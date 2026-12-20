//! Modèle local : llama.cpp déjà compilé (version b13512), chargé au
//! démarrage depuis ses DLL, et un fichier GGUF. Aucun appel réseau.
//!
//! Les liaisons sont écrites à la main d'après `llama/llama.h` de la même
//! version : changer de version de llama.cpp demande de relire ce fichier.
//! Des grandes structures de paramètres, on ne touche que quelques champs, dont
//! les décalages sont vérifiés sur les valeurs par défaut au chargement ; le reste
//! garde les valeurs par défaut de llama.cpp.
//!
//! **Processeur seul** (`couches_gpu` = 0, le défaut) : seul le moteur processeur
//! de ggml est chargé (`ggml-cpu-*.dll`, jamais `ggml-vulkan.dll`), la liste des
//! périphériques passée au modèle est vide et rien n'est délégué à une carte :
//! aucune mémoire graphique, même temporaire. Les fils de calcul (4 par défaut,
//! `VC_DIALOGUE_FILS`) passent en priorité basse, le reste du processus n'est pas touché.
//!
//! **Préfixe gardé** : la mémoire du modèle (cache KV) n'est plus vidée à chaque
//! réponse ; seuls les jetons qui suivent le plus long début commun avec la
//! génération précédente sont recalculés.

use crate::moteur::{Cerveau, FiltrePartiel, Message, Role, Tache};
use std::ffi::{CStr, CString, c_char, c_void};
use std::path::{Path, PathBuf};
use std::ptr;
use std::sync::{Arc, Mutex};
use std::time::Instant;

/// Version de llama.cpp pour laquelle ces liaisons sont écrites.
pub const VERSION_LLAMA: &str = "b13512";
/// Contexte en jetons : consignes, fiche, douze derniers échanges et réponse.
const CONTEXTE: u32 = 8192;
/// Jetons calculés en un lot : 512 suffit sur processeur (et borne la mémoire de calcul).
const LOT_PROCESSEUR: u32 = 512;
const LOT_CARTE: u32 = 2048;
/// Fils de calcul par défaut sur processeur (variable `VC_DIALOGUE_FILS`).
pub const FILS_DEFAUT: u32 = 4;
/// Modèle par défaut, relatif au dossier `dialogue/` : Gemma 4 E4B, calculé sur processeur.
pub const MODELE_DEFAUT: &str = "modeles/gemma4/gemma-4-E4B-it-Q3_K_S.gguf";

// --- Windows : chargement des DLL ---------------------------------------------

const LOAD_WITH_ALTERED_SEARCH_PATH: u32 = 0x8;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryExW(nom: *const u16, fichier: *mut c_void, options: u32) -> *mut c_void;
    fn GetProcAddress(module: *mut c_void, nom: *const c_char) -> *mut c_void;
    fn GetLastError() -> u32;
    fn FreeLibrary(module: *mut c_void) -> i32;
    fn GetModuleHandleW(nom: *const u16) -> *mut c_void;
    fn K32GetProcessMemoryInfo(processus: *mut c_void, compteurs: *mut [usize; 10], taille: u32) -> i32;
    fn K32GetModuleInformation(processus: *mut c_void, module: *mut c_void, info: *mut InfoModule, taille: u32) -> i32;
    fn GetCurrentProcess() -> *mut c_void;
    fn GetCurrentProcessId() -> u32;
    fn GetCurrentThread() -> *mut c_void;
    fn GetThreadPriority(fil: *mut c_void) -> i32;
    fn SetThreadPriority(fil: *mut c_void, priorite: i32) -> i32;
    fn CreateToolhelp32Snapshot(drapeaux: u32, processus: u32) -> *mut c_void;
    fn Thread32First(instantane: *mut c_void, entree: *mut EntreeFil) -> i32;
    fn Thread32Next(instantane: *mut c_void, entree: *mut EntreeFil) -> i32;
    fn OpenThread(acces: u32, heritable: i32, id: u32) -> *mut c_void;
    fn CloseHandle(h: *mut c_void) -> i32;
}

#[repr(C)]
struct InfoModule {
    base: *mut c_void,
    taille: u32,
    entree: *mut c_void,
}

#[repr(C)]
struct EntreeFil {
    taille: u32,
    usage: u32,
    id: u32,
    processus: u32,
    priorite_base: i32,
    priorite_delta: i32,
    drapeaux: u32,
}

/// Mémoire vive du processus : (ensemble de travail, mémoire privée), en octets. L'ensemble de travail
/// compte les pages du modèle lues depuis le fichier (projection, partageable) ; la mémoire privée, le reste.
pub fn memoire_processus() -> (u64, u64) {
    // PROCESS_MEMORY_COUNTERS_EX : cb, PageFaultCount, Peak/WorkingSetSize, …, PrivateUsage (dixième mot).
    let mut c = [0usize; 10];
    c[0] = size_of::<[usize; 10]>();
    unsafe {
        if K32GetProcessMemoryInfo(GetCurrentProcess(), &mut c, size_of::<[usize; 10]>() as u32) == 0 {
            return (0, 0);
        }
    }
    (c[2] as u64, c[9] as u64)
}

fn large(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

/// Priorité des fils de calcul : sous celle des fils d'Unreal (rendu, jeu, tâches de fond à « au-dessous de la normale »).
const PRIORITE_CALCUL: i32 = -2; // THREAD_PRIORITY_LOWEST

/// Passe en priorité basse les fils de calcul de llama.cpp : ceux d'OpenMP (`libomp.dll`, utilisé par
/// ggml-cpu), reconnus à leur adresse de départ. Les autres fils du processus (Unreal) ne sont pas touchés.
/// Renvoie le nombre de fils trouvés.
fn baisser_fils_calcul() -> usize {
    const TH32CS_SNAPTHREAD: u32 = 0x4;
    const THREAD_SET_INFORMATION: u32 = 0x20;
    const THREAD_QUERY_INFORMATION: u32 = 0x40;
    type Requete = unsafe extern "system" fn(*mut c_void, u32, *mut c_void, u32, *mut u32) -> i32;
    unsafe {
        let omp = GetModuleHandleW(large("libomp.dll").as_ptr());
        let ntdll = GetModuleHandleW(large("ntdll.dll").as_ptr());
        if omp.is_null() || ntdll.is_null() {
            return 0;
        }
        let mut info = InfoModule { base: ptr::null_mut(), taille: 0, entree: ptr::null_mut() };
        if K32GetModuleInformation(GetCurrentProcess(), omp, &mut info, size_of::<InfoModule>() as u32) == 0 {
            return 0;
        }
        let q = GetProcAddress(ntdll, c"NtQueryInformationThread".as_ptr());
        if q.is_null() {
            return 0;
        }
        let requete: Requete = std::mem::transmute(q);
        let (debut, fin) = (info.base as usize, info.base as usize + info.taille as usize);
        let instantane = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
        if instantane.is_null() || instantane as isize == -1 {
            return 0;
        }
        let moi = GetCurrentProcessId();
        let mut e = EntreeFil { taille: size_of::<EntreeFil>() as u32, usage: 0, id: 0, processus: 0, priorite_base: 0, priorite_delta: 0, drapeaux: 0 };
        let mut n = 0;
        let mut ok = Thread32First(instantane, &mut e);
        while ok != 0 {
            if e.processus == moi {
                let h = OpenThread(THREAD_QUERY_INFORMATION | THREAD_SET_INFORMATION, 0, e.id);
                if !h.is_null() {
                    let mut depart: usize = 0;
                    // 9 : ThreadQuerySetWin32StartAddress
                    let r = requete(h, 9, (&mut depart as *mut usize).cast(), size_of::<usize>() as u32, ptr::null_mut());
                    if r == 0 && (debut..fin).contains(&depart) {
                        n += 1;
                        if GetThreadPriority(h) != PRIORITE_CALCUL {
                            SetThreadPriority(h, PRIORITE_CALCUL);
                        }
                    }
                    CloseHandle(h);
                }
            }
            e.taille = size_of::<EntreeFil>() as u32;
            ok = Thread32Next(instantane, &mut e);
        }
        CloseHandle(instantane);
        n
    }
}

/// Le fil qui appelle passe en priorité basse le temps d'une génération (il calcule aussi), puis retrouve la sienne.
struct PrioriteBasse(i32);

impl PrioriteBasse {
    fn prendre() -> Self {
        unsafe {
            let avant = GetThreadPriority(GetCurrentThread());
            SetThreadPriority(GetCurrentThread(), PRIORITE_CALCUL);
            PrioriteBasse(avant)
        }
    }
}

impl Drop for PrioriteBasse {
    fn drop(&mut self) {
        unsafe { SetThreadPriority(GetCurrentThread(), self.0) };
    }
}

fn ouvrir_dll(chemin: &Path) -> Result<*mut c_void, String> {
    use std::os::windows::ffi::OsStrExt;
    let large: Vec<u16> = chemin.as_os_str().encode_wide().chain(Some(0)).collect();
    // Avec un chemin absolu, les DLL dont celle-ci dépend sont cherchées à côté d'elle.
    let h = unsafe { LoadLibraryExW(large.as_ptr(), ptr::null_mut(), LOAD_WITH_ALTERED_SEARCH_PATH) };
    if h.is_null() {
        return Err(format!("impossible d'ouvrir {} (erreur Windows {})", chemin.display(), unsafe {
            GetLastError()
        }));
    }
    Ok(h)
}

fn symbole(module: *mut c_void, nom: &str) -> Result<*mut c_void, String> {
    let c = CString::new(nom).unwrap();
    let f = unsafe { GetProcAddress(module, c.as_ptr()) };
    if f.is_null() {
        return Err(format!("fonction {nom} absente : version de llama.cpp différente de {VERSION_LLAMA} ?"));
    }
    Ok(f)
}

// --- Types de llama.h ---------------------------------------------------------

type Jeton = i32;

/// `llama_model_params` ou `llama_context_params`, vues comme un bloc d'octets
/// plus grand que la vraie structure (80 et ~150 octets). Sous Windows x64,
/// ces structures passent toujours par adresse : la taille en trop ne gêne pas.
#[repr(C)]
#[derive(Clone, Copy)]
struct Params([u64; 64]);

impl Params {
    fn octets(&mut self) -> *mut u8 {
        self.0.as_mut_ptr() as *mut u8
    }
    fn mettre_i32(&mut self, octet: usize, valeur: i32) {
        assert!(octet.is_multiple_of(4) && octet + 4 <= size_of::<Self>());
        unsafe { self.octets().add(octet).cast::<i32>().write(valeur) }
    }
    fn lire_i32(&self, octet: usize) -> i32 {
        assert!(octet.is_multiple_of(4) && octet + 4 <= size_of::<Self>());
        unsafe { (self.0.as_ptr() as *const u8).add(octet).cast::<i32>().read() }
    }
    fn lire_f32(&self, octet: usize) -> f32 {
        f32::from_bits(self.lire_i32(octet) as u32)
    }
    fn mettre_bool(&mut self, octet: usize, valeur: bool) {
        assert!(octet < size_of::<Self>());
        unsafe { self.octets().add(octet).write(valeur as u8) }
    }
    fn lire_u8(&self, octet: usize) -> u8 {
        unsafe { (self.0.as_ptr() as *const u8).add(octet).read() }
    }
    fn mettre_ptr(&mut self, octet: usize, valeur: *mut c_void) {
        assert!(octet.is_multiple_of(8) && octet + 8 <= size_of::<Self>());
        unsafe { self.octets().add(octet).cast::<*mut c_void>().write(valeur) }
    }
}

// Décalages des champs utilisés (llama.h, b13512 ; Windows x64).
// llama_model_params : devices (pointeur), tensor_buft_overrides (pointeur), n_gpu_layers…
const MODELE_DEVICES: usize = 0;
const MODELE_N_GPU_LAYERS: usize = 16;
// llama_context_params : neuf entiers de 32 bits, cinq énumérations, sept réels, un entier,
// deux pointeurs (cb_eval), type_k, type_v, un size_t, un réel, deux pointeurs (abort), puis les booléens.
const CONTEXTE_N_CTX: usize = 0;
const CONTEXTE_N_BATCH: usize = 4;
const CONTEXTE_N_UBATCH: usize = 8;
const CONTEXTE_N_SEQ_MAX: usize = 12;
const CONTEXTE_N_THREADS: usize = 28;
const CONTEXTE_N_THREADS_BATCH: usize = 32;
const CONTEXTE_FLASH_ATTN: usize = 52;
const CONTEXTE_YARN_EXT_FACTOR: usize = 64;
const CONTEXTE_TYPE_K: usize = 104;
const CONTEXTE_TYPE_V: usize = 108;
const CONTEXTE_EMBEDDINGS: usize = 144;
const CONTEXTE_OFFLOAD_KQV: usize = 145;
const CONTEXTE_OP_OFFLOAD: usize = 147;
const CONTEXTE_SWA_FULL: usize = 148;
// ggml_type
const GGML_TYPE_F16: i32 = 1;
const GGML_TYPE_Q8_0: i32 = 8;
const FLASH_ATTN_AUTO: i32 = -1;
const FLASH_ATTN_OUI: i32 = 1;

/// Les valeurs par défaut connues de llama.cpp aux décalages qu'on modifie : sinon, la structure
/// a changé (autre version) et l'on refuse plutôt que d'écrire au mauvais endroit.
fn verifier_decalages(pm: &Params, pc: &Params) -> Result<(), String> {
    let attendu = [
        ("n_seq_max", pc.lire_i32(CONTEXTE_N_SEQ_MAX) == 1),
        ("flash_attn_type", pc.lire_i32(CONTEXTE_FLASH_ATTN) == FLASH_ATTN_AUTO),
        ("yarn_ext_factor", pc.lire_f32(CONTEXTE_YARN_EXT_FACTOR) == -1.0),
        ("type_k", pc.lire_i32(CONTEXTE_TYPE_K) == GGML_TYPE_F16),
        ("type_v", pc.lire_i32(CONTEXTE_TYPE_V) == GGML_TYPE_F16),
        ("embeddings", pc.lire_u8(CONTEXTE_EMBEDDINGS) == 0),
        ("offload_kqv", pc.lire_u8(CONTEXTE_OFFLOAD_KQV) == 1),
        ("op_offload", pc.lire_u8(CONTEXTE_OP_OFFLOAD) == 1),
        ("n_threads", pc.lire_i32(CONTEXTE_N_THREADS) > 0 && pc.lire_i32(CONTEXTE_N_THREADS_BATCH) > 0),
        ("devices", pm.lire_i32(MODELE_DEVICES) == 0 && pm.lire_i32(MODELE_DEVICES + 4) == 0),
    ];
    match attendu.iter().find(|(_, ok)| !ok) {
        None => Ok(()),
        Some((champ, _)) => Err(format!(
            "paramètres de llama.cpp inattendus ({champ}) : version différente de {VERSION_LLAMA} ? relire llama/llama.h"
        )),
    }
}

#[repr(C)]
struct ParamsChaine {
    no_perf: bool,
}

#[repr(C)]
struct MessageChat {
    role: *const c_char,
    content: *const c_char,
}

#[repr(C)]
struct Lot {
    n_tokens: i32,
    token: *mut Jeton,
    embd: *mut f32,
    pos: *mut i32,
    n_seq_id: *mut i32,
    seq_id: *mut *mut i32,
    logits: *mut i8,
}

#[repr(C)]
#[derive(Clone, Copy)]
struct Candidat {
    id: Jeton,
    logit: f32,
    p: f32,
}

#[repr(C)]
struct Candidats {
    data: *mut Candidat,
    size: usize,
    selected: i64,
    sorted: bool,
}

type Ptr = *mut c_void;
type Journal = extern "C" fn(niveau: i32, texte: *const c_char, donnees: Ptr);

/// Fonctions de llama.dll utilisées ici.
struct Llama {
    backend_init: unsafe extern "C" fn(),
    model_default_params: unsafe extern "C" fn() -> Params,
    context_default_params: unsafe extern "C" fn() -> Params,
    sampler_chain_default_params: unsafe extern "C" fn() -> ParamsChaine,
    model_load_from_file: unsafe extern "C" fn(*const c_char, Params) -> Ptr,
    model_free: unsafe extern "C" fn(Ptr),
    init_from_model: unsafe extern "C" fn(Ptr, Params) -> Ptr,
    free: unsafe extern "C" fn(Ptr),
    get_memory: unsafe extern "C" fn(Ptr) -> Ptr,
    memory_clear: unsafe extern "C" fn(Ptr, bool),
    memory_seq_rm: unsafe extern "C" fn(Ptr, i32, i32, i32) -> bool,
    memory_seq_pos_min: unsafe extern "C" fn(Ptr, i32) -> i32,
    memory_seq_pos_max: unsafe extern "C" fn(Ptr, i32) -> i32,
    model_get_vocab: unsafe extern "C" fn(Ptr) -> Ptr,
    model_chat_template: unsafe extern "C" fn(Ptr, *const c_char) -> *const c_char,
    chat_apply_template: unsafe extern "C" fn(*const c_char, *const MessageChat, usize, bool, *mut c_char, i32) -> i32,
    tokenize: unsafe extern "C" fn(Ptr, *const c_char, i32, *mut Jeton, i32, bool, bool) -> i32,
    token_to_piece: unsafe extern "C" fn(Ptr, Jeton, *mut c_char, i32, i32, bool) -> i32,
    batch_get_one: unsafe extern "C" fn(*mut Jeton, i32) -> Lot,
    decode: unsafe extern "C" fn(Ptr, Lot) -> i32,
    sampler_chain_init: unsafe extern "C" fn(ParamsChaine) -> Ptr,
    sampler_chain_add: unsafe extern "C" fn(Ptr, Ptr),
    sampler_init_grammar: unsafe extern "C" fn(Ptr, *const c_char, *const c_char) -> Ptr,
    sampler_init_top_k: unsafe extern "C" fn(i32) -> Ptr,
    sampler_init_top_p: unsafe extern "C" fn(f32, usize) -> Ptr,
    sampler_init_min_p: unsafe extern "C" fn(f32, usize) -> Ptr,
    sampler_init_temp: unsafe extern "C" fn(f32) -> Ptr,
    sampler_init_dist: unsafe extern "C" fn(u32) -> Ptr,
    sampler_sample: unsafe extern "C" fn(Ptr, Ptr, i32) -> Jeton,
    sampler_apply: unsafe extern "C" fn(Ptr, *mut Candidats),
    sampler_accept: unsafe extern "C" fn(Ptr, Jeton),
    sampler_free: unsafe extern "C" fn(Ptr),
    vocab_is_eog: unsafe extern "C" fn(Ptr, Jeton) -> bool,
    vocab_n_tokens: unsafe extern "C" fn(Ptr) -> i32,
    get_logits_ith: unsafe extern "C" fn(Ptr, i32) -> *mut f32,
    log_set: unsafe extern "C" fn(Option<Journal>, Ptr),
}

macro_rules! lier {
    ($dll:expr, $($champ:ident),* $(,)?) => {
        Llama { $($champ: unsafe { std::mem::transmute::<*mut c_void, _>(symbole($dll, concat!("llama_", stringify!($champ)))?) },)* }
    };
}

#[allow(clippy::missing_transmute_annotations)] // chaque type est celui du champ
impl Llama {
    fn lier(dll: *mut c_void) -> Result<Self, String> {
        Ok(lier!(
            dll,
            backend_init,
            model_default_params,
            context_default_params,
            sampler_chain_default_params,
            model_load_from_file,
            model_free,
            init_from_model,
            free,
            get_memory,
            memory_clear,
            memory_seq_rm,
            memory_seq_pos_min,
            memory_seq_pos_max,
            model_get_vocab,
            model_chat_template,
            chat_apply_template,
            tokenize,
            token_to_piece,
            batch_get_one,
            decode,
            sampler_chain_init,
            sampler_chain_add,
            sampler_init_grammar,
            sampler_init_top_k,
            sampler_init_top_p,
            sampler_init_min_p,
            sampler_init_temp,
            sampler_init_dist,
            sampler_sample,
            sampler_apply,
            sampler_accept,
            sampler_free,
            vocab_is_eog,
            vocab_n_tokens,
            get_logits_ith,
            log_set,
        ))
    }
}

extern "C" fn silence(_: i32, _: *const c_char, _: Ptr) {}

// --- Le cerveau ---------------------------------------------------------------

/// La réplique en train de s'écrire, lisible depuis un autre fil (`vc_dialogue_partiel`).
#[derive(Debug, Clone, Default, serde::Serialize)]
pub struct Partiel {
    /// Une génération est en cours (entre le début et la fin d'une réplique, d'un souvenir…).
    pub actif: bool,
    /// « replique », « souvenir » ou « portrait » : seule une réplique s'affiche.
    pub sorte: &'static str,
    /// Numéro de la génération dans cette réplique : 1, puis 2, 3… quand le moteur la refait.
    pub generation: u32,
    /// La réplique a été recommencée (generation > 1) : le texte repart de zéro.
    pub recommence: bool,
    /// Ce qui peut déjà s'afficher : mots entiers, contrôlés (rien d'un secret ni d'un nom inventé).
    pub texte: String,
    /// Le texte de la réplique est fini dans cette génération (le reste de la réponse suit).
    pub complet: bool,
    /// Jetons produits dans cette génération.
    pub jetons: u32,
    /// Change à chaque mise à jour : inutile de relire si elle n'a pas bougé.
    pub version: u64,
}

/// Mesures cumulées depuis le chargement (`essai` les affiche).
#[derive(Debug, Clone, Default)]
pub struct Mesures {
    pub generations: u32,
    /// Jetons des invites, dont ceux repris du cache (début commun avec la génération précédente).
    pub jetons_invite: u64,
    pub jetons_repris: u64,
    /// Temps de lecture de l'invite (jusqu'au premier jeton), en secondes.
    pub s_invite: f64,
    pub s_invite_max: f64,
    pub jetons_produits: u64,
    /// Jetons imposés par la grammaire, calculés par lots sans tirage.
    pub jetons_imposes: u64,
    pub s_production: f64,
    /// Fils de calcul d'OpenMP trouvés et passés en priorité basse.
    pub fils_baisses: usize,
    /// Invites calculées d'avance (`preparer`) et leur durée.
    pub prechargements: u32,
    pub s_prechargement: f64,
}

pub struct CerveauLocal {
    f: Llama,
    modele: Ptr,
    contexte: Ptr,
    vocab: Ptr,
    /// Modèle de mise en forme de la conversation, lu dans le GGUF.
    gabarit: Option<CString>,
    /// Le gabarit connaît un bloc de réflexion (`<think>`), qu'on laisse vide.
    reflexion: bool,
    /// Jetons présents dans la mémoire du modèle (séquence 0), dans l'ordre.
    cache: Vec<Jeton>,
    /// Lot maximal passé à `llama_decode`.
    lot: usize,
    /// Garder le début commun (faux avec `VC_SANS_PREFIXE`, pour mesurer).
    prefixe: bool,
    /// Calculer d'un coup les textes imposés par la grammaire (faux avec `VC_SANS_IMPOSE`).
    imposer: bool,
    pub couches_gpu: u32,
    pub fils: u32,
    partiel: Arc<Mutex<Partiel>>,
    filtre: Option<FiltrePartiel>,
    mesures: Mesures,
}

// Les pointeurs ne servent qu'à travers `&mut self` : un seul fil à la fois.
unsafe impl Send for CerveauLocal {}

/// Dossier des DLL de llama.cpp : variable `VC_LLAMA`, sinon à côté du
/// programme, sinon `llama/b13512` du dépôt (développement).
pub fn dossier_llama() -> PathBuf {
    if let Some(d) = std::env::var_os("VC_LLAMA") {
        return d.into();
    }
    if let Ok(exe) = std::env::current_exe()
        && let Some(d) = exe.parent()
        && d.join("llama.dll").exists()
    {
        return d.to_path_buf();
    }
    Path::new(env!("CARGO_MANIFEST_DIR")).join("llama").join(VERSION_LLAMA)
}

/// Fils de calcul : `fils` s'il n'est pas nul, sinon `VC_DIALOGUE_FILS`, sinon 4.
pub fn fils_voulus(fils: u32) -> u32 {
    if fils > 0 {
        return fils;
    }
    std::env::var("VC_DIALOGUE_FILS").ok().and_then(|v| v.trim().parse().ok()).filter(|&n| n > 0).unwrap_or(FILS_DEFAUT)
}

/// Le meilleur moteur processeur de ggml pour cette machine (`ggml-cpu-*.dll`, note la plus haute de
/// `ggml_backend_score`, 0 : jeu d'instructions absent), comme le ferait `ggml_backend_load_all`, mais
/// sans jamais ouvrir un moteur pour carte graphique.
fn meilleur_moteur_processeur(dossier: &Path) -> Result<PathBuf, String> {
    let mut meilleur: Option<(i32, PathBuf)> = None;
    let entrees = std::fs::read_dir(dossier).map_err(|e| format!("{} : {e}", dossier.display()))?;
    for e in entrees.flatten() {
        let nom = e.file_name().to_string_lossy().to_lowercase();
        if !(nom.starts_with("ggml-cpu") && nom.ends_with(".dll")) {
            continue;
        }
        let chemin = e.path();
        let Ok(h) = ouvrir_dll(&chemin) else { continue };
        let note = unsafe {
            let f = GetProcAddress(h, c"ggml_backend_score".as_ptr());
            let note = if f.is_null() {
                1
            } else {
                std::mem::transmute::<*mut c_void, unsafe extern "C" fn() -> i32>(f)()
            };
            FreeLibrary(h);
            note
        };
        if note > 0 && meilleur.as_ref().is_none_or(|(n, _)| note > *n) {
            meilleur = Some((note, chemin));
        }
    }
    meilleur.map(|(_, c)| c).ok_or_else(|| format!("aucun ggml-cpu*.dll utilisable dans {}", dossier.display()))
}

impl CerveauLocal {
    /// `couches_gpu` : couches du modèle placées sur la carte graphique (0 : processeur seul, rien sur la carte).
    pub fn charger(chemin: &Path, couches_gpu: u32) -> Result<Self, String> {
        Self::charger_avec(&dossier_llama(), chemin, couches_gpu, 0)
    }

    /// `fils` : fils de calcul (0 : `VC_DIALOGUE_FILS`, sinon 4).
    pub fn charger_avec(dossier: &Path, chemin: &Path, couches_gpu: u32, fils: u32) -> Result<Self, String> {
        let dossier = std::path::absolute(dossier).map_err(|e| e.to_string())?;
        if !chemin.exists() {
            return Err(format!("modèle introuvable : {}", chemin.display()));
        }
        let processeur_seul = couches_gpu == 0;
        let fils = fils_voulus(fils);
        let ggml = ouvrir_dll(&dossier.join("ggml.dll"))?;
        let dll = ouvrir_dll(&dossier.join("llama.dll"))?;
        let f = Llama::lier(dll)?;
        unsafe {
            if std::env::var_os("VC_LLAMA_JOURNAL").is_none() {
                (f.log_set)(Some(silence), ptr::null_mut());
            }
            (f.backend_init)();
            if processeur_seul {
                // Le moteur processeur seul : ggml-vulkan.dll n'est jamais ouvert, aucune carte n'est vue.
                let charger_un: unsafe extern "C" fn(*const c_char) -> Ptr =
                    std::mem::transmute(symbole(ggml, "ggml_backend_load")?);
                let cpu = meilleur_moteur_processeur(&dossier)?;
                let c = CString::new(cpu.to_string_lossy().as_bytes()).map_err(|e| e.to_string())?;
                if charger_un(c.as_ptr()).is_null() {
                    return Err(format!("ggml n'a pas pu charger {}", cpu.display()));
                }
            } else {
                // Vulkan et processeur : DLL séparées, chargées depuis le même dossier.
                let charger_tout: unsafe extern "C" fn(*const c_char) =
                    std::mem::transmute(symbole(ggml, "ggml_backend_load_all_from_path")?);
                let d = CString::new(dossier.to_string_lossy().as_bytes()).map_err(|e| e.to_string())?;
                charger_tout(d.as_ptr());
            }
        }

        let mut pm = unsafe { (f.model_default_params)() };
        let mut pc = unsafe { (f.context_default_params)() };
        verifier_decalages(&pm, &pc)?;
        // Liste de périphériques vide (terminée par nul) : même si un autre moteur était déjà chargé
        // dans le processus, le modèle n'en voit aucun.
        static AUCUN: [usize; 1] = [0];
        if processeur_seul {
            pm.mettre_ptr(MODELE_DEVICES, AUCUN.as_ptr() as *mut c_void);
        }
        pm.mettre_i32(MODELE_N_GPU_LAYERS, couches_gpu.min(i32::MAX as u32) as i32);
        let c = CString::new(chemin.to_string_lossy().as_bytes()).map_err(|e| e.to_string())?;
        let modele = unsafe { (f.model_load_from_file)(c.as_ptr(), pm) };
        if modele.is_null() {
            return Err(format!("llama.cpp n'a pas pu lire {}", chemin.display()));
        }

        let lot = if processeur_seul { LOT_PROCESSEUR } else { LOT_CARTE };
        pc.mettre_i32(CONTEXTE_N_CTX, CONTEXTE as i32);
        pc.mettre_i32(CONTEXTE_N_BATCH, lot as i32);
        pc.mettre_i32(CONTEXTE_N_UBATCH, lot as i32);
        // Toute l'attention glissante (SWA) gardée : le début commun reste réutilisable.
        pc.mettre_bool(CONTEXTE_SWA_FULL, true);
        if processeur_seul {
            pc.mettre_i32(CONTEXTE_N_THREADS, fils as i32);
            pc.mettre_i32(CONTEXTE_N_THREADS_BATCH, fils as i32);
            // Cache KV en f16 (476 Mo pour Gemma 4 E4B, 8192 jetons). Quantifié en q8_0 (avec l'attention
            // « flash », qu'il exige), il ne pèse que la moitié, mais avec b13512 sur processeur, la mémoire
            // devient fausse dès qu'on retire la fin d'une séquence (réponses absurdes) : voir LISEZMOI.md.
            // `VC_KV_Q8=1` le remet, pour réessayer avec une autre version de llama.cpp.
            if std::env::var_os("VC_KV_Q8").is_some() {
                pc.mettre_i32(CONTEXTE_FLASH_ATTN, FLASH_ATTN_OUI);
                pc.mettre_i32(CONTEXTE_TYPE_K, GGML_TYPE_Q8_0);
                pc.mettre_i32(CONTEXTE_TYPE_V, GGML_TYPE_Q8_0);
            }
            pc.mettre_bool(CONTEXTE_OFFLOAD_KQV, false);
            pc.mettre_bool(CONTEXTE_OP_OFFLOAD, false);
        }
        let contexte = unsafe { (f.init_from_model)(modele, pc) };
        if contexte.is_null() {
            unsafe { (f.model_free)(modele) };
            return Err("llama.cpp n'a pas pu créer le contexte (mémoire ?)".into());
        }
        let vocab = unsafe { (f.model_get_vocab)(modele) };
        let gabarit = unsafe {
            let g = (f.model_chat_template)(modele, ptr::null());
            (!g.is_null()).then(|| CStr::from_ptr(g).to_owned())
        };
        let reflexion = gabarit.as_ref().is_some_and(|g| g.to_bytes().windows(7).any(|w| w == b"<think>"));
        Ok(Self {
            f,
            modele,
            contexte,
            vocab,
            gabarit,
            reflexion,
            cache: Vec::new(),
            lot: lot as usize,
            prefixe: std::env::var_os("VC_SANS_PREFIXE").is_none(),
            imposer: std::env::var_os("VC_SANS_IMPOSE").is_none(),
            couches_gpu,
            fils: if processeur_seul { fils } else { 0 },
            partiel: Arc::new(Mutex::new(Partiel::default())),
            filtre: None,
            mesures: Mesures::default(),
        })
    }

    /// La réplique en cours, partagée avec les autres fils (voir `ffi::vc_dialogue_partiel`).
    pub fn partiel(&self) -> Arc<Mutex<Partiel>> {
        self.partiel.clone()
    }

    pub fn mesures(&self) -> &Mesures {
        &self.mesures
    }

    fn maj_partiel(&self, m: impl FnOnce(&mut Partiel)) {
        if let Ok(mut p) = self.partiel.lock() {
            m(&mut p);
            p.version += 1;
        }
    }

    /// Vide la mémoire du modèle (après une erreur, l'état n'est plus sûr).
    fn oublier_cache(&mut self) {
        unsafe { (self.f.memory_clear)((self.f.get_memory)(self.contexte), true) };
        self.cache.clear();
    }

    /// Met `jetons` dans la mémoire du modèle : garde le plus long début commun avec ce qui y est
    /// déjà, retire le reste, et ne calcule que la fin (au moins le dernier jeton, pour ses logits).
    /// Renvoie le nombre de jetons repris.
    fn lire_invite(&mut self, jetons: &[Jeton]) -> Result<usize, String> {
        let f = &self.f;
        let mem = unsafe { (f.get_memory)(self.contexte) };
        let mut commun = if self.prefixe {
            self.cache.iter().zip(jetons).take_while(|(a, b)| a == b).count().min(jetons.len().saturating_sub(1))
        } else {
            0
        };
        let coherent = unsafe { (f.memory_seq_pos_max)(mem, 0) } == self.cache.len() as i32 - 1;
        let garde = commun > 0
            && coherent
            && unsafe { (f.memory_seq_rm)(mem, 0, commun as i32, -1) }
            // Le début doit être entier (une attention glissante non gardée l'aurait rogné).
            && unsafe { (f.memory_seq_pos_min)(mem, 0) } <= 0;
        if !garde {
            commun = 0;
            self.oublier_cache();
        }
        self.cache.truncate(commun);
        let mut reste = jetons[commun..].to_vec();
        for morceau in reste.chunks_mut(self.lot) {
            if unsafe { (self.f.decode)(self.contexte, (self.f.batch_get_one)(morceau.as_mut_ptr(), morceau.len() as i32)) } != 0 {
                self.oublier_cache();
                return Err("échec du calcul de la conversation".into());
            }
            self.cache.extend_from_slice(morceau);
        }
        Ok(commun)
    }

    /// La conversation mise en forme pour ce modèle, prête pour sa réponse.
    fn invite(&self, systeme: &str, echanges: &[Message]) -> Result<String, String> {
        let textes: Vec<(CString, CString)> = std::iter::once(("system", systeme))
            .chain(echanges.iter().map(|m| {
                (
                    match m.role {
                        Role::Camille => "user",
                        Role::Personnage => "assistant",
                    },
                    m.texte.as_str(),
                )
            }))
            .map(|(r, t)| Ok((CString::new(r).unwrap(), CString::new(t).map_err(|e| e.to_string())?)))
            .collect::<Result<_, String>>()?;
        let msgs: Vec<MessageChat> =
            textes.iter().map(|(r, t)| MessageChat { role: r.as_ptr(), content: t.as_ptr() }).collect();
        let total: usize = textes.iter().map(|(_, t)| t.as_bytes().len()).sum();
        let chatml = CString::new("chatml").unwrap();
        let mut gabarits: Vec<&CStr> = self.gabarit.iter().map(|g| g.as_c_str()).collect();
        gabarits.push(&chatml);
        for g in gabarits {
            let mut tampon = vec![0u8; total * 2 + 1024];
            let appliquer = |t: &mut Vec<u8>| unsafe {
                (self.f.chat_apply_template)(g.as_ptr(), msgs.as_ptr(), msgs.len(), true, t.as_mut_ptr().cast(), t.len() as i32)
            };
            let mut n = appliquer(&mut tampon);
            if n > tampon.len() as i32 {
                tampon.resize(n as usize, 0);
                n = appliquer(&mut tampon);
            }
            if n >= 0 {
                tampon.truncate(n as usize);
                let mut s = String::from_utf8(tampon).map_err(|e| e.to_string())?;
                if self.reflexion {
                    // Réponse directe, comme le gabarit sans réflexion des modèles Qwen.
                    s.push_str("<think>\n\n</think>\n\n");
                }
                return Ok(s);
            }
        }
        Err("aucun gabarit de conversation ne convient à ce modèle".into())
    }

    fn jetons(&self, texte: &str) -> Result<Vec<Jeton>, String> {
        self.decouper(texte, true)
    }

    /// `debut` : texte du début de l'invite (jeton de début ajouté, balises spéciales lues).
    fn decouper(&self, texte: &str, debut: bool) -> Result<Vec<Jeton>, String> {
        let n = texte.len() as i32;
        let decouper = |v: &mut Vec<Jeton>| unsafe {
            (self.f.tokenize)(self.vocab, texte.as_ptr().cast(), n, v.as_mut_ptr(), v.len() as i32, debut, debut)
        };
        let mut v = vec![0; texte.len() + 16];
        let mut k = decouper(&mut v);
        if k < 0 {
            v.resize((-k) as usize, 0);
            k = decouper(&mut v);
        }
        if k < 0 {
            return Err("découpage en jetons impossible".into());
        }
        v.truncate(k as usize);
        Ok(v)
    }

    fn morceau(&self, jeton: Jeton, sortie: &mut Vec<u8>) {
        let mut b = [0u8; 256];
        let n = unsafe { (self.f.token_to_piece)(self.vocab, jeton, b.as_mut_ptr().cast(), b.len() as i32, 0, false) };
        if n > 0 {
            sortie.extend_from_slice(&b[..n as usize]);
        }
    }

    /// Les jetons d'un texte imposé, acceptés un à un par la grammaire. S'arrête au premier refusé
    /// (découpage différent de celui qu'attend la grammaire) : le modèle reprend alors la main.
    fn accepter_impose(&self, g: Ptr, texte: &str) -> Result<Vec<Jeton>, String> {
        let mut v = self.decouper(texte, false)?;
        let mut n = 0;
        for &j in &v {
            let mut un = [Candidat { id: j, logit: 1.0, p: 0.0 }];
            let mut c = Candidats { data: un.as_mut_ptr(), size: 1, selected: -1, sorted: false };
            unsafe {
                (self.f.sampler_apply)(g, &mut c);
                if un[0].logit == f32::NEG_INFINITY {
                    break;
                }
                (self.f.sampler_accept)(g, j);
            }
            n += 1;
        }
        v.truncate(n);
        Ok(v)
    }

    fn liberer_echantillonneurs(&self, chaine: Ptr, gram: Option<Ptr>) {
        unsafe {
            (self.f.sampler_free)(chaine);
            if let Some(g) = gram {
                (self.f.sampler_free)(g);
            }
        }
    }

    /// Chaîne de tirage libre (sans grammaire), et grammaire à part, ou aucune.
    fn echantillonneurs(&self, grammaire: Option<&str>) -> Result<(Ptr, Option<Ptr>), String> {
        let f = &self.f;
        unsafe {
            let g = match grammaire {
                Some(g) => {
                    let g = CString::new(g).map_err(|e| e.to_string())?;
                    let racine = CString::new("root").unwrap();
                    let s = (f.sampler_init_grammar)(self.vocab, g.as_ptr(), racine.as_ptr());
                    if s.is_null() {
                        return Err("grammaire refusée par llama.cpp".into());
                    }
                    Some(s)
                }
                None => None,
            };
            let chaine = (f.sampler_chain_init)((f.sampler_chain_default_params)());
            (f.sampler_chain_add)(chaine, (f.sampler_init_top_k)(40));
            (f.sampler_chain_add)(chaine, (f.sampler_init_top_p)(0.95, 1));
            (f.sampler_chain_add)(chaine, (f.sampler_init_min_p)(0.05, 1));
            (f.sampler_chain_add)(chaine, (f.sampler_init_temp)(0.7));
            // Graine tirée par llama.cpp : deux fois la même question, deux tournures.
            (f.sampler_chain_add)(chaine, (f.sampler_init_dist)(0xFFFF_FFFF));
            Ok((chaine, g))
        }
    }

    /// Jeton suivant. Comme llama.cpp lui-même : on tire librement, et on ne
    /// vérifie que ce jeton avec la grammaire ; s'il est refusé seulement,
    /// la grammaire filtre tout le vocabulaire (bien plus lent) et on retire.
    fn tirer(&self, chaine: Ptr, grammaire: Option<Ptr>) -> Result<Jeton, String> {
        let f = &self.f;
        let mut j = unsafe { (f.sampler_sample)(chaine, self.contexte, -1) };
        let Some(g) = grammaire else { return Ok(j) };
        unsafe {
            let mut un = [Candidat { id: j, logit: 1.0, p: 0.0 }];
            let mut c = Candidats { data: un.as_mut_ptr(), size: 1, selected: -1, sorted: false };
            (f.sampler_apply)(g, &mut c);
            if (*c.data).logit == f32::NEG_INFINITY {
                let n = (f.vocab_n_tokens)(self.vocab) as usize;
                let logits = std::slice::from_raw_parts((f.get_logits_ith)(self.contexte, -1), n);
                let mut tous: Vec<Candidat> =
                    logits.iter().enumerate().map(|(i, &l)| Candidat { id: i as Jeton, logit: l, p: 0.0 }).collect();
                let mut c = Candidats { data: tous.as_mut_ptr(), size: n, selected: -1, sorted: false };
                (f.sampler_apply)(g, &mut c);
                (f.sampler_apply)(chaine, &mut c);
                if c.selected < 0 || c.selected as usize >= c.size {
                    return Err("la grammaire n'admet aucun jeton".into());
                }
                j = (*c.data.add(c.selected as usize)).id;
            }
            (f.sampler_accept)(g, j);
        }
        Ok(j)
    }
}

/// La règle `root` d'une grammaire, quand elle n'est qu'une suite de textes fixes et de valeurs :
/// `root ::= "{\"a\": " x ", \"b\": " y "}"` → les textes fixes, un de plus que les valeurs.
/// Ces textes, imposés, sont calculés d'un coup au lieu d'être tirés jeton par jeton.
pub(crate) fn squelette(grammaire: &str) -> Option<Vec<String>> {
    let regle = grammaire.lines().find_map(|l| l.trim().strip_prefix("root ::="))?;
    let mut textes = vec![String::new()];
    let mut car = regle.trim().chars().peekable();
    let mut valeur_avant = false;
    while let Some(c) = car.next() {
        match c {
            ' ' => {}
            '"' => {
                let t = textes.last_mut()?;
                loop {
                    match car.next()? {
                        '"' => break,
                        '\\' => match car.next()? {
                            'n' => t.push('\n'),
                            't' => t.push('\t'),
                            c => t.push(c),
                        },
                        c => t.push(c),
                    }
                }
                valeur_avant = false;
            }
            c if c.is_ascii_alphanumeric() || c == '_' || c == '-' => {
                while car.peek().is_some_and(|c| c.is_ascii_alphanumeric() || *c == '_' || *c == '-') {
                    car.next();
                }
                // Deux valeurs de suite : rien de fixe entre elles, on ne sait pas où finit la première.
                if valeur_avant {
                    return None;
                }
                textes.push(String::new());
                valeur_avant = true;
            }
            _ => return None, // alternatives, groupes, répétitions : pas un simple squelette
        }
    }
    Some(textes)
}

/// La part d'un texte imposé qu'on calcule d'avance : sans les espaces de la fin. Découpée seule,
/// une espace finale ferait un jeton isolé que le modèle ne voit jamais à l'entraînement (` "` y est un
/// seul jeton) : il perdait alors le fil et écrivait n'importe quoi dans la valeur suivante.
fn imposable(t: &str) -> &str {
    t.trim_end()
}

/// Longueur (en octets) de la valeur JSON complète au début de `t` : chaîne, tableau, booléen ; sinon aucune.
pub(crate) fn fin_valeur(t: &str) -> Option<usize> {
    let mut profondeur = 0;
    let mut chaine = false;
    let mut echappe = false;
    for (i, c) in t.char_indices() {
        if chaine {
            match (echappe, c) {
                (true, _) => echappe = false,
                (false, '\\') => echappe = true,
                (false, '"') => {
                    chaine = false;
                    if profondeur == 0 {
                        return Some(i + 1);
                    }
                }
                _ => {}
            }
            continue;
        }
        match c {
            '"' => chaine = true,
            '[' | '{' => profondeur += 1,
            ']' | '}' => {
                profondeur -= 1;
                if profondeur == 0 {
                    return Some(i + 1);
                }
            }
            // Espaces avant la valeur : laissés au modèle à la fin du texte imposé (voir `imposable`).
            c if profondeur == 0 && c.is_whitespace() => {}
            _ if profondeur == 0 => {
                for mot in ["true", "false", "null"] {
                    if t[i..].starts_with(mot) {
                        return Some(i + mot.len());
                    }
                }
                return None;
            }
            _ => {}
        }
    }
    None
}

/// Le champ `"texte": "…"` d'une réponse JSON encore incomplète : son contenu jusqu'ici, et s'il est fermé.
pub(crate) fn texte_partiel(brut: &str) -> (String, bool) {
    let Some(i) = brut.find("\"texte\": \"") else { return (String::new(), false) };
    let mut t = String::new();
    let mut car = brut[i + 10..].chars();
    while let Some(c) = car.next() {
        match c {
            '"' => return (t, true),
            '\\' => match car.next() {
                Some('n') => t.push('\n'),
                Some('t') => t.push('\t'),
                Some(c) => t.push(c),
                None => break,
            },
            c => t.push(c),
        }
    }
    (t, false)
}

/// Ce qui peut s'afficher d'un texte qui s'écrit : jusqu'au dernier mot entier.
fn mots_entiers(t: &str, complet: bool) -> &str {
    if complet {
        return t;
    }
    match t.rfind(|c: char| c.is_whitespace()) {
        Some(i) => t[..i].trim_end(),
        None => "",
    }
}

impl Cerveau for CerveauLocal {
    fn commencer(&mut self, sorte: Tache, filtre: Option<FiltrePartiel>) {
        self.filtre = filtre;
        self.maj_partiel(|p| {
            *p = Partiel { actif: true, sorte: sorte.nom(), version: p.version, ..Default::default() };
        });
    }

    fn finir(&mut self) {
        self.filtre = None;
        self.maj_partiel(|p| p.actif = false);
    }

    fn precharger(&mut self, systeme: &str, echanges: &[Message]) -> Result<usize, String> {
        let _priorite = (self.couches_gpu == 0).then(PrioriteBasse::prendre);
        let jetons = self.jetons(&self.invite(systeme, echanges)?)?;
        if jetons.len() >= CONTEXTE as usize {
            return Err(format!("conversation trop longue : {} jetons sur {CONTEXTE}", jetons.len()));
        }
        if self.couches_gpu == 0 {
            self.mesures.fils_baisses = baisser_fils_calcul();
        }
        let debut = Instant::now();
        // La réplique vide de la fin ne sert pas : on s'arrête avant elle.
        let utiles = jetons.len().saturating_sub(4).max(1);
        let repris = self.lire_invite(&jetons[..utiles])?;
        if self.couches_gpu == 0 {
            self.mesures.fils_baisses = baisser_fils_calcul();
        }
        self.mesures.prechargements += 1;
        self.mesures.s_prechargement += debut.elapsed().as_secs_f64();
        Ok(utiles - repris)
    }

    fn generer(
        &mut self,
        systeme: &str,
        echanges: &[Message],
        grammaire: Option<&str>,
        max_jetons: u32,
    ) -> Result<String, String> {
        let _priorite = (self.couches_gpu == 0).then(PrioriteBasse::prendre);
        let invite = self.invite(systeme, echanges)?;
        let jetons = self.jetons(&invite)?;
        if jetons.len() + max_jetons as usize > CONTEXTE as usize {
            return Err(format!("conversation trop longue : {} jetons sur {CONTEXTE}", jetons.len()));
        }
        let replique = self.partiel.lock().map(|p| p.actif && p.sorte == Tache::Replique.nom()).unwrap_or(false);
        self.maj_partiel(|p| {
            p.generation += 1;
            p.recommence = p.generation > 1;
            p.texte.clear();
            p.complet = false;
            p.jetons = 0;
        });
        if self.couches_gpu == 0 {
            self.mesures.fils_baisses = baisser_fils_calcul();
        }
        let (chaine, gram) = self.echantillonneurs(grammaire)?;
        // Textes imposés par la grammaire (clés du JSON…) : calculés en un lot, sans tirage.
        let os = if self.imposer { grammaire.and_then(squelette) } else { None };
        let mut sortie = Vec::new();
        let mut jetons = jetons;
        // Le premier texte imposé rejoint l'invite.
        if let (Some(os), Some(g)) = (&os, gram) {
            let impose = self.accepter_impose(g, imposable(&os[0]))?;
            for &j in &impose {
                self.morceau(j, &mut sortie);
            }
            jetons.extend(impose);
        }
        let debut = Instant::now();
        let repris = match self.lire_invite(&jetons) {
            Ok(r) => r,
            Err(e) => {
                self.liberer_echantillonneurs(chaine, gram);
                return Err(e);
            }
        };
        let s_invite = debut.elapsed().as_secs_f64();
        if self.couches_gpu == 0 {
            // Les fils d'OpenMP naissent au premier calcul : on les rattrape aussitôt.
            self.mesures.fils_baisses = baisser_fils_calcul();
        }
        let debut = Instant::now();
        let mut erreur = None;
        let mut produits = 0u32;
        let mut imposes = 0u32;
        let mut montre = String::new();
        // Valeur en cours dans le squelette : numéro, et où elle commence dans la sortie.
        let mut etape = 1usize;
        let mut debut_valeur = sortie.len();
        let mut fini = false;
        for _ in 0..max_jetons {
            if fini {
                break;
            }
            let mut j = match self.tirer(chaine, gram) {
                Ok(j) => j,
                Err(e) => {
                    erreur = Some(e);
                    break;
                }
            };
            if unsafe { (self.f.vocab_is_eog)(self.vocab, j) } {
                break;
            }
            self.morceau(j, &mut sortie);
            produits += 1;
            if unsafe { (self.f.decode)(self.contexte, (self.f.batch_get_one)(&mut j, 1)) } != 0 {
                erreur = Some("échec du calcul pendant la réponse".to_string());
                break;
            }
            self.cache.push(j);
            // La valeur est complète : le texte fixe qui suit est imposé, on le calcule d'un coup.
            if let (Some(os), Some(g)) = (&os, gram) {
                while etape < os.len() {
                    let lisible = String::from_utf8_lossy(&sortie[debut_valeur..]).into_owned();
                    let Some(n) = fin_valeur(&lisible) else { break };
                    let apres = &lisible[n..];
                    let fixe = &os[etape];
                    if apres.len() >= fixe.len() {
                        // Le jeton tiré contenait déjà tout le texte fixe.
                        if !apres.starts_with(fixe.as_str()) {
                            etape = os.len();
                            break;
                        }
                        debut_valeur += n + fixe.len();
                        etape += 1;
                        fini = etape == os.len();
                        continue;
                    }
                    let Some(reste) = fixe.strip_prefix(apres) else {
                        etape = os.len();
                        break;
                    };
                    let mut impose = match self.accepter_impose(g, imposable(reste)) {
                        Ok(v) => v,
                        Err(e) => {
                            erreur = Some(e);
                            break;
                        }
                    };
                    for &k in &impose {
                        self.morceau(k, &mut sortie);
                    }
                    imposes += impose.len() as u32;
                    etape += 1;
                    debut_valeur = sortie.len();
                    if etape == os.len() {
                        // Fin de la grammaire : rien à calculer de plus.
                        fini = true;
                        break;
                    }
                    if unsafe { (self.f.decode)(self.contexte, (self.f.batch_get_one)(impose.as_mut_ptr(), impose.len() as i32)) } != 0 {
                        erreur = Some("échec du calcul pendant la réponse".to_string());
                        break;
                    }
                    self.cache.extend_from_slice(&impose);
                }
                if erreur.is_some() {
                    break;
                }
            }
            if replique {
                // Au fil de l'écriture : le texte de la réplique, mots entiers, passé au filtre du moteur.
                let lisible = match std::str::from_utf8(&sortie) {
                    Ok(s) => s,
                    Err(e) => std::str::from_utf8(&sortie[..e.valid_up_to()]).unwrap_or(""),
                };
                let (t, complet) = texte_partiel(lisible);
                let vu = mots_entiers(&t, complet);
                let vu = match &self.filtre {
                    Some(f) => f(vu),
                    None => vu.to_string(),
                };
                if vu != montre || complet {
                    montre = vu.clone();
                    self.maj_partiel(|p| {
                        p.texte = vu;
                        p.complet = complet;
                        p.jetons = produits;
                    });
                }
            }
        }
        self.liberer_echantillonneurs(chaine, gram);
        let m = &mut self.mesures;
        m.jetons_imposes += imposes as u64;
        m.generations += 1;
        m.jetons_invite += jetons.len() as u64;
        m.jetons_repris += repris as u64;
        m.s_invite += s_invite;
        m.s_invite_max = m.s_invite_max.max(s_invite);
        m.jetons_produits += produits as u64;
        m.s_production += debut.elapsed().as_secs_f64();
        if std::env::var_os("VC_MESURES").is_some() {
            eprintln!(
                "    [mesure] invite {} jetons dont {repris} repris, lue en {:.2} s ; {produits} jetons tirés et {imposes} imposés en {:.2} s",
                jetons.len(),
                s_invite,
                debut.elapsed().as_secs_f64()
            );
        }
        if let Some(e) = erreur {
            self.oublier_cache();
            return Err(e);
        }
        Ok(String::from_utf8_lossy(&sortie).trim().to_string())
    }
}

impl Drop for CerveauLocal {
    fn drop(&mut self) {
        unsafe {
            (self.f.free)(self.contexte);
            (self.f.model_free)(self.modele);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn squelette_des_grammaires() {
        let r = crate::moteur::grammaire_reponse(&["a"]);
        let os = squelette(&r).unwrap();
        assert_eq!(os.first().unwrap(), r#"{"camille": "#);
        assert_eq!(os[1], r#", "emotion": "#);
        assert_eq!(os.last().unwrap(), "}");
        assert_eq!(os.len(), 8);
        assert!(squelette("root ::= a | b\n").is_none());
        assert!(squelette("root ::= a b\n").is_none());
    }

    #[test]
    fn texte_d_une_reponse_incomplete() {
        assert_eq!(texte_partiel(r#"{"camille": "aimable", "emotion": "#), (String::new(), false));
        assert_eq!(texte_partiel(r#"{"camille": "aimable", "revele": [], "texte": "Bonjour, ch"#), ("Bonjour, ch".into(), false));
        assert_eq!(
            texte_partiel(r#"{"texte": "Il a dit \"non\".", "refus": false"#),
            ("Il a dit \"non\".".into(), true)
        );
        assert_eq!(fin_valeur(r#""aimable", "emotion"#), Some(9));
        assert_eq!(fin_valeur(r#""il dit \"non\"" "#), Some(16));
        assert_eq!(fin_valeur(r#"["a", "b"], "#), Some(10));
        assert_eq!(fin_valeur("[]"), Some(2));
        assert_eq!(fin_valeur("false}"), Some(5));
        assert_eq!(fin_valeur(r#""inach"#), None);
        assert_eq!(fin_valeur("fa"), None);
        assert_eq!(fin_valeur(r#" "neutre", "#), Some(9));
        assert_eq!(mots_entiers("Bonjour, ch", false), "Bonjour,");
        assert_eq!(mots_entiers("Bonjour", false), "");
        assert_eq!(mots_entiers("Bonjour", true), "Bonjour");
    }
}

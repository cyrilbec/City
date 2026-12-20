//! Modèle local : llama.cpp déjà compilé (Vulkan, version b13512), chargé au
//! démarrage depuis ses DLL, et un fichier GGUF. Aucun appel réseau.
//!
//! Les liaisons sont écrites à la main d'après `llama/llama.h` de la même
//! version : changer de version de llama.cpp demande de relire ce fichier.
//! Des grandes structures de paramètres, on ne touche que les premiers champs,
//! les plus stables ; le reste garde les valeurs par défaut de llama.cpp.

use crate::moteur::{Cerveau, Message, Role};
use std::ffi::{CStr, CString, c_char, c_void};
use std::path::{Path, PathBuf};
use std::ptr;

/// Version de llama.cpp pour laquelle ces liaisons sont écrites.
pub const VERSION_LLAMA: &str = "b13512";
/// Contexte en jetons : consignes, fiche, douze derniers échanges et réponse.
const CONTEXTE: u32 = 8192;

// --- Windows : chargement des DLL ---------------------------------------------

const LOAD_WITH_ALTERED_SEARCH_PATH: u32 = 0x8;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryExW(nom: *const u16, fichier: *mut c_void, options: u32) -> *mut c_void;
    fn GetProcAddress(module: *mut c_void, nom: *const c_char) -> *mut c_void;
    fn GetLastError() -> u32;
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
    fn mettre_i32(&mut self, octet: usize, valeur: i32) {
        assert!(octet.is_multiple_of(4) && octet + 4 <= size_of::<Self>());
        unsafe { (self.0.as_mut_ptr() as *mut u8).add(octet).cast::<i32>().write(valeur) }
    }
}

// Décalages des champs modifiés (llama.h, b13512).
const MODELE_N_GPU_LAYERS: usize = 16; // après deux pointeurs
const CONTEXTE_N_CTX: usize = 0;
const CONTEXTE_N_BATCH: usize = 4;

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

pub struct CerveauLocal {
    f: Llama,
    modele: Ptr,
    contexte: Ptr,
    vocab: Ptr,
    /// Modèle de mise en forme de la conversation, lu dans le GGUF.
    gabarit: Option<CString>,
    /// Le gabarit connaît un bloc de réflexion (`<think>`), qu'on laisse vide.
    reflexion: bool,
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

impl CerveauLocal {
    /// `couches_gpu` : couches du modèle placées sur la carte graphique (0 : processeur seul).
    pub fn charger(chemin: &Path, couches_gpu: u32) -> Result<Self, String> {
        Self::charger_depuis(&dossier_llama(), chemin, couches_gpu)
    }

    pub fn charger_depuis(dossier: &Path, chemin: &Path, couches_gpu: u32) -> Result<Self, String> {
        let dossier = std::path::absolute(dossier).map_err(|e| e.to_string())?;
        if !chemin.exists() {
            return Err(format!("modèle introuvable : {}", chemin.display()));
        }
        let ggml = ouvrir_dll(&dossier.join("ggml.dll"))?;
        let dll = ouvrir_dll(&dossier.join("llama.dll"))?;
        let f = Llama::lier(dll)?;
        let charger_tout: unsafe extern "C" fn(*const c_char) =
            unsafe { std::mem::transmute(symbole(ggml, "ggml_backend_load_all_from_path")?) };
        unsafe {
            if std::env::var_os("VC_LLAMA_JOURNAL").is_none() {
                (f.log_set)(Some(silence), ptr::null_mut());
            }
            (f.backend_init)();
            // Vulkan et processeur : DLL séparées, chargées depuis le même dossier.
            let d = CString::new(dossier.to_string_lossy().as_bytes()).map_err(|e| e.to_string())?;
            charger_tout(d.as_ptr());
        }

        let mut pm = unsafe { (f.model_default_params)() };
        pm.mettre_i32(MODELE_N_GPU_LAYERS, couches_gpu.min(i32::MAX as u32) as i32);
        let c = CString::new(chemin.to_string_lossy().as_bytes()).map_err(|e| e.to_string())?;
        let modele = unsafe { (f.model_load_from_file)(c.as_ptr(), pm) };
        if modele.is_null() {
            return Err(format!("llama.cpp n'a pas pu lire {}", chemin.display()));
        }

        let mut pc = unsafe { (f.context_default_params)() };
        pc.mettre_i32(CONTEXTE_N_CTX, CONTEXTE as i32);
        // Toute la conversation passe en un lot.
        pc.mettre_i32(CONTEXTE_N_BATCH, CONTEXTE as i32);
        let contexte = unsafe { (f.init_from_model)(modele, pc) };
        if contexte.is_null() {
            unsafe { (f.model_free)(modele) };
            return Err("llama.cpp n'a pas pu créer le contexte (mémoire graphique ?)".into());
        }
        let vocab = unsafe { (f.model_get_vocab)(modele) };
        let gabarit = unsafe {
            let g = (f.model_chat_template)(modele, ptr::null());
            (!g.is_null()).then(|| CStr::from_ptr(g).to_owned())
        };
        let reflexion = gabarit.as_ref().is_some_and(|g| g.to_bytes().windows(7).any(|w| w == b"<think>"));
        Ok(Self { f, modele, contexte, vocab, gabarit, reflexion })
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
        let n = texte.len() as i32;
        let decouper = |v: &mut Vec<Jeton>| unsafe {
            (self.f.tokenize)(self.vocab, texte.as_ptr().cast(), n, v.as_mut_ptr(), v.len() as i32, true, true)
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

impl Cerveau for CerveauLocal {
    fn generer(
        &mut self,
        systeme: &str,
        echanges: &[Message],
        grammaire: Option<&str>,
        max_jetons: u32,
    ) -> Result<String, String> {
        let invite = self.invite(systeme, echanges)?;
        let mut jetons = self.jetons(&invite)?;
        if jetons.len() + max_jetons as usize > CONTEXTE as usize {
            return Err(format!("conversation trop longue : {} jetons sur {CONTEXTE}", jetons.len()));
        }
        let f = &self.f;
        unsafe {
            (f.memory_clear)((f.get_memory)(self.contexte), true);
            if (f.decode)(self.contexte, (f.batch_get_one)(jetons.as_mut_ptr(), jetons.len() as i32)) != 0 {
                return Err("échec du calcul de la conversation".into());
            }
        }
        let (chaine, gram) = self.echantillonneurs(grammaire)?;
        let mut sortie = Vec::new();
        let mut erreur = None;
        for _ in 0..max_jetons {
            let mut j = match self.tirer(chaine, gram) {
                Ok(j) => j,
                Err(e) => {
                    erreur = Some(e);
                    break;
                }
            };
            if unsafe { (f.vocab_is_eog)(self.vocab, j) } {
                break;
            }
            self.morceau(j, &mut sortie);
            if unsafe { (f.decode)(self.contexte, (f.batch_get_one)(&mut j, 1)) } != 0 {
                erreur = Some("échec du calcul pendant la réponse".to_string());
                break;
            }
        }
        unsafe {
            (f.sampler_free)(chaine);
            if let Some(g) = gram {
                (f.sampler_free)(g);
            }
        }
        if let Some(e) = erreur {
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

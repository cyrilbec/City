//! Interface C pour Unreal (`dialogue.dll`), sans aucun appel réseau.
//!
//! Le modèle est chargé une fois (`vc_cerveau_charger`) et sert à toutes les
//! conversations. Toutes les chaînes sont en UTF-8 terminées par zéro ; celles que
//! renvoie la bibliothèque se libèrent avec `vc_chaine_liberer`. Les appels qui
//! génèrent du texte prennent une à quelques secondes : Unreal doit les lancer hors
//! du fil du jeu (AsyncTask), un seul à la fois par cerveau.
//!
//! Réponses JSON : `{"ok": true, ...}` ou `{"ok": false, "erreur": "..."}`.

use crate::{Apparence, CerveauLocal, Conversation, Fiche, Partiel, Quartier, Situation, fiche_passant_vu};
use serde_json::{Value, json};
use std::ffi::{CStr, CString, c_char};
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

/// Réplique en cours de chaque cerveau chargé, par adresse : `vc_dialogue_partiel` la lit depuis
/// un autre fil sans toucher au cerveau, qui calcule.
static PARTIELS: Mutex<Vec<(usize, Arc<Mutex<Partiel>>)>> = Mutex::new(Vec::new());

unsafe fn lire(p: *const c_char) -> Option<String> {
    if p.is_null() {
        return None;
    }
    unsafe { CStr::from_ptr(p) }.to_str().ok().map(str::to_owned)
}

fn chaine(v: Value) -> *mut c_char {
    CString::new(v.to_string().replace('\0', "")).map_or(std::ptr::null_mut(), CString::into_raw)
}

fn erreur(msg: impl Into<String>) -> Value {
    json!({ "ok": false, "erreur": msg.into() })
}

fn proteger(f: impl FnOnce() -> Value) -> *mut c_char {
    chaine(catch_unwind(AssertUnwindSafe(f)).unwrap_or_else(|_| erreur("panique dans dialogue.dll")))
}

fn ecrire_erreur(sortie: *mut *mut c_char, e: String) {
    if !sortie.is_null() {
        unsafe { *sortie = chaine(erreur(e)) };
    }
}

/// Charge le modèle GGUF. `couches_gpu` : 0 pour le processeur seul (rien sur la carte graphique,
/// le défaut conseillé), 999 pour tout sur la carte. Fils de calcul : `VC_DIALOGUE_FILS`, sinon 4.
/// Renvoie nul en cas d'échec (message dans `*erreur_sortie` si ce pointeur n'est pas nul).
///
/// # Safety
/// Pointeurs nuls ou chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_cerveau_charger(
    chemin_modele: *const c_char,
    couches_gpu: u32,
    erreur_sortie: *mut *mut c_char,
) -> *mut CerveauLocal {
    unsafe { vc_cerveau_charger_avec(chemin_modele, couches_gpu, 0, erreur_sortie) }
}

/// Comme `vc_cerveau_charger`, avec le nombre de fils de calcul sur processeur (0 : `VC_DIALOGUE_FILS`, sinon 4).
///
/// # Safety
/// Pointeurs nuls ou chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_cerveau_charger_avec(
    chemin_modele: *const c_char,
    couches_gpu: u32,
    fils: u32,
    erreur_sortie: *mut *mut c_char,
) -> *mut CerveauLocal {
    let chemin = unsafe { lire(chemin_modele) };
    let r = catch_unwind(AssertUnwindSafe(|| {
        let chemin = PathBuf::from(chemin.ok_or("chemin du modèle absent")?);
        CerveauLocal::charger_avec(&crate::local::dossier_llama(), &chemin, couches_gpu, fils)
    }))
    .unwrap_or_else(|_| Err("panique dans dialogue.dll".into()));
    match r {
        Ok(c) => {
            let partiel = c.partiel();
            let p = Box::into_raw(Box::new(c));
            if let Ok(mut v) = PARTIELS.lock() {
                v.push((p as usize, partiel));
            }
            p
        }
        Err(e) => {
            ecrire_erreur(erreur_sortie, e);
            std::ptr::null_mut()
        }
    }
}

/// # Safety
/// `c` vient de `vc_cerveau_charger`, ou est nul ; plus aucune conversation ne doit s'en servir.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_cerveau_liberer(c: *mut CerveauLocal) {
    if !c.is_null() {
        if let Ok(mut v) = PARTIELS.lock() {
            v.retain(|(a, _)| *a != c as usize);
        }
        drop(unsafe { Box::from_raw(c) });
    }
}

/// La réplique en train de s'écrire, à interroger depuis **n'importe quel fil** pendant que
/// `vc_dialogue_dire` calcule sur un autre (le cerveau n'est pas touché) :
/// `{"ok": true, "actif", "sorte", "generation", "recommence", "texte", "complet", "jetons", "version"}`.
/// `texte` : mots entiers déjà contrôlés (ni secret, ni nom inventé, trois phrases au plus) ;
/// quand `generation` change (`recommence` vrai), la réplique est refaite et le texte repart de zéro.
/// Seule `sorte` = « replique » s'affiche (pas « souvenir » ni « portrait »). La réponse de
/// `vc_dialogue_dire` reste la seule qui compte : elle peut encore être raccourcie ou corrigée.
///
/// # Safety
/// `cerveau` vient de `vc_cerveau_charger*` (il peut être en train de calculer), ou est nul.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_partiel(cerveau: *const CerveauLocal) -> *mut c_char {
    proteger(|| {
        let partiel = PARTIELS
            .lock()
            .ok()
            .and_then(|v| v.iter().find(|(a, _)| *a == cerveau as usize).map(|(_, p)| p.clone()));
        let Some(p) = partiel else { return erreur("cerveau inconnu") };
        let p = p.lock().map(|p| p.clone()).unwrap_or_default();
        let mut v = serde_json::to_value(&p).unwrap_or_default();
        v["ok"] = json!(true);
        v
    })
}

/// Ouvre une conversation avec une fiche écrite (`personnages/<id>.json`).
/// `sauvegarde` : chemin du fichier de mémoire, ou nul.
///
/// # Safety
/// Pointeurs nuls ou chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_ouvrir(
    fiche_json: *const c_char,
    sauvegarde: *const c_char,
    erreur_sortie: *mut *mut c_char,
) -> *mut Conversation {
    let fiche = unsafe { lire(fiche_json) };
    let sauvegarde = unsafe { lire(sauvegarde) }.map(PathBuf::from);
    let r = catch_unwind(AssertUnwindSafe(|| {
        Fiche::depuis_json(&fiche.ok_or("fiche absente")?).map(|f| Conversation::ouvrir(f, sauvegarde))
    }))
    .unwrap_or_else(|_| Err("panique dans dialogue.dll".into()));
    match r {
        Ok(c) => Box::into_raw(Box::new(c)),
        Err(e) => {
            ecrire_erreur(erreur_sortie, e);
            std::ptr::null_mut()
        }
    }
}

/// Ouvre une conversation avec un passant tiré au sort : `graine` (identifiant du passant),
/// `activite` (type d'activité de `vie.json`), `profil` (« peintre », « musicien »… ou nul),
/// `apparence` (JSON ou nul) : `{"sexe": "F", "personnage": "Business_Female_01", "objets": ["lunettes", "sac_kraft"]}`
/// (étiquettes `vc_*` du passant dans Unreal ; `age_min`, `age_max` facultatifs),
/// pour que la fiche ressemble au personnage de la foule. Une apparence illisible est ignorée.
///
/// # Safety
/// Pointeurs nuls ou chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_ouvrir_passant(
    graine: u64,
    activite: *const c_char,
    profil: *const c_char,
    apparence: *const c_char,
    sauvegarde: *const c_char,
) -> *mut Conversation {
    let activite = unsafe { lire(activite) }.unwrap_or_default();
    let profil = unsafe { lire(profil) };
    let apparence: Apparence =
        unsafe { lire(apparence) }.and_then(|j| serde_json::from_str(&j).ok()).unwrap_or_default();
    let sauvegarde = unsafe { lire(sauvegarde) }.map(PathBuf::from);
    catch_unwind(AssertUnwindSafe(|| {
        let fiche = fiche_passant_vu(graine, &activite, profil.as_deref(), &apparence);
        Box::into_raw(Box::new(Conversation::ouvrir(fiche, sauvegarde)))
    }))
    .unwrap_or(std::ptr::null_mut())
}

/// Fiche de la conversation (nom, rôle… pour l'affichage) : `{"ok": true, "fiche": {...}}`.
///
/// # Safety
/// `c` vient de `vc_dialogue_ouvrir*` et n'est pas fermée.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_fiche(c: *const Conversation) -> *mut c_char {
    let Some(c) = (unsafe { c.as_ref() }) else { return chaine(erreur("conversation nulle")) };
    proteger(|| json!({ "ok": true, "fiche": c.fiche() }))
}

/// Le joueur dit `replique` dans `situation_json` (voir `Situation`) : `{"ok": true, "tour": {...}}`.
///
/// # Safety
/// `cerveau` et `c` valides et non fermés ; chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_dire(
    cerveau: *mut CerveauLocal,
    c: *mut Conversation,
    situation_json: *const c_char,
    replique: *const c_char,
) -> *mut c_char {
    let Some(cerveau) = (unsafe { cerveau.as_mut() }) else { return chaine(erreur("cerveau nul")) };
    let Some(c) = (unsafe { c.as_mut() }) else { return chaine(erreur("conversation nulle")) };
    let situation = unsafe { lire(situation_json) };
    let replique = unsafe { lire(replique) };
    proteger(|| {
        let situation: Situation = match serde_json::from_str(situation.as_deref().unwrap_or("{}")) {
            Ok(s) => s,
            Err(e) => return erreur(format!("situation invalide : {e}")),
        };
        let Some(replique) = replique else { return erreur("réplique absente") };
        match c.dire(cerveau, &situation, &replique) {
            Ok(tour) => json!({ "ok": true, "tour": tour }),
            Err(e) => erreur(e),
        }
    })
}

/// À l'ouverture d'une conversation (ou dès que le joueur commence à écrire) : calcule d'avance la fiche,
/// les consignes et ce qui s'est dit, pour que la réponse à `vc_dialogue_dire` ne lise que la réplique
/// (sur processeur, une fiche entière demande plusieurs dizaines de secondes). Ne change pas la mémoire.
/// Même règle que `vc_dialogue_dire` : hors du fil du jeu, un appel à la fois par cerveau.
/// → `{"ok": true, "jetons": n}` (jetons calculés, 0 s'ils l'étaient déjà).
///
/// # Safety
/// `cerveau` et `c` valides et non fermés ; chaîne C valide ou nulle.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_preparer(
    cerveau: *mut CerveauLocal,
    c: *mut Conversation,
    situation_json: *const c_char,
) -> *mut c_char {
    let Some(cerveau) = (unsafe { cerveau.as_mut() }) else { return chaine(erreur("cerveau nul")) };
    let Some(c) = (unsafe { c.as_mut() }) else { return chaine(erreur("conversation nulle")) };
    let situation = unsafe { lire(situation_json) };
    proteger(|| {
        let situation: Situation = match serde_json::from_str(situation.as_deref().unwrap_or("{}")) {
            Ok(s) => s,
            Err(e) => return erreur(format!("situation invalide : {e}")),
        };
        match c.preparer(cerveau, &situation) {
            Ok(n) => json!({ "ok": true, "jetons": n }),
            Err(e) => erreur(e),
        }
    })
}

/// Mémoire actuelle du personnage : `{"ok": true, "memoire": {...}}`.
///
/// # Safety
/// `c` vient de `vc_dialogue_ouvrir*` et n'est pas fermée.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_memoire(c: *const Conversation) -> *mut c_char {
    let Some(c) = (unsafe { c.as_ref() }) else { return chaine(erreur("conversation nulle")) };
    proteger(|| json!({ "ok": true, "memoire": c.memoire() }))
}

/// Termine la conversation (souvenir résumé, mémoire enregistrée) et la libère.
///
/// # Safety
/// `cerveau` valide ; `c` vient de `vc_dialogue_ouvrir*` et n'est plus utilisable ensuite.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_fermer(cerveau: *mut CerveauLocal, c: *mut Conversation) -> *mut c_char {
    if c.is_null() {
        return chaine(erreur("conversation nulle"));
    }
    let conv = unsafe { Box::from_raw(c) };
    let Some(cerveau) = (unsafe { cerveau.as_mut() }) else { return chaine(erreur("cerveau nul")) };
    proteger(move || json!({ "ok": true, "memoire": conv.terminer(cerveau) }))
}

/// Le personnage `personnage` (identifiant de fiche, `passant_<graine>` pour un passant) a vu le joueur
/// sans lui parler : `situation_json` dit où et quand, `quoi` ce qu'il faisait (ou nul). Noté dans
/// `quartier.json`, à côté de `chemin_sauvegarde` (le dossier des sauvegardes de la partie) ; il pourra le lui dire.
/// Aucun modèle n'est appelé : instantané. → `{"ok": true}`.
///
/// # Safety
/// Pointeurs nuls ou chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_dialogue_apercevoir(
    chemin_sauvegarde: *const c_char,
    personnage: *const c_char,
    situation_json: *const c_char,
    quoi: *const c_char,
) -> *mut c_char {
    let (chemin, qui, sit, quoi) =
        unsafe { (lire(chemin_sauvegarde), lire(personnage), lire(situation_json), lire(quoi)) };
    proteger(move || {
        let r = (|| -> Result<(), String> {
            let chemin = PathBuf::from(chemin.ok_or("chemin de sauvegarde absent")?);
            let dossier = chemin.parent().ok_or("chemin de sauvegarde sans dossier")?;
            let situation: Situation =
                serde_json::from_str(&sit.ok_or("situation absente")?).map_err(|e| format!("situation illisible : {e}"))?;
            let fichier = dossier.join("quartier.json");
            let mut q = Quartier::lire(&fichier);
            q.apercevoir(&qui.ok_or("personnage absent")?, &situation, quoi.as_deref().unwrap_or(""));
            q.ecrire(&fichier)
        })();
        match r {
            Ok(()) => json!({ "ok": true }),
            Err(e) => erreur(e),
        }
    })
}

/// Qui est où : pour chaque fiche du dossier `dossier_personnages` (le dossier `personnages/`),
/// le lieu de son créneau à `heure` (« 16 h 10 ») le jour `jour` (« lundi », ou le jour de jeu, 1 = lundi).
/// Le jeu place ceux dont `present` est vrai d'après `ancre` (voir `lieux.rs`, `tools/lieux.py`).
/// Aucun modèle n'est appelé : instantané.
/// → `{"ok": true, "presences": [{"id", "nom", "lieu", "nom_lieu", "present", "interieur", "ancre", "mobile", "fait", "presse", "attitude"}], "erreurs": [...]}`.
///
/// # Safety
/// Pointeurs nuls ou chaînes C valides.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_personnages_presents(
    dossier_personnages: *const c_char,
    jour: *const c_char,
    heure: *const c_char,
) -> *mut c_char {
    let (dossier, jour, heure) = unsafe { (lire(dossier_personnages), lire(jour), lire(heure)) };
    proteger(move || {
        let (Some(dossier), Some(jour), Some(heure)) = (dossier, jour, heure) else {
            return erreur("dossier, jour ou heure absent");
        };
        if crate::lieux::nom_du_jour(&jour).is_none() {
            return erreur(format!("jour illisible : {jour}"));
        }
        if crate::fiche::minutes(&heure).is_none() {
            return erreur(format!("heure illisible : {heure}"));
        }
        match crate::lieux::lire_dossier(&PathBuf::from(dossier)) {
            Ok((fiches, lieux, erreurs)) => {
                json!({ "ok": true, "presences": crate::presences(&fiches, &lieux, &jour, &heure), "erreurs": erreurs })
            }
            Err(e) => erreur(e),
        }
    })
}

/// # Safety
/// `s` vient de cette bibliothèque, ou est nul.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vc_chaine_liberer(s: *mut c_char) {
    if !s.is_null() {
        drop(unsafe { CString::from_raw(s) });
    }
}

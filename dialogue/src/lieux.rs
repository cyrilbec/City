//! Où sont les personnages : chaque créneau de `journee` nomme un lieu de `personnages/lieux.json`.
//!
//! Le jeu demande qui est présent tel jour à telle heure (`presences`, ou `vc_personnages_presents`
//! dans `dialogue.dll`) et place les personnages d'après l'ancre du lieu ; `tools/lieux.py` calcule
//! les coordonnées des ancres pour une ville.

use crate::fiche::{Creneau, Fiche};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;
use std::path::Path;

/// Jours de la semaine de jeu : le jour 1 est le lundi de l'arrivée de Camille.
pub const JOURS: [&str; 7] = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"];

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Lieu {
    /// « la sacristie, derrière le chœur »
    pub nom: String,
    /// Repère d'un monument (`monument`, `s`, `d`) ou rue (`rue`, `pres_de`) : voir l'en-tête de lieux.json.
    #[serde(default)]
    pub ancre: Option<Value>,
    #[serde(default)]
    pub interieur: bool,
    /// Faux : pas dans le quartier, ou chez lui : le jeu ne le place pas.
    pub present: bool,
    /// Il suit ce véhicule (« caleche_lucien »).
    #[serde(default)]
    pub mobile: Option<String>,
    #[serde(default)]
    pub note: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Lieux {
    pub lieux: BTreeMap<String, Lieu>,
}

impl Lieux {
    pub fn depuis_json(texte: &str) -> Result<Self, String> {
        serde_json::from_str(texte).map_err(|e| format!("lieux.json invalide : {e}"))
    }

    pub fn lire(chemin: &Path) -> Result<Self, String> {
        Self::depuis_json(&std::fs::read_to_string(chemin).map_err(|e| format!("{} : {e}", chemin.display()))?)
    }
}

/// Où est un personnage à un moment donné, et ce qu'il y fait.
#[derive(Debug, Clone, Serialize)]
pub struct Presence {
    pub id: String,
    pub nom: String,
    pub lieu: String,
    pub nom_lieu: String,
    pub present: bool,
    pub interieur: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ancre: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub mobile: Option<String>,
    pub fait: String,
    pub presse: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attitude: Option<String>,
}

/// « lundi », « Mardi » ou un jour de jeu (« 3 », 1 = lundi) → nom du jour.
pub fn nom_du_jour(jour: &str) -> Option<&'static str> {
    let j = jour.trim();
    if let Ok(n) = j.parse::<u32>() {
        return (n >= 1).then(|| JOURS[((n - 1) % 7) as usize]);
    }
    JOURS.iter().copied().find(|x| x.eq_ignore_ascii_case(j))
}

fn presence(f: &Fiche, c: &Creneau, lieux: &Lieux) -> Presence {
    let id_lieu = c.lieu.clone().unwrap_or_default();
    let l = lieux.lieux.get(&id_lieu);
    Presence {
        id: f.id.clone(),
        nom: f.nom.clone(),
        nom_lieu: l.map_or_else(|| id_lieu.clone(), |l| l.nom.clone()),
        present: l.is_some_and(|l| l.present),
        interieur: l.is_some_and(|l| l.interieur),
        ancre: l.and_then(|l| l.ancre.clone()),
        mobile: l.and_then(|l| l.mobile.clone()),
        lieu: id_lieu,
        fait: c.fait.clone(),
        presse: c.presse,
        attitude: c.attitude.clone(),
    }
}

/// Où est `f` ce jour-là à cette heure (« 16 h 10 ») ; `None` si sa journée ne dit rien de ce moment.
pub fn ou_est(f: &Fiche, lieux: &Lieux, jour: &str, heure: &str) -> Option<Presence> {
    let jour = nom_du_jour(jour)?;
    f.occupation(jour, heure).map(|c| presence(f, c, lieux))
}

/// Tous les personnages à ce moment, présents d'abord.
pub fn presences(fiches: &[Fiche], lieux: &Lieux, jour: &str, heure: &str) -> Vec<Presence> {
    let mut v: Vec<Presence> = fiches.iter().filter_map(|f| ou_est(f, lieux, jour, heure)).collect();
    v.sort_by_key(|p| !p.present);
    v
}

/// Fiches et lieux d'un dossier `personnages/` : toute fiche `*.json` sauf `lieux.json` et `apparences.json`.
/// Les fichiers illisibles sont rendus dans la liste d'erreurs, sans arrêter la lecture.
pub fn lire_dossier(dossier: &Path) -> Result<(Vec<Fiche>, Lieux, Vec<String>), String> {
    let lieux = Lieux::lire(&dossier.join("lieux.json"))?;
    let mut fiches = Vec::new();
    let mut erreurs = Vec::new();
    let mut noms: Vec<_> = std::fs::read_dir(dossier)
        .map_err(|e| format!("{} : {e}", dossier.display()))?
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| p.extension().is_some_and(|x| x == "json"))
        .filter(|p| !matches!(p.file_name().and_then(|n| n.to_str()), Some("lieux.json" | "apparences.json")))
        .collect();
    noms.sort();
    for p in noms {
        match Fiche::lire(&p) {
            Ok(f) => fiches.push(f),
            Err(e) => erreurs.push(format!("{} : {e}", p.display())),
        }
    }
    Ok((fiches, lieux, erreurs))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fiche::minutes;

    fn lieux() -> Lieux {
        Lieux::depuis_json(include_str!("../personnages/lieux.json")).unwrap()
    }

    fn fiches() -> Vec<Fiche> {
        crate::fiche::tests::FICHES.iter().map(|(_, t)| Fiche::depuis_json(t).unwrap()).collect()
    }

    #[test]
    fn jours() {
        assert_eq!(nom_du_jour("1"), Some("lundi"));
        assert_eq!(nom_du_jour("9"), Some("mardi"));
        assert_eq!(nom_du_jour("Jeudi"), Some("jeudi"));
        assert_eq!(nom_du_jour("0"), None);
        assert_eq!(nom_du_jour("demain"), None);
    }

    /// Chaque personnage principal est quelque part à toute heure de chaque jour, dans un lieu connu.
    #[test]
    fn journees_completes_et_lieux_connus() {
        let l = lieux();
        for f in fiches() {
            for c in &f.journee {
                let id = c.lieu.as_deref().unwrap_or_else(|| panic!("{} : créneau {} sans lieu", f.id, c.de));
                assert!(l.lieux.contains_key(id), "{} : lieu inconnu {id}", f.id);
                assert!(minutes(&c.de).is_some() && minutes(&c.a).is_some(), "{} : heure illisible {} - {}", f.id, c.de, c.a);
            }
            for jour in JOURS {
                for t in (0..24 * 60).step_by(10) {
                    let h = format!("{} h {}", t / 60, t % 60);
                    assert!(ou_est(&f, &l, jour, &h).is_some(), "{} : rien le {jour} à {h}", f.id);
                }
            }
        }
        for (id, x) in &l.lieux {
            assert!(!x.present || x.ancre.is_some(), "lieu {id} : présent sans ancre");
        }
    }

    #[test]
    fn qui_est_ou() {
        let (f, l) = (fiches(), lieux());
        let p = |jour: &str, h: &str, id: &str| presences(&f, &l, jour, h).into_iter().find(|p| p.id == id).unwrap();
        assert_eq!(p("lundi", "16 h 10", "hippolyte").lieu, "sacristie");
        assert!(!p("mardi", "10 h", "hippolyte").present);
        assert_eq!(p("lundi", "21 h", "wendell").lieu, "grille_place");
        assert!(p("lundi", "9 h", "wendell").presse);
        assert_eq!(p("3", "15 h", "lucien").mobile.as_deref(), Some("caleche_lucien"));
        assert!(!p("lundi", "3 h", "lucien").present);
        assert_eq!(p("lundi", "19 h", "hippolyte").lieu, "place_jackson");
        assert_eq!(p("lundi", "13 h 30", "odile").lieu, "cour_librairie");
        let v = presences(&f, &l, "lundi", "21 h");
        let ici: Vec<&str> = v.iter().filter(|p| p.present).map(|p| p.id.as_str()).collect();
        assert!(ici.contains(&"wendell") && ici.contains(&"lucien") && ici.contains(&"delery") && !ici.contains(&"odile"), "{ici:?}");
        assert!(v.iter().position(|p| !p.present).unwrap() >= ici.len(), "présents d'abord");
    }

    #[test]
    fn dossier_des_personnages() {
        let (f, l, err) = lire_dossier(&Path::new(env!("CARGO_MANIFEST_DIR")).join("personnages")).unwrap();
        assert!(err.is_empty(), "{err:?}");
        assert_eq!(f.len(), crate::fiche::tests::FICHES.len());
        assert!(l.lieux.contains_key("nef"));
    }
}

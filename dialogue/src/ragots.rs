//! Ragots : ce que Camille a fait chez l'un finit par se savoir chez les autres.
//!
//! Un ragot part d'un constat du moteur (elle a été blessante, elle a su plaire, elle pose
//! beaucoup de questions), jamais d'un texte du modèle : il est vrai. Il est rangé dans
//! `quartier.json`, à côté des mémoires. Un personnage l'apprend un jour plus tard s'il partage
//! un cercle avec celui qui le raconte (même rue, même place, la cathédrale), trois jours plus
//! tard une fois sur trois sinon. Les touristes, sans cercle, n'en racontent ni n'en entendent.
//!
//! Le même fichier garde les **aperçus** : le jeu signale qu'un personnage a vu Camille passer
//! sans lui parler (`apercevoir`) ; il pourra le lui dire (« je vous ai vue ce matin devant la cathédrale »).

use crate::fiche::Fiche;
use serde::{Deserialize, Serialize};
use std::path::Path;

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Quartier {
    #[serde(default)]
    pub ragots: Vec<Ragot>,
    /// Par personnage, les fois où il a vu Camille sans lui parler (les plus récentes).
    #[serde(default)]
    pub vues: std::collections::BTreeMap<String, Vec<Apercu>>,
}

/// Camille vue de loin.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Apercu {
    pub jour: u32,
    #[serde(default)]
    pub libelle: String,
    #[serde(default)]
    pub heure: String,
    pub lieu: String,
    /// Ce qu'elle faisait (« photographiait la façade »), ou vide.
    #[serde(default)]
    pub quoi: String,
}

/// Aperçus gardés par personnage.
pub const APERCUS_GARDES: usize = 3;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Ragot {
    /// « hippolyte/blessante » : un personnage ne répand chaque sorte de ragot qu'une fois.
    pub id: String,
    /// Jour de jeu où c'est arrivé.
    pub jour: u32,
    #[serde(default)]
    pub libelle: String,
    pub source: String,
    #[serde(default)]
    pub cercles: Vec<String>,
    /// « Hippolyte, le sacristain de la cathédrale, raconte qu'une Française… »
    pub texte: String,
    /// Effet sur la confiance de qui l'apprend (une fois).
    #[serde(default)]
    pub effet: i32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Sorte {
    Blessante,
    Eloge,
    Questions,
}

impl Quartier {
    /// Le fichier absent ou illisible donne un quartier sans ragot.
    pub fn lire(chemin: &Path) -> Self {
        std::fs::read_to_string(chemin).ok().and_then(|t| serde_json::from_str(&t).ok()).unwrap_or_default()
    }

    pub fn ecrire(&self, chemin: &Path) -> Result<(), String> {
        if let Some(dossier) = chemin.parent() {
            std::fs::create_dir_all(dossier).map_err(|e| e.to_string())?;
        }
        let texte = serde_json::to_string_pretty(self).map_err(|e| e.to_string())?;
        std::fs::write(chemin, texte).map_err(|e| format!("écriture de {} : {e}", chemin.display()))
    }

    /// Ajoute un ragot, sauf s'il court déjà.
    pub fn ajouter(&mut self, r: Ragot) {
        if !self.ragots.iter().any(|x| x.id == r.id) {
            self.ragots.push(r);
        }
    }

    /// Note que `personnage` a vu Camille : `situation` dit où et quand, `quoi` ce qu'elle faisait.
    pub fn apercevoir(&mut self, personnage: &str, situation: &crate::Situation, quoi: &str) {
        let v = self.vues.entry(personnage.to_string()).or_default();
        v.push(Apercu {
            jour: situation.jour_de_jeu,
            libelle: situation.jour.clone(),
            heure: situation.heure.clone(),
            lieu: situation.lieu.clone(),
            quoi: quoi.trim().to_string(),
        });
        let trop = v.len().saturating_sub(APERCUS_GARDES);
        v.drain(..trop);
    }

    /// Ragots arrivés jusqu'à `fiche` au jour `maintenant`, du plus ancien au plus récent.
    pub fn entendus<'a>(&'a self, fiche: &'a Fiche, maintenant: u32) -> impl Iterator<Item = &'a Ragot> + 'a {
        self.ragots.iter().filter(move |r| entendu(fiche, r, maintenant))
    }
}

/// Ce que `fiche` raconte d'une conversation, ou rien (sans cercle, personne ne l'écoute).
pub fn ragot(fiche: &Fiche, sorte: Sorte, jour: u32, libelle: &str) -> Option<Ragot> {
    if fiche.cercles.is_empty() || jour == 0 {
        return None;
    }
    // « Hippolyte, le sacristain de la cathédrale, raconte… » : l'apposition se referme.
    let qui = match &fiche.designation {
        Some(d) if d.contains(',') => format!("{d},"),
        Some(d) => d.clone(),
        None => fiche.nom.clone(),
    };
    let lui = if fiche.femme { "elle" } else { "lui" };
    let (nom, texte, effet) = match sorte {
        Sorte::Blessante => ("blessante", format!("{qui} raconte qu'une Française, qui pose des questions dans le quartier, a été désagréable avec {lui}."), -1),
        Sorte::Eloge => ("eloge", format!("{qui} dit beaucoup de bien d'une Française de passage : polie, attentive, qui sait écouter."), 1),
        Sorte::Questions => ("questions", format!("{qui} dit qu'une Française pose beaucoup de questions dans le quartier."), 0),
    };
    Some(Ragot {
        id: format!("{}/{nom}", fiche.id),
        jour,
        libelle: libelle.to_string(),
        source: fiche.id.clone(),
        cercles: fiche.cercles.clone(),
        texte,
        effet,
    })
}

fn entendu(fiche: &Fiche, r: &Ragot, maintenant: u32) -> bool {
    if maintenant == 0 || r.jour == 0 || r.source == fiche.id || fiche.cercles.is_empty() || r.cercles.is_empty() {
        return false;
    }
    if fiche.cercles.iter().any(|c| r.cercles.contains(c)) {
        maintenant > r.jour
    } else {
        maintenant >= r.jour + 3 && hache(&format!("{}|{}", fiche.id, r.id)).is_multiple_of(3)
    }
}

/// FNV-1a : même partie, mêmes oreilles.
fn hache(s: &str) -> u64 {
    s.bytes().fold(0xcbf2_9ce4_8422_2325, |h, b| (h ^ b as u64).wrapping_mul(0x100_0000_01b3))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::passant::fiche_passant;

    fn hippolyte() -> Fiche {
        Fiche::depuis_json(include_str!("../personnages/hippolyte.json")).unwrap()
    }

    #[test]
    fn le_ragot_court_dans_le_cercle() {
        let h = hippolyte();
        let r = ragot(&h, Sorte::Blessante, 2, "mardi").unwrap();
        assert!(r.texte.starts_with("Hippolyte, le sacristain"));
        let mut voisin = fiche_passant(7, "regarder", Some("peintre"));
        voisin.cercles = vec!["place_jackson".into()];
        assert!(!entendu(&voisin, &r, 2), "pas le jour même");
        assert!(entendu(&voisin, &r, 3));
        assert!(!entendu(&h, &r, 9), "pas à celui qui le raconte");
    }

    #[test]
    fn hors_du_cercle_plus_tard_et_pas_partout() {
        let r = ragot(&hippolyte(), Sorte::Blessante, 1, "lundi").unwrap();
        let mut ont_su = 0;
        for g in 0..90 {
            let mut f = fiche_passant(g, "porte", Some("habitant"));
            f.cercles = vec!["ailleurs".into()];
            assert!(!entendu(&f, &r, 3));
            ont_su += entendu(&f, &r, 4) as u32;
        }
        assert!((15..=45).contains(&ont_su), "{ont_su} sur 90");
    }

    #[test]
    fn les_touristes_n_en_savent_rien() {
        let t = fiche_passant(42, "regarder", Some("touriste"));
        assert!(t.cercles.is_empty());
        assert!(ragot(&t, Sorte::Blessante, 1, "lundi").is_none());
        let r = ragot(&hippolyte(), Sorte::Blessante, 1, "lundi").unwrap();
        assert!(!entendu(&t, &r, 10));
    }

    #[test]
    fn apercus_bornes() {
        let mut q = Quartier::default();
        for n in 1..=5 {
            let s = crate::Situation { jour_de_jeu: n, lieu: "parvis".into(), ..Default::default() };
            q.apercevoir("hippolyte", &s, "");
        }
        assert_eq!(q.vues["hippolyte"].len(), APERCUS_GARDES);
        assert_eq!(q.vues["hippolyte"][0].jour, 3);
    }

    #[test]
    fn un_seul_ragot_de_chaque_sorte() {
        let h = hippolyte();
        let mut q = Quartier::default();
        q.ajouter(ragot(&h, Sorte::Questions, 1, "lundi").unwrap());
        q.ajouter(ragot(&h, Sorte::Questions, 2, "mardi").unwrap());
        assert_eq!(q.ragots.len(), 1);
        assert_eq!(q.ragots[0].jour, 1);
    }
}

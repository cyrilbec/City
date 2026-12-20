//! Fiche d'un personnage, lue depuis `personnages/<id>.json`.

use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::path::Path;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Fiche {
    pub id: String,
    pub nom: String,
    pub age: u32,
    pub role: String,
    #[serde(default)]
    pub biographie: Vec<String>,
    #[serde(default)]
    pub personnalite: Vec<String>,
    #[serde(default)]
    pub facon_de_parler: Vec<String>,
    /// Répliques types, pour le ton seulement : jamais de fait de l'enquête dedans.
    #[serde(default)]
    pub exemples: Vec<String>,
    /// Mots que le personnage ne dit jamais (« mademoiselle ») : la réplique est refaite.
    #[serde(default)]
    pub jamais: Vec<String>,
    /// Détails sur lesquels le modèle peut improviser librement.
    #[serde(default)]
    pub quotidien: Vec<String>,
    #[serde(default)]
    pub ne_sait_pas: Vec<String>,
    #[serde(default)]
    pub reactions: Reactions,
    #[serde(default)]
    pub confiance_initiale: i32,
    pub faits: Vec<Fait>,
    /// Pour les accords des ragots qu'il répand (« désagréable avec elle »).
    #[serde(default)]
    pub femme: bool,
    /// Comment les gens du quartier parlent de lui (« Hippolyte, le sacristain de la cathédrale ») ; à défaut, son nom.
    #[serde(default)]
    pub designation: Option<String>,
    /// Ceux qu'il fréquente (« cathedrale », « place_jackson », sa rue) : les ragots y courent vite.
    /// Vide : ni ne raconte ni n'apprend rien (touristes).
    #[serde(default)]
    pub cercles: Vec<String>,
    /// Sa journée : ce qu'il fait à chaque heure (le premier créneau qui convient l'emporte).
    #[serde(default)]
    pub journee: Vec<Creneau>,
    /// Sa vie de la semaine : ce qui lui arrive tel jour de jeu (1 = lundi de l'arrivée).
    #[serde(default)]
    pub jours: Vec<JourDeVie>,
    /// Ce qu'il veut en ce moment, de Camille ou de sa journée : il pose des questions, demande, propose.
    #[serde(default)]
    pub envies: Vec<String>,
    /// Ce qu'il sait de Camille avant de l'avoir rencontrée (le diocèse l'a annoncée à Hippolyte) ;
    /// vide : rien, sinon ce qu'il voit, ce qu'elle lui dit et les ragots.
    #[serde(default)]
    pub sait_de_camille: Vec<String>,
    /// Les gens qu'il connaît et ce qu'il en pense : il peut en parler, y envoyer Camille.
    #[serde(default)]
    pub connaissances: Vec<Connaissance>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Connaissance {
    /// Identifiant de sa fiche (« lucien »), s'il en a une.
    #[serde(default)]
    pub qui: String,
    /// « Lucien Boudreaux, le cocher de la rue de Chartres, et sa mule Praline »
    pub nom: String,
    /// Ce qu'il en pense, ce qu'il en sait (rien de l'enquête).
    pub avis: String,
}

/// « de 16 h à 16 h 30, boit son café dans la sacristie ».
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Creneau {
    /// « 6 h 30 » ; `a` avant `de` : passe minuit.
    pub de: String,
    pub a: String,
    /// « boit son café à la chicorée dans la sacristie, porte fermée »
    pub fait: String,
    /// Pressé : il abrège et s'en va.
    #[serde(default)]
    pub presse: bool,
    /// Son humeur à cette heure, si elle compte (« on le dérange pendant sa pause »).
    #[serde(default)]
    pub attitude: Option<String>,
    /// Seulement ces jours-là (« mardi ») ; vide : tous les jours.
    #[serde(default)]
    pub jours: Vec<String>,
    /// Où il est : identifiant de `personnages/lieux.json` (« sacristie », « chez_soi »), voir `lieux.rs`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub lieu: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct JourDeVie {
    pub jour: u32,
    pub texte: String,
}

/// « 9 h 15 », « 17 h », « 16h30 » → minutes depuis minuit.
pub fn minutes(heure: &str) -> Option<u32> {
    let mut n = heure.split(|c: char| !c.is_ascii_digit()).filter(|s| !s.is_empty()).map(|s| s.parse::<u32>().ok());
    let h = n.next()??;
    let m = n.next().flatten().unwrap_or(0);
    (h <= 24 && m < 60).then_some(h * 60 + m)
}

impl Creneau {
    fn couvre(&self, jour: &str, t: u32) -> bool {
        if !self.jours.is_empty() && !self.jours.iter().any(|j| j.eq_ignore_ascii_case(jour)) {
            return false;
        }
        match (minutes(&self.de), minutes(&self.a)) {
            (Some(de), Some(a)) if de <= a => (de..a).contains(&t),
            (Some(de), Some(a)) => t >= de || t < a,
            _ => false,
        }
    }
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Reactions {
    #[serde(default)]
    pub confiance_monte: Vec<String>,
    #[serde(default)]
    pub confiance_baisse: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Fait {
    pub id: String,
    pub texte: String,
    /// Une seule condition remplie suffit ; liste vide : toujours dicible.
    #[serde(default)]
    pub conditions: Vec<Condition>,
    /// Attitude du personnage quand le sujet vient avant d'être débloqué.
    #[serde(default)]
    pub quand_cache: Option<String>,
}

/// Tous les éléments d'une condition doivent être remplis.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Condition {
    /// Indices du joueur, ou faits déjà révélés par ce personnage.
    #[serde(default)]
    pub indices: Vec<String>,
    #[serde(default)]
    pub confiance_min: Option<i32>,
}

impl Condition {
    fn remplie(&self, connus: &HashSet<&str>, confiance: i32) -> bool {
        self.indices.iter().all(|i| connus.contains(i.as_str()))
            && self.confiance_min.is_none_or(|c| confiance >= c)
    }
}

impl Fait {
    /// Un fait déjà révélé reste dicible, même si la confiance retombe.
    pub fn debloque(&self, connus: &HashSet<&str>, confiance: i32) -> bool {
        self.conditions.is_empty()
            || connus.contains(self.id.as_str())
            || self.conditions.iter().any(|c| c.remplie(connus, confiance))
    }
}

impl Fiche {
    pub fn lire(chemin: &Path) -> Result<Self, String> {
        let texte = std::fs::read_to_string(chemin)
            .map_err(|e| format!("lecture de {} : {e}", chemin.display()))?;
        Self::depuis_json(&texte)
    }

    pub fn depuis_json(texte: &str) -> Result<Self, String> {
        let fiche: Fiche = serde_json::from_str(texte).map_err(|e| format!("fiche invalide : {e}"))?;
        fiche.verifier()?;
        Ok(fiche)
    }

    fn verifier(&self) -> Result<(), String> {
        let mut vus = HashSet::new();
        for f in &self.faits {
            if !vus.insert(f.id.as_str()) {
                return Err(format!("fait en double : {}", f.id));
            }
        }
        Ok(())
    }

    /// Ce qu'il fait ce jour-là à cette heure, s'il le sait.
    pub fn occupation(&self, jour: &str, heure: &str) -> Option<&Creneau> {
        let t = minutes(heure)?;
        self.journee.iter().find(|c| c.couvre(jour, t))
    }

    /// Faits dicibles et faits encore cachés, selon ce qui est connu et la confiance.
    pub fn partager<'a>(&'a self, connus: &HashSet<&str>, confiance: i32) -> (Vec<&'a Fait>, Vec<&'a Fait>) {
        self.faits.iter().partition(|f| f.debloque(connus, confiance))
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    fn hippolyte() -> Fiche {
        Fiche::depuis_json(include_str!("../personnages/hippolyte.json")).unwrap()
    }

    fn dicibles(f: &Fiche, connus: &[&str], confiance: i32) -> Vec<String> {
        let connus: HashSet<&str> = connus.iter().copied().collect();
        f.partager(&connus, confiance).0.iter().map(|f| f.id.clone()).collect()
    }

    #[test]
    fn au_depart_seuls_les_faits_libres() {
        let d = dicibles(&hippolyte(), &[], 0);
        assert_eq!(d, ["role_clefs", "commande_vitrail", "histoire_cathedrale"]);
    }

    #[test]
    fn le_nom_demande_motif_restauration_et_confiance() {
        let f = hippolyte();
        assert!(!dicibles(&f, &["motif_releve", "restauration_1996"], 1).contains(&"nom_vasseur".into()));
        assert!(dicibles(&f, &["motif_releve", "restauration_1996"], 2).contains(&"nom_vasseur".into()));
        assert!(dicibles(&f, &["registre_arrache"], 1).contains(&"nom_vasseur".into()));
    }

    #[test]
    fn heures_et_creneaux() {
        assert_eq!(minutes("9 h 15"), Some(555));
        assert_eq!(minutes("17 h"), Some(1020));
        assert_eq!(minutes("16h30"), Some(990));
        assert_eq!(minutes("midi"), None);
        let f = hippolyte();
        assert!(f.occupation("lundi", "16 h 10").unwrap().fait.contains("café"));
        assert!(f.occupation("lundi", "18 h 10").unwrap().presse);
        assert!(f.occupation("lundi", "23 h").unwrap().fait.contains("rentré"));
        assert!(f.occupation("mardi", "10 h").unwrap().fait.contains("repos"));
    }

    /// Les fiches écrites : id, texte.
    pub(crate) const FICHES: &[(&str, &str)] = &[
        ("hippolyte", include_str!("../personnages/hippolyte.json")),
        ("lucien", include_str!("../personnages/lucien.json")),
        ("wendell", include_str!("../personnages/wendell.json")),
        ("odile", include_str!("../personnages/odile.json")),
        ("delery", include_str!("../personnages/delery.json")),
    ];
    /// Indices que Camille trouve elle-même (le reste vient des faits révélés, inscrits au carnet).
    const INDICES_DU_JEU: &[&str] = &["copie_vitrail", "motif_releve", "registre_arrache"];

    #[test]
    fn fiches_coherentes() {
        let fiches: Vec<Fiche> = FICHES.iter().map(|(id, t)| {
            let f = Fiche::depuis_json(t).unwrap_or_else(|e| panic!("{id} : {e}"));
            assert_eq!(&f.id, id);
            f
        }).collect();
        let faits: HashSet<&str> = fiches.iter().flat_map(|f| f.faits.iter().map(|x| x.id.as_str())).collect();
        let ids: HashSet<&str> = fiches.iter().map(|f| f.id.as_str()).collect();
        for f in &fiches {
            for x in &f.faits {
                for c in &x.conditions {
                    for i in &c.indices {
                        assert!(INDICES_DU_JEU.contains(&i.as_str()) || faits.contains(i.as_str()), "{} / {} : indice inconnu {i}", f.id, x.id);
                    }
                }
            }
            for c in &f.connaissances {
                assert!(c.qui.is_empty() || ids.contains(c.qui.as_str()), "{} connaît {} : pas de fiche", f.id, c.qui);
            }
            assert!(!f.journee.is_empty() && !f.envies.is_empty() && f.designation.is_some(), "{} : vie incomplète", f.id);
            // Aucun nom propre d'un fait encore caché dans ce que le modèle voit toujours.
            let mut visible = serde_json::to_value(f).unwrap();
            visible.as_object_mut().unwrap().remove("faits");
            let mut visible = visible.to_string();
            for x in &f.faits {
                visible += &format!(" {}", x.quand_cache.clone().unwrap_or_default());
                if x.conditions.is_empty() {
                    visible += &format!(" {}", x.texte);
                }
            }
            let mots: HashSet<String> = visible.split(|c: char| !c.is_alphanumeric()).map(str::to_lowercase).collect();
            let connus: String = f.connaissances.iter().map(|c| c.nom.to_lowercase()).collect::<Vec<_>>().join(" ") + &f.nom.to_lowercase();
            for x in f.faits.iter().filter(|x| !x.conditions.is_empty()) {
                for n in crate::moteur::noms_propres(&x.texte) {
                    let permis = crate::moteur::NOMS_PERMIS.iter().chain(crate::moteur::LIEUX_PERMIS).any(|p| p.to_lowercase().split(|c: char| !c.is_alphanumeric()).any(|w| w == n));
                    if n != "camille" && !connus.contains(&n) && !permis {
                        assert!(!mots.contains(&n), "{} : « {n} » (fait caché {}) est visible", f.id, x.id);
                    }
                }
            }
        }
    }

    #[test]
    fn un_fait_revele_reste_dicible() {
        let f = hippolyte();
        assert!(dicibles(&f, &["nom_vasseur"], -5).contains(&"nom_vasseur".into()));
    }
}

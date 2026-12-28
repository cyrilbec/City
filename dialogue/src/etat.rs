//! Ce que le jeu sait du moment (situation) et ce que le personnage retient (mémoire).

use serde::{Deserialize, Serialize};
use std::path::Path;

/// Envoyée par le jeu à chaque réplique.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Situation {
    /// « lundi », « mardi »…
    pub jour: String,
    /// Jour de jeu, compté depuis l'arrivée du joueur en ville (1 = premier jour) ; 0 : inconnu.
    /// Sert à dater les souvenirs (« hier », « il y a trois jours ») et à faire courir les ragots.
    #[serde(default)]
    pub jour_de_jeu: u32,
    /// « 17 h »
    pub heure: String,
    /// « sacristie », « parvis »…
    pub lieu: String,
    #[serde(default)]
    pub meteo: Option<String>,
    /// Indices trouvés par le joueur (identifiants du carnet).
    #[serde(default)]
    pub indices: Vec<String>,
    /// Ce qui se passe autour, en clair (« la fanfare joue devant la grille »).
    #[serde(default)]
    pub autour: Vec<String>,
    /// Ce qu'on voit du joueur (« trempé par l'orage », « son ballot de fourrures sur le dos », « sort de la sacristie »).
    #[serde(default)]
    pub joueur: Vec<String>,
}

/// Une conversation passée, du point de vue du personnage.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Souvenir {
    /// Jour de jeu (0 : inconnu) et son nom (« lundi »).
    #[serde(default)]
    pub jour: u32,
    #[serde(default)]
    pub libelle: String,
    /// Ce qu'il en retient : écrit par le modèle, vérifié (rien qui n'ait été dit).
    pub impression: String,
    /// Une phrase du joueur gardée mot pour mot, ou vide.
    #[serde(default)]
    pub phrase: String,
}

/// Ce que le moteur a constaté lui-même pendant les conversations : vrai par construction.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Constat {
    /// Il a dit son nom.
    Nom,
    Blessant,
    /// Il a insisté juste après un refus.
    Insistant,
    ToucheJuste,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FaitSur {
    pub constat: Constat,
    /// Dernière fois (jour de jeu, 0 : inconnu) et son nom.
    pub jour: u32,
    #[serde(default)]
    pub libelle: String,
    pub fois: u32,
}

/// Conservée entre les conversations, dans `sauvegardes/<id>.json`.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Memoire {
    pub personnage: String,
    /// De −5 (fermé) à 5 (confiance totale).
    pub confiance: i32,
    /// Faits déjà dits au joueur.
    pub reveles: Vec<String>,
    /// Le joueur lui a dit son nom : avant, il ne doit pas l'appeler par son nom.
    #[serde(default)]
    pub connait_son_nom: bool,
    /// Constats du moteur (nom donné, blessant…), le plus récent compte.
    #[serde(default)]
    pub faits_surs: Vec<FaitSur>,
    /// Les plus vieux souvenirs, fondus en deux phrases : ce qu'il sait et pense de lui.
    #[serde(default)]
    pub portrait: String,
    /// Les dernières conversations, en détail (au plus `SOUVENIRS_GARDES`).
    #[serde(default)]
    pub souvenirs: Vec<Souvenir>,
    pub rencontres: u32,
    /// Ragots déjà entendus (identifiants) : leur effet sur la confiance ne compte qu'une fois.
    #[serde(default)]
    pub ragots: Vec<String>,
}

impl Memoire {
    pub const MIN: i32 = -5;
    pub const MAX: i32 = 5;
    /// Souvenirs gardés en détail ; les plus vieux rejoignent le portrait.
    pub const SOUVENIRS_GARDES: usize = 3;

    pub fn neuve(personnage: &str, confiance: i32) -> Self {
        Memoire {
            personnage: personnage.to_string(),
            confiance: confiance.clamp(Self::MIN, Self::MAX),
            reveles: Vec::new(),
            connait_son_nom: false,
            faits_surs: Vec::new(),
            portrait: String::new(),
            souvenirs: Vec::new(),
            rencontres: 0,
            ragots: Vec::new(),
        }
    }

    pub fn lire(chemin: &Path) -> Option<Self> {
        let texte = std::fs::read_to_string(chemin).ok()?;
        serde_json::from_str(&texte).ok()
    }

    pub fn ecrire(&self, chemin: &Path) -> Result<(), String> {
        if let Some(dossier) = chemin.parent() {
            std::fs::create_dir_all(dossier).map_err(|e| e.to_string())?;
        }
        let texte = serde_json::to_string_pretty(self).map_err(|e| e.to_string())?;
        std::fs::write(chemin, texte).map_err(|e| format!("écriture de {} : {e}", chemin.display()))
    }

    /// Le joueur l'a blessé et ne s'est pas encore fait pardonner (pas su le toucher depuis).
    pub fn blessure_a_pardonner(&self) -> bool {
        let jour = |c: Constat| self.faits_surs.iter().find(|f| f.constat == c).map(|f| f.jour);
        match (jour(Constat::Blessant), jour(Constat::ToucheJuste)) {
            (Some(_), None) => true,
            (Some(b), Some(t)) => b > t,
            _ => false,
        }
    }

    /// Note un constat ; s'il existe déjà, il est daté de nouveau et compté une fois de plus.
    pub fn constater(&mut self, constat: Constat, jour: u32, libelle: &str) {
        match self.faits_surs.iter_mut().find(|f| f.constat == constat) {
            Some(f) => {
                f.jour = jour;
                f.libelle = libelle.to_string();
                f.fois += 1;
            }
            None => self.faits_surs.push(FaitSur { constat, jour, libelle: libelle.to_string(), fois: 1 }),
        }
    }
}

/// Date relative d'un jour de jeu vue depuis `maintenant` : « hier », « il y a 3 jours (lundi) ».
/// Sans numéro, le nom du jour seul.
pub fn quand(jour: u32, libelle: &str, maintenant: u32) -> String {
    if jour == 0 || maintenant == 0 || jour > maintenant {
        return if libelle.is_empty() { "un autre jour".into() } else { libelle.to_string() };
    }
    let precise = |t: String| if libelle.is_empty() { t } else { format!("{t} ({libelle})") };
    match maintenant - jour {
        0 => "aujourd'hui, un peu plus tôt".into(),
        1 => "hier".into(),
        2 => "avant-hier".into(),
        d @ 3..=6 => precise(format!("il y a {d} jours")),
        7..=13 => "la semaine dernière".into(),
        _ => "il y a longtemps".into(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dates_relatives() {
        assert_eq!(quand(3, "mercredi", 4), "hier");
        assert_eq!(quand(1, "lundi", 4), "il y a 3 jours (lundi)");
        assert_eq!(quand(4, "jeudi", 4), "aujourd'hui, un peu plus tôt");
        assert_eq!(quand(0, "lundi", 4), "lundi");
        assert_eq!(quand(1, "", 20), "il y a longtemps");
    }

    #[test]
    fn ancienne_memoire_lisible() {
        let m: Memoire = serde_json::from_str(r#"{"personnage": "hippolyte", "confiance": 1, "reveles": [], "rencontres": 0}"#).unwrap();
        assert!(!m.connait_son_nom && m.souvenirs.is_empty());
    }

    #[test]
    fn constats_comptes() {
        let mut m = Memoire::neuve("x", 0);
        m.constater(Constat::Blessant, 1, "lundi");
        m.constater(Constat::Blessant, 3, "mercredi");
        assert_eq!(m.faits_surs.len(), 1);
        assert_eq!((m.faits_surs[0].jour, m.faits_surs[0].fois), (3, 2));
    }
}

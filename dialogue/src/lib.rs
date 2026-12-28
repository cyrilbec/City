//! Dialogues libres avec les personnages du jeu, entièrement hors ligne.
//!
//! Le modèle de langage local choisit les mots ; le jeu garde les faits.
//! Chaque personnage a une fiche (tirée au sort pour les passants, ou écrite dans
//! `personnages/<id>.json` ; aucune n'est écrite pour l'instant) : biographie, personnalité, façon de parler, et des faits
//! débloqués par des conditions (indices trouvés, confiance). Le modèle ne reçoit
//! que les faits débloqués, et sa grammaire de réponse n'en autorise pas d'autres.
//! Chacun se souvient de Camille (constats sûrs, impressions vérifiées, portrait)
//! et apprend par les ragots ce qu'elle a fait chez les autres.

pub mod etat;
pub mod ffi;
pub mod fiche;
pub mod lieux;
pub mod local;
pub mod moteur;
pub mod passant;
pub mod ragots;

pub use etat::{Memoire, Situation, Souvenir};
pub use ragots::Quartier;
pub use fiche::Fiche;
pub use lieux::{Lieux, Presence, presences};
pub use local::{CerveauLocal, Mesures, Partiel};
pub use moteur::{Cerveau, Comportement, Conversation, Emotion, FiltrePartiel, Geste, Message, Role, Tache, Tour};
pub use passant::{Apparence, fiche_passant, fiche_passant_vu};

//! Essai sans intervention : quelques scènes jouées d'avance avec le modèle local,
//! pour juger la langue et le temps de réponse.
//! Rien n'est gardé : les dernières scènes, qui essaient la mémoire et les ragots,
//! écrivent dans un dossier temporaire effacé à la fin.
//!
//!   cargo run --release --bin essai -- [--modele fichier.gguf] [--gpu 999] [--fils 4] [--depuis N] [--scenes 2,10] [--sans-preparer]
//!
//! `--depuis 7` : à partir de la 7e scène (les trois scènes de mémoire) ; `--scenes 2,10` : celles-là seulement.

use dialogue::{CerveauLocal, Conversation, Fiche, Geste, Situation, fiche_passant};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::Instant;

const RACINE: &str = env!("CARGO_MANIFEST_DIR");

struct Scene {
    titre: &'static str,
    fiche: Fiche,
    situation: Situation,
    repliques: &'static [&'static str],
    /// Garde la mémoire (et les ragots) d'une scène à l'autre.
    suite: bool,
}

/// Trois répliques banales pour comparer deux caractères.
const CAUSETTE: [&str; 3] = ["Bonjour ! Il fait chaud aujourd'hui, hein ?", "Vous habitez le quartier depuis longtemps ?", "Et vous, ça va en ce moment ?"];

fn main() {
    if let Err(e) = lancer() {
        eprintln!("erreur : {e}");
        std::process::exit(1);
    }
}

fn lancer() -> Result<(), String> {
    let racine = PathBuf::from(RACINE);
    let mut modele = racine.join(dialogue::local::MODELE_DEFAUT);
    let mut gpu = 0;
    let mut fils = 0;
    let mut depuis: usize = 1;
    let mut choisies: Vec<usize> = Vec::new();
    let mut preparer = true;
    let mut args = std::env::args().skip(1);
    while let Some(a) = args.next() {
        let mut valeur = || args.next().ok_or(format!("valeur manquante après {a}"));
        match a.as_str() {
            "--modele" => modele = PathBuf::from(valeur()?),
            "--gpu" => gpu = valeur()?.parse().map_err(|_| "nombre de couches invalide")?,
            "--fils" => fils = valeur()?.parse().map_err(|_| "nombre de fils invalide")?,
            "--sans-preparer" => preparer = false,
            "--depuis" => depuis = valeur()?.parse().map_err(|_| "numéro de scène invalide")?,
            "--scenes" => {
                choisies = valeur()?
                    .split(',')
                    .map(|n| n.trim().parse().map_err(|_| format!("numéro de scène invalide : {n}")))
                    .collect::<Result<_, _>>()?
            }
            _ => return Err(format!("option inconnue : {a}")),
        }
    }

    let parvis = Situation {
        jour: "lundi".into(),
        heure: "9 h 15".into(),
        lieu: "parvis de la cathédrale, devant le portail".into(),
        ..Default::default()
    };
    let scenes = [
        Scene {
            titre: "Passant tiré au sort (graine 7, peintre, Jackson Square)",
            fiche: fiche_passant(7, "regarder", Some("peintre")),
            situation: Situation { lieu: "Jackson Square, près des grilles".into(), ..parvis.clone() },
            suite: false,
            repliques: &[
                "Bonjour ! C'est vous qui peignez ces tableaux ?",
                "Vous connaissez bien le quartier ?",
                "Vous vendez beaucoup de toiles ?",
            ],
        },
        Scene {
            titre: "Passant tiré au sort (graine 42, touriste)",
            fiche: fiche_passant(42, "regarder", Some("touriste")),
            situation: Situation { lieu: "rue de Chartres, devant la cathédrale".into(), ..parvis.clone() },
            repliques: &["Excusez-moi, vous savez où est la sacristie ?", "Vous êtes d'où ?"],
            suite: false,
        },
        // Mêmes répliques, deux caractères tirés au sort : la différence doit s'entendre.
        Scene {
            titre: "Habitant bavard (graine 12 : pince-sans-rire, sa mère à l'hôpital)",
            fiche: fiche_passant(12, "porte", Some("habitant")),
            situation: Situation { lieu: "rue Saint-Pierre, devant sa porte".into(), ..parvis.clone() },
            repliques: &CAUSETTE,
            suite: false,
        },
        Scene {
            titre: "Habitante taiseuse (graine 11 : méfiante, sérieuse)",
            fiche: fiche_passant(11, "porte", Some("habitant")),
            situation: Situation { lieu: "rue Saint-Pierre, devant sa porte".into(), ..parvis.clone() },
            repliques: &CAUSETTE,
            suite: false,
        },
        // Mémoire : Camille se présente puis se montre blessante ; deux jours plus tard,
        // il se souvient (nom, date, rancune) et la voisine en a entendu parler.
        Scene {
            titre: "Mémoire 1 : lundi (jour 1), Camille se présente à Earl puis le blesse",
            fiche: fiche_passant(12, "porte", Some("habitant")),
            situation: Situation { jour_de_jeu: 1, lieu: "rue Saint-Pierre, devant sa porte".into(), ..parvis.clone() },
            repliques: &[
                "Bonjour, je m'appelle Camille, je viens d'arriver.",
                "Vous avez l'air de vous ennuyer. Vous n'avez rien de mieux à faire de vos journées ?",
                "Laissez tomber, vous ne servez à rien.",
            ],
            suite: true,
        },
        Scene {
            titre: "Mémoire 2 : mercredi (jour 3), Camille revient voir Earl",
            fiche: fiche_passant(12, "porte", Some("habitant")),
            situation: Situation {
                jour: "mercredi".into(),
                jour_de_jeu: 3,
                lieu: "rue Saint-Pierre, devant sa porte".into(),
                ..parvis.clone()
            },
            repliques: &["Bonjour… On s'est déjà vus, je crois ?", "Je voulais m'excuser pour l'autre jour."],
            suite: true,
        },
        Scene {
            titre: "Mémoire 3 : mercredi (jour 3), la voisine (même cercle) a entendu le ragot ; elle ne sait pas son nom",
            fiche: fiche_passant(11, "porte", Some("habitant")),
            situation: Situation {
                jour: "mercredi".into(),
                jour_de_jeu: 3,
                lieu: "rue Saint-Pierre, devant sa porte".into(),
                ..parvis
            },
            repliques: &["Bonjour, je peux vous poser une question ?", "Vous connaissez bien les gens de la rue ?"],
            suite: true,
        },
        // Sa propre vie : pressé, il abrège.
        Scene {
            titre: "Livreur qui marche, pressé : il doit abréger",
            fiche: fiche_passant(5, "marche", Some("livreur")),
            situation: Situation { jour: "jeudi".into(), jour_de_jeu: 4, heure: "15 h".into(), lieu: "rue Royale".into(), ..Default::default() },
            repliques: &["Excusez-moi, vous avez une minute ?", "Vous connaissez bien le quartier ?"],
            suite: false,
        },
    ];

    println!("Chargement du modèle {}…", modele.display());
    let t = Instant::now();
    let mut cerveau = CerveauLocal::charger_avec(&dialogue::local::dossier_llama(), &modele, gpu, fils)?;
    println!(
        "Modèle chargé en {:.1} s ({}, {} fils).",
        t.elapsed().as_secs_f32(),
        if gpu == 0 { "processeur seul".to_string() } else { format!("{gpu} couches sur la carte") },
        cerveau.fils
    );
    // Texte au fil de l'écriture : quand le premier mot de la réplique devient lisible.
    let partiel = cerveau.partiel();
    let debut_tour: Arc<Mutex<Option<Instant>>> = Arc::new(Mutex::new(None));
    let premier_mot: Arc<Mutex<Option<f32>>> = Arc::new(Mutex::new(None));
    {
        let (debut_tour, premier_mot) = (debut_tour.clone(), premier_mot.clone());
        std::thread::spawn(move || {
            loop {
                std::thread::sleep(std::time::Duration::from_millis(10));
                let lisible = partiel.lock().map(|p| p.actif && p.sorte == "replique" && !p.texte.is_empty()).unwrap_or(false);
                if lisible
                    && let Some(t) = *debut_tour.lock().unwrap()
                {
                    let mut pm = premier_mot.lock().unwrap();
                    if pm.is_none() {
                        *pm = Some(t.elapsed().as_secs_f32());
                    }
                }
            }
        });
    }
    let (mut duree_max, mut premiers) = (0.0f32, Vec::new());

    let dossier = std::env::temp_dir().join(format!("vc_essai_{}", std::process::id()));
    let (mut tours, mut erreurs, mut duree) = (0, 0, 0.0);
    let gardee = |n: usize| if choisies.is_empty() { n >= depuis } else { choisies.contains(&n) };
    for (_, s) in scenes.into_iter().enumerate().filter(|(i, _)| gardee(i + 1)) {
        let f = &s.fiche;
        println!("\n=== {}\n    {} , {} ans, {}", s.titre, f.nom, f.age, f.role);
        let prenom = f.nom.split_whitespace().next().unwrap_or("?").to_string();
        if s.suite {
            println!("    cercles : {}", f.cercles.join(", "));
        }
        let sauvegarde = s.suite.then(|| dossier.join(format!("{}.json", f.id)));
        let mut conv = Conversation::ouvrir(s.fiche, sauvegarde);
        if preparer {
            // Comme dans le jeu : la fiche est calculée pendant que Camille s'approche et écrit.
            let t = Instant::now();
            match conv.preparer(&mut cerveau, &s.situation) {
                Ok(n) => println!("    (préparée : {n} jetons en {:.1} s)", t.elapsed().as_secs_f32()),
                Err(e) => println!("    (préparation impossible : {e})"),
            }
        }
        for r in s.repliques {
            println!("\nCamille : « {r} »");
            let t = Instant::now();
            *debut_tour.lock().unwrap() = Some(t);
            *premier_mot.lock().unwrap() = None;
            let resultat = conv.dire(&mut cerveau, &s.situation, r);
            *debut_tour.lock().unwrap() = None;
            match resultat {
                Ok(tour) => {
                    let sec = t.elapsed().as_secs_f32();
                    tours += 1;
                    duree += sec;
                    duree_max = duree_max.max(sec);
                    let premier = *premier_mot.lock().unwrap();
                    premiers.extend(premier);
                    let mut att = tour.emotion.libelle().to_string();
                    if tour.geste != Geste::Aucun {
                        att = format!("{att} ; {}", tour.geste.libelle());
                    }
                    println!("{prenom} ({att}) : « {} »", tour.texte);
                    let mut notes = vec![
                        match premier {
                            Some(p) => format!("{sec:.1} s, premier mot à {p:.1} s"),
                            None => format!("{sec:.1} s"),
                        },
                        format!("Camille : {}", tour.camille.libelle()),
                    ];
                    if !tour.nouveaux_faits.is_empty() {
                        notes.push(format!("révèle {}", tour.nouveaux_faits.join(", ")));
                    }
                    if tour.confiance_apres != tour.confiance_avant {
                        notes.push(format!("confiance {} → {}", tour.confiance_avant, tour.confiance_apres));
                    }
                    println!("   [{}]", notes.join("] ["));
                    if tour.fin {
                        println!("   (fin de la conversation)");
                        break;
                    }
                }
                Err(e) => {
                    erreurs += 1;
                    println!("   (erreur : {e})");
                }
            }
        }
        let t = Instant::now();
        let m = conv.terminer(&mut cerveau);
        let dernier = m.souvenirs.last();
        println!(
            "\n  Souvenir ({:.1} s) : {}\n  Phrase gardée : {}\n  Confiance {} ; révélés : {} ; son nom : {} ; ragots entendus : {}",
            t.elapsed().as_secs_f32(),
            dernier.map_or("(aucun)", |s| s.impression.as_str()),
            dernier.filter(|s| !s.phrase.is_empty()).map_or("(aucune)".into(), |s| format!("« {} »", s.phrase)),
            m.confiance,
            if m.reveles.is_empty() { "aucun".into() } else { m.reveles.join(", ") },
            if m.connait_son_nom { "connu" } else { "inconnu" },
            if m.ragots.is_empty() { "aucun".into() } else { m.ragots.join(", ") }
        );
    }
    if let Ok(t) = std::fs::read_to_string(dossier.join("quartier.json")) {
        println!("\nRagots du quartier :\n{t}");
    }
    let _ = std::fs::remove_dir_all(&dossier);
    println!(
        "\nBilan : {tours} réponses, {erreurs} erreurs, {:.1} s en moyenne, {duree_max:.1} s au plus.",
        if tours > 0 { duree / tours as f32 } else { 0.0 }
    );
    if !premiers.is_empty() {
        println!("Premier mot lisible à {:.1} s en moyenne.", premiers.iter().sum::<f32>() / premiers.len() as f32);
    }
    let m = cerveau.mesures();
    if m.prechargements > 0 {
        println!("Préparations : {} en {:.1} s en moyenne.", m.prechargements, m.s_prechargement / m.prechargements as f64);
    }
    let (travail, privee) = dialogue::local::memoire_processus();
    println!(
        "Modèle : {} générations ; invite {:.0} jetons en moyenne, dont {:.0} % repris du cache ; lecture de l'invite {:.2} s en moyenne, {:.2} s au plus ; \
         {:.1} jetons/s produits ; mémoire du processus : {:.2} Go (dont privée {:.2} Go) ; fils de calcul en priorité basse : {}.",
        m.generations,
        m.jetons_invite as f64 / m.generations.max(1) as f64,
        100.0 * m.jetons_repris as f64 / m.jetons_invite.max(1) as f64,
        m.s_invite / m.generations.max(1) as f64,
        m.s_invite_max,
        m.jetons_produits as f64 / m.s_production.max(1e-9),
        travail as f64 / 1e9,
        privee as f64 / 1e9,
        m.fils_baisses
    );
    Ok(())
}

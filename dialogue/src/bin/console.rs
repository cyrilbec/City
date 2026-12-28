//! Prototype en console : parler à un personnage sans lancer Unreal, hors ligne.
//!
//!   cargo run --release --bin console -- [--fiche F|nom | --passant GRAINE [--activite A] [--profil P] [--apparence JSON]]
//!       [--jour lundi] [--jour-de-jeu 1] [--heure "17 h"] [--lieu sacristie] [--meteo "..."] [--indices a,b]
//!       [--camille "trempée par l'orage"] [--modele fichier.gguf] [--gpu 999] [--fils 4] [--neuf] [--fiche-seule]
//!
//! `--apparence '{"sexe": "F", "age_min": 60, "personnage": "Business_Female_01"}'` : la fiche
//! ressemble au personnage de la foule. `--fiche-seule` affiche la fiche sans charger le modèle.
//!
//! `--jour-de-jeu` : jour compté depuis l'arrivée de Camille, pour dater les souvenirs et faire courir les ragots.
//!
//! Commandes : /indice X, /sans X, /jour J [N], /heure H, /lieu L, /etat, /fiche, /oubli, /fin.

use dialogue::{Apparence, CerveauLocal, Conversation, Fiche, Geste, Situation, Tour, fiche_passant_vu};
use std::io::{self, BufRead, Write};
use std::path::PathBuf;

const RACINE: &str = env!("CARGO_MANIFEST_DIR");
const MODELE: &str = dialogue::local::MODELE_DEFAUT;

fn main() {
    if let Err(e) = lancer() {
        eprintln!("erreur : {e}");
        std::process::exit(1);
    }
}

fn lancer() -> Result<(), String> {
    let racine = PathBuf::from(RACINE);
    let mut fiche: Option<PathBuf> = None;
    let mut passant: Option<u64> = None;
    let mut activite = String::from("regarder");
    let mut profil = None;
    let mut modele = racine.join(MODELE);
    let mut gpu = 0;
    let mut fils = 0;
    let mut situation = Situation {
        jour: "lundi".into(),
        jour_de_jeu: 1,
        heure: "9 h 15".into(),
        lieu: "place Jackson".into(),
        ..Default::default()
    };
    let mut neuf = false;
    let mut apparence = Apparence::default();
    let mut fiche_seule = false;

    let mut args = std::env::args().skip(1);
    while let Some(a) = args.next() {
        let mut valeur = || args.next().ok_or(format!("valeur manquante après {a}"));
        match a.as_str() {
            "--fiche" => {
                // « --fiche nom » : personnages/nom.json
                let v = valeur()?;
                fiche = Some(if v.contains(['/', '\\', '.']) { PathBuf::from(v) } else { racine.join(format!("personnages/{v}.json")) });
            }
            "--camille" => situation.camille.push(valeur()?),
            "--passant" => passant = Some(valeur()?.parse().map_err(|_| "graine invalide")?),
            "--activite" => activite = valeur()?,
            "--profil" => profil = Some(valeur()?),
            "--apparence" => apparence = serde_json::from_str(&valeur()?).map_err(|e| format!("apparence illisible : {e}"))?,
            "--fiche-seule" => fiche_seule = true,
            "--modele" => modele = PathBuf::from(valeur()?),
            "--gpu" => gpu = valeur()?.parse().map_err(|_| "nombre de couches invalide")?,
            "--fils" => fils = valeur()?.parse().map_err(|_| "nombre de fils invalide")?,
            "--jour" => situation.jour = valeur()?,
            "--jour-de-jeu" => situation.jour_de_jeu = valeur()?.parse().map_err(|_| "jour de jeu invalide")?,
            "--heure" => situation.heure = valeur()?,
            "--lieu" => situation.lieu = valeur()?,
            "--meteo" => situation.meteo = Some(valeur()?),
            "--indices" => situation.indices = valeur()?.split(',').map(|s| s.trim().to_string()).collect(),
            "--neuf" => neuf = true,
            _ => return Err(format!("option inconnue : {a}")),
        }
    }

    // Sans « --fiche » : un passant (graine 1 par défaut).
    let fiche = match &fiche {
        Some(f) if passant.is_none() => Fiche::lire(f)?,
        _ => fiche_passant_vu(passant.unwrap_or(1), &activite, profil.as_deref(), &apparence),
    };
    if fiche_seule {
        println!("{}", serde_json::to_string_pretty(&fiche).map_err(|e| e.to_string())?);
        return Ok(());
    }
    let sauvegarde = racine.join("sauvegardes").join(format!("{}.json", fiche.id));
    let mut conv = Conversation::ouvrir(fiche, Some(sauvegarde));
    if neuf {
        conv.oublier();
    }
    let prenom = conv.fiche().nom.split_whitespace().next().unwrap_or("?").to_string();

    println!("Chargement du modèle {}…", modele.display());
    let debut = std::time::Instant::now();
    let mut cerveau = CerveauLocal::charger_avec(&dialogue::local::dossier_llama(), &modele, gpu, fils)?;
    println!("Modèle chargé en {:.1} s.\n", debut.elapsed().as_secs_f32());

    println!("Conversation avec {}, {} ans. {}", conv.fiche().nom, conv.fiche().age, conv.fiche().role);
    afficher_etat(&conv, &situation);
    println!("Tapez ce que dit Camille ; /fin pour terminer, /etat pour l'état.\n");

    let stdin = io::stdin();
    loop {
        print!("Camille > ");
        io::stdout().flush().ok();
        let mut ligne = String::new();
        if stdin.lock().read_line(&mut ligne).map_err(|e| e.to_string())? == 0 {
            break;
        }
        let ligne = ligne.trim();
        if ligne.is_empty() {
            continue;
        }
        if let Some(cmd) = ligne.strip_prefix('/') {
            let (nom, arg) = cmd.split_once(' ').unwrap_or((cmd, ""));
            let arg = arg.trim().to_string();
            match nom {
                "fin" | "quitter" => break,
                "etat" | "état" => afficher_etat(&conv, &situation),
                "fiche" => println!("{}", serde_json::to_string_pretty(conv.fiche()).unwrap_or_default()),
                "indice" if !arg.is_empty() => {
                    if !situation.indices.contains(&arg) {
                        situation.indices.push(arg);
                    }
                    afficher_etat(&conv, &situation);
                }
                "sans" => situation.indices.retain(|i| *i != arg),
                "jour" => {
                    // « /jour mardi 2 » : le nom du jour et son numéro.
                    let (j, n) = arg.split_once(' ').unwrap_or((&arg, ""));
                    situation.jour = j.to_string();
                    if let Ok(n) = n.trim().parse() {
                        situation.jour_de_jeu = n;
                    }
                }
                "heure" => situation.heure = arg,
                "lieu" => situation.lieu = arg,
                "oubli" => {
                    conv.oublier();
                    println!("(mémoire de {prenom} effacée)");
                }
                _ => println!("commandes : /indice X, /sans X, /jour J [N], /heure H, /lieu L, /etat, /fiche, /oubli, /fin"),
            }
            continue;
        }

        let debut = std::time::Instant::now();
        match conv.dire(&mut cerveau, &situation, ligne) {
            Ok(tour) => {
                afficher_tour(&prenom, &tour, debut.elapsed().as_secs_f32());
                if tour.fin {
                    break;
                }
            }
            Err(e) => println!("  (erreur : {e})"),
        }
    }

    println!("\n{prenom} range ce souvenir…");
    let memoire = conv.terminer(&mut cerveau);
    if let Some(s) = memoire.souvenirs.last() {
        println!("Souvenir : {}", s.impression);
        if !s.phrase.is_empty() {
            println!("Phrase gardée : « {} »", s.phrase);
        }
    }
    if !memoire.portrait.is_empty() {
        println!("Portrait : {}", memoire.portrait);
    }
    println!("Confiance : {}, faits révélés : {}", memoire.confiance, memoire.reveles.join(", "));
    Ok(())
}

fn afficher_tour(prenom: &str, t: &Tour, secondes: f32) {
    let mut attitude = t.emotion.libelle().to_string();
    if t.geste != Geste::Aucun {
        attitude += " ; ";
        attitude += t.geste.libelle();
    }
    println!("\n{prenom} ({attitude}) : « {} »", t.texte);
    let mut notes = vec![format!("Camille : {}", t.camille.libelle())];
    if !t.nouveaux_faits.is_empty() {
        notes.push(format!("révèle : {}", t.nouveaux_faits.join(", ")));
    }
    if t.confiance_apres != t.confiance_avant {
        notes.push(format!("confiance {} → {}", t.confiance_avant, t.confiance_apres));
    }
    notes.push(format!("{secondes:.1} s"));
    println!("   [{}]\n", notes.join("] ["));
}

fn afficher_etat(conv: &Conversation, s: &Situation) {
    let m = conv.memoire();
    let (dicibles, caches) = conv.faits(s);
    let ids = |v: &[&dialogue::fiche::Fait]| v.iter().map(|f| f.id.as_str()).collect::<Vec<_>>().join(", ");
    println!("  {} (jour {}), {}, {}", s.jour, s.jour_de_jeu, s.heure, s.lieu);
    println!("  indices : {}", if s.indices.is_empty() { "aucun".into() } else { s.indices.join(", ") });
    println!("  confiance : {} ; rencontres : {} ; déjà révélés : {}", m.confiance, m.rencontres, m.reveles.join(", "));
    println!(
        "  son nom : {} ; ragots entendus : {}",
        if m.connait_son_nom { "connu" } else { "inconnu" },
        if m.ragots.is_empty() { "aucun".into() } else { m.ragots.join(", ") }
    );
    println!("  dicibles : {}", ids(&dicibles));
    println!("  cachés : {}", ids(&caches));
}

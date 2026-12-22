//! Fiches de passants tirées au sort, hors ligne.
//!
//! Même graine (identifiant du passant dans `vie.json`), même personne :
//! prénom, âge, profil d'après son activité, et une personnalité en couches tirées
//! chacune à part (caractère sur cinq axes, histoire et famille, souci du moment,
//! opinions, tic de langage, humeur). L'apparence du personnage de la foule
//! (sexe, âge, tenue) s'impose à la fiche.
//! Certains habitants de longue date se souviennent du verrier de 1996.

use crate::fiche::{Connaissance, Creneau, Fait, Fiche, JourDeVie, Reactions};
use serde::Deserialize;

/// Petit générateur déterministe (splitmix64), sans dépendance.
struct Tirage(u64);

impl Tirage {
    fn suivant(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn entre(&mut self, a: u32, b: u32) -> u32 {
        a + (self.suivant() % u64::from(b - a + 1)) as u32
    }
    fn chance(&mut self, p: f64) -> bool {
        (self.suivant() >> 11) as f64 / (1u64 << 53) as f64 <= p
    }
    fn un<'a, T>(&mut self, v: &'a [T]) -> &'a T {
        &v[(self.suivant() % v.len() as u64) as usize]
    }
    /// `n` éléments distincts.
    fn plusieurs<'a>(&mut self, v: &[&'a str], n: usize) -> Vec<&'a str> {
        let mut reste = v.to_vec();
        let mut choix = Vec::new();
        while choix.len() < n && !reste.is_empty() {
            let i = (self.suivant() % reste.len() as u64) as usize;
            choix.push(reste.swap_remove(i));
        }
        choix
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Profil {
    Touriste,
    Habitant,
    Serveur,
    Musicien,
    Peintre,
    Cocher,
    Livreur,
    Commercant,
    Etudiant,
    Retraite,
}

impl Profil {
    pub fn depuis_nom(nom: &str) -> Option<Profil> {
        Some(match nom {
            "touriste" => Profil::Touriste,
            "habitant" => Profil::Habitant,
            "serveur" => Profil::Serveur,
            "musicien" => Profil::Musicien,
            "peintre" => Profil::Peintre,
            "cocher" => Profil::Cocher,
            "livreur" => Profil::Livreur,
            "commercant" => Profil::Commercant,
            "etudiant" => Profil::Etudiant,
            "retraite" => Profil::Retraite,
            _ => return None,
        })
    }

    /// Profil probable d'après l'activité de `vie.json`.
    fn tirer(activite: &str, t: &mut Tirage) -> Profil {
        use Profil::*;
        let poids: &[(Profil, u32)] = match activite {
            "musicien" => &[(Musicien, 1)],
            "chaise" | "table" => &[(Touriste, 6), (Habitant, 3), (Etudiant, 2), (Retraite, 2), (Serveur, 1)],
            "regarder" => &[(Touriste, 8), (Habitant, 2), (Etudiant, 1), (Peintre, 1)],
            "porte" => &[(Habitant, 5), (Commercant, 3), (Serveur, 2), (Livreur, 2), (Touriste, 3)],
            "banc" => &[(Retraite, 4), (Habitant, 3), (Touriste, 3), (Etudiant, 1)],
            "arret_caleche" => &[(Touriste, 8), (Cocher, 1)],
            "garde_corps" | "gradins" => &[(Touriste, 5), (Habitant, 2), (Etudiant, 2), (Retraite, 2)],
            "discussion" => &[(Habitant, 4), (Touriste, 4), (Commercant, 2), (Etudiant, 2)],
            _ => &[(Touriste, 5), (Habitant, 3), (Livreur, 1), (Etudiant, 1), (Retraite, 1)],
        };
        let total: u32 = poids.iter().map(|(_, p)| p).sum();
        let mut n = t.entre(1, total);
        for (profil, p) in poids {
            if n <= *p {
                return *profil;
            }
            n -= p;
        }
        poids[0].0
    }
}

const PRENOMS_F: &[&str] = &[
    "Marie", "Josette", "Claudette", "Ruth", "Keisha", "Ashley", "Danielle", "Rose", "Mae", "Nadine",
    "Brittany", "Simone", "Odette", "Latoya", "Jennifer", "Camila", "Linh", "Grace", "Eloïse", "Dorothy",
];
const PRENOMS_H: &[&str] = &[
    "Antoine", "Jean-Baptiste", "Clarence", "Darnell", "Tyler", "Mike", "Rémy", "Alcide", "Earl", "Marcus",
    "Gérard", "Duc", "Ray", "Jacques", "Kevin", "Terrence", "Luis", "Pierre", "Walter", "Brandon",
];
const NOMS: &[&str] = &[
    "Broussard", "Landry", "Guidry", "LeBlanc", "Hebert", "Thibodeaux", "Robichaux", "Fontenot", "Batiste",
    "Johnson", "Williams", "Nguyen", "Boudreaux", "Melançon", "Duplantier", "Charbonnet", "Jackson", "Miller",
    "Castillo", "Arnaud", "Picou", "Sonnier", "Washington", "Babineaux",
];
const VILLES_TOURISTES: &[&str] = &[
    "Chicago", "l'Ohio", "Houston", "Atlanta", "Montréal", "Québec", "Toronto", "Paris", "Bruxelles",
    "le Minnesota", "Denver", "Seattle", "Lyon", "Genève", "New York", "Memphis",
];
/// Répliques types selon la façon de parler et le métier (sans tirage : la graine
/// donne toujours la même personne). Aucune ne touche à l'enquête.
fn exemples(profil: Profil, ville: Option<&str>) -> Vec<String> {
    use Profil::*;
    let louisiane = [
        "« Mais là, il fait chaud, hein ? »",
        "« Asteur, c'est l'orage qu'on espère. »",
        "« Icitte ? Depuis toujours, cher. »",
        "« Well, ça, c'est une autre histoire. »",
    ];
    let melange = ["« Sorry, je suis busy, là. »", "« Ah, ça, no idea. »", "« Okay, deux secondes. »"];
    let mut v: Vec<&str> = match profil {
        Touriste => match ville {
            Some("Montréal" | "Québec") => {
                vec!["« Ben voyons, il fait chaud en titi ! »", "« On est ben contents d'être icitte. »", "« Pas sûr pantoute. »"]
            }
            Some("Paris" | "Lyon" | "Bruxelles" | "Genève") => {
                vec!["« Oh, vous parlez français ! »", "« On repart jeudi, normalement. »", "« Aucune idée, désolé. »"]
            }
            _ => vec!["« Sorry, mon français… pas très bon. »", "« Oh, right… là-bas, je crois ? »", "« How do you say… quatre jours. »"],
        },
        Serveur | Livreur | Etudiant => melange.to_vec(),
        _ => louisiane.to_vec(),
    };
    v.push(match profil {
        Touriste => "« Les beignets, c'est obligatoire, paraît-il. »",
        Habitant => "« La voisine arrose ses fougères à midi. »",
        Serveur => "« Table pour une ? Non ? Okay. »",
        Musicien => "« On joue jusqu'à la nuit, cher. »",
        Peintre => "« La lumière du matin, cher… »",
        Cocher => "« Montez, je vous conte le quartier. »",
        Livreur => "« Je suis en retard, là. »",
        Commercant => "« Entrez, regarder coûte rien. »",
        Etudiant => "« Rue Frenchmen ce soir, trust me. »",
        Retraite => "« Dans le temps, cher… »",
    });
    v.into_iter().map(String::from).collect()
}

const QUARTIERS: &[&str] = &[
    "le Marigny", "le Tremé", "Bywater", "le Vieux Carré même", "Mid-City", "Algiers, de l'autre côté du fleuve",
    "le Garden District", "Gentilly", "le Septième (le « 7th Ward »)",
];
/// Humeur du moment (le caractère, lui, vient des axes ci-dessous).
const HUMEURS: &[&str] = &[
    "de bonne humeur", "pressé[|e], répond vite", "fatigué[|e] par la chaleur", "rêveu[r|se], distrait[|e]",
    "grognon ce matin", "détendu[|e], rien ne presse", "un peu soucieu[x|se]", "enjoué[|e]",
];
/// Détails tirés au sort : rien qui se voie (le corps de la foule n'a ni chien ni parapluie) ;
/// ce qui se voit vient de l'apparence (`Apparence::objets`, tenue).
const DETAILS: &[&str] = &[
    "Transpire à grosses gouttes et s'en plaint.",
    "Fredonne un air de jazz.",
    "Parle de l'ouragan annoncé pour la fin de la semaine.",
    "Rentre du travail, fatigué[|e].",
    "Va retrouver des amis au café du coin.",
    "Cherche un coin d'ombre où souffler.",
    "Sent le café à la chicorée.",
    "A la voix un peu rauque.",
    "Sort tout juste de la messe de midi.",
    "Attend quelqu'un qui est en retard.",
];

/// Objets visibles sur le personnage de la foule (accessoires de `passants.json`, objets attachés
/// par `foule.py`) → ce que la fiche en dit.
fn objet_vu(objet: &str) -> Option<&'static str> {
    Some(match objet {
        "lunettes" => "Porte des lunettes de soleil.",
        "dos" => "Porte un sac à dos.",
        "paille" => "Porte un chapeau de paille.",
        "casquette" => "Porte une casquette.",
        "feutre" => "Porte un chapeau de feutre.",
        "cabas_toile" => "Porte un cabas de toile, de retour du marché.",
        o if o.starts_with("sac_") => "Porte un sac de courses.",
        "telephone" => "A son téléphone à la main.",
        "trompette" => "Joue de la trompette.",
        "saxophone" => "Joue du saxophone.",
        "soubassophone" => "Joue du soubassophone, le gros cuivre des fanfares, porté sur l'épaule.",
        "trombone" => "Joue du trombone à coulisse.",
        "grosse_caisse" => "Bat la grosse caisse et la cymbale dans la fanfare.",
        "micro" => "Chante au micro.",
        "tambour" => "Joue de la caisse claire.",
        "guitare" => "Joue de la guitare.",
        "palette" | "pinceau" => "Tient sa palette et ses pinceaux, devant son chevalet.",
        _ => return None,
    })
}

/// Âge apparent des personnages de la foule (`personnages/apparences.json`).
fn age_vu(personnage: &str) -> Option<(u32, u32)> {
    static TABLE: std::sync::OnceLock<std::collections::HashMap<String, (u32, u32)>> = std::sync::OnceLock::new();
    TABLE
        .get_or_init(|| {
            #[derive(Deserialize)]
            struct Apparences {
                ages: std::collections::HashMap<String, (u32, u32)>,
            }
            serde_json::from_str::<Apparences>(include_str!("../personnages/apparences.json")).map(|a| a.ages).unwrap_or_default()
        })
        .get(personnage)
        .copied()
}

// ------------------------------------------------------------------ couches de personnalité
//
// Chaque couche est tirée à part (sa propre suite de tirages) : en ajouter une ne change pas
// les autres. Textes accordés par `accorder` : « [a|b] » donne a pour un homme, b pour une femme.

/// Qui peut recevoir une entrée.
#[derive(Clone, Copy, PartialEq)]
enum Qui {
    Tous,
    /// Tout le monde sauf les touristes.
    Local,
    Touriste,
    Etudiant,
}

/// Une entrée de couche, réservée à un public et à des âges.
struct Trait(&'static str, Qui, u32, u32);

const fn tous(t: &'static str) -> Trait {
    Trait(t, Qui::Tous, 0, 200)
}
const fn local(t: &'static str, a: u32, b: u32) -> Trait {
    Trait(t, Qui::Local, a, b)
}
const fn touriste(t: &'static str, a: u32, b: u32) -> Trait {
    Trait(t, Qui::Touriste, a, b)
}
const fn etudiant(t: &'static str) -> Trait {
    Trait(t, Qui::Etudiant, 0, 200)
}

/// Un axe de caractère : (trait, ce qui fait monter la confiance, ce qui la fait baisser).
type Axe = &'static [(&'static str, &'static str, &'static str)];

const AXES: &[Axe] = &[
    &[
        ("Bavard[|e] : une question en appelle dix, [il|elle] raconte volontiers sa vie.", "Camille l'écoute raconter sans l'interrompre.", "Camille lui coupe la parole."),
        ("Taiseu[x|se] : répond en peu de mots et va droit au but.", "Camille va droit au but.", "Camille l'oblige à parler longtemps."),
        ("Parle quand on lui parle, sans plus.", "", ""),
    ],
    &[
        ("Chaleureu[x|se] avec tout le monde, inconnus compris.", "Camille sourit et prend le temps.", "Camille est froide ou pressée."),
        ("Poli[|e] mais distant[|e] avec les inconnus.", "Camille reste polie et discrète.", "Camille est trop familière."),
        ("Bourru[|e] au premier abord, [il|elle] se radoucit vite si on reste aimable.", "Camille ne se laisse pas démonter par sa mauvaise humeur.", "Camille se vexe ou lui fait la leçon."),
    ],
    &[
        ("Humour pince-sans-rire.", "Camille saisit ses plaisanteries.", ""),
        ("Farceu[r|se], [il|elle] taquine volontiers.", "Camille joue le jeu de ses taquineries.", "Camille prend tout au sérieux."),
        ("Rit facilement, de tout et [de lui|d'elle]-même.", "Camille rit avec [lui|elle].", ""),
        ("Sérieu[x|se], ne plaisante guère.", "", "Camille se moque de quelque chose."),
    ],
    &[
        ("Curieu[x|se] des autres : pose des questions en retour.", "Camille lui parle d'elle, d'où elle vient, de son métier.", "Camille élude toutes ses questions."),
        ("Peu curieu[x|se] : ce que font les autres ne [le|la] regarde pas.", "", "Camille lui demande de se mêler de ce qui ne [le|la] regarde pas."),
        ("Adore les potins du quartier.", "Camille l'écoute raconter les potins.", ""),
    ],
    &[
        ("Fait confiance facilement.", "", "Camille lui ment."),
        ("Méfiant[|e] envers les inconnus qui posent des questions.", "Camille dit franchement qui elle est et ce qu'elle fait.", "Camille pose des questions sans dire pourquoi."),
        ("Prudent[|e] avec les gens d'ailleurs, puis fidèle une fois en confiance.", "Camille revient [le|la] voir.", "Camille [le|la] traite comme un guide touristique."),
    ],
];

const HISTOIRES: &[Trait] = &[
    local("A vécu l'ouragan Katrina en 2005 : [il|elle] a tout perdu et a mis des années à revenir dans le quartier.", 38, 200),
    local("A vu l'ouragan Katrina enfant ; [il|elle] se souvient de l'eau dans la rue et de l'école fermée des mois.", 27, 37),
    local("A été docker sur le port avant que le travail ne s'en aille.", 58, 200),
    local("A passé vingt ans à Houston pour le travail, puis est revenu[|e] : « on ne vit qu'icitte ».", 48, 200),
    local("Sa grand-mère ne lui parlait qu'en français ; [il|elle] l'a appris avec elle, sur la galerie.", 0, 200),
    local("A joué de la trompette dans une fanfare de lycée et n'a jamais tout à fait arrêté.", 0, 200),
    local("A tenu une petite cantine de po-boys qui a fermé pendant l'épidémie de 2020.", 40, 200),
    local("A grandi dans une famille de huit enfants ; [il|elle] connaît tout le monde par un cousin.", 0, 200),
    local("S'est marié[|e] à la cathédrale, un samedi de juin, sous l'orage.", 30, 200),
    local("Défile chaque année au carnaval avec la même krewe depuis l'adolescence.", 0, 200),
    local("Parle encore cadien avec sa mère au téléphone, chaque dimanche.", 25, 200),
    local("A travaillé trente ans dans le même hôtel de la rue Royale, dont [il|elle] connaît tous les secrets.", 55, 200),
    etudiant("Étudie l'architecture et dessine les galeries de fer forgé dans un carnet."),
    etudiant("Étudie la musique ; joue du saxophone le soir avec des amis."),
    etudiant("Travaille le soir dans un bar de la rue Frenchmen pour payer ses études."),
    etudiant("Vient d'un petit village du bayou ; c'est sa première année en ville."),
    touriste("Fête un anniversaire important pendant ce voyage.", 25, 200),
    touriste("En voyage de noces.", 22, 40),
    touriste("Retraité[|e] de l'enseignement, [il|elle] voyage enfin comme [il|elle] en rêvait.", 60, 200),
    touriste("Vient voir sa fille, installée ici depuis deux ans.", 45, 200),
    touriste("Passionné[|e] de jazz depuis l'adolescence : ce voyage est un pèlerinage.", 0, 200),
    touriste("Voyage seul[|e] pour la première fois de sa vie.", 0, 200),
    touriste("A un ancêtre acadien et cherche des traces de sa famille.", 30, 200),
    touriste("Est venu[|e] pour un congrès et s'échappe dès qu'[il|elle] peut.", 28, 65),
];

const FAMILLES: &[Trait] = &[
    Trait("Célibataire, et s'en porte très bien.", Qui::Tous, 20, 200),
    Trait("En couple depuis peu ; en parle dès qu'on lui en donne l'occasion.", Qui::Tous, 18, 60),
    Trait("Marié[|e], deux enfants qui [le|la] font tourner en bourrique.", Qui::Tous, 28, 55),
    Trait("Élève seul[|e] un adolescent qui ne lui parle plus guère.", Qui::Tous, 34, 56),
    Trait("Veu[f|ve] depuis quelques années ; parle encore de [sa femme|son mari] au présent.", Qui::Tous, 60, 200),
    Trait("Grand-[père|mère] de cinq petits-enfants, dont [il|elle] montre volontiers les photos.", Qui::Tous, 58, 200),
    Trait("Vit encore chez ses parents, faute de loyer abordable.", Qui::Local, 18, 30),
    Trait("Divorcé[|e], en bons termes ; [il|elle] en plaisante.", Qui::Tous, 35, 200),
];

const SOUCIS: &[Trait] = &[
    local("Son loyer vient encore d'augmenter : les locations aux touristes font monter les prix.", 0, 200),
    local("L'ouragan annoncé pour la fin de la semaine l'inquiète : faut-il barricader les fenêtres ?", 0, 200),
    local("Sa mère est à l'hôpital ; [il|elle] y passe tous les soirs.", 30, 70),
    tous("Les Saints jouent dimanche et [il|elle] ne parle que de ça."),
    local("Cherche discrètement un autre travail.", 20, 60),
    Trait("A un rendez-vous galant ce soir et ne sait pas quoi mettre.", Qui::Tous, 18, 45),
    local("La climatisation de son appartement est en panne depuis une semaine.", 0, 200),
    Trait("Son dos [le|la] fait souffrir depuis l'hiver.", Qui::Tous, 50, 200),
    touriste("A oublié sa crème solaire : les coups de soleil [le|la] piquent déjà.", 0, 200),
    touriste("Son vol de retour risque d'être annulé à cause de l'orage annoncé.", 0, 200),
    touriste("Ne sait pas où dîner ce soir et demande conseil à tout le monde.", 0, 200),
    touriste("A trop marché avec des chaussures neuves : ses pieds [le|la] font souffrir.", 0, 200),
    etudiant("A un examen lundi et n'a encore rien révisé."),
];

/// Où va un passant qui marche.
const DESTINATIONS: &[Trait] = &[
    local("Rentre chez [lui|elle] avec les courses du marché.", 0, 200),
    local("Va au travail, un peu en retard.", 18, 66),
    local("Va retrouver des amis au café du coin.", 0, 200),
    local("Va chercher son petit-fils à l'école.", 55, 200),
    local("Fait sa promenade du jour, sans but, malgré la chaleur.", 0, 200),
    local("Va à la pharmacie de la rue Royale.", 0, 200),
    touriste("Cherche le Café du Monde, son plan à la main.", 0, 200),
    touriste("Visite le quartier à pied, en regardant les balcons.", 0, 200),
    touriste("Rentre à son hôtel se rafraîchir.", 0, 200),
    touriste("Cherche le point de départ d'une visite guidée.", 0, 200),
    etudiant("Va retrouver des amis rue Frenchmen."),
];
/// Ce qui arrive à un passant tel jour de la semaine (la moitié des jours, rien de notable).
const NOUVELLES: &[Trait] = &[
    tous("A mal dormi à cause de la chaleur."),
    tous("A reçu une bonne nouvelle de sa famille au téléphone."),
    tous("A trouvé un billet de vingt dollars par terre ce matin."),
    tous("A suivi la fanfare de la place pendant un bon moment."),
    tous("A mangé trop de beignets au petit déjeuner."),
    local("S'est disputé[|e] avec un voisin pour une histoire de poubelles.", 0, 200),
    local("A eu une panne de courant toute la nuit.", 0, 200),
    local("Un ami lui a offert des places pour un concert ce soir.", 0, 200),
    local("A croisé un vieil ami d'école qu'[il|elle] n'avait pas vu depuis des années.", 30, 200),
    local("Son patron lui a demandé de rester plus tard ce soir.", 18, 66),
    local("Le plombier n'est pas venu, encore une fois.", 0, 200),
    touriste("A raté la visite guidée qu'[il|elle] avait réservée.", 0, 200),
    touriste("A goûté son premier gombo et ne parle que de ça.", 0, 200),
    touriste("A pris un coup de soleil en faisant la queue au Café du Monde.", 0, 200),
    etudiant("A rendu un devoir en retard."),
];

const OPINIONS: &[Trait] = &[
    local("Trouve que les touristes marchent trop lentement, mais qu'ils font vivre le quartier.", 0, 200),
    local("Pense que le Vieux Carré était plus vrai avant, quand les familles y vivaient encore.", 45, 200),
    local("Défend la fanfare de la place contre ceux qui la trouvent trop bruyante.", 0, 200),
    local("Trouve la fanfare de la place bien trop bruyante.", 0, 200),
    local("Jure que les meilleurs beignets ne sont pas ceux des cafés à touristes, mais ceux de sa tante.", 0, 200),
    local("Pense que la rue Bourbon est devenue une honte.", 30, 200),
    local("Aime la rue Bourbon le samedi soir et ne s'en cache pas.", 18, 45),
    local("Croit dur comme fer aux fantômes du quartier.", 0, 200),
    local("Trouve que la ville répare tout trop tard, à commencer par les trottoirs.", 0, 200),
    local("Connaît de vue le vieil Hippolyte de la cathédrale : bougon, mais brave.", 30, 200),
    touriste("Trouve la chaleur insupportable, mais la musique merveilleuse.", 0, 200),
    touriste("Trouve la ville plus belle encore que sur les photos.", 0, 200),
    touriste("Est déçu[|e] par la rue Bourbon, trop bruyante à son goût.", 0, 200),
    touriste("Trouve les gens d'ici plus aimables que partout ailleurs.", 0, 200),
    touriste("Trouve qu'on mange beaucoup trop bien, et beaucoup trop.", 0, 200),
    tous("Pense qu'il va pleuvoir avant ce soir, quoi qu'en dise la météo."),
];

const TICS: &[Trait] = &[
    local("Commence souvent ses phrases par « Ben… ».", 0, 200),
    local("Ponctue ses phrases de « tu connais ? », même quand [il|elle] vouvoie.", 0, 200),
    local("Dit « mais là » à tout bout de champ.", 0, 200),
    local("Compare tout à la cuisine : « c'est comme un gombo, ça ».", 0, 200),
    local("Raconte tout en commençant par « Dans le temps… ».", 55, 200),
    touriste("Cherche ses mots, puis se reprend à voix haute.", 0, 200),
    touriste("S'excuse presque à chaque phrase.", 0, 200),
    tous("Finit ses phrases par un petit rire."),
    tous("Exagère tout : « jamais vu une chaleur pareille ! »."),
    tous("Laisse un silence avant de répondre."),
    tous("Répète la question avant d'y répondre."),
    tous("Parle avec les mains et hausse le ton quand [il|elle] s'emballe."),
];

/// « [a|b] » → a (homme) ou b (femme).
fn accorder(texte: &str, femme: bool) -> String {
    let mut sortie = String::with_capacity(texte.len());
    let mut reste = texte;
    while let Some(debut) = reste.find('[') {
        let Some(fin) = reste[debut..].find(']').map(|f| debut + f) else { break };
        sortie += &reste[..debut];
        let (h, f) = reste[debut + 1..fin].split_once('|').unwrap_or((&reste[debut + 1..fin], ""));
        sortie += if femme { f } else { h };
        reste = &reste[fin + 1..];
    }
    sortie + reste
}

/// Première lettre en minuscule.
fn minuscule(t: &str) -> String {
    let mut c = t.chars();
    c.next().map(|p| p.to_lowercase().chain(c).collect()).unwrap_or_default()
}

/// Entrées de `table` permises pour ce passant.
fn permises(table: &[Trait], profil: Profil, age: u32) -> Vec<&str> {
    table
        .iter()
        .filter(|Trait(_, qui, a, b)| {
            (*a..=*b).contains(&age)
                && match qui {
                    Qui::Tous => true,
                    Qui::Local => profil != Profil::Touriste,
                    Qui::Touriste => profil == Profil::Touriste,
                    Qui::Etudiant => profil == Profil::Etudiant,
                }
        })
        .map(|t| t.0)
        .collect()
}

/// Les couches tirées pour un passant.
struct Couches {
    caractere: Vec<String>,
    monte: Vec<String>,
    baisse: Vec<String>,
    bavard: Option<bool>,
    histoire: Vec<String>,
    souci: String,
    opinions: Vec<String>,
    tic: String,
}

fn couches(graine: u64, profil: Profil, age: u32, femme: bool) -> Couches {
    // Une suite de tirages par couche.
    let tirage = |n: u64| Tirage(graine ^ 0x434F_5543_4845_0000 ^ n.wrapping_mul(0x9E37_79B9_7F4A_7C15));
    let a = |t: &str| accorder(t, femme);

    let mut t = tirage(1);
    let mut caractere = Vec::new();
    let (mut monte, mut baisse) = (Vec::new(), Vec::new());
    let mut bavard = None;
    for (i, axe) in AXES.iter().enumerate() {
        let k = (t.suivant() % axe.len() as u64) as usize;
        let (texte, m, b) = axe[k];
        if i == 0 {
            bavard = [Some(true), Some(false), None][k];
        }
        caractere.push(a(texte));
        if !m.is_empty() {
            monte.push(a(m));
        }
        if !b.is_empty() {
            baisse.push(a(b));
        }
    }

    let mut t = tirage(2);
    let mut histoire: Vec<String> = t.plusieurs(&permises(HISTOIRES, profil, age), 2).into_iter().map(a).collect();
    let familles = permises(FAMILLES, profil, age);
    if !familles.is_empty() {
        histoire.push(a(t.un(&familles)));
    }

    let mut t = tirage(3);
    let soucis = permises(SOUCIS, profil, age);
    let souci = a(t.un(&soucis));

    let mut t = tirage(4);
    let opinions = t.plusieurs(&permises(OPINIONS, profil, age), 2).into_iter().map(a).collect();

    let mut t = tirage(5);
    let tic = a(t.un(&permises(TICS, profil, age)));

    Couches { caractere, monte, baisse, bavard, histoire, souci, opinions, tic }
}

// ------------------------------------------------------------------ apparence vue dans la foule

/// Ce que montre le personnage de la foule : la fiche doit lui ressembler.
#[derive(Debug, Clone, Default, Deserialize)]
pub struct Apparence {
    /// « F » ou « M » ; à défaut, lu dans le nom du personnage.
    #[serde(default)]
    pub sexe: Option<String>,
    #[serde(default)]
    pub age_min: Option<u32>,
    #[serde(default)]
    pub age_max: Option<u32>,
    /// Personnage de la foule (`passants.json`) : « Business_Female_01 », « Police_Male_01 »…
    /// Donne aussi l'âge apparent quand `age_min` et `age_max` manquent.
    #[serde(default)]
    pub personnage: Option<String>,
    /// Objets visibles : accessoires (« lunettes », « paille »…), sac, téléphone, instrument, palette.
    #[serde(default)]
    pub objets: Vec<String>,
}

impl Apparence {
    fn femme(&self) -> Option<bool> {
        match self.sexe.as_deref() {
            Some("F" | "f") => Some(true),
            Some("M" | "m" | "H" | "h") => Some(false),
            _ => {
                let p = self.personnage.as_deref()?;
                if p.contains("Female") {
                    Some(true)
                } else if p.contains("Male") {
                    Some(false)
                } else {
                    None
                }
            }
        }
    }

    /// Métier lisible sur la tenue (rôle, profil pour le reste) et description de la tenue.
    fn tenue(&self) -> (Option<(&'static str, Profil)>, Option<&'static str>) {
        let p = self.personnage.as_deref().unwrap_or("");
        let debut = p.split('_').next().unwrap_or("");
        use Profil::*;
        match debut {
            "Police" => (Some(("Polici[er|ère] en patrouille dans le Vieux Carré.", Habitant)), Some("En uniforme de police.")),
            "Security" => (Some(("Agent de sécurité à l'entrée d'un bar de la rue Bourbon.", Habitant)), Some("En uniforme d'agent de sécurité.")),
            "Construction" => (Some(("Ouvri[er|ère] sur le chantier d'une maison du quartier.", Habitant)), Some("En tenue de chantier, casque à la main.")),
            "Gardener" => (Some(("Jardini[er|ère] qui entretient les cours du quartier.", Habitant)), Some("En tenue de jardinier.")),
            "Chef" => (Some(("Cuisini[er|ère] d'un restaurant du quartier, en pause.", Habitant)), Some("En veste de cuisine.")),
            "Delivery" => (Some(("", Livreur)), Some("En tenue de livreur.")),
            "Business" => (None, Some("En tenue de bureau, chaussures de ville.")),
            "Party" => (None, Some("Habillé[|e] pour sortir le soir.")),
            "Sports" => (None, Some("En tenue de sport, essoufflé[|e] : court le long du fleuve.")),
            _ => (None, None),
        }
    }
}

/// Âges possibles d'un profil.
fn plage(profil: Profil) -> (u32, u32) {
    use Profil::*;
    match profil {
        Etudiant => (19, 26),
        Retraite => (66, 84),
        Touriste => (22, 72),
        Peintre | Musicien => (24, 78),
        Cocher => (35, 70),
        _ => (20, 64),
    }
}

/// Fiche d'un passant. `profil` force le profil (« peintre », « musicien »…) ; sinon il découle de `activite`.
pub fn fiche_passant(graine: u64, activite: &str, profil: Option<&str>) -> Fiche {
    fiche_passant_vu(graine, activite, profil, &Apparence::default())
}

/// Fiche d'un passant qui ressemble à `apparence` (sexe, âge, tenue du personnage de la foule).
pub fn fiche_passant_vu(graine: u64, activite: &str, profil: Option<&str>, apparence: &Apparence) -> Fiche {
    let mut t = Tirage(graine ^ 0x5649_4555_5843_4152); // « VIEUXCAR »
    let force = profil.and_then(Profil::depuis_nom);
    let (metier, tenue) = apparence.tenue();
    let mut profil = force.unwrap_or_else(|| Profil::tirer(activite, &mut t));
    if let Some((_, p)) = metier {
        profil = p;
    }
    // Âge : celui du profil, restreint à ce qu'on voit ; un profil impossible à cet âge est remplacé.
    let table = apparence.personnage.as_deref().and_then(age_vu);
    let vu_min = apparence.age_min.or(table.map(|t| t.0)).unwrap_or(0);
    let vu_max = apparence.age_max.or(table.map(|t| t.1)).unwrap_or(200).max(vu_min);
    let (mut a, mut b) = plage(profil);
    if (a.max(vu_min)) > (b.min(vu_max)) {
        if force.is_none() && metier.is_none() {
            profil = if vu_min >= 66 { Profil::Retraite } else { Profil::Habitant };
            (a, b) = plage(profil);
        }
        if a.max(vu_min) > b.min(vu_max) {
            (a, b) = (vu_min.max(18), vu_max.min(95));
        }
    }
    let (a, b) = (a.max(vu_min), b.min(vu_max).max(a.max(vu_min)));

    let tire = t.chance(0.5);
    let femme = apparence.femme().unwrap_or(tire);
    let prenom = *t.un(if femme { PRENOMS_F } else { PRENOMS_H });
    let nom = *t.un(NOMS);
    let e = if femme { "e" } else { "" };

    use Profil::*;
    let age = t.entre(a, b);
    let quartier = *t.un(QUARTIERS);
    let mut ville_touriste = None;
    let (role, origine, langue) = match profil {
        Touriste => {
            let ville = *t.un(VILLES_TOURISTES);
            ville_touriste = Some(ville);
            // « de le Minnesota » → « du Minnesota »
            let de_ville = ville.strip_prefix("le ").map_or(format!("de {ville}"), |v| format!("du {v}"));
            let francophone = ["Montréal", "Québec", "Paris", "Bruxelles", "Lyon", "Genève"].contains(&ville);
            (
                format!("Touriste venu{e} {de_ville}, en visite dans le Vieux Carré pour quelques jours."),
                format!("Vient {de_ville} ; ne connaît la ville que depuis son arrivée."),
                if francophone {
                    format!("Parle français avec l'accent de {ville}.")
                } else {
                    "Parle un français scolaire, hésitant, mêlé d'anglais ; s'excuse de ses fautes.".to_string()
                },
            )
        }
        Habitant => (
            format!("Habitant{e} du quartier, qui vit à deux rues d'ici."),
            format!("A grandi dans {quartier} ; connaît les voisins, les commerces, les potins."),
            "Parle français avec l'accent de Louisiane, glisse des mots d'anglais ; appelle volontiers les gens « cher ».".to_string(),
        ),
        Serveur => (
            format!("Serveu{} dans un café de la rue, en pause ou entre deux services.", if femme { "se" } else { "r" }),
            format!("Habite {quartier} ; travaille dans le Vieux Carré depuis quelques années."),
            "Parle vite, un français mêlé d'anglais, habitué aux touristes.".to_string(),
        ),
        Musicien => (
            format!("Musicien{} de rue ; joue avec une petite formation près de la place Jackson.", if femme { "ne" } else { "" }),
            format!("Né{e} dans {quartier} ; joue dans la rue depuis l'adolescence."),
            "Parle français avec l'accent de Louisiane, en argot de musicien ; appelle volontiers les gens « cher ».".to_string(),
        ),
        Peintre => (
            "Peintre de la place Jackson ; peint et vend ses propres toiles, accrochées aux grilles du square.".to_string(),
            format!("Vit dans {quartier} ; expose sur la place depuis des années."),
            "Parle français avec l'accent de Louisiane ; aime parler de la lumière et des couleurs ; appelle volontiers les gens « cher ».".to_string(),
        ),
        Cocher => (
            format!("Cocher{} de calèche ; attend des clients rue de Chartres.", if femme { "e" } else { "" }),
            format!("Vit dans {quartier} ; connaît par cœur l'histoire (et les légendes) du quartier."),
            "Parle français avec l'accent de Louisiane, en conteur ; appelle volontiers les gens « cher ».".to_string(),
        ),
        Livreur => (
            format!("Livreu{} qui fait sa tournée dans le quartier.", if femme { "se" } else { "r" }),
            format!("Habite {quartier}."),
            "Parle un français rapide mêlé d'anglais ; toujours pressé.".to_string(),
        ),
        Commercant => (
            "Tient une petite boutique du quartier (souvenirs, épices ou antiquités modestes).".to_string(),
            "Vit au-dessus de sa boutique ; connaît tous les commerçants de la rue.".to_string(),
            format!("Parle français avec l'accent de Louisiane, en vendeu{} aimable.", if femme { "se" } else { "r" }),
        ),
        Etudiant => (
            format!("Étudiant{e} à l'université, qui traîne dans le quartier avec des amis."),
            format!("Habite {quartier}, en colocation."),
            "Parle un français appris à l'école, avec des mots d'anglais ; décontracté.".to_string(),
        ),
        Retraite => (
            format!("Retraité{e} du quartier, qui passe ses journées dehors."),
            format!("A toujours vécu dans {quartier} ; se souvient du quartier d'avant."),
            "Parle le français de Louisiane, lentement, avec plaisir ; appelle volontiers les gens « cher ».".to_string(),
        ),
    };

    let role = match metier {
        Some((r, _)) if !r.is_empty() => accorder(r, femme),
        _ => role,
    };
    let c = couches(graine, profil, age, femme);
    let humeur = accorder(t.un(HUMEURS), femme);
    // Un détail invisible tiré au sort (deux tirages, comme avant : la suite ne bouge pas) ; ce qui se voit vient de l'apparence.
    let details: Vec<String> = t.plusieurs(DETAILS, 2).into_iter().take(1).map(|d| accorder(d, femme)).collect();
    let mut vus: Vec<&str> = apparence.objets.iter().filter_map(|o| objet_vu(o)).collect();
    vus.dedup();

    // Rumeur de l'enquête : ceux qui étaient là en 1996 et fréquentent la place.
    let ancien = age >= 50 && !matches!(profil, Touriste | Etudiant | Livreur);
    let temoin = match profil {
        Peintre => ancien,
        Cocher | Retraite | Musicien | Habitant | Commercant => ancien && t.chance(0.25),
        _ => false,
    };
    let mut faits = vec![Fait {
        id: "quartier".into(),
        texte: format!("{} peut parler du quartier, de sa vie, de la chaleur et de l'orage qui menace, sans rien savoir de l'enquête.", if femme { "Elle" } else { "Il" }),
        conditions: Vec::new(),
        quand_cache: None,
    }];
    if temoin {
        faits.push(Fait {
            id: "verrier_francais".into(),
            texte: "Se souvient vaguement qu'il y a une trentaine d'années, un verrier français a travaillé tout un été à la cathédrale ; il prenait son café au marché le matin. Ne connaît pas son nom.".into(),
            conditions: Vec::new(),
            quand_cache: None,
        });
    }

    let mut personnalite = c.caractere;
    personnalite.extend(c.opinions.iter().cloned());
    personnalite.push(format!("En ce moment : {humeur}. La chaleur, l'heure et le temps qu'il fait jouent sur son humeur."));
    let brievete = match c.bavard {
        Some(true) => "Même avec une inconnue qui l'aborde dans la rue, se laisse aller à raconter, en phrases courtes.",
        Some(false) => "Répond en très peu de mots : Camille est une inconnue qui l'aborde dans la rue.",
        None => "Répond brièvement : Camille est une inconnue qui l'aborde dans la rue.",
    };
    let mut quotidien = Vec::new();
    if let Some(tenue) = tenue {
        quotidien.push(accorder(tenue, femme));
    }
    quotidien.extend(vus.iter().map(|v| v.to_string()));
    quotidien.extend(details);
    quotidien.push(format!(
        "Son souci au début de la semaine : {} (la suite, jour après jour, est dans « Aujourd'hui » et « Depuis votre dernière rencontre »).",
        minuscule(&c.souci)
    ));
    let mut ne_sait_pas =
        vec!["Rien de ce que cherche Camille sur la cathédrale et ses vitraux, au-delà de ce que sait tout passant.".to_string()];
    if personnalite.iter().any(|o| o.contains("Hippolyte")) {
        ne_sait_pas.push("D'Hippolyte, ne connaît que sa tête et sa mauvaise humeur : rien de sa vie ni de son travail.".into());
    }
    let mut monte = vec![format!("Camille est aimable, s'intéresse à {}.", if femme { "elle" } else { "lui" })];
    monte.extend(c.monte);
    let mut baisse = vec!["Camille est insistante ou impolie.".to_string()];
    baisse.extend(c.baisse);

    // Sa journée, sa semaine et ses envies : tirages à part, la suite des autres ne bouge pas.
    let (journee, jours, envies) = vie(graine, profil, activite, age, femme, &c.souci);

    // Comment le quartier parle de lui, et ceux qu'il fréquente (les ragots y courent).
    let (designation, mut cercles): (Option<String>, Vec<&str>) = match profil {
        Touriste => (None, Vec::new()),
        Habitant => (Some(accorder("[un habitant|une habitante] du quartier", femme)), vec!["voisinage"]),
        Retraite => (Some(accorder("[un retraité|une retraitée] du quartier", femme)), vec!["voisinage"]),
        Serveur => (Some(accorder("[un serveur|une serveuse] d'un café de la rue", femme)), vec!["commerces"]),
        Livreur => (Some(accorder("[le livreur|la livreuse] du quartier", femme)), vec!["commerces"]),
        Commercant => (Some("qui tient une boutique du quartier".into()), vec!["commerces", "voisinage"]),
        Musicien => (Some(accorder("[un musicien|une musicienne] de la place Jackson", femme)), vec!["place_jackson"]),
        Peintre => (Some("un des peintres de la place Jackson".into()), vec!["place_jackson"]),
        Cocher => (Some(accorder("[un cocher|une cochère] de la rue de Chartres", femme)), vec!["place_jackson"]),
        Etudiant => (Some(accorder("[un étudiant|une étudiante] qui traîne dans le quartier", femme)), vec!["etudiants"]),
    };
    if !cercles.is_empty() {
        cercles.push(quartier);
    }

    Fiche {
        id: format!("passant_{graine}"),
        nom: format!("{prenom} {nom}"),
        age,
        role,
        biographie: std::iter::once(origine).chain(c.histoire).collect(),
        personnalite,
        facon_de_parler: vec![langue, c.tic, brievete.into()],
        exemples: exemples(profil, ville_touriste),
        jamais: Vec::new(),
        quotidien,
        ne_sait_pas,
        reactions: Reactions { confiance_monte: monte, confiance_baisse: baisse },
        confiance_initiale: 0,
        faits,
        femme,
        designation: designation.map(|d| format!("{prenom}, {d}")),
        cercles: cercles.into_iter().map(String::from).collect(),
        journee,
        jours,
        envies,
        connaissances: connaissances(graine, &cercles_fiche(profil)),
        sait_de_camille: Vec::new(),
    }
}

fn cercles_fiche(profil: Profil) -> Vec<&'static str> {
    use Profil::*;
    match profil {
        Touriste => vec![],
        Musicien | Peintre | Cocher => vec!["place_jackson"],
        Serveur | Livreur | Commercant => vec!["commerces"],
        Etudiant => vec!["etudiants"],
        Habitant | Retraite => vec!["voisinage"],
    }
}

/// Qui, parmi les personnages de l'histoire, un passant connaît de vue ou de nom (sans rien de l'enquête).
const CONNUS: &[(&str, &str, &[&str], &[&str])] = &[
    ("hippolyte", "Hippolyte, le vieux bougon qui garde les clés de la cathédrale", &["place_jackson", "voisinage", "commerces"],
        &["il ne sourit jamais, mais il dépanne toujours.", "il chasse les touristes bruyants comme des pigeons.", "il veille sur la cathédrale comme sur sa propre maison."]),
    ("wendell", "Wendell, le trompettiste de la fanfare de la place", &["place_jackson", "voisinage", "etudiants"],
        &["le meilleur souffle du quartier.", "il voit tout ce qui se passe sur la place, le soir.", "il joue trop fort, mais on l'aime bien."]),
    ("lucien", "Lucien, le vieux cocher, et sa mule Praline", &["place_jackson", "voisinage"],
        &["il connaît toutes les histoires du quartier, vraies ou pas.", "il parle à sa mule comme à une personne."]),
    ("odile", "Odile, la libraire de l'allée des Pirates", &["commerces", "etudiants"],
        &["une drôle de dame, qui lit tout le temps.", "elle a toujours le livre qu'on cherche, mais prend son temps pour le trouver."]),
    ("delery", "Augustin Delery, l'antiquaire chic de la rue Royale", &["commerces"],
        &["toujours aimable, un peu trop.", "tiré à quatre épingles, même en plein mois d'août."]),
];

fn connaissances(graine: u64, cercles: &[&str]) -> Vec<Connaissance> {
    let mut t = Tirage(graine ^ 0x434F_4E4E_5553_0000); // « CONNUS »
    let mut v = Vec::new();
    for (qui, nom, ou, avis) in CONNUS {
        if v.len() < 2 && ou.iter().any(|c| cercles.contains(c)) && t.chance(0.5) {
            v.push(Connaissance { qui: qui.to_string(), nom: nom.to_string(), avis: t.un(avis).to_string() });
        }
    }
    v
}

/// Ce que devient un souci au fil de la semaine : trois étapes, deux jours d'écart.
const SUITES: &[(&str, [&str; 3])] = &[
    ("loyer", ["A écrit à son propriétaire pour le loyer ; pas de réponse.", "Le propriétaire veut bien attendre un mois : un peu de répit.", "A visité un appartement moins cher, loin du quartier, et n'arrive pas à se décider."]),
    ("ouragan", ["A acheté des planches pour barricader les fenêtres.", "La météo dit que l'ouragan pourrait passer au large ; [il|elle] n'y croit qu'à moitié.", "La tempête arrive : tout est barricadé chez [lui|elle]."]),
    ("mère est à l'hôpital", ["Sa mère a passé une mauvaise nuit à l'hôpital ; [il|elle] n'a presque pas dormi.", "Les médecins sont plus confiants : sa mère va mieux.", "Sa mère est sortie de l'hôpital ; [il|elle] respire enfin."]),
    ("Saints", ["A trouvé des places pour le match de dimanche.", "Le meilleur joueur des Saints est blessé : quelle catastrophe.", "Ne pense plus qu'au match de dimanche."]),
    ("autre travail", ["A envoyé trois candidatures en cachette.", "A un entretien d'embauche demain et n'en dort pas.", "L'entretien s'est bien passé : on doit [le|la] rappeler."]),
    ("rendez-vous galant", ["Le rendez-vous s'est bien passé : [il|elle] sourit tout seul[|e].", "Attend un message qui ne vient pas.", "Le message est arrivé : un deuxième rendez-vous samedi."]),
    ("climatisation", ["Le réparateur n'est pas venu pour la climatisation.", "Dort chez un ami à cause de la chaleur.", "La climatisation remarche enfin."]),
    ("Son dos", ["Son dos va un peu mieux grâce à une pommade de sa voisine.", "S'est bloqué le dos en portant des courses.", "A enfin pris rendez-vous chez le médecin pour son dos."]),
    ("crème solaire", ["A racheté de la crème solaire, trop tard : ça pèle.", "Ses coups de soleil [le|la] brûlent moins.", "Ne sort plus sans chapeau."]),
    ("vol de retour", ["La compagnie dit que le vol de retour est maintenu, pour l'instant.", "Le vol de retour est avancé d'un jour à cause de la tempête.", "Fait ses valises en catastrophe."]),
    ("où dîner", ["A dîné dans un piège à touristes et le regrette.", "Un serveur lui a conseillé un restaurant de gombo : une merveille.", "Cherche déjà où dîner demain."]),
    ("chaussures neuves", ["A acheté des pansements à la pharmacie pour ses pieds.", "A racheté des sandales.", "Ses pieds vont mieux."]),
    ("examen", ["A ouvert ses cours pour la première fois.", "A révisé toute la nuit avec des amis, ou presque.", "Panique : l'examen approche et rien n'est su."]),
];

/// Ce qu'il fait en ce moment (un créneau toute la journée : un passant n'est vu qu'à un endroit),
/// ce qui lui arrive chaque jour de la semaine, ce qu'il veut.
fn vie(graine: u64, profil: Profil, activite: &str, age: u32, femme: bool, souci: &str) -> (Vec<Creneau>, Vec<JourDeVie>, Vec<String>) {
    use Profil::*;
    let tirage = |n: u64| Tirage(graine ^ 0x5649_4500_0000_0000 ^ n.wrapping_mul(0x9E37_79B9_7F4A_7C15)); // « VIE »
    let a = |t: &str| accorder(t, femme);
    let mut t = tirage(1);
    let marche = activite == "marche";
    let fait = match profil {
        Peintre => "Peint devant son chevalet et guette les acheteurs ; s'interrompt volontiers pour parler de ses toiles.".to_string(),
        Musicien => "Joue avec sa formation ; entre deux morceaux, a le temps de parler.".to_string(),
        Cocher => "Attend des clients près de sa calèche, à l'ombre.".to_string(),
        Livreur => "Fait sa tournée, en retard sur l'horaire.".to_string(),
        _ if marche => a(t.un(&permises(DESTINATIONS, profil, age))),
        _ => a(match activite {
            "attente" => "Attend quelqu'un qui est en retard.",
            "discussion" => "Discute avec des connaissances ; n'aime pas être interrompu[|e] longtemps.",
            "chaise" | "table" => "Prend un verre en terrasse.",
            "banc" => "Se repose sur un banc, à l'ombre.",
            "regarder" => "Regarde ce qui se passe sur la place.",
            "porte" => "Prend le frais devant sa porte.",
            _ => "Flâne dans le quartier.",
        }),
    };
    // Qui marche est souvent pressé ; le livreur toujours.
    let presse = profil == Livreur || (marche && profil != Touriste && t.chance(0.4));
    let journee = vec![Creneau { de: "0 h".into(), a: "24 h".into(), fait, presse, attitude: None, jours: Vec::new(), lieu: None }];

    // Son souci avance de deux jours en deux jours ; les autres jours, une nouvelle une fois sur deux.
    let nouvelles = permises(NOUVELLES, profil, age);
    let suite = SUITES.iter().find(|(cle, _)| souci.contains(cle)).map(|(_, e)| e);
    let debut = tirage(3).entre(1, 2);
    let jours = (1..=7)
        .filter_map(|j| {
            let etape = suite.and_then(|e| (j >= debut && (j - debut) % 2 == 0).then(|| e.get(((j - debut) / 2) as usize)).flatten());
            if let Some(e) = etape {
                return Some(JourDeVie { jour: j, texte: a(e) });
            }
            let mut t = tirage(10 + j as u64);
            t.chance(0.5).then(|| JourDeVie { jour: j, texte: a(t.un(&nouvelles)) })
        })
        .collect();

    let envies: &[&str] = match profil {
        Touriste => &["Trouver un bon endroit pour dîner ce soir, loin des pièges à touristes.", "Savoir où écouter du vrai jazz ce soir.", "Qu'on [le|la] prenne en photo sur la place Jackson."],
        Habitant | Retraite => &["Savoir ce qu'une Française vient faire dans le quartier.", "Parler de l'ouragan annoncé avec qui voudra l'écouter.", "Trouver quelqu'un pour l'aider à monter un meuble chez [lui|elle]."],
        Serveur => &["Que des clients s'installent enfin à sa terrasse.", "Finir son service à l'heure."],
        Musicien => &["Un pourboire dans l'étui, ou au moins qu'on écoute un morceau jusqu'au bout.", "Trouver une salle où jouer ce week-end."],
        Peintre => &["Vendre une toile : le mois a été maigre.", "Qu'on regarde ses tableaux pour de vrai, pas en passant."],
        Cocher => &["Trouver des clients pour une promenade en calèche.", "Que la chaleur ne fatigue pas trop sa mule."],
        Livreur => &["Finir sa tournée avant l'orage."],
        Commercant => &["Faire entrer quelqu'un dans sa boutique."],
        Etudiant => &["Trouver une fête pour ce soir.", "Pratiquer son français avec quelqu'un de France."],
    };
    (journee, jours, vec![a(tirage(2).un(envies))])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn meme_graine_meme_personne() {
        let a = fiche_passant(42, "banc", None);
        let b = fiche_passant(42, "banc", None);
        assert_eq!(serde_json::to_string(&a).unwrap(), serde_json::to_string(&b).unwrap());
        assert_ne!(fiche_passant(43, "banc", None).nom, a.nom);
    }

    #[test]
    fn les_vieux_peintres_se_souviennent() {
        let temoins = (0..200)
            .map(|g| fiche_passant(g, "regarder", Some("peintre")))
            .filter(|f| f.age >= 50)
            .all(|f| f.faits.iter().any(|x| x.id == "verrier_francais"));
        assert!(temoins);
        assert!(fiche_passant(7, "musicien", None).role.contains("Musicien"));
    }

    fn textes(f: &Fiche) -> Vec<String> {
        let mut v = vec![f.role.clone()];
        for l in [&f.biographie, &f.personnalite, &f.facon_de_parler, &f.exemples, &f.quotidien, &f.reactions.confiance_monte, &f.reactions.confiance_baisse] {
            v.extend(l.iter().cloned());
        }
        v.extend(f.envies.iter().cloned());
        v.extend(f.journee.iter().map(|c| c.fait.clone()));
        v.extend(f.jours.iter().map(|j| j.texte.clone()));
        v
    }

    #[test]
    fn le_souci_avance_et_les_connaissances() {
        let mut suivis = 0;
        let mut connait = 0;
        for g in 0..300 {
            let f = fiche_passant(g, "porte", Some("habitant"));
            if f.quotidien.iter().any(|q| q.contains("mère est à l'hôpital")) {
                suivis += 1;
                assert!(f.jours.iter().any(|j| j.texte.contains("sortie de l'hôpital")), "{} : la mère ne sort jamais", f.nom);
            }
            connait += !f.connaissances.is_empty() as u32;
        }
        assert!(suivis > 0);
        assert!(connait > 100, "{connait} habitants sur 300 connaissent quelqu'un");
        assert!(fiche_passant(1, "regarder", Some("touriste")).connaissances.is_empty());
    }

    #[test]
    fn une_vie_a_soi() {
        let mut presses = 0;
        let mut semaines = std::collections::HashSet::new();
        for g in 0..200 {
            let f = fiche_passant_vu(g, "marche", None, &Apparence::default());
            let c = f.occupation("lundi", "10 h").expect("un passant fait toujours quelque chose");
            presses += c.presse as u32;
            assert_eq!(f.envies.len(), 1);
            assert!(f.jours.iter().all(|j| (1..=7).contains(&j.jour)));
            semaines.insert(f.jours.iter().map(|j| j.texte.clone()).collect::<Vec<_>>().join("|"));
            for t in textes(&f) {
                assert!(!t.contains('['), "{} : accord oublié dans « {t} »", f.nom);
            }
        }
        assert!((40..=120).contains(&presses), "{presses} pressés sur 200 marcheurs");
        assert!(semaines.len() > 150, "semaines trop semblables : {}", semaines.len());
        let livreur = fiche_passant(3, "porte", Some("livreur"));
        assert!(livreur.occupation("jeudi", "15 h").unwrap().presse);
    }

    fn passants() -> impl Iterator<Item = Fiche> {
        (0..400).map(|g| fiche_passant(g, ["banc", "regarder", "porte", "musicien", "table", "discussion"][g as usize % 6], None))
    }

    #[test]
    fn accord_au_feminin() {
        assert_eq!(accorder("Curieu[x|se], [il|elle] taquine.", true), "Curieuse, elle taquine.");
        assert_eq!(accorder("Veu[f|ve] ; poli[|e].", false), "Veuf ; poli.");
        for f in passants() {
            for t in textes(&f) {
                assert!(!t.contains('[') && !t.contains(']'), "{} : « {t} » mal accordé", f.nom);
            }
        }
    }

    /// Deux passants du même profil ne se ressemblent presque jamais.
    #[test]
    fn personnalites_variees() {
        let habitants: Vec<Fiche> = (0..200).map(|g| fiche_passant(g, "porte", Some("habitant"))).collect();
        let distinctes: std::collections::HashSet<String> =
            habitants.iter().map(|f| format!("{:?}{:?}", f.personnalite, f.biographie)).collect();
        assert!(distinctes.len() >= 195, "{} personnalités distinctes sur 200", distinctes.len());
    }

    /// Chaque couche respecte l'âge et l'origine.
    #[test]
    fn couches_coherentes() {
        for f in passants() {
            let bio = f.biographie.join(" ") + &f.personnalite.join(" ") + &f.quotidien.join(" ");
            let touriste = f.role.starts_with("Touriste");
            if touriste {
                for local in ["Katrina", "Hippolyte", "loyer", "krewe", "« Ben… »"] {
                    assert!(!bio.contains(local) && !f.facon_de_parler.join(" ").contains(local), "{} (touriste) : {local}", f.nom);
                }
            }
            if f.age < 30 {
                for vieux in ["Veu", "Grand-", "docker", "trente ans dans le même hôtel"] {
                    assert!(!bio.contains(vieux), "{} ({} ans) : {vieux}", f.nom, f.age);
                }
            }
            if !f.role.starts_with("Étudiant") {
                assert!(!bio.contains("examen") && !bio.contains("ses études"), "{} : vie d'étudiant", f.nom);
            }
        }
    }

    /// L'apparence du personnage de la foule s'impose à la fiche.
    #[test]
    fn apparence_respectee() {
        let vieille = Apparence { sexe: Some("F".into()), age_min: Some(70), age_max: Some(80), ..Default::default() };
        for g in 0..200 {
            let f = fiche_passant_vu(g, ["banc", "porte", "table"][g as usize % 3], None, &vieille);
            assert!((70..=80).contains(&f.age), "{} : {} ans", f.nom, f.age);
            assert!(PRENOMS_F.contains(&f.nom.split(' ').next().unwrap()), "{} n'est pas une femme", f.nom);
            assert!(!f.role.starts_with("Étudiant"));
        }
        let agent = Apparence { personnage: Some("Police_Male_01".into()), ..Default::default() };
        let f = fiche_passant_vu(3, "attente", None, &agent);
        assert!(f.role.starts_with("Policier "), "{}", f.role);
        assert!(f.quotidien[0].contains("uniforme"));
        // Rien de visible qui ne soit sur le corps : sans objets, ni chien, ni sac, ni lunettes…
        for f in passants().chain((0..100).map(|g| fiche_passant_vu(g, "attente", None, &agent))) {
            for d in &f.quotidien {
                for vu in ["chien", "parapluie", "casquette", "lunettes", "sac", "beignet", "gobelet", "téléphone", "journal"] {
                    assert!(!d.contains(vu), "{} : « {d} » ne se voit pas sur le corps", f.nom);
                }
            }
        }
        // L'âge vient de la table quand le jeu ne le donne pas ; les objets vus passent dans la fiche.
        let vu = Apparence { personnage: Some("Male_Adult_03".into()), objets: vec!["paille".into(), "sac_kraft".into(), "inconnu".into()], ..Default::default() };
        for g in 0..50 {
            let f = fiche_passant_vu(g, "banc", None, &vu);
            assert!((55..=70).contains(&f.age), "{} : {} ans", f.nom, f.age);
            assert!(f.quotidien.iter().any(|d| d.contains("chapeau de paille")) && f.quotidien.iter().any(|d| d.contains("sac de courses")));
        }
        let f = fiche_passant_vu(3, "attente", None, &Apparence { personnage: Some("Police_Female_01".into()), ..Default::default() });
        assert!(f.role.starts_with("Policière"), "{}", f.role);
        let f = fiche_passant_vu(5, "porte", None, &Apparence { personnage: Some("Delivery_Male_01".into()), ..Default::default() });
        assert!(f.role.starts_with("Livreur"), "{}", f.role);
    }

    /// Les exemples donnent le ton ; ils ne doivent rien souffler de l'enquête.
    #[test]
    fn exemples_sans_enquete() {
        const INTERDITS: &[&str] = &["vitra", "verrier", "Vasseur", "1996", "Delery", "registre", "sacristain"];
        let hippolyte = Fiche::depuis_json(include_str!("../personnages/hippolyte.json")).unwrap();
        for f in std::iter::once(hippolyte).chain(passants()) {
            assert!(f.exemples.len() >= 4, "{} : trop peu d'exemples", f.nom);
            for e in &f.exemples {
                assert!(!INTERDITS.iter().any(|m| e.contains(m)), "{} : « {e} » touche à l'enquête", f.nom);
            }
        }
        // Les couches non plus (seuls les faits peuvent en parler).
        for f in passants() {
            for t in textes(&f) {
                assert!(!INTERDITS.iter().any(|m| t.contains(m)), "{} : « {t} » touche à l'enquête", f.nom);
            }
        }
    }
}

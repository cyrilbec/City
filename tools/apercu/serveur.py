"""La visite en direct : une page qu'on garde ouverte, où l'on se promène dans une zone, et qui suit les corrections toute seule.

    python tools/apercu/serveur.py [--zone monts|monts_jeu] [--port 8765] [--ouvrir]

Écoute sur 127.0.0.1 seulement. Surveille les sorties de l'atelier (date et empreinte), attend que l'écriture soit finie, convertit ce qui
a changé et prévient la page (Server-Sent Events). Voir docs/APERCU.md."""
import argparse
import hashlib
import json
import queue
import re
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import zones          # noqa: E402

CIEL = zones.RACINE / "assets" / "skies" / "kloofendal_48d_partly_cloudy_puresky.hdr"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
ZONES = {}
ABONNES = []
RANG = {"fixe": 0, "arbre": 0, "bati": 1, "nu": 2, "paroi": 3, "canne": 3, "herbe": 4, "interieur": 7}
PORT = 8765
T0 = time.time()


NOTES = zones.CACHE / "notes.jsonl"
TAILLE_NOTE = 4096
VERROU_NOTES = threading.Lock()


def note_propre(d):
    """Ne garde que les champs attendus, avec leurs types et des tailles bornées ; le texte reste du texte."""
    def nombres(v, n):
        if not (isinstance(v, list) and len(v) == n and all(type(x) in (int, float) and abs(x) < 1e6 for x in v)):
            raise ValueError("nombres")
        return [round(float(x), 2) for x in v]

    def mot(v, n=80):
        if not isinstance(v, str):
            raise ValueError("texte")
        return "".join(c for c in v if c >= " " or c == "\n")[:n]

    texte = mot(d["texte"], 1000).strip()
    if not texte or d["zone"] not in zones.ZONES:
        raise ValueError("vide")
    cam, objet = d["camera"], d.get("objet")
    return dict(heure=time.strftime("%Y-%m-%d %H:%M:%S"), zone=d["zone"], texte=texte, position=nombres(d["p"], 3),
                camera=dict(p=nombres(cam["p"], 3), cap=nombres([cam["cap"]], 1)[0], tangage=nombres([cam["tangage"]], 1)[0]),
                objet=None if objet is None else dict(nature=mot(objet["nature"]), p=nombres(objet["p"], 3), echelle=nombres([objet["echelle"]], 1)[0]),
                heure_jeu=nombres([d.get("heure_jeu", 0)], 1)[0])


def notes(zone):
    try:
        lignes = NOTES.read_text(encoding="utf-8").splitlines()[-500:]
    except OSError:
        return []
    out = []
    for l in lignes:
        try:
            n = json.loads(l)
        except ValueError:
            continue
        if n.get("zone") == zone:
            out.append(n)
    return out[-200:]


def purge():
    """Vide out/apercu/blocs de ce que plus rien ne cite : états courants et précédents, modèles, textures. Jamais les blocs récents."""
    garde = set()
    cite = re.compile(r"[0-9a-f]{20}")
    for a in list(ZONES.values()):
        with a.z.verrou:
            for m in (a.z.manifeste, a.z.precedent):
                if m:
                    garde.update(cite.findall(json.dumps(m)))
            garde.update(cite.findall(json.dumps([a.z.modeles.cache.copy(), list(a.z.modeles.textures), list(a.z.couches.values())])))
    try:
        for f in zones.CACHE.glob("modeles_*.json"):          # aussi les zones pas ouvertes cette fois
            garde.update(cite.findall(f.read_text(encoding="utf-8")))
    except OSError:
        return
    n = octets = 0
    for f in zones.BLOCS.iterdir():
        if f.parent != zones.BLOCS or not f.is_file() or not re.fullmatch(r"[0-9a-f]{20}(\.tmp)?", f.name) or f.name in garde:
            continue
        try:
            st = f.stat()
            if time.time() - st.st_mtime > 86400:            # un autre serveur peut servir des blocs que celui-ci ne connaît pas
                f.unlink()
                n, octets = n + 1, octets + st.st_size
        except OSError:
            pass
    if n:
        log(f"cache purgé : {n} blocs, {octets / 1e6:.0f} Mo")


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def diffuse(evenement, donnees):
    for q in list(ABONNES):
        q.put((evenement, donnees))


def annonce(z):
    m = z.manifeste
    diffuse("maj", dict(zone=z.nom, version=m["version"], attente=m["attente"]))


class Atelier(threading.Thread):
    """Une zone ouverte : publication initiale, modèles convertis peu à peu, puis surveillance des fichiers."""

    def __init__(s, nom):
        super().__init__(daemon=True)
        s.z = zones.creer(nom)
        s.pret = threading.Event()
        s.erreur = None
        s.signature = {}
        s.empreintes = {}
        s.file = queue.PriorityQueue()
        s.demandes = set()

    def releve(s):
        sig = {}
        for f in s.z.fichiers():
            try:
                st = f.stat()
                sig[f] = (st.st_mtime_ns, st.st_size)
            except OSError:
                pass
        for d in s.z.dossiers():
            if d.exists():
                t = max((p.stat().st_mtime_ns for p in d.glob("*.fbx")), default=0)
                sig[d] = (t, 0)
        return sig

    def vraiment_change(s, sig):
        """Parmi les fichiers dont la date ou la taille diffèrent, ceux dont le contenu a changé."""
        change = []
        for f, v in sig.items():
            if s.signature.get(f) == v:
                continue
            if f.is_dir():
                change.append(f)
                continue
            try:
                h = hashlib.sha1(f.read_bytes()).digest()
            except OSError:
                continue
            if s.empreintes.get(f) != h:
                s.empreintes[f] = h
                change.append(f)
        return change + [f for f in s.signature if f not in sig]

    def publie(s, origine=None):
        m, restants = s.z.publie(origine=origine)
        log(f"{s.z.nom} : version {m['version']} en {m['conversion_s']} s" + (f", {m['maj']['texte']}" if origine and m.get("maj") else "")
            + (f", {len(restants)} modèles à convertir" if restants else ""))
        annonce(s.z)
        purge()
        for n in restants:
            if n not in s.demandes:
                s.demandes.add(n)
                s.file.put((RANG.get(zones.modeles.classe(n), 9), n))
        return restants

    def convertit(s):
        """Fil à part : les modèles manquants, les arbres d'abord ; la page les reçoit par paquets, la surveillance continue."""
        dernier, nouveaux = time.time(), 0
        while True:
            _, nom = s.file.get()
            try:
                s.z.modeles.donne(nom)
                nouveaux += 1
            except Exception:
                log("modèle non converti :", nom)
                traceback.print_exc()
            s.demandes.discard(nom)
            if nouveaux and (s.file.empty() or time.time() - dernier > 6):
                s.z.modeles.enregistre()
                if s.z.manifeste:
                    s.z.ajoute_modeles(len(s.demandes))
                    annonce(s.z)
                    if s.file.empty():
                        log(f"{s.z.nom} : tous les modèles sont prêts")
                dernier, nouveaux = time.time(), 0

    def run(s):
        try:
            if not s.z.disponible():
                raise FileNotFoundError(f"sources absentes pour la zone {s.z.nom}")
            s.signature = s.releve()
            s.vraiment_change(s.signature)
            threading.Thread(target=s.convertit, daemon=True).start()
            s.publie()
            s.pret.set()
        except Exception as e:
            s.erreur = str(e)
            log("zone impossible :", e)
            traceback.print_exc()
            s.pret.set()
            return
        vus, depuis, signalé = s.signature, None, False
        while True:
            time.sleep(0.3)
            try:
                sig = s.releve()
                if sig != vus:          # ça écrit encore
                    vus, depuis = sig, time.time()
                    continue
                if depuis is None or time.time() - depuis < 1.2:
                    continue
                if not s.z.cohérent() and time.time() - depuis < 45:
                    if not signalé:
                        diffuse("travail", dict(zone=s.z.nom, texte="un plan est en cours de calcul…"))
                        signalé = True
                    continue
                change = s.vraiment_change(sig)
                if not change:
                    s.signature, depuis = sig, None
                    continue
                origine = max((v[0] for f, v in sig.items() if f in change), default=0) / 1e9
                diffuse("travail", dict(zone=s.z.nom, texte="conversion…"))
                s.publie(origine)
                s.signature, depuis, signalé = sig, None, False
            except Exception as e:          # fichier à moitié écrit : on réessaie
                log("lecture remise à plus tard :", e)
                for f in list(s.empreintes):
                    s.empreintes.pop(f)
                s.signature, depuis = {}, time.time()


def atelier(nom):
    with VERROU_ZONES:
        if nom not in ZONES:
            ZONES[nom] = Atelier(nom)
            ZONES[nom].start()
    return ZONES[nom]


VERROU_ZONES = threading.Lock()


class Requete(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "visite"
    sys_version = ""

    def log_message(s, *a):
        pass

    def permis(s):
        """Refuse tout ce qui ne vient pas de cette page : autre hôte (rebinding DNS), autre origine."""
        hotes = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        if s.headers.get("Host", "") not in hotes:
            return False
        o = s.headers.get("Origin")
        if o is not None and o not in {"http://" + h for h in hotes}:
            return False
        return s.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none")

    def envoie(s, code, corps=b"", type_="text/plain; charset=utf-8", cache="no-store"):
        s.send_response(code)
        s.send_header("Content-Type", type_)
        s.send_header("Content-Length", str(len(corps)))
        s.send_header("Cache-Control", cache)
        s.send_header("X-Content-Type-Options", "nosniff")
        s.send_header("Cross-Origin-Resource-Policy", "same-origin")
        s.end_headers()
        if s.command != "HEAD":
            s.wfile.write(corps)

    def fichier(s, f, type_, cache="no-store"):
        try:
            s.envoie(200, f.read_bytes(), type_, cache)
        except OSError:
            s.envoie(404, b"absent")

    def do_GET(s):
        if not s.permis():
            return s.envoie(403, b"refuse")
        u = urlparse(s.path)
        chemin = u.path
        if chemin == "/":
            return s.fichier(ICI / "web" / "index.html", TYPES[".html"])
        if m := re.fullmatch(r"/web/([a-z_]+\.(?:js|css))", chemin):
            return s.fichier(ICI / "web" / m[1], TYPES[Path(m[1]).suffix])
        if m := re.fullmatch(r"/lib/three/((?:build|examples/jsm/[a-z]+)/[A-Za-z0-9_.]+\.js)", chemin):
            return s.fichier(ICI / "lib" / "three" / m[1], TYPES[".js"], "max-age=3600")
        if m := re.fullmatch(r"/blob/([0-9a-f]{20})", chemin):
            return s.fichier(zones.BLOCS / m[1], "application/octet-stream", "max-age=31536000, immutable")
        if chemin == "/ciel.hdr":
            return s.fichier(CIEL, "application/octet-stream", "max-age=86400")
        if chemin == "/api/etat":
            return s.etat(parse_qs(u.query).get("zone", [None])[0])
        if chemin == "/api/evenements":
            return s.evenements()
        if chemin == "/api/notes":
            return s.envoie(200, json.dumps(notes(parse_qs(u.query).get("zone", [DEFAUT])[0])).encode(), "application/json")
        s.envoie(404, b"inconnu")

    def do_POST(s):
        """Une seule écriture possible : une note de l'utilisateur, ajoutée à out/apercu/notes.jsonl."""
        s.close_connection = True
        if not s.permis() or s.headers.get("Origin") is None:
            return s.envoie(403, b"refuse")
        if urlparse(s.path).path != "/api/notes":
            return s.envoie(404, b"inconnu")
        if s.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return s.envoie(415, b"json attendu")
        try:
            n = int(s.headers.get("Content-Length", ""))
        except ValueError:
            return s.envoie(411, b"taille")
        if not 0 < n <= TAILLE_NOTE:
            return s.envoie(413, b"trop grand")
        try:
            note = note_propre(json.loads(s.rfile.read(n).decode("utf-8")))
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError):
            return s.envoie(400, b"note refusee")
        with VERROU_NOTES:
            NOTES.parent.mkdir(parents=True, exist_ok=True)
            with NOTES.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(note, ensure_ascii=False) + "\n")
        log(f"note ({note['zone']}) : {note['texte'][:120]!r}")
        s.envoie(200, json.dumps(note).encode(), "application/json")

    def etat(s, nom):
        nom = nom or DEFAUT
        if nom not in zones.ZONES:
            return s.envoie(404, b"zone inconnue")
        a = atelier(nom)
        a.pret.wait(120)
        liste = [dict(nom=k, titre=v["titre"]) for k, v in zones.ZONES.items() if zones.disponible(k)]
        if a.z.manifeste is None:
            return s.envoie(503, json.dumps(dict(erreur=a.erreur or "conversion en cours")).encode(), "application/json")
        d = dict(courant=a.z.manifeste, precedent=a.z.precedent, zones=liste)
        s.envoie(200, json.dumps(d).encode(), "application/json")

    def evenements(s):
        q = queue.Queue()
        ABONNES.append(q)
        try:
            s.send_response(200)
            s.send_header("Content-Type", "text/event-stream")
            s.send_header("Cache-Control", "no-store")
            s.end_headers()
            s.wfile.write(f"event: bonjour\ndata: {{\"depuis\": {T0}}}\n\n".encode())
            s.wfile.flush()
            while True:
                try:
                    ev, d = q.get(timeout=15)
                    s.wfile.write(f"event: {ev}\ndata: {json.dumps(d)}\n\n".encode())
                except queue.Empty:
                    s.wfile.write(b": veille\n\n")
                s.wfile.flush()
        except (ConnectionError, OSError):
            pass
        finally:
            ABONNES.remove(q)
            s.close_connection = True


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def handle_error(s, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


DEFAUT = "monts"

if __name__ == "__main__":
    a = argparse.ArgumentParser(description="Visite en direct d'une zone, dans le navigateur.")
    a.add_argument("--zone", default="monts", choices=list(zones.ZONES))
    a.add_argument("--port", type=int, default=8765)
    a.add_argument("--ouvrir", action="store_true", help="ouvrir la page dans le navigateur")
    a.add_argument("--copie", help="essais : zone « copie » lue dans ce dossier (plan/ et Data/ comme la sortie du nouveau quartier)")
    o = a.parse_args()
    DEFAUT, PORT = o.zone, o.port
    if o.copie:
        d = Path(o.copie).resolve()
        zones.ZONES["copie"] = dict(zones.ZONES["monts"], titre="Copie d'essai", plan=d / "plan", decor=d / "Data" / "montagne.json",
                                    vues=d / "Data" / "vues.json", inst=d / "Data" / "inst")
        DEFAUT = "copie"
    try:
        srv = Serveur(("127.0.0.1", PORT), Requete)
    except OSError:
        sys.exit(f"Le port {PORT} est déjà pris : la visite tourne sans doute déjà (http://127.0.0.1:{PORT}/).")
    adresse = f"http://127.0.0.1:{PORT}/"
    log("visite en direct :", adresse, "(Ctrl+C pour arrêter)")
    atelier(DEFAUT)
    if o.ouvrir:
        webbrowser.open(adresse)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass

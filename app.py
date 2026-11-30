"""Interface locale et API JSON du registre documentaire."""

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit

from assistant import Registre, ROOT
from corpus import DATE_DEMO
from evaluation import QUESTION_ADRESSE


LOT = ROOT / "donnees" / "adresse-v3.jsonl"
STATIQUES = {"/": "index.html", "/style.css": "style.css", "/app.js": "app.js"}


def cree_handler(registre):
    class Handler(BaseHTTPRequestHandler):
        def envoyer(self, compatible, contenu, type_mime):
            self.send_response(compatible)
            self.send_header("Content-Type", type_mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(contenu)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(contenu)

        def json(self, resultat, statut=HTTPStatus.OK):
            self.envoyer(statut, json.dumps(resultat, ensure_ascii=False).encode(), "application/json")

        def do_GET(self):
            chemin = urlsplit(self.path).path
            if chemin in STATIQUES:
                fichier = ROOT / "interface" / STATIQUES[chemin]
                self.envoyer(HTTPStatus.OK, fichier.read_bytes(), mimetypes.guess_type(fichier)[0] or "text/plain")
            elif chemin == "/api/etat":
                stats = registre.chiffres()
                adresse = registre.repondre(QUESTION_ADRESSE, journaliser=False)
                self.json({**stats, "date_demo": DATE_DEMO, "adresse": adresse["sources"][0] if adresse["sources"] else None})
            elif chemin == "/api/evaluation":
                source = ROOT / "resultats" / "evaluation.json"
                if source.is_file():
                    self.envoyer(HTTPStatus.OK, source.read_bytes(), "application/json")
                else:
                    self.json({"erreur": "Lancez evaluation.py pour produire le rapport."}, HTTPStatus.NOT_FOUND)
            else:
                self.json({"erreur": "Page introuvable."}, HTTPStatus.NOT_FOUND)

        def do_POST(self):
            chemin = urlsplit(self.path).path
            if chemin not in ("/api/question", "/api/import-demo"):
                self.json({"erreur": "Action introuvable."}, HTTPStatus.NOT_FOUND)
                return
            origine = self.headers.get("Origin")
            attendu = f"http://127.0.0.1:{self.server.server_port}"
            if origine and origine != attendu:
                self.json({"erreur": "Origine de la requête inattendue."}, HTTPStatus.FORBIDDEN)
                return
            try:
                taille = int(self.headers.get("Content-Length", "0"))
                if self.headers.get_content_type() != "application/json" or not 1 <= taille <= 8192:
                    raise ValueError("Un petit objet JSON est attendu.")
                payload = json.loads(self.rfile.read(taille))
                if not isinstance(payload, dict):
                    raise ValueError("Un objet JSON est attendu.")
                if chemin == "/api/import-demo":
                    self.json(registre.charger(LOT))
                else:
                    self.json(registre.repondre(payload.get("question"), payload.get("scope", "RESEAU"),
                                                payload.get("arrete", DATE_DEMO)))
            except ValueError as erreur:
                self.json({"erreur": str(erreur)}, HTTPStatus.BAD_REQUEST)

        def log_message(self, format, *args):
            # Le registre conserve seulement le résultat, le périmètre et la durée.
            return

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "var" / "registre.sqlite")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--importer", type=Path, help="Importer ce lot après initialisation, puis quitter.")
    args = parser.parse_args()
    registre = Registre(args.base)
    if registre.chiffres()["versions"] == 0:
        charge = registre.charger(ROOT / "donnees" / "initial.jsonl")
        print(f"Catalogue initial · {charge['ajoutees']} versions, {charge['passages']} passages.", flush=True)
    if args.importer:
        print(registre.charger(args.importer))
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), cree_handler(registre)) as serveur:
        print(f"Assistant documentaire · http://127.0.0.1:{serveur.server_port}", flush=True)
        try:
            serveur.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

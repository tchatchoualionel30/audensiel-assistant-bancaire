"""Indexation versionnée et réponses extractives avec citations."""

from contextlib import closing, contextmanager
from datetime import UTC, date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import perf_counter
import unicodedata

from corpus import DATE_DEMO, SECTIONS, TYPES


ROOT = Path(__file__).resolve().parent
RECHERCHE = (ROOT / "sql" / "recherche.sql").read_text(encoding="utf-8")
FACETTES = {
    "pieces": ("document", "documents", "pieces", "piece", "justificatif", "justificatifs", "que fournir", "quels papiers", "quelle preuve"),
    "canal": ("ou deposer", "ou transmettre", "ou envoyer", "comment deposer", "quel canal", "deposer la demande", "transmettre la demande"),
    "delai": ("delai", "delais", "combien de temps", "combien de jours", "duree", "attendre"),
    "exception": ("cas particulier", "divergence", "illisible", "incoherence", "signature manque", "signataire absent", "operation en cours"),
    "suivi": ("suivre", "suivi", "etat de ma demande", "statut de mon dossier"),
    "controle": ("avant validation", "points de controle", "quoi verifier", "quels controles"),
}
HORS_CORPUS = ("tarif", "tarifs", "frais", "coute", "cout", "prix", "taux", "prix du service",
               "gratuit", "montant", "jours calendaires", "coffre fort", "obligation legale",
               "titres boursiers", "a l'etranger", "mot de passe du conseiller", "code pin", "revele")
INTROS = {1: "La procédure en vigueur indique le passage suivant.", 2: "La procédure en vigueur indique les passages suivants."}


def normaliser(texte):
    ascii_fr = "".join(c for c in unicodedata.normalize("NFKD", texte.casefold())
                       if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", ascii_fr))


def motif(texte):
    return re.compile(r"\b" + re.escape(normaliser(texte)) + r"\b")


SUJETS = [(sujet, motif(alias)) for sujet, configuration in TYPES.items() for alias in configuration[2]]
FACETTES_INDEX = {cle: [motif(alias) for alias in aliases] for cle, aliases in FACETTES.items()}
EXCLUSIONS = [motif(terme) for terme in HORS_CORPUS]


def router(question):
    termes = normaliser(question)
    if any(pattern.search(termes) for pattern in EXCLUSIONS):
        return None, [], "La précision demandée n’est pas documentée dans ce corpus."
    matches = [(m.start(), m.end(), sujet) for sujet, pattern in SUJETS for m in pattern.finditer(termes)]
    retenus = []
    for debut, fin, sujet in sorted(matches, key=lambda x: (x[0] - x[1], x[0])):
        if not any(debut >= bas and fin <= haut for bas, haut, _ in retenus):
            retenus.append((debut, fin, sujet))
    sujets = {sujet for _, _, sujet in retenus}
    if not sujets:
        return None, [], "Aucune procédure correspondante n’a été identifiée dans le corpus."
    if len(sujets) > 1:
        return None, [], "Plusieurs procédures correspondent. Précisez le sujet de la demande."
    rubriques = [cle for cle, patterns in FACETTES_INDEX.items() if any(p.search(termes) for p in patterns)]
    if not rubriques and termes.startswith("comment "):
        rubriques = ["canal"]
    if not rubriques:
        return None, [], "Précisez l’information recherchée, par exemple les pièces à fournir ou le délai."
    if len(rubriques) > 2:
        return None, [], "Posez une question ciblée sur une ou deux informations à la fois."
    return next(iter(sujets)), rubriques, ""


def date_iso(valeur):
    if not isinstance(valeur, str) or date.fromisoformat(valeur).isoformat() != valeur:
        raise ValueError("Utilisez une date au format AAAA-MM-JJ.")
    return valeur


def horodatage():
    return datetime.now(UTC).isoformat(timespec="seconds")


def verifier_version(document):
    champs = {"reference", "version", "date_effet", "statut", "scope", "sujet", "titre", "sections"}
    if not isinstance(document, dict) or set(document) != champs:
        raise ValueError("Champs de document invalides.")
    sujet, scope = document["sujet"], document["scope"]
    if not isinstance(sujet, str) or sujet not in TYPES:
        raise ValueError("Sujet inconnu.")
    if not isinstance(scope, str) or re.fullmatch(r"RESEAU|[A-Z]{3,10}-[0-9]{2}", scope) is None:
        raise ValueError("Périmètre invalide.")
    if document["reference"] != f"PR-{TYPES[sujet][0]}-{scope}":
        raise ValueError("Référence incohérente avec le sujet ou le périmètre.")
    if type(document["version"]) is not int or not 1 <= document["version"] <= 999:
        raise ValueError("Version invalide.")
    if document["statut"] not in ("validee", "brouillon"):
        raise ValueError("Statut invalide.")
    date_iso(document["date_effet"])
    if not isinstance(document["titre"], str) or not document["titre"].strip() or len(document["titre"]) > 160:
        raise ValueError("Titre invalide.")
    sections = document["sections"]
    if not isinstance(sections, list) or not 1 <= len(sections) <= len(SECTIONS):
        raise ValueError("Rubriques absentes ou trop nombreuses.")
    vues = set()
    for section in sections:
        if not isinstance(section, dict) or set(section) != {"rubrique", "titre", "texte"}:
            raise ValueError("Rubrique invalide.")
        if not all(isinstance(item, str) and item.strip() for item in section.values()):
            raise ValueError("Rubrique vide.")
        rubrique = section["rubrique"]
        if rubrique not in SECTIONS or rubrique in vues or len(section["texte"]) > 2400 or len(section["titre"]) > 160:
            raise ValueError("Rubrique inconnue, répétée ou trop longue.")
        vues.add(rubrique)


class Registre:
    def __init__(self, base):
        self.base = Path(base)
        self.base.parent.mkdir(parents=True, exist_ok=True)
        with self.connexion() as sql:
            sql.execute("PRAGMA journal_mode=WAL")
            sql.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))

    @contextmanager
    def connexion(self):
        with closing(sqlite3.connect(self.base, timeout=15)) as sql, sql:
            sql.row_factory = sqlite3.Row
            yield sql

    def charger(self, fichier):
        fichier = Path(fichier)
        compteurs = {"ajoutees": 0, "passages": 0, "ignorees": 0}
        with self.connexion() as sql, fichier.open("r", encoding="utf-8-sig") as source:
            sql.execute("BEGIN IMMEDIATE")
            for numero, ligne in enumerate(source, start=1):
                if not ligne.strip():
                    continue
                try:
                    document = json.loads(ligne)
                    verifier_version(document)
                    reference, version = document["reference"], document["version"]
                    empreinte = sha256(json.dumps(document, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                    existante = sql.execute("SELECT empreinte FROM versions WHERE reference=? AND version=?",
                                            (reference, version)).fetchone()
                    if existante:
                        if existante["empreinte"] != empreinte:
                            raise ValueError(f"{reference} v{version} existe avec un contenu différent.")
                        compteurs["ignorees"] += 1
                        continue
                    sql.execute("INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                (reference, version, document["date_effet"], document["statut"],
                                 document["scope"], document["sujet"], document["titre"], empreinte))
                    sql.executemany("INSERT INTO passages VALUES (?, ?, ?, ?, ?, ?)",
                                    [(reference, version, item["rubrique"], item["titre"], item["texte"],
                                      f"{document['sujet']} {item['rubrique']}") for item in document["sections"]])
                    compteurs["ajoutees"] += 1
                    compteurs["passages"] += len(document["sections"])
                except (ValueError, sqlite3.IntegrityError) as erreur:
                    raise ValueError(f"{fichier.name}, ligne {numero} : {erreur}") from erreur
            sql.execute("INSERT INTO imports(fichier, horodatage, ajoutees, passages, ignorees) VALUES (?, ?, ?, ?, ?)",
                        (fichier.name, horodatage(), *compteurs.values()))
        return {"fichier": fichier.name, **compteurs}

    def chiffres(self):
        with self.connexion() as sql:
            sql.execute("BEGIN")
            versions, documents, scopes = sql.execute(
                "SELECT COUNT(*), COUNT(DISTINCT reference), COUNT(DISTINCT scope) FROM versions").fetchone()
            passages, = sql.execute("SELECT COUNT(*) FROM passages").fetchone()
            perimetres = [row[0] for row in sql.execute(
                "SELECT DISTINCT scope FROM versions ORDER BY (scope <> 'RESEAU'), scope")]
            imports = [dict(row) for row in sql.execute("SELECT * FROM imports ORDER BY id DESC LIMIT 10")]
        return {"versions": versions, "documents": documents, "perimetres": scopes,
                "passages": passages, "scopes": perimetres, "imports": imports}

    def repondre(self, question, scope="RESEAU", arrete=DATE_DEMO, *, journaliser=True):
        if not isinstance(question, str) or not question.strip() or len(question) > 360:
            raise ValueError("Saisissez une question de 1 à 360 caractères.")
        if not isinstance(scope, str) or re.fullmatch(r"RESEAU|[A-Z]{3,10}-[0-9]{2}", scope) is None:
            raise ValueError("Périmètre invalide.")
        date_iso(arrete)
        start = perf_counter()
        sujet, rubriques, raison = router(question)
        sources = []
        with self.connexion() as sql:
            sql.execute("BEGIN IMMEDIATE" if journaliser else "BEGIN")
            for rubrique in rubriques:
                # MATCH est formé uniquement à partir de valeurs du catalogue applicatif.
                ligne = sql.execute(RECHERCHE, {
                    "scope": scope, "sujet": sujet, "arrete": arrete, "rubrique": rubrique,
                    "termes": f'reperes : ("{sujet}" AND "{rubrique}")',
                }).fetchone()
                if ligne is None:
                    sources = []
                    raison = "Aucun passage applicable ne couvre la question pour ce périmètre et cette date."
                    break
                sources.append(dict(ligne))
            duree = round((perf_counter() - start) * 1000, 2)
            decision = "sourcee" if sources else "abstention"
            if journaliser:
                sql.execute("INSERT INTO recherches(horodatage, scope, decision, sources, duree_ms) VALUES (?, ?, ?, ?, ?)",
                            (horodatage(), scope, decision, len(sources), duree))
        return {"decision": decision, "motif": raison, "introduction": INTROS.get(len(sources), ""),
                "scope": scope, "arrete": arrete, "sources": sources, "duree_ms": duree}

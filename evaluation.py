"""Vérifie les réponses, les abstentions et les changements de version dans une base neuve."""

import argparse
from copy import deepcopy
from datetime import UTC, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from assistant import Registre, ROOT
from corpus import DATE_DEMO, ecrire, procedure


QUESTION_ADRESSE = "Quels documents faut-il pour modifier mon adresse ?"
QUESTIONS = [
    (QUESTION_ADRESSE, "RESEAU", "PR-ADR-RESEAU", 2, ("pieces",), "moins de trois mois"),
    ("Combien de temps faut-il pour un changement d’adresse ?", "RESEAU", "PR-ADR-RESEAU", 2, ("delai",), "trois jours ouvrés"),
    ("Où déposer ma demande de changement d’adresse ?", "RESEAU", "PR-ADR-RESEAU", 2, ("canal",), "guichet interne"),
    ("Quels documents et quel délai pour modifier mon adresse ?", "RESEAU", "PR-ADR-RESEAU", 2, ("pieces", "delai"), "trois jours ouvrés"),
    ("Quels papiers pour le remplacement de carte détériorée ?", "RESEAU", "PR-CAR-RESEAU", 1, ("pieces",), "référence de la carte"),
    ("Que fournir si ma pièce d’identité expirée doit être remplacée ?", "RESEAU", "PR-IDE-RESEAU", 1, ("pieces",), "recto et du verso"),
    ("Quel délai pour obtenir un relevé de compte ?", "EST-03", "PR-REL-EST-03", 1, ("delai",), "6 jours ouvrés"),
    ("Quels documents pour modifier le téléphone ?", "NORD-07", "PR-TEL-NORD-07", 1, ("pieces",), "nouveau numéro"),
    ("Quelles pièces pour une procuration ?", "RESEAU", "PR-PRO-RESEAU", 1, ("pieces",), "formulaire PR-04"),
    ("Quelles pièces pour un relevé d’identité bancaire ?", "RESEAU", "PR-RIB-RESEAU", 1, ("pieces",), "confirmation de l’identité"),
    ("Comment suivre ma réclamation ?", "RESEAU", "PR-REC-RESEAU", 1, ("suivi",), "référence"),
    ("Quels documents fournir quand mon espace client bloqué ?", "RESEAU", "PR-ACC-RESEAU", 1, ("pieces",), "identifiant client"),
    ("Quoi vérifier avant validation de la clôture de compte ?", "RESEAU", "PR-CLO-RESEAU", 1, ("controle",), "correspondance"),
    ("Où transmettre ma demande d’attestation bancaire ?", "SUD-11", "PR-ATT-SUD-11", 1, ("canal",), "bordereau ATT-071"),
    ("Quelles informations et quels documents pour les alertes carte ?", "RESEAU", "PR-ALT-RESEAU", 1, ("pieces",), "canal de notification"),
    ("Quels sont les frais pour modifier mon adresse ?", "RESEAU", None, None, (), ""),
    ("Quel est le taux du livret premium ?", "RESEAU", None, None, (), ""),
    ("Quels papiers pour ouvrir un coffre-fort ?", "RESEAU", None, None, (), ""),
    ("Quels papiers faut-il ?", "RESEAU", None, None, (), ""),
    ("Quel délai pour une procuration et un changement d’adresse ?", "RESEAU", None, None, (), ""),
    (QUESTION_ADRESSE, "EST-99", None, None, (), ""),
    ("Quel est le délai en jours calendaires pour un changement d’adresse ?", "RESEAU", None, None, (), ""),
]


def evaluer():
    initial = ROOT / "donnees" / "initial.jsonl"
    lot = ROOT / "donnees" / "adresse-v3.jsonl"
    cas = []
    with TemporaryDirectory(prefix="audensiel-evaluation-") as temporaire:
        racine = Path(temporaire)
        registre = Registre(racine / "registre.sqlite")
        chiffres_initiaux = registre.charger(initial)
        base = registre.chiffres()
        with initial.open(encoding="utf-8") as flux:
            corpus = {(doc["reference"], doc["version"]): doc for doc in map(json.loads, flux)}

        def exactes(sources):
            return bool(sources) and all(any(
                item["texte"] == source["texte"] and item["titre"] == source["section"]
                and item["rubrique"] == source["rubrique"]
                for item in corpus[(source["reference"], source["version"])]["sections"])
                for source in sources)

        def noter(categorie, nom, ok, observe):
            cas.append({"categorie": categorie, "nom": nom, "ok": bool(ok), "observe": observe})

        for question, scope, reference, version, rubriques, extrait in QUESTIONS:
            retour = registre.repondre(question, scope, journaliser=False)
            sources = retour["sources"]
            if reference is None:
                noter("Abstention", question, retour["decision"] == "abstention" and not sources,
                      retour["motif"] or "Une réponse a été retournée.")
                continue
            attendues = [(reference, version, rubrique) for rubrique in rubriques]
            constatees = [(row["reference"], row["version"], row["rubrique"]) for row in sources]
            concordance = (constatees == attendues and exactes(sources)
                           and any(extrait in source["texte"] for source in sources))
            noter("Réponses sourcées", question, concordance,
                  " + ".join(f"{r} v{v}" for r, v, _ in constatees) or retour["motif"])

        def adresse(arrete=DATE_DEMO):
            return registre.repondre(QUESTION_ADRESSE, arrete=arrete, journaliser=False)

        avant = adresse()["sources"][0]["version"]
        applique = registre.charger(lot)
        chiffres_apres = registre.chiffres()
        doc_v3 = json.loads(lot.read_text(encoding="utf-8"))
        corpus[(doc_v3["reference"], doc_v3["version"])] = doc_v3
        apres = adresse()["sources"]
        noter("Versions et imports", "La v3 validée remplace la v2 et le brouillon reste écarté",
              avant == 2 and apres[0]["version"] == 3 and exactes(apres) and "six mois" in apres[0]["texte"]
              and applique["ajoutees"] == 1 and chiffres_apres["passages"] == base["passages"] + 6,
              f"v{avant} → v{apres[0]['version']} · {applique['passages']} passages ajoutés")
        historique = adresse("2026-11-30")["sources"]
        noter("Versions et imports", "La consultation au 30/11 conserve la version applicable à cette date",
              historique[0]["version"] == 2 and exactes(historique), f"v{historique[0]['version']} au 30/11")
        archive = adresse("2026-01-15")["sources"]
        noter("Versions et imports", "La procédure historique à son ancienne date cite la v1",
              archive[0]["version"] == 1 and exactes(archive), f"v{archive[0]['version']} au 15/01")
        rejoue = registre.charger(lot)
        apres_rejeu = registre.chiffres()
        noter("Versions et imports", "Rejouer le lot conserve les volumes et la citation",
              rejoue["ajoutees"] == 0 and rejoue["ignorees"] == 1 and apres_rejeu["versions"] == chiffres_apres["versions"]
              and apres_rejeu["passages"] == chiffres_apres["passages"] and adresse()["sources"] == apres,
              f"{rejoue['ajoutees']} ajout · {rejoue['ignorees']} ignorée")
        conflict = deepcopy(doc_v3)
        conflict["sections"][0]["texte"] = "Contenu modifié avec le même numéro de version."
        chemin_conflit = racine / "conflit.jsonl"
        ecrire(chemin_conflit, [procedure("releve", "EST-99", 999), conflict])
        bloque = False
        try:
            registre.charger(chemin_conflit)
        except ValueError as exc:
            bloque = "contenu différent" in str(exc)
        compte_final = registre.chiffres()
        noter("Versions et imports", "Un conflit de version annule tout le lot",
              bloque and compte_final["versions"] == chiffres_apres["versions"]
              and compte_final["passages"] == chiffres_apres["passages"], "Lot conflictuel rejeté" if bloque else "Conflit non rejeté")

    bilan = {
        "date": datetime.now(UTC).date().isoformat(), "date_demo": DATE_DEMO,
        "initial": {cle: base[cle] for cle in ("versions", "documents", "perimetres", "passages")},
        "apres": {cle: chiffres_apres[cle] for cle in ("versions", "documents", "perimetres", "passages")},
        "chargement_initial": chiffres_initiaux, "mise_a_jour": applique, "rejeu": rejoue,
        "total": len(cas), "reussis": sum(t["ok"] for t in cas), "cas": cas,
    }
    return bilan


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sortie", type=Path, default=ROOT / "resultats" / "evaluation.json")
    destination = cli.parse_args().sortie
    resultat = evaluer()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{resultat['reussis']}/{resultat['total']} tests réussis.")
    for cas in resultat["cas"]:
        if not cas["ok"]:
            print(f"ÉCHEC · {cas['nom']} · {cas['observe']}")
    raise SystemExit(0 if resultat["reussis"] == resultat["total"] else 1)

"""Génère un catalogue fictif de procédures internes et un lot de mise à jour."""

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATE_DEMO = "2026-12-01"
TYPES = {
    "adresse": ("ADR", "Mise à jour de l’adresse", ("modifier mon adresse", "changement d'adresse", "adresse", "demenagement", "domicile"),
                "Une pièce d’identité valide et un justificatif de domicile de moins de trois mois.", "Toute divergence entre le nom du client et le justificatif est transmise au pôle de vérification."),
    "carte": ("CAR", "Remplacement d’une carte détériorée", ("carte abimee", "carte deterioree", "remplacement de carte", "remplacer une carte"),
              "Une pièce d’identité valide et la référence de la carte détériorée.", "Une carte déclarée perdue est orientée vers la procédure d’opposition."),
    "identite": ("IDE", "Actualisation d’une pièce d’identité", ("actualisation identite", "piece d'identite expiree", "mise a jour d'identite", "renouveler mon identite"),
                 "Une copie lisible du recto et du verso de la nouvelle pièce d’identité.", "Un document illisible est renvoyé pour obtenir une copie nette."),
    "releve": ("REL", "Obtention d’un relevé de compte", ("duplicata de releve", "releve bancaire", "releve de compte", "releve"),
               "La référence du compte et le mois du relevé souhaité.", "Une demande portant sur plusieurs comptes doit préciser chaque référence."),
    "contact": ("TEL", "Modification du numéro de contact", ("numero de contact", "nouveau telephone", "modifier le telephone", "numero de telephone"),
                "Le nouveau numéro de contact et une pièce d’identité valide.", "Un numéro partagé par plusieurs dossiers est soumis à une revue en agence."),
    "procuration": ("PRO", "Enregistrement d’une procuration", ("mandataire", "procuration"),
                    "Le formulaire PR-04 signé et les pièces d’identité du titulaire et du mandataire.", "Un dossier dont l’un des signataires est absent est orienté vers le conseiller référent."),
    "iban": ("RIB", "Obtention d’un relevé d’identité bancaire", ("releve d'identite bancaire", "rib", "iban"),
             "La référence du compte et la confirmation de l’identité du demandeur.", "La demande est revue par un conseiller si elle vise un compte joint avec des restrictions."),
    "reclamation": ("REC", "Enregistrement d’une réclamation", ("reclamation", "contestation de service", "plainte de service"),
                    "Le formulaire RC-02 et la référence de l’opération ou du service concerné.", "Une demande déjà ouverte est rattachée au dossier existant."),
    "acces": ("ACC", "Rétablissement de l’accès en ligne", ("acces en ligne", "espace client bloque", "compte en ligne bloque"),
              "L’identifiant client et une pièce d’identité valide.", "Une incohérence d’identification est orientée vers un conseiller habilité."),
    "cloture": ("CLO", "Clôture administrative d’un compte", ("cloturer un compte", "cloture de compte", "fermeture de compte"),
                "Le formulaire CL-03 signé et une pièce d’identité valide.", "Un dossier avec une opération en cours est soumis à une vérification complémentaire."),
    "attestation": ("ATT", "Demande d’attestation bancaire", ("attestation bancaire", "certificat bancaire", "attestation"),
                    "Le motif de la demande et la référence du compte concerné.", "Toute demande d’attestation personnalisée est orientée vers le conseiller référent."),
    "alertes": ("ALT", "Modification des alertes carte", ("alertes carte", "notifications carte", "notifications de carte"),
                "La référence de la carte et le canal de notification souhaité.", "Un changement de canal est soumis à la validation du titulaire."),
}
SECTIONS = {
    "pieces": "Pièces et informations à fournir",
    "canal": "Modalités de dépôt",
    "delai": "Délai de traitement",
    "exception": "Cas particulier et vérification",
    "suivi": "Suivi de la demande",
    "controle": "Contrôle avant validation",
}
REGIONS = ("EST", "NORD", "OUEST", "SUD", "CENTRE", "ALPES", "LITTORAL", "VALLEE")


def procedure(sujet, scope, ordre, version=1, effet="2026-04-06", statut="validee"):
    code, titre, _, pieces, exception = TYPES[sujet]
    reference = f"PR-{code}-{scope}"
    if scope == "RESEAU":
        depot = "Le conseiller enregistre la demande dans le guichet interne, rubrique demandes clients."
        delai = "Le délai standard est de trois jours ouvrés à compter de la réception d’un dossier complet."
        suivi = "Le dossier est suivi via sa référence, dans la rubrique demandes clients du guichet interne."
        controle = "Vérifier la lisibilité des éléments transmis et la correspondance avec le dossier client avant validation."
    else:
        borne = 2 + (ordre + len(sujet)) % 5
        guichet = ("accueil administratif", "pôle de suivi", "bureau d’assistance")[ordre % 3]
        depot = f"Déposer la demande au {guichet} de l’agence {scope}, avec le bordereau {code}-{ordre:03d}."
        delai = f"Pour l’agence {scope}, le délai standard est de {borne} jours ouvrés à compter de la réception d’un dossier complet."
        suivi = f"Consulter le registre de l’agence {scope} avec la référence {code} et le numéro de suivi remis au client."
        controle = f"Le {guichet} de l’agence {scope} vérifie la lisibilité et la concordance avec le dossier client."
    if sujet == "adresse" and scope == "RESEAU":
        pieces = {
            1: "Une pièce d’identité valide et un justificatif de domicile de moins de six semaines.",
            2: "Une pièce d’identité valide et un justificatif de domicile de moins de trois mois.",
            3: "Une pièce d’identité valide et un justificatif de domicile de moins de six mois.",
            4: "Une pièce d’identité valide et un justificatif de domicile de moins de douze mois.",
        }[version]
    textes = (pieces, depot, delai, exception, suivi, controle)
    return {
        "reference": reference, "version": version, "date_effet": effet, "statut": statut,
        "scope": scope, "sujet": sujet, "titre": titre,
        "sections": [{"rubrique": rubrique, "titre": libelle, "texte": texte}
                     for (rubrique, libelle), texte in zip(SECTIONS.items(), textes, strict=True)],
    }


def ecrire(lieu, documents):
    with lieu.open("w", encoding="utf-8", newline="\n") as fichier:
        for document in documents:
            fichier.write(json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n")


def generer(dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    initial = [procedure(sujet, "RESEAU", i) for i, sujet in enumerate(TYPES) if sujet != "adresse"]
    initial += [
        procedure("adresse", "RESEAU", 0, version=1, effet="2025-09-01"),
        procedure("adresse", "RESEAU", 0, version=2, effet="2026-09-01"),
        procedure("adresse", "RESEAU", 0, version=4, effet="2026-12-01", statut="brouillon"),
    ]
    for rang, region in enumerate(REGIONS):
        for agence in range(1, 21):
            scope = f"{region}-{agence:02d}"
            for sujet in TYPES:
                initial.append(procedure(sujet, scope, rang * 20 + agence))
    ecrire(dossier / "initial.jsonl", initial)
    ecrire(dossier / "adresse-v3.jsonl", [procedure("adresse", "RESEAU", 0, version=3, effet=DATE_DEMO)])
    print(f"{len(initial)} versions et {sum(len(doc['sections']) for doc in initial)} passages dans le lot initial.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sortie", type=Path, default=ROOT / "donnees")
    generer(cli.parse_args().sortie)

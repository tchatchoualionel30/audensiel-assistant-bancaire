# Registre · Assistant de procédures bancaires

Projet personnel de candidature Data & IA pour **Audensiel Grand Est**. Le scénario met un conseiller d’une banque fictive face à une question sur une procédure. Il peut vérifier l’extrait exact, sa référence, sa version et sa date d’effet.

**Corpus initial** · 1 932 procédures distinctes, 1 934 versions, 11 604 passages indexés, 160 agences fictives et un périmètre Réseau. Le corpus contient 12 types de procédures et des variantes générées par agence. Le lot initial représente environ 2,3 Mo de JSONL avant compression.

**Résultats** · 27 contrôles réussis, avec vérification des passages cités, du changement de version et de l’abstention lorsqu’une information manque. [Télécharger le projet en ZIP](https://github.com/tchatchoualionel30/audensiel-assistant-bancaire/archive/refs/heads/main.zip)

## Aperçu

![L’assistant cite le passage exact d’une procédure de changement d’adresse, en version 2](captures/01-reponse-sourcee.png)

<details>
<summary>Voir les autres captures de la démonstration</summary>

**Publication de la v3 et journal d’import**

![Journal indiquant une version et six passages ajoutés](captures/02-publication-v3.png)

**Même question après la mise à jour**

![L’assistant cite la version 3 de la procédure et le passage actualisé](captures/03-reponse-v3.png)

**Abstention quand le tarif demandé est absent**

![L’assistant signale qu’aucune réponse sourcée n’est disponible](captures/04-abstention.png)

**Résultats de l’évaluation**

![Bilan des 27 contrôles avec le détail des tests de version et d’import](captures/05-evaluation.png)

</details>

## Parcours de démonstration

1. Depuis **Assistant**, cliquer sur **Changement d’adresse**. La version **v2** cite un justificatif de domicile de moins de trois mois. Ouvrir les détails pour vérifier la date d’effet et le périmètre.
2. Dans **Versions et imports**, cliquer sur **Charger le lot v3**, puis **Vérifier dans l’assistant**. À la date du 1er décembre 2026, la version **v3** cite un justificatif de moins de six mois. Rejouer le même lot pour voir **0 ajout et 1 version ignorée**. Revenir au 30 novembre dans l’assistant pour retrouver la v2.
3. Cliquer sur **Frais non documentés**. L’assistant s’abstient et explique le manque de source. Ouvrir **Évaluation** pour voir les résultats du jeu de tests.

| Capture | Observation |
| --- | --- |
| [Réponse sourcée](captures/01-reponse-sourcee.png) | Référence et extrait vérifiable de la v2. |
| [Publication et journal](captures/02-publication-v3.png) | Une version et six passages ajoutés. |
| [Réponse après publication](captures/03-reponse-v3.png) | Citation de la v3 et règle documentaire actualisée. |
| [Question sans source](captures/04-abstention.png) | Abstention motivée. |
| [Évaluation](captures/05-evaluation.png) | Résultats des trois catégories de contrôle. |

## Lancer en local

Prérequis · Python 3.11 ou plus récent avec SQLite FTS5, fourni par l’installation Windows standard de Python. Ouvrir PowerShell dans le dossier extrait.

```powershell
python -B .\app.py
```

Ouvrir **http://127.0.0.1:8765**. Le premier lancement crée la base SQLite locale dans `var/` et charge le corpus initial. L’interface et l’index tournent sur la machine, avec la bibliothèque standard de Python. Appuyer sur `Ctrl+C` pour arrêter le serveur.

Le lot chargé via l’interface reste dans la base. Pour rejouer la démonstration dans une base neuve, choisir un nom de fichier SQLite encore inutilisé.

```powershell
python -B .\app.py --base .\var\demo-neuve.sqlite
python -B .\evaluation.py
```

La commande d’évaluation exécute les scénarios dans une base temporaire et régénère `resultats/evaluation.json`. Elle retourne un code d’erreur si un contrôle échoue. Pour régénérer les données fictives, lancer `python -B .\corpus.py`.

## Choix techniques

- **Ingestion** · Validation du schéma des deux lots JSONL, empreinte par version, import transactionnel. Un conflit de contenu sur une version existante annule le lot. Un rejeu identique est journalisé.
- **Recherche** · Le vocabulaire du corpus identifie le sujet et la rubrique. SQLite sélectionne la version validée applicable à la date et au périmètre demandé, puis recherche le passage dans l’index FTS5. Une demande sur deux rubriques retourne deux extraits quand les deux sources sont disponibles.
- **Réponses extractives** · L’interface restitue les extraits exacts. L’assistant s’abstient lorsque le sujet, la précision ou le périmètre demandé ne permet pas de trouver un passage. L’approche correspond aux sujets et formulations documentés dans le catalogue et les scénarios d’évaluation.
- **Traçabilité** · Référence, version, rubrique et date d’effet visibles. Le journal des imports affiche les versions ajoutées ou ignorées. La table de suivi des recherches conserve la décision, le périmètre et la durée.
- **Périmètre** · Cette démo applique un filtre documentaire sélectionné dans l’interface. Son corpus et ses règles sont fictifs. L’authentification, les habilitations d’entreprise et l’intégration SI relèvent d’un futur déploiement.

**Évaluation livrée** · 27 contrôles, dont 15 réponses sourcées, 7 abstentions et 5 vérifications de version ou d’import. Les contrôles comparent la référence, la version, la rubrique et le texte cité au lot source. Le score concerne les scénarios fournis.

## Fichiers

- `corpus.py`, `donnees/` · Générateur, catalogue initial et lot v3.
- `assistant.py`, `sql/` · Ingestion, index et sélection de la version.
- `app.py`, `interface/` · API locale et interface.
- `evaluation.py`, `resultats/evaluation.json` · Scénarios reproductibles et résultats.
- `captures/` · Captures de l’application exécutée.

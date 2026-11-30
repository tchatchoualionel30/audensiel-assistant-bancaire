CREATE TABLE IF NOT EXISTS versions (
    reference TEXT NOT NULL,
    version INTEGER NOT NULL,
    date_effet TEXT NOT NULL,
    statut TEXT NOT NULL CHECK (statut IN ('validee', 'brouillon')),
    scope TEXT NOT NULL,
    sujet TEXT NOT NULL,
    titre TEXT NOT NULL,
    empreinte TEXT NOT NULL,
    PRIMARY KEY (reference, version),
    UNIQUE (scope, sujet, version)
) STRICT;

CREATE INDEX IF NOT EXISTS versions_applicables ON versions (scope, sujet, statut, date_effet, version);

CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
    reference UNINDEXED, version UNINDEXED, rubrique UNINDEXED, titre UNINDEXED, texte,
    reperes, tokenize='unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS imports (
    id INTEGER PRIMARY KEY,
    fichier TEXT NOT NULL,
    horodatage TEXT NOT NULL,
    ajoutees INTEGER NOT NULL,
    passages INTEGER NOT NULL,
    ignorees INTEGER NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS recherches (
    id INTEGER PRIMARY KEY,
    horodatage TEXT NOT NULL,
    scope TEXT NOT NULL,
    decision TEXT NOT NULL,
    sources INTEGER NOT NULL,
    duree_ms REAL NOT NULL
) STRICT;

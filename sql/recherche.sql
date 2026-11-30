WITH active AS (
    SELECT reference, version, date_effet, titre
    FROM versions
    WHERE scope = :scope AND sujet = :sujet
        AND statut = 'validee' AND date_effet <= :arrete
    ORDER BY date_effet DESC, version DESC
    LIMIT 1
)
SELECT active.reference, active.version, active.date_effet, active.titre AS procedure,
    passages.rubrique, passages.titre AS section, passages.texte
FROM passages
JOIN active ON active.reference = passages.reference AND active.version = passages.version
WHERE passages MATCH :termes AND passages.rubrique = :rubrique
ORDER BY bm25(passages)
LIMIT 1;

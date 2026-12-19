-- Migration du 18/12/2026 — point 8.3.2
-- Aligne une base créée avec l'ancien schéma (vecteurs à 4 dimensions,
-- index en distance cosinus) sur schema.sql : vector(6) et distance L2,
-- utilisée par l'approche A (classement par distance euclidienne).
--
-- Prérequis : colonnes embedding vides (les vecteurs à 4 dimensions ne sont
-- pas convertibles). Vérifié en local le 18/12/2026 : 0 embedding sur 2 870 vols,
-- 0 profil. La migration s'arrête si ce n'est pas le cas.
--
-- Rejouable : sans effet si la base est déjà à jour.
-- Usage : psql -v ON_ERROR_STOP=1 -U <user> -d <base> -f 2026-12-18_embedding_vector6.sql
-- (Dossier migrations/ : non exécuté automatiquement par docker-entrypoint-initdb.d.)

BEGIN;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM vols WHERE embedding IS NOT NULL
 AND vector_dims(embedding) <> 6) THEN
        RAISE EXCEPTION 'vols contient des embeddings qui ne sont pas à 6 dimensions : à vider avant migration.';
    END IF;
    IF EXISTS (SELECT 1 FROM profils_utilisateur WHERE embedding IS NOT NULL
        AND vector_dims(embedding) <> 6) THEN
 RAISE EXCEPTION 'profils_utilisateur contient des embeddings qui ne sont pas à 6 dimensions : à vider avant migration.';
    END IF;
END $$;

DROP INDEX IF EXISTS idx_vols_embedding;

ALTER TABLE vols         ALTER COLUMN embedding TYPE vector(6);
ALTER TABLE profils_utilisateur ALTER COLUMN embedding TYPE vector(6);

CREATE INDEX idx_vols_embedding ON vols USING hnsw (embedding vector_l2_ops);

COMMIT;

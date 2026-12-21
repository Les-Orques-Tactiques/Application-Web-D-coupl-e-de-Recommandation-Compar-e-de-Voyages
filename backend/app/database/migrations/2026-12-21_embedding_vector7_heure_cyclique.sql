-- Migration du 21/12/2026 — heure de départ cyclique (sin, cos)
-- L'heure de départ n'est plus une seule valeur linéaire (0 h → -1, 24 h → +1),
-- mais deux valeurs sin et cos : 23 h 50 et 0 h 10 deviennent proches.
-- Les embeddings passent donc de 6 à 7 dimensions (vols et profils).
--
-- Les anciens vecteurs ne sont pas convertibles : ils sont vidés, puis à
-- recalculer avec : python -m service_externe.embedding.calculer_embeddings
-- Les profils (moyennes d'embeddings) sont recalculés à la connexion suivante.
--
-- Rejouable : sans effet si la colonne vols.embedding est déjà en vector(7)
-- (les embeddings recalculés ne sont alors pas effacés).
-- Prérequis : migration 2026-12-18_embedding_vector6.sql déjà appliquée.
-- Base neuve créée depuis schema.sql : inutile (déjà en vector(7)).
-- Usage : psql -v ON_ERROR_STOP=1 -U <user> -d <base> -f 2026-12-21_embedding_vector7_heure_cyclique.sql

BEGIN;

DO $$
BEGIN
    IF (SELECT format_type(atttypid, atttypmod) FROM pg_attribute
        WHERE attrelid = 'vols'::regclass AND attname = 'embedding') = 'vector(7)' THEN
        RAISE NOTICE 'vols.embedding est déjà en vector(7) : rien à faire.';
        RETURN;
    END IF;

    DROP INDEX IF EXISTS idx_vols_embedding;

    UPDATE vols SET embedding = NULL WHERE embedding IS NOT NULL;
    UPDATE profils_utilisateur SET embedding = NULL WHERE embedding IS NOT NULL;

    ALTER TABLE vols  ALTER COLUMN embedding TYPE vector(7);
    ALTER TABLE profils_utilisateur ALTER COLUMN embedding TYPE vector(7);

    CREATE INDEX idx_vols_embedding ON vols USING hnsw (embedding vector_l2_ops);
END $$;

COMMIT;

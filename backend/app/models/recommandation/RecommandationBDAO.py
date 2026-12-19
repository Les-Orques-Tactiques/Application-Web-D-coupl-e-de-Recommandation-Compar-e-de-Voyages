"""Accès aux données de l'approche B (groupes k-prototypes).

Séparé de RecommandationDAO (approche A) pour pouvoir comparer les deux.
Les tables groupes_utilisateurs et prototypes_groupes sont créées par
service_externe/clustering/kprototypes.py (commande « appliquer »).
"""
from typing import Optional
from uuid import UUID

from app.database.initdb import get_db_cursor


class RecommandationBDAO:

    def groupes_disponibles(self) -> bool:
        """Faux si le clustering n'a jamais été lancé (tables absentes)."""
        with get_db_cursor() as cursor:
            cursor.execute("SELECT to_regclass('public.groupes_utilisateurs') IS NOT NULL "
             "AND to_regclass('public.prototypes_groupes') IS NOT NULL AS ok;")
            return bool(cursor.fetchone()["ok"])

    def lister_prototypes(self) -> list[dict]:
        with get_db_cursor() as cursor:
            cursor.execute(
                """
         SELECT groupe, nb_membres, budget_max::float AS budget_max,
         part_directs::float AS part_directs,
                part_aller_simple::float AS part_aller_simple, axe
                FROM prototypes_groupes ORDER BY groupe;
                """
            )
            return [dict(l) for l in cursor.fetchall()]

    def groupe_de(self, utilisateur_id: UUID) -> Optional[int]:
        with get_db_cursor() as cursor:
            cursor.execute("SELECT groupe FROM groupes_utilisateurs WHERE utilisateur_id = %s;",
             (utilisateur_id,))
            ligne = cursor.fetchone()
            return ligne["groupe"] if ligne else None

    def notes_trajets(self, groupe: int, utilisateur_id: UUID) -> list[dict]:
        """Note de chaque trajet (paire de villes, dans les deux sens) pour un groupe.

        Aimer CDG->DSS ou DSS->CDG, c'est aimer la liaison Paris-Dakar : un
        voyageur de Dakar peut ainsi profiter des goûts de son groupe.
        Chaque membre compte UNE fois par trajet (sa meilleure interaction, ou
        son avis négatif s'il en a donné un) : un membre très actif ne décide
        pas seul pour tout le groupe.
        """
        with get_db_cursor() as cursor:
            cursor.execute(
                """
                WITH par_membre AS (
                    SELECT i.utilisateur_id,
                           LEAST(v.origine, v.destination) AS ville_1,
                    GREATEST(v.origine, v.destination) AS ville_2,
                    CASE WHEN MIN(i.poids) < 0 THEN MIN(i.poids)
                         ELSE MAX(i.poids) END AS poids
                    FROM interactions i
                    JOIN vols v ON v.id = i.vol_id
                    JOIN groupes_utilisateurs g ON g.utilisateur_id = i.utilisateur_id
                    WHERE g.groupe = %s AND i.utilisateur_id <> %s
                    GROUP BY 1, 2, 3
                )
                SELECT ville_1, ville_2,
                       SUM(poids)::float AS note,
                       COUNT(*) FILTER (WHERE poids > 0) AS membres
                FROM par_membre
                GROUP BY ville_1, ville_2
                HAVING SUM(poids) > 0
                ORDER BY note DESC;
                """,
                (groupe, utilisateur_id),
            )
            return [dict(l) for l in cursor.fetchall()]

    def trajets_connus(self, utilisateur_id: UUID) -> set[tuple[str, str]]:
        with get_db_cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT LEAST(v.origine, v.destination) AS ville_1,
                       GREATEST(v.origine, v.destination) AS ville_2
                FROM interactions i JOIN vols v ON v.id = i.vol_id
                WHERE i.utilisateur_id = %s;
                """,
                (utilisateur_id,),
            )
            return {(l["ville_1"].strip().upper(), l["ville_2"].strip().upper()) for l in cursor.fetchall()}

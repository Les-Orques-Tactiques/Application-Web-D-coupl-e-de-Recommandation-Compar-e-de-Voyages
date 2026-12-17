# app/models/reservation/ReservationDAO.py
from typing import Optional
from uuid import UUID

from psycopg2.extras import Json

from app.database.initdb import get_db_cursor
from app.models.reservation.Reservation import InfosReservation
from app.models.reservation.ReservationInterface import ReservationInterface


class ReservationDAO(ReservationInterface):

    def lire(self, vol_id: UUID) -> Optional[InfosReservation]:
        with get_db_cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    v.id,
                    v.date_depart,
                    v.origine,
                    v.destination,
                    v.date_retour,
                    v.aller_retour,
                    v.ignav_id,
                    v.compagnie_aller,
                    v.compagnie_retour,
                    v.liens_reservation,
                    v.liens_obtenus_le,
                    aller.code_compagnie AS outbound_carrier_code,
                    aller.numero_vol AS outbound_flight_number,
                    retour.code_compagnie AS inbound_carrier_code,
                    retour.numero_vol AS inbound_flight_number
                FROM vols v
                LEFT JOIN LATERAL (
                    SELECT code_compagnie, numero_vol
                    FROM segments_vol
                    WHERE vol_id = v.id AND sens = 'aller'
                    ORDER BY ordre
                    LIMIT 1
                ) aller ON TRUE
                LEFT JOIN LATERAL (
                    SELECT code_compagnie, numero_vol
                    FROM segments_vol
                    WHERE vol_id = v.id AND sens = 'retour'
                    ORDER BY ordre
                    LIMIT 1
                ) retour ON TRUE
                WHERE v.id = %s;
                """,
                (vol_id,),
            )
            row = cursor.fetchone()
            if row is None:
                return None
            return InfosReservation(
                vol_id=row["id"],
                date_depart=row["date_depart"],
                origine=row["origine"],
                destination=row["destination"],
                date_retour=row["date_retour"],
                aller_retour=row["aller_retour"],
                outbound_carrier_code=row["outbound_carrier_code"],
                outbound_flight_number=row["outbound_flight_number"],
                inbound_carrier_code=row["inbound_carrier_code"],
                inbound_flight_number=row["inbound_flight_number"],
                ignav_id=row["ignav_id"],
                compagnie_aller=row["compagnie_aller"],
                compagnie_retour=row["compagnie_retour"],
                liens_reservation=row["liens_reservation"],  # JSONB : déjà un dict côté psycopg2
                liens_obtenus_le=row["liens_obtenus_le"],
            )

    def ecrire_liens(self, vol_id: UUID, reponse: dict) -> None:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                """
                UPDATE vols
                SET liens_reservation = %s, liens_obtenus_le = NOW()
                WHERE id = %s;
                """,
                (Json(reponse), vol_id),
            )

    def journaliser(self, utilisateur_id: UUID, vol_id: UUID) -> bool:
        with get_db_cursor(commit=True) as cursor:
            cursor.execute(
                """
                INSERT INTO interactions (utilisateur_id, vol_id, type)
                SELECT %s, %s, 'reserver'::type_interaction
                WHERE NOT EXISTS (
                    SELECT 1 FROM interactions
                    WHERE utilisateur_id = %s AND vol_id = %s AND type = 'reserver'
                );
                """,
                (utilisateur_id, vol_id, utilisateur_id, vol_id),
            )
            return cursor.rowcount == 1

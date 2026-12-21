"""Client minimal d'Ignav pour les liens de réservation (POST /api/fares/booking-links).

Les recherches de tarifs, elles, restent dans collecte_ignav_2.py.
"""
import logging

import requests

from app.models.reservation.ReservationInterface import FournisseurLiensInterface
from app.settings import settings
from app.utils.exceptions import LienReservationIndisponibleError, ServiceExterneError

logger = logging.getLogger(__name__)

URL_LIENS = "https://ignav.com/api/fares/booking-links"
# Court : l'appel est fait pendant qu'une personne attend, contrairement au script de collecte
TIMEOUT_SECONDES = 45


class IgnavClient(FournisseurLiensInterface):

    def obtenir_liens(self, ignav_id: str, avant_requete=None) -> dict:
        return self._poster({"ignav_id": ignav_id}, avant_requete=avant_requete)

    def obtenir_liens_manuels(self, *, origine: str, destination: str, date_depart: str,
                              compagnie_aller: str | None = None,
                              numero_vol_aller: str | None = None,
                              date_retour: str | None = None,
                              compagnie_retour: str | None = None,
                              numero_vol_retour: str | None = None) -> dict:
        """Retente une recherche avec les paramètres documentés par Ignav.

        Ce mode est utilisé lorsqu'un ignav_id ancien n'est plus reconnu.
        """
        payload = {
            "origin": origine,
            "destination": destination,
            "departure_date": date_depart,
        }
        if compagnie_aller and numero_vol_aller:
            payload["outbound_carrier_code"] = compagnie_aller
            payload["outbound_flight_number"] = numero_vol_aller
        if date_retour:
            payload["return_date"] = date_retour
        if compagnie_retour and numero_vol_retour:
            payload["inbound_carrier_code"] = compagnie_retour
            payload["inbound_flight_number"] = numero_vol_retour
        return self._poster(payload)

    def _poster(self, payload: dict, avant_requete=None) -> dict:
        cle = settings.ignav_api_key
        if not cle:
            raise ServiceExterneError("La clé d'API Ignav n'est pas configurée.")

        if avant_requete is not None:
            avant_requete()

        try:
            reponse = requests.post(
                URL_LIENS,
                json=payload,
                headers={"X-Api-Key": cle},
                timeout=TIMEOUT_SECONDES,
            )
        except requests.RequestException as erreur:
            logger.warning("Ignav booking-links injoignable : %s", type(erreur).__name__)
            raise ServiceExterneError("Le service de réservation ne répond pas.") from erreur

        if reponse.status_code == 429 or reponse.status_code >= 500:
            logger.warning("Ignav booking-links : HTTP %s", reponse.status_code)
            raise ServiceExterneError("Le service de réservation est momentanément indisponible.")
        if reponse.status_code != 200:
            logger.warning("Ignav booking-links refusé : HTTP %s", reponse.status_code)
            raise LienReservationIndisponibleError()

        try:
            donnees = reponse.json()
        except ValueError as erreur:
            raise ServiceExterneError("Réponse illisible du service de réservation.") from erreur
        if not isinstance(donnees, dict):
            raise ServiceExterneError("Réponse inattendue du service de réservation.")
        return donnees

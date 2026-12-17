# app/services/ReservationService.py
import logging
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import UUID

from app.models.reservation.Reservation import (
    InfosReservation,
    LienReservation,
    ReservationVol,
    liens_depuis_reponse,
)
from app.models.reservation.CompagniesSites import liens_compagnies
from app.models.reservation.ReservationInterface import (
    FournisseurLiensInterface,
    ReservationInterface,
)
from app.models.utilisateur.UtilisateurInterface import UtilisateurInterface
from app.utils.exceptions import LienReservationIndisponibleError, ServiceExterneError, VolIntrouvableError

logger = logging.getLogger(__name__)

# Au-delà, on redemande les liens à Ignav : un identifiant ancien finit par ne plus répondre
DUREE_VALIDITE_LIENS = timedelta(hours=24)


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


class ReservationService:

    def __init__(
        self,
        reservation_dao: ReservationInterface,
        fournisseur: FournisseurLiensInterface,
        utilisateur_dao: UtilisateurInterface,
        maintenant: Callable[[], datetime] = _maintenant,
    ):
        self.reservation_dao = reservation_dao
        self.fournisseur = fournisseur
        self.utilisateur_dao = utilisateur_dao
        self._maintenant = maintenant

    def obtenir_liens(self, utilisateur_id: UUID, vol_id: UUID) -> ReservationVol:
        """Liens de réservation d'un vol, appelés au clic sur « Réserver ».

        1. liens déjà en base et récents : renvoyés sans appeler Ignav ;
        2. sinon : appel à Ignav avec l'ignav_id du vol, puis enregistrement en base ;
        3. sinon (Ignav sans lien, identifiant expiré, quota, panne) : site officiel de la compagnie
           (exact=False). La liste n'est jamais vide : tout vol affiché a un lien.
        Lève VolIntrouvableError (404) si le vol n'existe pas ou est déjà parti.
        """
        infos = self.reservation_dao.lire(vol_id)
        if infos is None or infos.date_depart < self._maintenant().date():
            raise VolIntrouvableError()

        liens = self._liens_en_cache(infos)
        obtenus_le = infos.liens_obtenus_le
        if not liens:
            try:
                liens, reponse = self._interroger_fournisseur(infos)
                self.reservation_dao.ecrire_liens(vol_id, reponse)
                obtenus_le = self._maintenant()
            except (LienReservationIndisponibleError, ServiceExterneError) as erreur:
                # Un vol affiché doit toujours mener vers sa compagnie : sans page précise
                # (identifiant expiré, quota, panne, clé absente), on renvoie son site officiel.
                # Rien n'est enregistré : le prochain clic retentera Ignav.
                logger.warning("Repli sur le site de la compagnie (vol %s) : %s", vol_id, type(erreur).__name__)
                liens = liens_compagnies(infos)
                obtenus_le = None

        self._journaliser(utilisateur_id, vol_id)
        return ReservationVol(vol_id=vol_id, liens=liens, obtenus_le=obtenus_le)

    # ------------------------------------------------------------------
    # Helpers internes
    # ------------------------------------------------------------------
    def _liens_en_cache(self, infos: InfosReservation) -> list[LienReservation]:
        if not infos.liens_reservation or infos.liens_obtenus_le is None:
            return []
        if self._maintenant() - infos.liens_obtenus_le >= DUREE_VALIDITE_LIENS:
            return []
        return liens_depuis_reponse(infos.liens_reservation)

    def _interroger_fournisseur(self, infos: InfosReservation) -> tuple[list[LienReservation], dict]:
        if not infos.ignav_id:
            raise LienReservationIndisponibleError()
        try:
            reponse = self.fournisseur.obtenir_liens(infos.ignav_id)
            liens = liens_depuis_reponse(reponse)
        except LienReservationIndisponibleError:
            # Un ignav_id peut expirer alors que les données du vol restent connues.
            # Si le fournisseur expose la recherche manuelle, on retente avec ces données.
            recherche_manuelle = getattr(self.fournisseur, "obtenir_liens_manuels", None)
            if recherche_manuelle is None or not infos.origine or not infos.destination:
                raise
            reponse = recherche_manuelle(
                origine=infos.origine,
                destination=infos.destination,
                date_depart=infos.date_depart.isoformat(),
                compagnie_aller=infos.outbound_carrier_code,
                numero_vol_aller=infos.outbound_flight_number,
                date_retour=infos.date_retour.isoformat() if infos.date_retour else None,
                compagnie_retour=infos.inbound_carrier_code,
                numero_vol_retour=infos.inbound_flight_number,
            )
            liens = liens_depuis_reponse(reponse)
            # Certains itinéraires aller-retour ne sont plus retrouvés par Ignav,
            # alors que le trajet aller possède encore une page de réservation.
            if not liens and infos.date_retour:
                reponse = recherche_manuelle(
                    origine=infos.origine,
                    destination=infos.destination,
                    date_depart=infos.date_depart.isoformat(),
                    compagnie_aller=infos.outbound_carrier_code,
                    numero_vol_aller=infos.outbound_flight_number,
                )
                liens = liens_depuis_reponse(reponse)
        if not liens:
            # Rien n'est enregistré : on pourra retenter plus tard
            raise LienReservationIndisponibleError()
        return liens, reponse

    def _journaliser(self, utilisateur_id: UUID, vol_id: UUID) -> None:
        # Comme pour les favoris : le clic compte pour le profil seulement avec le
        # consentement « personnalisation ».
        consentements = self.utilisateur_dao.find_consentements(utilisateur_id)
        if consentements.get("personnalisation", False):
            self.reservation_dao.journaliser(utilisateur_id, vol_id)

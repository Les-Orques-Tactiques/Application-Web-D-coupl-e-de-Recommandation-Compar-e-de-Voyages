# app/models/reservation/ReservationInterface.py
from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID

from app.models.reservation.Reservation import InfosReservation


class ReservationInterface(ABC):

    @abstractmethod
    def lire(self, vol_id: UUID) -> Optional[InfosReservation]:
        """ignav_id, date de départ et liens déjà enregistrés pour ce vol.
        None si le vol n'existe pas."""

    @abstractmethod
    def ecrire_liens(self, vol_id: UUID, reponse: dict) -> None:
        """Enregistre la réponse brute d'Ignav dans vols.liens_reservation et pose
        liens_obtenus_le = NOW()."""

    @abstractmethod
    def journaliser(self, utilisateur_id: UUID, vol_id: UUID) -> bool:
        """Ajoute une interaction 'reserver' (poids 5), une seule par couple
        utilisateur/vol : cliquer dix fois ne pèse pas dix fois dans l'approche B.
        Renvoie True si la ligne vient d'être créée."""


class FournisseurLiensInterface(ABC):
    """Service tiers capable de donner les liens de réservation d'un vol."""

    @abstractmethod
    def obtenir_liens(self, ignav_id: str) -> dict:
        """Réponse brute du fournisseur pour cet itinéraire.
 Lève ServiceExterneError (panne, quota, clé absente) ou
        LienReservationIndisponibleError (identifiant refusé ou inconnu)."""

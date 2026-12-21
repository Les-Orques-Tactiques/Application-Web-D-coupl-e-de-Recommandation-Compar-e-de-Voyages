import math
from datetime import time

from app.models.vol.Vol import Vol
from app.models.vol.VolInterface import VolInterface
from app.constantes import PRIX_MAX  # prix supposé en DEVISE_REFERENCE (filtré par le DAO)

# Bornes de normalisation : au-delà, la valeur est plafonnée.
DUREE_MAX_MIN = 1440.0   # 24 h
ESCALES_MAX = 3
DIM = 7
(I_PRIX, I_DUREE_ALLER, I_DUREE_RETOUR, I_ESCALES_ALLER, I_ESCALES_RETOUR,
 I_HEURE_SIN, I_HEURE_COS) = range(DIM)


def encoder_heure(h: time | None) -> tuple[float, float]:
    """Place l'heure sur un cercle (sin, cos) : 23 h 50 et 0 h 10 restent proches.
    Heure inconnue : (0, 0), le centre du cercle, à égale distance de toutes les heures."""
    if h is None:
        return 0.0, 0.0
    angle = 2 * math.pi * (h.hour * 60 + h.minute) / 1440
    return math.sin(angle), math.cos(angle)


def normaliser(prix: float, duree_aller: float, duree_retour: float, escales_aller: int,
        escales_retour: int, heure_sin: float, heure_cos: float) -> list[float]:
    """7 dimensions dans [-1, 1] : les 5 premières plafonnées à 1 puis recentrées,
    sin et cos de l'heure gardés tels quels (déjà dans [-1, 1])."""
    brut = [
        min(prix / PRIX_MAX, 1.0),
        min(duree_aller / DUREE_MAX_MIN, 1.0),
        min(duree_retour / DUREE_MAX_MIN, 1.0),
        min(escales_aller / ESCALES_MAX, 1.0),
        min(escales_retour / ESCALES_MAX, 1.0),
    ]
    return [2 * x - 1 for x in brut] + [heure_sin, heure_cos]


def vecteur_vol(vol: Vol) -> list[float]:
    """Vecteur à 7 valeurs dans [-1, 1] : prix, duree_aller, duree_retour,
    escales_aller, escales_retour, sin et cos de l'heure de départ."""
    heure_sin, heure_cos = encoder_heure(vol.heure_depart_aller)

    if vol.aller_retour and vol.duree_retour_min is not None:
        duree_retour = vol.duree_retour_min
        escales_retour = vol.escales_retour or 0
    else:
        # aller simple : on recopie l'aller
        duree_retour = vol.duree_aller_min
        escales_retour = vol.escales_aller

    return normaliser(vol.prix, vol.duree_aller_min, duree_retour, vol.escales_aller,
        escales_retour, heure_sin, heure_cos)


def profil_depuis_preferences(
    budget_max: float | None,
    escales_max: int | None,
    moyenne: list[float],
) -> list[float] | None:
    """Vecteur de requête d'un utilisateur sans historique.
    Part du vol moyen du catalogue, puis vise le minimum sur ce que
    l'utilisateur a renseigné (prix, escales) et sur la durée.
    L'heure reste celle du vol moyen (pas de « meilleure » heure).
    Renvoie None s'il n'y a aucune préférence."""
    if budget_max is None and escales_max is None:
        return None
    v = list(moyenne)
    if budget_max is not None:
        v[I_PRIX] = -1.0    # prix : le moins cher possible (le budget est un filtre)
    
    v[I_DUREE_ALLER] = -1.0    # durée : la plus courte possible
    v[I_DUREE_RETOUR] = -1.0   # durée : la plus courte possible
    
    if escales_max is not None:
        v[I_ESCALES_ALLER] = -1.0   # escales : le plus direct possible
        v[I_ESCALES_RETOUR] = -1.0   # escales : le plus direct possible
    return v

class EmbeddingService:
    def __init__(self, vol_dao: VolInterface):
        self.vol_dao = vol_dao

    def calculer_en_attente(self, taille_lot: int = 1000) -> int:
        """Calcule les embeddings manquants, lot par lot. Renvoie le total écrit."""
        if taille_lot <= 0:
            raise ValueError("La taille du lot doit être strictement positive.")

        total = 0
        while True:
            vols = self.vol_dao.lister_sans_embedding(taille_lot)
            if not vols:
                return total

            embeddings = {vol.id: vecteur_vol(vol) for vol in vols}
            ecrits = self.vol_dao.ecrire_embeddings(embeddings)
            if ecrits <= 0:
                raise RuntimeError(
                    f"Aucun embedding enregistré pour un lot de {len(vols)} vols. "
                    "Traitement interrompu."
                )
            total += ecrits
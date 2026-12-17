# app/models/reservation/Reservation.py
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional
from urllib.parse import urlsplit
from uuid import UUID

# Seuls ces schémas peuvent partir vers le front : jamais javascript:, data:, etc.
SCHEMAS_AUTORISES = ("http", "https")

# La documentation d'Ignav ne fixe pas le nom du champ qui désigne le vendeur :
# on essaie ces clés, puis on se rabat sur le domaine de l'URL.
CLES_NOM_FOURNISSEUR = (
    "provider_name",
    "provider",
    "name",
    "label",
    "carrier",
    "vendor",
    "site",
)


@dataclass
class LienReservation:
    """Un lien direct vers une page de réservation (compagnie ou agence en ligne)."""

    url: str
    fournisseur: str
    exact: bool = True  # False : site de la compagnie, pas la page de l'itinéraire


@dataclass
class InfosReservation:
    """Ce que la table vols sait déjà sur la réservation d'un vol."""

    vol_id: UUID
    date_depart: date
    origine: Optional[str] = None
    destination: Optional[str] = None
    date_retour: Optional[date] = None
    aller_retour: bool = False
    outbound_carrier_code: Optional[str] = None
    outbound_flight_number: Optional[str] = None
    inbound_carrier_code: Optional[str] = None
    inbound_flight_number: Optional[str] = None
    ignav_id: Optional[str] = None
    liens_reservation: Optional[dict[str, Any]] = None  # réponse brute d'Ignav (JSONB)
    liens_obtenus_le: Optional[datetime] = None
    compagnie_aller: Optional[str] = None
    compagnie_retour: Optional[str] = None


@dataclass
class ReservationVol:
    """Résultat renvoyé par le service : les liens utilisables pour un vol."""

    vol_id: UUID
    liens: list[LienReservation] = field(default_factory=list)
    obtenus_le: Optional[datetime] = None


def _normaliser_url(brut: Any) -> Optional[str]:
    """Renvoie une URL http(s) propre, ou None. La doc donne des exemples sans schéma
    (par ex. aa.com/booking/...) : on ajoute alors https://."""
    if not isinstance(brut, str):
        return None
    url = brut.strip()
    if not url:
        return None
    # Un préfixe « mot: » sans point (javascript:, data:, mailto:) est un schéma, pas un
    # domaine : on ne lui ajoute rien, pour que le contrôle ci-dessous le refuse.
    # « aa.com:8080/x » contient un point : c'est un domaine avec un port.
    prefixe = url.split(":", 1)[0]
    a_un_schema = ":" in url and "." not in prefixe and "/" not in prefixe
    if "://" not in url and not a_un_schema:
        url = "https://" + url.lstrip("/")
    parties = urlsplit(url)
    if parties.scheme.lower() not in SCHEMAS_AUTORISES or not parties.netloc:
        return None
    return url


def _nom_fournisseur(lien: dict[str, Any], url: str) -> str:
    for cle in CLES_NOM_FOURNISSEUR:
        valeur = lien.get(cle)
        if isinstance(valeur, str) and valeur.strip():
            return valeur.strip()
    return urlsplit(url).netloc.removeprefix("www.")


def liens_depuis_reponse(reponse: Any) -> list[LienReservation]:
    """Extrait les liens utilisables de la réponse de POST /api/fares/booking-links.

    Forme attendue : {"itinerary": ..., "booking_options": [{"links": [{"url": ...}]}]}.
    Tout ce qui ne ressemble pas à cette forme est ignoré : on préfère renvoyer
    une liste vide (donc « lien indisponible ») qu'une erreur 500.
    """
    options = reponse.get("booking_options") if isinstance(reponse, dict) else None
    if not isinstance(options, list):
        return []

    trouves: list[LienReservation] = []
    vus: set[str] = set()
    for option in options:
        liens = option.get("links") if isinstance(option, dict) else None
        if not isinstance(liens, list):
            continue
        for lien in liens:
            if not isinstance(lien, dict):
                continue
            url = _normaliser_url(lien.get("url"))
            if url is None or url in vus:
                continue
            vus.add(url)
            trouves.append(LienReservation(url=url, fournisseur=_nom_fournisseur(lien, url)))
    return trouves

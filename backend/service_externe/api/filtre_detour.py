"""Filtre des détours aberrants à l'import Ignav.

Constat (21/12/2026, sur les 14 873 vols en base) : Ignav renvoie des trajets
qu'aucun voyageur ne choisirait, par exemple Paris -> Dakar via Toronto et
Addis-Abeba (54 h), ou Paris -> Londres via Addis-Abeba. Ils ne sont pas
forcément chers : le filtre de prix (filtre_prix.py) ne les détecte donc pas.

Mesure, pour chaque sens (aller, retour) :
  - distance parcourue = somme des distances orthodromiques des segments ;
  - distance directe   = distance orthodromique premier départ -> dernière arrivée ;
  - détour      = distance parcourue / distance directe.

Règle : une offre est écartée si, sur l'aller OU sur le retour,
  détour >= RATIO_DETOUR_MAX  ET  distance parcourue - distance directe >= KM_EN_PLUS_MAX.

Pourquoi deux conditions (mesuré le 21/12/2026) :
  - le ratio seul pénalise les routes courtes : CDG>MUC>BCN fait 2,07 pour
    seulement 918 km de plus, une correspondance banale ;
  - les kilomètres seuls écartent les vraies offres africaines :
    CDG>ADD>DLA (Ethiopian) fait 3 789 km de plus, mais avec un ratio de 1,75 ;
  - avec 2 et 2 500 km : 920 vols écartés sur 14 873 (6,2 %), dont
    CDG>YYZ>ADD>BKO>DSS (5,61), CDG>BEG>LHR (8,99), CDG>CAI>TUN (3,57).
    Aucune route ne se vide.

Les correspondances peu intéressantes mais réelles (ex. CDG>VIE>LHR, +1 962 km)
sont conservées : elles relèvent du classement, pas du nettoyage des données.

Si un aéroport n'a pas de coordonnées, le détour est inconnu : l'offre est
conservée (on ne supprime pas ce qu'on ne sait pas mesurer).

Utilisé par collecte_ignav_2.normaliser().
"""
from math import asin, cos, radians, sin, sqrt

RAYON_TERRE_KM = 6371
RATIO_DETOUR_MAX = 2
KM_EN_PLUS_MAX = 2500


def distance_km(a, b):
    """Distance orthodromique (formule de haversine) entre deux points (latitude, longitude)."""
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * RAYON_TERRE_KM * asin(sqrt(h))


def codes_trajet(trajet):
    """Suite des aéroports d'un sens : départ du 1er segment, puis chaque arrivée."""
    segments = (trajet or {}).get("segments") or []
    if not segments:
        return []
    return [segments[0]["departure_airport"]] + [s["arrival_airport"] for s in segments]


def mesurer_detour(codes, coords):
    """(ratio, km_en_plus) pour une suite d'aéroports, ou None si non mesurable.

    coords : dict code IATA -> (latitude, longitude).
    """
    if len(codes) < 2 or any(c not in coords for c in codes):
        return None
    direct = distance_km(coords[codes[0]], coords[codes[-1]])
    if direct == 0:
        return None
    parcouru = sum(distance_km(coords[a], coords[b]) for a, b in zip(codes, codes[1:]))
    return parcouru / direct, parcouru - direct


def sens_aberrant(mesure, ratio_max=RATIO_DETOUR_MAX, km_max=KM_EN_PLUS_MAX):
    """True si une mesure (ratio, km_en_plus) dépasse les deux seuils."""
    return mesure is not None and mesure[0] >= ratio_max and mesure[1] >= km_max


def detour_aberrant(it, coords):
    """True si l'aller ou le retour est un détour aberrant, False sinon,
    None si un sens n'est pas mesurable et qu'aucun autre n'est aberrant."""
    inconnu = False
    for sens in ("outbound", "inbound"):
        codes = codes_trajet(it.get(sens))
        if not codes:
            continue
        mesure = mesurer_detour(codes, coords)
        if mesure is None:
            inconnu = True
        elif sens_aberrant(mesure):
            return True
    return None if inconnu else False

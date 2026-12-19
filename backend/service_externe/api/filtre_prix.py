"""Filtre des prix aberrants à l'import Ignav (point 8.3.3).

Cas réel : le 29/10/2026, Ignav a renvoyé deux offres CDG-DXB aller-retour
à 74 619 USD en classe économique (statut « verified »), alors que la médiane
des 148 offres du même fichier était de 1 369 USD.

Règle (double condition) : une offre est écartée si son prix dépasse
  - FACTEUR_PRIX_ABERRANT fois la médiane de la même réponse Ignav
    (même route, mêmes dates, même type de trajet),
  - ET le plancher absolu PRIX_PLANCHER_ABERRANT.

Pourquoi deux conditions (mesuré le 18/12/2026 sur les 604 fichiers bruts) :
  - « 5 x médiane » seule écartait 199 offres, dont des prix plausibles
    (ex. 327 USD sur CDG-BRU, où la médiane du fichier est de 37 USD) ;
  - « 10 x médiane ET > 10 000 USD » écarte 35 offres, toutes entre
    22 560 et 74 619 USD, et conserve les offres Air France CDG-DXB à 4 663 USD.

Utilisé par collecte_ignav_2.normaliser() (règle validée le 18/12/2026).
"""
from statistics import median

FACTEUR_PRIX_ABERRANT = 10
PRIX_PLANCHER_ABERRANT = 10_000  # en USD (devise de référence)
MIN_OFFRES_POUR_FILTRER = 3  # en dessous, la médiane n'est pas représentative


def prix_offre(it):
    """Montant de l'offre, ou None s'il est absent."""
    return (it.get("price") or {}).get("amount")


def seuil_aberrant(itineraires, facteur=FACTEUR_PRIX_ABERRANT, plancher=PRIX_PLANCHER_ABERRANT):
    """Prix au-delà duquel une offre est jugée aberrante, ou None si trop peu d'offres."""
    prix = [p for p in map(prix_offre, itineraires) if p is not None]
    if len(prix) < MIN_OFFRES_POUR_FILTRER:
        return None
    return max(facteur * median(prix), plancher)


def est_aberrant(it, seuil):
    """True si l'offre dépasse le seuil (jamais True quand le seuil est None)."""
    prix = prix_offre(it)
    return seuil is not None and prix is not None and prix > seuil

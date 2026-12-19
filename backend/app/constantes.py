# app/constantes.py
"""Constantes partagées sur les prix (point 8 : normalisation et devises).

Une seule devise de référence : tous les calculs de l'approche A (embeddings,
vecteur moyen du catalogue, profils d'interactions) et les recommandations
n'utilisent que les vols dans cette devise. Les vols d'autres devises restent
en base mais ne participent pas aux recommandations (pas de conversion).
"""

DEVISE_REFERENCE = "USD"

# Borne de normalisation du prix (en DEVISE_REFERENCE) : au-delà, la valeur est plafonnée.
# Justification (diagnostic du 18/12/2026, 2 870 vols, tous en USD) :
#   médiane 231 · p90 790 · p95 1 151 · p99 ≈ 3 449 · max 74 619 (aberrant)
#   → 2,09 % des vols plafonnés (> 2 000), dans la zone « raisonnable » (1 à 5 %).
# Monter la borne au p99 (≈ 3 500) écraserait encore plus les 90 % de vols sous 790 USD
# (la médiane passerait de -0,77 à -0,87) : on garde 2 000.
# Si cette valeur change, il faut RECALCULER TOUS les embeddings, pas seulement les manquants.
PRIX_MAX = 2000.0

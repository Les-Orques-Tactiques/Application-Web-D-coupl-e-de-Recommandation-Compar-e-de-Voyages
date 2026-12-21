"""Tests du filtre des détours aberrants à l'import Ignav (parcours réels du 21/12/2026)."""
import unittest

from service_externe.api.filtre_detour import (
    codes_trajet,
    detour_aberrant,
    distance_km,
    mesurer_detour,
)

# Coordonnées relevées dans la table aeroports (OurAirports).
COORDS = {
    "ADD": (8.97789, 38.799301),
    "BCN": (41.2971, 2.07846),
    "BEG": (44.818401, 20.309099),
    "BKO": (12.5335, -7.94994),
    "CAI": (30.111534, 31.396694),
    "CDG": (49.00896, 2.554117),
    "DLA": (4.00608, 9.71948),
    "DSS": (14.670878, -17.072829),
    "LHR": (51.470748, -0.459909),
    "MAD": (40.493407, -3.572249),
    "MUC": (48.353802, 11.7861),
    "TUN": (36.851002, 10.2272),
    "YYZ": (43.675935, -79.629421),
}


def trajet(*codes):
    return {"segments": [{"departure_airport": a, "arrival_airport": b}
           for a, b in zip(codes, codes[1:])]}


def offre(aller, retour=None):
    it = {"outbound": trajet(*aller)}
    if retour:
        it["inbound"] = trajet(*retour)
    return it


class TestFiltreDetour(unittest.TestCase):

    def test_distance_connue(self):
        # CDG-LHR : environ 348 km (valeur de l'analyse en base).
        self.assertAlmostEqual(distance_km(COORDS["CDG"], COORDS["LHR"]), 348, delta=2)

    def test_codes_trajet(self):
        self.assertEqual(codes_trajet(trajet("CDG", "ADD", "DLA")), ["CDG", "ADD", "DLA"])
        self.assertEqual(codes_trajet(None), [])

    def test_vol_direct_conserve(self):
        ratio, km = mesurer_detour(["CDG", "DSS"], COORDS)
        self.assertAlmostEqual(ratio, 1.0)
        self.assertAlmostEqual(km, 0.0)
        self.assertFalse(detour_aberrant(offre(["CDG", "DSS"]), COORDS))

    def test_ecarte_paris_dakar_via_toronto(self):
        # Ethiopian, 54 h : ratio 5,61.
        self.assertTrue(detour_aberrant(offre(["CDG", "YYZ", "ADD", "BKO", "DSS"]), COORDS))

    def test_ecarte_paris_londres_via_addis(self):
        self.assertTrue(detour_aberrant(offre(["CDG", "ADD", "LHR"]), COORDS))

    def test_ecarte_paris_tunis_via_le_caire(self):
        # Ratio 3,57, +3 819 km : écarté de justesse au-dessus de 2 500 km.
        ratio, km = mesurer_detour(["CDG", "CAI", "TUN"], COORDS)
        self.assertGreater(ratio, 3.5)
        self.assertGreater(km, 3700)
        self.assertTrue(detour_aberrant(offre(["CDG", "CAI", "TUN"]), COORDS))

    def test_conserve_douala_via_addis(self):
        # Vraie offre Ethiopian : +3 789 km mais ratio 1,75 < 2.
        ratio, km = mesurer_detour(["CDG", "ADD", "DLA"], COORDS)
        self.assertLess(ratio, 2)
        self.assertGreater(km, 2500)
        self.assertFalse(detour_aberrant(offre(["CDG", "ADD", "DLA"]), COORDS))

    def test_conserve_correspondance_courte(self):
        # CDG>MUC>BCN : ratio 2,07 mais seulement +918 km.
        ratio, km = mesurer_detour(["CDG", "MUC", "BCN"], COORDS)
        self.assertGreaterEqual(ratio, 2)
        self.assertLess(km, 2500)
        self.assertFalse(detour_aberrant(offre(["CDG", "MUC", "BCN"]), COORDS))

    def test_conserve_belgrade_madrid_sous_le_seuil(self):
        # CDG>BEG>MAD : ratio 3,22, +2 364 km -> conservé (niveau 2 : classement).
        self.assertFalse(detour_aberrant(offre(["CDG", "BEG", "MAD"]), COORDS))

    def test_retour_seul_aberrant(self):
        # Aller normal, retour via Toronto : l'offre entière est écartée.
        it = offre(["CDG", "ADD", "DLA"], ["DSS", "BKO", "ADD", "YYZ", "CDG"])
        self.assertTrue(detour_aberrant(it, COORDS))

    def test_coordonnees_manquantes_conserve(self):
        it = offre(["CDG", "XXX", "DSS"])
        self.assertIsNone(detour_aberrant(it, COORDS))

    def test_aberrant_prioritaire_sur_inconnu(self):
        # Retour non mesurable, mais aller aberrant : écarté quand même.
        it = offre(["CDG", "YYZ", "ADD", "BKO", "DSS"], ["DSS", "XXX", "CDG"])
        self.assertTrue(detour_aberrant(it, COORDS))


if __name__ == "__main__":
    unittest.main()

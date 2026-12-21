"""Tests du filtre des prix aberrants à l'import Ignav (point 8.3.3)."""
import unittest

from service_externe.api.filtre_prix import (
    PRIX_PLANCHER_ABERRANT,
    est_aberrant,
    prix_offre,
    seuil_aberrant,
)


def offre(montant):
    return {"price": {"amount": montant, "currency": "USD", "status": "verified"}}


class TestFiltrePrix(unittest.TestCase):

    def test_cas_reel_cdg_dxb(self):
        # Médiane 1 369 : 74 619 écarté, 4 663 (Air France) conservé.
        offres = [offre(p) for p in (1000, 1200, 1369, 4663, 74619)]
        seuil = seuil_aberrant(offres)
        # 10 x médiane = 13 690 ; 8 x min = 8 000 ; plancher 10 000 -> seuil 10 000.
        self.assertEqual(seuil, PRIX_PLANCHER_ABERRANT)
        self.assertTrue(est_aberrant(offre(74619), seuil))
        self.assertFalse(est_aberrant(offre(4663), seuil))

    def test_plancher_route_bon_marche(self):
        # Médiane 37 -> 10 x 37 = 370, mais le plancher de 10 000 s'applique.
        offres = [offre(p) for p in (30, 37, 45, 327)]
        seuil = seuil_aberrant(offres)
        self.assertEqual(seuil, PRIX_PLANCHER_ABERRANT)
        self.assertFalse(est_aberrant(offre(327), seuil))
        self.assertFalse(est_aberrant(offre(10000), seuil))  # strictement supérieur
        self.assertTrue(est_aberrant(offre(10000.01), seuil))

    def test_trop_peu_offres_pas_de_filtre(self):
        seuil = seuil_aberrant([offre(200), offre(90000)])
        self.assertIsNone(seuil)
        self.assertFalse(est_aberrant(offre(90000), seuil))

    def test_prix_absent(self):
        self.assertIsNone(prix_offre({}))
        self.assertIsNone(prix_offre({"price": None}))
        seuil = seuil_aberrant([offre(100), offre(200), offre(300), {}])
        self.assertFalse(est_aberrant({}, seuil))

    def test_cas_reel_dla_cdg_mediane_gonflee(self):
        # Réponse du 17/12/2026 : 27 offres de 744 à 1 866 USD + 9 offres United à 14 273.
        # Médiane 1 470 -> 10 x médiane = 14 700 aurait conservé les 9 offres ;
        # 8 x 744 = 5 952 < plancher -> seuil 10 000 : elles sont écartées.
        normaux = [744, 873, 873, 873, 873, 898, 966, 989, 989, 1046, 1359, 1370, 1404, 1422,
                    1447, 1470, 1470, 1470, 1470, 1475, 1551, 1551, 1551, 1551, 1551, 1735, 1866]
        offres = [offre(p) for p in normaux + [14273] * 9]
        seuil = seuil_aberrant(offres)
        self.assertEqual(seuil, PRIX_PLANCHER_ABERRANT)
        self.assertTrue(est_aberrant(offre(14273), seuil))
        self.assertFalse(any(est_aberrant(offre(p), seuil) for p in normaux))

    def test_min_ne_descend_pas_sous_le_plancher(self):
        # Un prix minimal anormalement bas ne doit pas faire écarter des vols normaux.
        seuil = seuil_aberrant([offre(p) for p in (5, 900, 1000, 1100, 4000)])
        self.assertEqual(seuil, PRIX_PLANCHER_ABERRANT)
        self.assertFalse(est_aberrant(offre(4000), seuil))

if __name__ == "__main__":
    unittest.main()

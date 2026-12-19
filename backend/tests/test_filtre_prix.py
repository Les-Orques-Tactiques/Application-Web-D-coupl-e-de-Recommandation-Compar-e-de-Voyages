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
        # Médiane 1 369 -> seuil 13 690 : 74 619 écarté, 4 663 (Air France) conservé.
        offres = [offre(p) for p in (1000, 1200, 1369, 4663, 74619)]
        seuil = seuil_aberrant(offres)
        self.assertEqual(seuil, 13690)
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


if __name__ == "__main__":
    unittest.main()

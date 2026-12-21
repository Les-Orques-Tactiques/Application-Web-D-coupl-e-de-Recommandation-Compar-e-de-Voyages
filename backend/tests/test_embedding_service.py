"""Tests des lots d'embeddings sans accès à PostgreSQL."""
import math
import unittest
from datetime import time
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from app.models.vol.VolDAO import VolDAO
from app.models.vol.VolInterface import VolInterface
from app.services.EmbeddingService import EmbeddingService, vecteur_vol


def vol_simple(heure=time(6)):
    return SimpleNamespace(
        id=uuid4(), prix=500.0, duree_aller_min=360, escales_aller=0,
        heure_depart_aller=heure, aller_retour=False,
    )


class TestEmbeddingService(unittest.TestCase):
    def setUp(self):
        self.dao = Mock(spec=VolInterface)
        self.service = EmbeddingService(self.dao)

    def test_aucun_vol(self):
        self.dao.lister_sans_embedding.return_value = []
        self.assertEqual(self.service.calculer_en_attente(), 0)
        self.dao.ecrire_embeddings.assert_not_called()

    def test_lots(self):
        for tailles in ([500], [1000, 1000, 1000, 500]):
            with self.subTest(tailles=tailles):
                self.dao.reset_mock()
                lots = [[vol_simple() for _ in range(n)] for n in tailles]
                self.dao.lister_sans_embedding.side_effect = [*lots, []]
                self.dao.ecrire_embeddings.side_effect = len
                self.assertEqual(self.service.calculer_en_attente(), sum(tailles))
                appels = self.dao.ecrire_embeddings.call_args_list
                self.assertEqual([len(a.args[0]) for a in appels], tailles)

    def test_ecriture_partielle(self):
        self.dao.lister_sans_embedding.side_effect = [[vol_simple(), vol_simple()], []]
        self.dao.ecrire_embeddings.return_value = 1
        self.assertEqual(self.service.calculer_en_attente(), 1)

    def test_absence_de_progression(self):
        self.dao.lister_sans_embedding.side_effect = [[vol_simple()], []]
        self.dao.ecrire_embeddings.return_value = 0
        with self.assertRaisesRegex(RuntimeError, 'Aucun embedding'):
            self.service.calculer_en_attente()
        self.dao.lister_sans_embedding.assert_called_once_with(1000)

    def test_taille_invalide(self):
        for taille in (0, -1):
            with self.subTest(taille=taille), self.assertRaises(ValueError):
                self.service.calculer_en_attente(taille)
        self.dao.lister_sans_embedding.assert_not_called()

    def test_aller_simple(self):
        # 6 h = quart de tour : sin = 1, cos = 0
        attendu = [-0.5, -0.5, -0.5, -1, -1, 1.0, 0.0]
        obtenu = vecteur_vol(vol_simple())
        self.assertEqual(len(obtenu), 7)
        for a, o in zip(attendu, obtenu):
            self.assertAlmostEqual(a, o)

    def test_heure_inconnue(self):
        self.assertEqual(vecteur_vol(vol_simple(None))[-2:], [0.0, 0.0])

    def test_heure_cyclique(self):
        """23 h 50 et 0 h 10 sont proches ; 0 h 10 et 12 h 10 sont opposées."""
        def heure(h, m):
            return vecteur_vol(vol_simple(time(h, m)))[-2:]

        self.assertLess(math.dist(heure(23, 50), heure(0, 10)), 0.1)
        self.assertAlmostEqual(math.dist(heure(0, 10), heure(12, 10)), 2.0)


class TestVolDAO(unittest.TestCase):
    @patch('app.models.vol.VolDAO.get_db_cursor')
    def test_compte_uniquement_les_lignes_modifiees(self, get_cursor):
        cursor = get_cursor.return_value.__enter__.return_value
        cursor.rowcount = 1
        embeddings = {uuid4(): [0.0] * 7 for _ in range(2)}
        self.assertEqual(VolDAO().ecrire_embeddings(embeddings), 1)
        sql, params = cursor.executemany.call_args.args
        self.assertIn('AND embedding IS NULL', sql)
        self.assertEqual(len(params), 2)

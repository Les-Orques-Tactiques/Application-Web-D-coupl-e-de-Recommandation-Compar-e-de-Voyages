"""Tests de la réservation : extraction des liens et logique du service.

Aucun accès réseau ni base : le DAO, le fournisseur Ignav et le DAO utilisateur
sont remplacés par de faux objets.
Lancer depuis backend/ :  python -m unittest discover -s tests -v
"""
import unittest
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from app.models.reservation.Reservation import InfosReservation, liens_depuis_reponse
from app.services.ReservationService import ReservationService
from app.utils.exceptions import (
    LienReservationIndisponibleError,
    ServiceExterneError,
    VolIntrouvableError,
)

MAINTENANT = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
DEMAIN = date(2026, 12, 15)
HIER = date(2026, 12, 13)

REPONSE_OK = {
    "itinerary": {},
    "booking_options": [
        {"links": [{"url": "https://www.condor.com/reservation/abc", "provider": "Condor"}]},
    ],
}


class FauxReservationDAO:
    def __init__(self, infos):
        self.infos = infos
        self.ecritures = []
        self.journal = []

    def lire(self, vol_id):
        return self.infos

    def ecrire_liens(self, vol_id, reponse):
        self.ecritures.append((vol_id, reponse))

    def journaliser(self, utilisateur_id, vol_id):
        self.journal.append((utilisateur_id, vol_id))
        return True


class FauxFournisseur:
    def __init__(self, reponse=None, erreur=None):
        self.reponse = reponse
        self.erreur = erreur
        self.appels = []

    def obtenir_liens(self, ignav_id):
        self.appels.append(ignav_id)
        if self.erreur is not None:
            raise self.erreur
        return self.reponse


class FauxUtilisateurDAO:
    def __init__(self, personnalisation=True):
        self.personnalisation = personnalisation

    def find_consentements(self, utilisateur_id):
        return {
            "politique": True,
            "personnalisation": self.personnalisation,
            "localisation": False,
        }


def infos(**champs):
    base = dict(vol_id=uuid4(), date_depart=DEMAIN, ignav_id="abc123")
    base.update(champs)
    return InfosReservation(**base)


def creer(infos_vol, fournisseur, personnalisation=True):
    dao = FauxReservationDAO(infos_vol)
    service = ReservationService(
        reservation_dao=dao,
        fournisseur=fournisseur,
        utilisateur_dao=FauxUtilisateurDAO(personnalisation),
        maintenant=lambda: MAINTENANT,
    )
    return service, dao


class TestLiensDepuisReponse(unittest.TestCase):

    def test_extrait_url_et_fournisseur(self):
        liens = liens_depuis_reponse(REPONSE_OK)
        self.assertEqual(len(liens), 1)
        self.assertEqual(liens[0].url, "https://www.condor.com/reservation/abc")
        self.assertEqual(liens[0].fournisseur, "Condor")

    def test_ajoute_https_quand_le_schema_manque(self):
        reponse = {"booking_options": [{"links": [{"url": "aa.com/booking/x"}]}]}
        liens = liens_depuis_reponse(reponse)
        self.assertEqual(liens[0].url, "https://aa.com/booking/x")
        self.assertEqual(liens[0].fournisseur, "aa.com")

    def test_ignore_les_schemas_dangereux(self):
        reponse = {
            "booking_options": [
                {"links": [
                    {"url": "javascript:alert(1)"},
                    {"url": "data:text/html;base64,AAAA"},
                    {"url": "ftp://exemple.com/x"},
                ]},
            ],
        }
        self.assertEqual(liens_depuis_reponse(reponse), [])

    def test_supprime_les_doublons(self):
        lien = {"url": "https://exemple.com/a"}
        reponse = {"booking_options": [{"links": [lien, lien]}, {"links": [lien]}]}
        self.assertEqual(len(liens_depuis_reponse(reponse)), 1)

    def test_reponses_mal_formees(self):
        mauvaises = (None, [], "texte", {}, {"booking_options": None}, {"booking_options": [None, 3, {"links": "non"}]})
        for reponse in mauvaises:
            self.assertEqual(liens_depuis_reponse(reponse), [], msg=repr(reponse))


class TestReservationService(unittest.TestCase):

    def test_liens_en_cache_recents_sans_appel(self):
        obtenus = MAINTENANT - timedelta(hours=2)
        vol = infos(liens_reservation=REPONSE_OK, liens_obtenus_le=obtenus)
        fournisseur = FauxFournisseur(reponse=REPONSE_OK)
        service, dao = creer(vol, fournisseur)

        resultat = service.obtenir_liens(uuid4(), vol.vol_id)

        self.assertEqual(fournisseur.appels, [])
        self.assertEqual(dao.ecritures, [])
        self.assertEqual(resultat.liens[0].fournisseur, "Condor")

    def test_cache_perime_rappelle_le_fournisseur(self):
        obtenus = MAINTENANT - timedelta(hours=25)
        vol = infos(liens_reservation=REPONSE_OK, liens_obtenus_le=obtenus)
        fournisseur = FauxFournisseur(reponse=REPONSE_OK)
        service, dao = creer(vol, fournisseur)

        service.obtenir_liens(uuid4(), vol.vol_id)

        self.assertEqual(fournisseur.appels, ["abc123"])
        self.assertEqual(len(dao.ecritures), 1)

    def test_sans_cache_appelle_et_enregistre(self):
        vol = infos()
        fournisseur = FauxFournisseur(reponse=REPONSE_OK)
        service, dao = creer(vol, fournisseur)

        resultat = service.obtenir_liens(uuid4(), vol.vol_id)

        self.assertEqual(fournisseur.appels, ["abc123"])
        self.assertEqual(dao.ecritures, [(vol.vol_id, REPONSE_OK)])
        self.assertEqual(resultat.obtenus_le, MAINTENANT)

    def test_reponse_sans_lien_exploitable(self):
        vol = infos()
        fournisseur = FauxFournisseur(reponse={"booking_options": []})
        service, dao = creer(vol, fournisseur)

        with self.assertRaises(LienReservationIndisponibleError):
            service.obtenir_liens(uuid4(), vol.vol_id)
        self.assertEqual(dao.ecritures, [])  # rien d'enregistré : on pourra retenter

    def test_vol_sans_ignav_id(self):
        vol = infos(ignav_id=None)
        fournisseur = FauxFournisseur(reponse=REPONSE_OK)
        service, _ = creer(vol, fournisseur)

        with self.assertRaises(LienReservationIndisponibleError):
            service.obtenir_liens(uuid4(), vol.vol_id)
        self.assertEqual(fournisseur.appels, [])

    def test_vol_deja_parti(self):
        vol = infos(date_depart=HIER)
        fournisseur = FauxFournisseur(reponse=REPONSE_OK)
        service, _ = creer(vol, fournisseur)

        with self.assertRaises(VolIntrouvableError):
            service.obtenir_liens(uuid4(), vol.vol_id)
        self.assertEqual(fournisseur.appels, [])

    def test_vol_du_jour_reste_reservable(self):
        vol = infos(date_depart=MAINTENANT.date())
        service, _ = creer(vol, FauxFournisseur(reponse=REPONSE_OK))

        resultat = service.obtenir_liens(uuid4(), vol.vol_id)
        self.assertEqual(len(resultat.liens), 1)

    def test_vol_inconnu(self):
        service, _ = creer(None, FauxFournisseur(reponse=REPONSE_OK))

        with self.assertRaises(VolIntrouvableError):
            service.obtenir_liens(uuid4(), uuid4())

    def test_panne_du_fournisseur(self):
        vol = infos()
        fournisseur = FauxFournisseur(erreur=ServiceExterneError("panne"))
        service, dao = creer(vol, fournisseur)

        with self.assertRaises(ServiceExterneError):
            service.obtenir_liens(uuid4(), vol.vol_id)
        self.assertEqual(dao.ecritures, [])
        self.assertEqual(dao.journal, [])

    def test_clic_journalise_avec_consentement(self):
        vol = infos()
        service, dao = creer(vol, FauxFournisseur(reponse=REPONSE_OK), personnalisation=True)
        utilisateur = uuid4()

        service.obtenir_liens(utilisateur, vol.vol_id)

        self.assertEqual(dao.journal, [(utilisateur, vol.vol_id)])

    def test_clic_non_journalise_sans_consentement(self):
        vol = infos()
        service, dao = creer(vol, FauxFournisseur(reponse=REPONSE_OK), personnalisation=False)

        service.obtenir_liens(uuid4(), vol.vol_id)

        self.assertEqual(dao.journal, [])


if __name__ == "__main__":
    unittest.main()

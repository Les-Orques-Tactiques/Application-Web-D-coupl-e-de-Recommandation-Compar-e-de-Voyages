"""Collecte automatique trimestrielle des vols Ignav.

Le module collecte une période complète avant de toucher à la table ``vols``.
Si une seule requête échoue après les tentatives configurées, la base actuelle
reste inchangée.

Usage :
    python -m service_externe.api.collecte_trimestrielle --dry-run
    python -m service_externe.api.collecte_trimestrielle

Variables d'environnement optionnelles :
    COLLECTE_JOURS=90                 durée de la période collectée
    COLLECTE_MAX_TENTATIVES=4         nombre de tentatives d'une collecte complète
    COLLECTE_DEBUT=YYYY-MM-DD         date de début forcée, réservé aux tests
    COLLECTE_ROUTES=CDG-DSS,DSS-CDG   routes séparées par des virgules
    COLLECTE_QUOTA_IGNAV=1000         quota Ignav disponible par collecte
    COLLECTE_MARGE_SECURITE=100       requêtes réservées comme marge de sécurité
    COLLECTE_BUDGET_REQUETES=900      budget maximal effectif par collecte
    COLLECTE_MAX_ITINERAIRES=1        itinéraires conservés par réponse, triés par prix
    COLLECTE_NOTIFICATION_EMAIL      destinataire des alertes, sinon NOTIFY_EMAIL

La clé IGNAV_API_KEY est lue depuis la configuration existante et n'est jamais
écrite dans les logs ni envoyée dans une notification.
"""

from __future__ import annotations

import argparse
import logging
import os
import smtplib
import ssl
import sys
import time
from dataclasses import dataclass
from datetime import date, timedelta
from email.mime.text import MIMEText
from typing import Any

from app.models.reservation.Reservation import liens_depuis_reponse
from app.settings import settings
from service_externe.api import collecte_ignav_2 as ignav
from service_externe.api.ignav_client import IgnavClient

LOG = logging.getLogger("collecte_trimestrielle")
JOURS_PAR_DEFAUT = 90
TENTATIVES_PAR_DEFAUT = 4
DELAI_ENTRE_TENTATIVES = 60
QUOTA_IGNAV_PAR_DEFAUT = 1000
MARGE_SECURITE_PAR_DEFAUT = 100
BUDGET_REQUETES_PAR_DEFAUT = QUOTA_IGNAV_PAR_DEFAUT - MARGE_SECURITE_PAR_DEFAUT


@dataclass(frozen=True)
class Periode:
    debut: date
    fin: date


class CollecteIncompleteError(RuntimeError):
    """La collecte n'est pas complète : la base ne doit pas être remplacée."""


@dataclass
class BudgetRequetes:
    """Compteur partagé entre la collecte et ses éventuelles tentatives."""

    maximum: int
    utilise: int = 0

    def reserver(self) -> int:
        if self.utilise >= self.maximum:
            raise CollecteIncompleteError(
                f"Budget Ignav atteint : {self.maximum} requêtes maximum"
            )
        self.utilise += 1
        return self.utilise


def configurer_logs() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [collecte-trimestrielle] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def lire_entier(nom: str, defaut: int, minimum: int = 1) -> int:
    valeur = os.getenv(nom, str(defaut))
    try:
        resultat = int(valeur)
    except ValueError as exc:
        raise ValueError(f"{nom} doit être un entier") from exc
    if resultat < minimum:
        raise ValueError(f"{nom} doit être supérieur ou égal à {minimum}")
    return resultat


def construire_periode(debut: date, jours: int = JOURS_PAR_DEFAUT) -> Periode:
    return Periode(debut, debut + timedelta(days=jours - 1))


def lire_routes(connexion) -> list[tuple[str, str]]:
    """Retourne uniquement les routes déjà présentes dans la table ``vols``."""
    brut = os.getenv("COLLECTE_ROUTES", "").strip()
    with connexion.cursor() as cur:
        if brut:
            routes: list[tuple[str, str]] = []
            for element in brut.split(","):
                morceaux = element.strip().upper().split("-")
                if len(morceaux) != 2 or any(len(code) != 3 for code in morceaux):
                    raise ValueError(f"Route invalide dans COLLECTE_ROUTES : {element!r}")
                origine, destination = morceaux
                cur.execute(
                    """SELECT 1 FROM vols
                       WHERE origine = %s AND destination = %s
                       LIMIT 1""",
                    (origine, destination),
                )
                if cur.fetchone():
                    routes.append((origine, destination))
            if not routes:
                raise ValueError("Aucune route de COLLECTE_ROUTES n'existe dans vols")
            return routes

        cur.execute(
            """SELECT DISTINCT origine, destination
               FROM vols
               WHERE origine <> destination
               ORDER BY origine, destination"""
        )
        return [(row[0], row[1]) for row in cur.fetchall()]


def prochaine_collecte(connexion, jours: int = JOURS_PAR_DEFAUT) -> tuple[date, Periode, list[tuple[str, str]]]:
    """Calcule la période suivant immédiatement la dernière période en base."""
    with connexion.cursor() as cur:
        cur.execute("SELECT MAX(date_depart) FROM vols;")
        dernier_depart = cur.fetchone()[0]
    if dernier_depart is None:
        raise CollecteIncompleteError("Impossible de planifier : la table vols est vide")
    debut = dernier_depart + timedelta(days=1)
    periode = construire_periode(debut, jours)
    declenchement = dernier_depart - timedelta(days=1)
    return declenchement, periode, lire_routes(connexion)


def dates_depart(periode: Periode) -> list[date]:
    """Retourne les dates à collecter, réparties sur la période selon le budget."""
    return [
        periode.debut + timedelta(days=decalage)
        for decalage in range((periode.fin - periode.debut).days + 1)
    ]


def limiter_itineraires(donnees: dict[str, Any], maximum: int) -> None:
    """Conserve les itinéraires les moins chers avant de demander leurs liens."""
    itineraires = donnees.get("itineraries")
    if not isinstance(itineraires, list) or len(itineraires) <= maximum:
        return

    def prix(itineraire: Any) -> float:
        if not isinstance(itineraire, dict):
            return float("inf")
        valeur = (itineraire.get("price") or {}).get("amount")
        try:
            return float(valeur)
        except (TypeError, ValueError):
            return float("inf")

    donnees["itineraries"] = sorted(itineraires, key=prix)[:maximum]


def nombre_recherches(periode: Periode, routes: list[tuple[str, str]]) -> int:
    return len(dates_depart(periode)) * len(routes) * (1 + len(ignav.DUREES_SEJOUR))


def dates_adaptees_au_budget(
    periode: Periode,
    routes: list[tuple[str, str]],
    budget_requetes: int,
    itineraires_par_recherche: int,
) -> list[date]:
    """Sélectionne des dates régulières dont les recherches tiennent dans le budget."""
    toutes = dates_depart(periode)
    recherches_par_date = len(routes) * (1 + len(ignav.DUREES_SEJOUR))
    cout_par_date = recherches_par_date * (1 + itineraires_par_recherche)
    if recherches_par_date <= 0:
        raise CollecteIncompleteError("Aucune route disponible pour la collecte")
    nombre_dates = min(len(toutes), budget_requetes // cout_par_date)
    if nombre_dates < 1:
        raise CollecteIncompleteError(
            f"Budget insuffisant : une date nécessite environ {cout_par_date} requêtes"
        )
    if nombre_dates == len(toutes):
        return toutes
    pas = (len(toutes) - 1) / (nombre_dates - 1) if nombre_dates > 1 else 0
    selection = [toutes[round(index * pas)] for index in range(nombre_dates)]
    return list(dict.fromkeys(selection))


def extraire_itineraires_uniques(reponses: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Retourne les itinéraires avec un ignav_id, sans doublon."""
    uniques: dict[str, dict[str, Any]] = {}
    for _, donnees in reponses:
        for itineraire in donnees.get("itineraries", []):
            if not isinstance(itineraire, dict):
                continue
            ignav_id = itineraire.get("ignav_id")
            if isinstance(ignav_id, str) and ignav_id.strip():
                uniques.setdefault(ignav_id, itineraire)
    return list(uniques.values())


def nombre_requetes(
    periode: Periode,
    routes: list[tuple[str, str]],
    itineraire_estime: int = 0,
) -> int:
    """Inclut les recherches et les appels booking-links estimés."""
    return nombre_recherches(periode, routes) + itineraire_estime


def lire_budget_requetes() -> tuple[int, int, int]:
    quota = lire_entier("COLLECTE_QUOTA_IGNAV", QUOTA_IGNAV_PAR_DEFAUT)
    marge = lire_entier("COLLECTE_MARGE_SECURITE", MARGE_SECURITE_PAR_DEFAUT, minimum=0)
    budget_configure = lire_entier(
        "COLLECTE_BUDGET_REQUETES",
        BUDGET_REQUETES_PAR_DEFAUT,
    )
    budget_autorise = min(quota - marge, BUDGET_REQUETES_PAR_DEFAUT)
    if budget_configure > budget_autorise:
        raise ValueError(
            "COLLECTE_BUDGET_REQUETES ne peut pas dépasser le plafond strict de "
            f"{budget_autorise} requêtes"
        )
    return quota, marge, budget_configure


def afficher_plan(
    periode: Periode,
    routes: list[tuple[str, str]],
    budget_requetes: int,
    maximum_itineraires: int,
) -> None:
    dates_planifiees = dates_adaptees_au_budget(
        periode,
        routes,
        budget_requetes,
        maximum_itineraires,
    )
    recherches_estimees = len(dates_planifiees) * len(routes) * (1 + len(ignav.DUREES_SEJOUR))
    LOG.info(
        "Recherches de vols estimées : %d ; les appels booking-links seront comptés "
        "sur les itinéraires réellement retournés",
        recherches_estimees,
    )
    estimees = recherches_estimees + (recherches_estimees * maximum_itineraires)
    LOG.info(
        "Période prévue : %s → %s (%d jours), %d route(s), %d requêtes estimées",
        periode.debut,
        periode.fin,
        len(dates_planifiees),
        len(routes),
        estimees,
    )
    LOG.info("Types : aller simple + aller-retour ; retours : %s jours", ignav.DUREES_SEJOUR)
    LOG.info("Budget maximal de la collecte : %d requêtes Ignav", budget_requetes)
    if estimees > budget_requetes:
        raise CollecteIncompleteError(
            f"Collecte refusée : {estimees} requêtes prévues, "
            f"budget maximal autorisé {budget_requetes}"
        )


def collecter_reponses(
    periode: Periode,
    routes: list[tuple[str, str]],
    budget: BudgetRequetes,
    dates_a_collecter: list[date],
    maximum_itineraires: int,
) -> list[tuple[str, dict[str, Any]]]:
    """Collecte toutes les réponses sans modifier ``vols``.

    Les fichiers JSON bruts sont sauvegardés immédiatement comme sauvegarde,
    mais l'insertion PostgreSQL est volontairement différée.
    """
    reponses: list[tuple[str, dict[str, Any]]] = []
    numero = 0
    client_liens = IgnavClient()
    liens_par_ignav_id: dict[str, dict[str, Any]] = {}

    for depart in dates_a_collecter:
        for origine, destination in routes:
            for type_req in ignav.TYPES:
                durees = [None] if type_req == "aller_simple" else ignav.DUREES_SEJOUR
                for duree in durees:
                    retour = depart + timedelta(days=duree) if duree is not None else None
                    corps: dict[str, str] = {
                        "origin": origine,
                        "destination": destination,
                        "departure_date": depart.isoformat(),
                    }
                    if type_req == "aller_simple":
                        chemin = "/api/fares/one-way"
                    else:
                        chemin = "/api/fares/round-trip"
                        corps["return_date"] = retour.isoformat()  # type: ignore[union-attr]

                    numero += 1
                    LOG.info(
                        "Requête de recherche %d/%d : %s→%s %s départ=%s retour=%s",
                        numero,
                        nombre_recherches(periode, routes),
                        origine,
                        destination,
                        type_req,
                        depart,
                        retour or "-",
                    )
                    donnees = ignav.appeler_api(
                        chemin,
                        corps,
                        avant_requete=budget.reserver,
                    )
                    if not isinstance(donnees, dict) or not isinstance(donnees.get("itineraries"), list):
                        raise CollecteIncompleteError(
                            f"Réponse Ignav invalide pour {origine}-{destination} le {depart}"
                        )
                    limiter_itineraires(donnees, maximum_itineraires)
                    ignav.sauver_json(type_req, donnees)
                    reponses.append((type_req, donnees))

    itineraires = extraire_itineraires_uniques(reponses)
    LOG.info(
        "%d itinéraire(s) unique(s) avec ignav_id trouvé(s) ; récupération des liens de redirection",
        len(itineraires),
    )
    for index, itineraire in enumerate(itineraires, start=1):
        ignav_id = itineraire["ignav_id"]
        LOG.info(
            "Booking-links %d/%d pour l'itinéraire %s",
            index,
            len(itineraires),
            ignav_id,
        )
        reponse_liens = client_liens.obtenir_liens(
            ignav_id,
            avant_requete=budget.reserver,
        )
        if not liens_depuis_reponse(reponse_liens):
            raise CollecteIncompleteError(
                f"Aucun lien de redirection valide pour l'itinéraire {ignav_id}"
            )
        liens_par_ignav_id[ignav_id] = reponse_liens

    reponses_avec_liens: list[tuple[str, dict[str, Any]]] = []
    for type_req, donnees in reponses:
        itineraires_avec_liens = []
        for itineraire in donnees.get("itineraries", []):
            if not isinstance(itineraire, dict):
                continue
            ignav_id = itineraire.get("ignav_id")
            liens = liens_par_ignav_id.get(ignav_id) if isinstance(ignav_id, str) else None
            if liens is None:
                continue
            itineraire["booking_links"] = liens
            itineraires_avec_liens.append(itineraire)
        donnees["itineraries"] = itineraires_avec_liens
        reponses_avec_liens.append((type_req, donnees))

    reponses = reponses_avec_liens

    attendu = len(dates_a_collecter) * len(routes) * (1 + len(ignav.DUREES_SEJOUR))
    if len(reponses) != attendu:
        raise CollecteIncompleteError(
            f"Collecte incomplète : {len(reponses)}/{attendu} réponses reçues"
        )
    return reponses


def remplacer_periode(
    periode: Periode,
    dates_a_collecter: list[date],
    reponses: list[tuple[str, dict[str, Any]]],
) -> tuple[int, int]:
    """Remplace la période dans une transaction PostgreSQL unique."""
    if not reponses:
        raise CollecteIncompleteError("La collecte n'a renvoyé aucune réponse")

    conn = ignav.psycopg2.connect(ignav.DATABASE_URL)
    nouveaux = 0
    mis_a_jour = 0
    try:
        with conn:
            with conn.cursor() as cur:
                # Les relations liées à vols utilisent ON DELETE CASCADE dans le schéma.
                # La suppression reste limitée à la nouvelle période.
                cur.execute(
                    "DELETE FROM vols WHERE date_depart = ANY(%s);",
                    (dates_a_collecter,),
                )
                supprimes = cur.rowcount
                LOG.info("%d ancien(s) vol(s) supprimé(s) dans la période", supprimes)

                for type_req, donnees in reponses:
                    ingestion_id = ignav.stocker_brut(cur, type_req, donnees)
                    n, m = ignav.normaliser(cur, ingestion_id, donnees)
                    for itineraire in donnees.get("itineraries", []):
                        ignav_id = itineraire.get("ignav_id")
                        reponse_liens = itineraire.get("booking_links")
                        if not isinstance(ignav_id, str) or not isinstance(reponse_liens, dict):
                            raise CollecteIncompleteError(
                                "Itinéraire normalisé sans identifiant ou sans réponse booking-links"
                            )
                        cur.execute(
                            """
                            UPDATE vols
                            SET liens_reservation = %s,
                                liens_obtenus_le = NOW()
                            WHERE ingestion_id = %s AND ignav_id = %s
                            """,
                            (ignav.Json(reponse_liens), ingestion_id, ignav_id),
                        )
                        if cur.rowcount != 1:
                            raise CollecteIncompleteError(
                                f"Impossible d'associer le lien au vol {ignav_id}"
                            )
                    cur.execute(
                        "UPDATE ingestions_brutes SET traite = TRUE WHERE id = %s",
                        (ingestion_id,),
                    )
                    nouveaux += n
                    mis_a_jour += m
    except Exception:
        LOG.exception("Remplacement annulé : la transaction PostgreSQL a été rollback")
        raise
    finally:
        conn.close()

    return nouveaux, mis_a_jour


def envoyer_notification_echec(erreur: Exception, periode: Periode) -> None:
    destinataire = (
        os.getenv("COLLECTE_NOTIFICATION_EMAIL")
        or settings.notify_email
    )
    if not destinataire:
        LOG.error("Aucun destinataire configuré : notification email non envoyée")
        return
    if not settings.smtp_user or not settings.smtp_password:
        LOG.error("SMTP non configuré : notification email non envoyée")
        return

    sujet = "[Orca Flight] Échec de la collecte trimestrielle"
    corps = (
        "La collecte automatique des vols a échoué.\n\n"
        f"Période : {periode.debut} → {periode.fin}\n"
        f"Erreur : {str(erreur)[:1000]}\n\n"
        "La base PostgreSQL n'a pas été remplacée."
    )
    message = MIMEText(corps, "plain", "utf-8")
    message["Subject"] = sujet
    message["From"] = settings.smtp_user
    message["To"] = destinataire

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.sendmail(settings.smtp_user, [destinataire], message.as_string())
        LOG.info("Notification email envoyée à %s", destinataire)
    except Exception:
        LOG.exception("Impossible d'envoyer la notification email")


def executer(dry_run: bool = False) -> None:
    jours = lire_entier("COLLECTE_JOURS", JOURS_PAR_DEFAUT)
    tentatives = lire_entier("COLLECTE_MAX_TENTATIVES", TENTATIVES_PAR_DEFAUT)
    _, _, budget_maximal = lire_budget_requetes()
    maximum_itineraires = lire_entier("COLLECTE_MAX_ITINERAIRES", 1)
    connexion_planification = ignav.psycopg2.connect(ignav.DATABASE_URL)
    try:
        debut_force = os.getenv("COLLECTE_DEBUT")
        if debut_force:
            debut = date.fromisoformat(debut_force)
            periode = construire_periode(debut, jours)
            routes = lire_routes(connexion_planification)
        else:
            _, periode, routes = prochaine_collecte(connexion_planification, jours)
        afficher_plan(periode, routes, budget_maximal, maximum_itineraires)
    finally:
        connexion_planification.close()

    if dry_run:
        LOG.info("Mode dry-run : aucune requête Ignav et aucune modification PostgreSQL")
        return

    derniere_erreur: Exception | None = None
    budget = BudgetRequetes(maximum=budget_maximal)
    for essai in range(1, tentatives + 1):
        try:
            LOG.info("Début de la collecte complète, tentative %d/%d", essai, tentatives)
            dates_planifiees = dates_adaptees_au_budget(
                periode,
                routes,
                budget_maximal,
                maximum_itineraires,
            )
            reponses = collecter_reponses(
                periode,
                routes,
                budget,
                dates_planifiees,
                maximum_itineraires,
            )
            nouveaux, mis_a_jour = remplacer_periode(periode, dates_planifiees, reponses)
            LOG.info(
                "Collecte terminée : %d réponses, %d vols insérés, %d mis à jour",
                len(reponses),
                nouveaux,
                mis_a_jour,
            )
            return
        except Exception as erreur:
            derniere_erreur = erreur
            LOG.exception("Échec de la tentative %d/%d", essai, tentatives)
            if essai < tentatives:
                time.sleep(DELAI_ENTRE_TENTATIVES)

    assert derniere_erreur is not None
    envoyer_notification_echec(derniere_erreur, periode)
    raise CollecteIncompleteError(
        f"Collecte échouée après {tentatives} tentatives ; base conservée"
    ) from derniere_erreur


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="affiche le plan sans appeler Ignav")
    args = parser.parse_args()
    configurer_logs()
    try:
        if not ignav.DATABASE_URL:
            raise RuntimeError("DATABASE_URL non configurée")
        if not args.dry_run and not ignav.API_KEY:
            raise RuntimeError("IGNAV_API_KEY non configurée")
        executer(dry_run=args.dry_run)
        return 0
    except Exception as erreur:
        LOG.exception("Collecte trimestrielle interrompue : %s", erreur)
        return 1


if __name__ == "__main__":
    sys.exit(main())

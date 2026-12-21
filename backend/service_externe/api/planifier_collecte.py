"""Planificateur autonome de la collecte basée sur la dernière date en base.

Le planificateur lit régulièrement ``MAX(vols.date_depart)``. Il lance une
collecte deux jours avant cette dernière date, afin que la nouvelle période soit
prête à partir du lendemain de la période actuelle.

Exemple :
    dernière date en base : 2027-03-20
    déclenchement         : 2027-03-19
    nouvelle période      : 2027-03-21 → 2027-06-18 (90 jours inclusifs)
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from datetime import date, datetime, time as heure, timedelta
from zoneinfo import ZoneInfo

import psycopg2

from app.settings import settings
from service_externe.api.collecte_trimestrielle import lire_entier

LOG = logging.getLogger("planifier_collecte")
PARIS = ZoneInfo("Europe/Paris")
DELAI_VERIFICATION_SECONDES = 300
DELAI_REESSAI_JOURS = 1


def configurer_logs() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [planificateur] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def lire_derniere_date() -> date | None:
    connexion = psycopg2.connect(settings.dsn)
    try:
        with connexion.cursor() as cur:
            cur.execute("SELECT MAX(date_depart) FROM vols;")
            resultat = cur.fetchone()[0]
            return resultat
    finally:
        connexion.close()


def calculer_declenchement(derniere_date: date, jours: int) -> tuple[datetime, date]:
    debut_nouvelle_periode = derniere_date + timedelta(days=1)
    declenchement = derniere_date - timedelta(days=1)
    instant = datetime.combine(declenchement, heure.min, tzinfo=PARIS)
    return instant, debut_nouvelle_periode


def lancer_collecte(debut: date) -> int:
    environnement = os.environ.copy()
    environnement["COLLECTE_DEBUT"] = debut.isoformat()
    return subprocess.run(
        [sys.executable, "-m", "service_externe.api.collecte_trimestrielle"],
        env=environnement,
        check=False,
    ).returncode


def attendre(secondes: float) -> None:
    time.sleep(max(1, secondes))


def boucle() -> None:
    jours = lire_entier("COLLECTE_JOURS", 90)
    while True:
        derniere_date = lire_derniere_date()
        if derniere_date is None:
            LOG.error("La table vols est vide : impossible de calculer la prochaine période")
            attendre(DELAI_VERIFICATION_SECONDES)
            continue

        echeance, debut_periode = calculer_declenchement(derniere_date, jours)
        maintenant = datetime.now(PARIS)
        if maintenant < echeance:
            attente = (echeance - maintenant).total_seconds()
            LOG.info(
                "Dernier départ en base : %s ; prochaine collecte le %s ; période suivante à partir du %s",
                derniere_date,
                echeance.isoformat(),
                debut_periode,
            )
            attendre(min(attente, DELAI_VERIFICATION_SECONDES))
            continue

        LOG.info(
            "Déclenchement atteint : collecte de la période suivante à partir du %s",
            debut_periode,
        )
        code = lancer_collecte(debut_periode)
        if code == 0:
            LOG.info("Collecte terminée avec succès")
        else:
            LOG.error(
                "Collecte échouée (code=%d) ; nouvelle tentative de planification dans %d jour(s)",
                code,
                DELAI_REESSAI_JOURS,
            )
            attendre(DELAI_REESSAI_JOURS * 24 * 60 * 60)

        # Après succès, MAX(date_depart) avance et le calcul pointe vers la période suivante.
        # Après échec, la pause évite de relancer quatre fois immédiatement en boucle.
        attendre(60)


if __name__ == "__main__":
    configurer_logs()
    try:
        boucle()
    except KeyboardInterrupt:
        LOG.info("Planificateur arrêté")

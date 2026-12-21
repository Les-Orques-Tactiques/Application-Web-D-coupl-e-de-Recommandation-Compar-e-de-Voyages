"""
Collecte des vols Ignav -> PostgreSQL (schema.sql)

Usage (dans le conteneur backend, depuis la racine du projet) :
    docker exec -w /app -e PYTHONPATH=/app sae_backend python -m service_externe.api.collecte_ignav_2 <commande>

    collecter           # appelle l'API, stocke le JSON brut, normalise
    collecter DLA-CDG   # idem, pour une seule route
    rejouer             # re-normalise les JSON bruts non traités (0 requête API)
    importer            # charge en base les fichiers JSON du dossier DOSSIER_JSON (0 requête API)

Chaque réponse de l'API est aussi enregistrée dans un fichier JSON, dans le dossier
DOSSIER_JSON lu par app.settings (.env). Valeur du projet :
/app/service_externe/api/data/raw (data/raw par défaut).

Seuls les vols sont conservés : les itinéraires contenant un train, un bus
ou un autre mode non aérien sont ignorés.

Variables d'environnement :
    IGNAV_API_KEY   clé API Ignav
    DATABASE_URL    ex. postgresql://user:mdp@localhost:5432/sae

Dépendances : pip install requests psycopg2-binary
"""
import hashlib
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from app.settings import settings
from service_externe.api.filtre_prix import est_aberrant, seuil_aberrant
from service_externe.api.filtre_detour import codes_trajet, detour_aberrant

import psycopg2
import requests
from psycopg2.extras import Json


BASE_URL = "https://ignav.com"
API_KEY = settings.ignav_api_key
DATABASE_URL = settings.dsn
DOSSIER_JSON = Path(settings.dossier_json or "data/raw")

# --- À adapter ---------------------------------------------------------------
DEPARTS = ["CDG", "ORY", "NCE", "LYS", "MRS", "TLS", "BOD", "LIL", "NTE", "MPL", "BES", "DLA" , "ABJ", "DSS", "ALG", "CMN", "TUN"]
DESTINATIONS = [
    "LHR", "FRA", "MAD", "FCO", "BCN", "AMS", "LIS", "BRU", "ZRH", "VIE", "CPH", "ATH",
    "IST", "DUB", "JFK", "YUL", "DXB", "CMN", "ALG", "TUN", "DSS", "ABJ", "DLA", "NBO",
    "BKK", "HND", "GRU", "cdg", "ory", "nce", "lys", "mrs", "tls", "bod", "lil", "nte", "mpl", "bes"
]

# Routes réellement collectées / rafraîchies. La combinaison complète DEPARTS x DESTINATIONS
# (135 routes) épuiserait vite le quota Ignav : on se limite aux routes utiles.
# Ajouter ou retirer un code ici suffit (il doit figurer dans DEPARTS / DESTINATIONS).
DEPARTS_PRIORITAIRES = ["CDG", "ORY", "LYS", "NCE"]
# Destinations africaines et européennes actuellement supportées par Ignav.
# Les codes européens doivent également figurer dans DESTINATIONS ci-dessus.
DESTINATIONS_PRIORITAIRES = [
    # Afrique
    "DLA", "ABJ", "DSS", "ALG", "CMN", "TUN",
    # Europe
    "LHR", "FRA", "MAD", "FCO", "BCN", "AMS", "LIS", "BRU",
    "ZRH", "VIE", "CPH", "ATH", "DUB","CDG"
]
ROUTES = [(o, d) for o in DEPARTS_PRIORITAIRES for d in DESTINATIONS_PRIORITAIRES if o != d]
ROUTES += [("DLA", "CDG")]   # retour Douala -> Paris CDG (+4 requêtes par passage complet)
# Pour tout recollecter (attention au quota) :
# ROUTES = [(o, d) for o in DEPARTS for d in DESTINATIONS if o != d]
# Une date de départ par semaine pendant environ 90 jours.
# Cela donne une couverture régulière du calendrier sans lancer immédiatement
# une collecte quotidienne trop coûteuse en requêtes API.
DECALAGES_JOURS = [7, 14, 21, 28, 35, 42, 49, 56, 63, 70, 77, 84, 90]
DUREES_SEJOUR = [7, 14, 21, 28]          # durées de séjour testées pour les retours
TYPES = ["aller_simple", "aller_retour"]  # types de trajets collectés
MAX_REQUETES = 100                         # plafond de requêtes API par lancement
# Avec la commande ciblée : 13 dates aller simple + 13 x 4 retours = 65 requêtes maximum.
# Avec toutes les routes prioritaires : le plafond protège le quota et arrête
# automatiquement le lancement avant une consommation excessive.
# -----------------------------------------------------------------------------

# Mots entiers (\b) pour ne pas matcher « Airbus ».
MODES_NON_AERIENS = re.compile(r"\b(train|bus|coach|rail|ferry|boat)\b", re.IGNORECASE)


def contient_non_aerien(it):
    """True si un segment est un train, un bus ou un autre mode non aérien."""
    for sens in ("outbound", "inbound"):
        for seg in (it.get(sens) or {}).get("segments", []):
            if MODES_NON_AERIENS.search(seg.get("aircraft") or ""):
                return True
    return False


def appeler_api(chemin, corps, tentatives=4, avant_requete=None):
    """POST JSON avec nouvelle tentative, en comptant chaque tentative HTTP."""
    for essai in range(tentatives):
        if avant_requete is not None:
            avant_requete()
        try:
            rep = requests.post(
                BASE_URL + chemin,
                json=corps,
                headers={"X-Api-Key": API_KEY},
                timeout=60,
            )
        except requests.RequestException:
            rep = None
        if rep is not None and rep.status_code == 200:
            return rep.json()
        if rep is not None and rep.status_code not in (424, 429, 500, 502, 503):
            raise RuntimeError(f"Erreur API {rep.status_code} : {rep.text[:300]}")
        time.sleep(2 ** essai)
    raise RuntimeError(f"Échec après {tentatives} tentatives : {chemin} {corps}")


def sauver_json(type_req, donnees):
    """Enregistre la réponse brute dans un fichier JSON horodaté."""
    DOSSIER_JSON.mkdir(parents=True, exist_ok=True)
    horodatage = donnees["observed_at"][:19].replace(":", "").replace("-", "")
    nom = (f"{type_req}_{donnees['origin']}-{donnees['destination']}_"
           f"{donnees['departure_date']}_{horodatage}.json")
    try:
        with open(DOSSIER_JSON / nom, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False, indent=2)
    except OSError as e:
        # La réponse a consommé du quota : on ne la perd pas pour un problème de droits.
        # Le fichier n'est qu'une copie de sauvegarde, l'insertion en base continue.
        print(f"AVERTISSEMENT : sauvegarde JSON impossible ({e}), la base reste alimentée")


def calculer_signature(itineraire):
    """SHA-256 des segments (compagnie | numéro | départ UTC), aller puis retour."""
    morceaux = []
    for sens in ("outbound", "inbound"):
        for seg in (itineraire.get(sens) or {}).get("segments", []):
            morceaux.append(f"{sens}|{seg['marketing_carrier_code']}|"
                            f"{seg['flight_number']}|{seg['departure_time_utc']}")
    return hashlib.sha256("#".join(morceaux).encode()).hexdigest()


def extraire_heure_depart(itineraire):
    """Heure locale de départ du 1er segment aller (datetime.time), ou None si absente."""
    segments = (itineraire.get("outbound") or {}).get("segments") or []
    if not segments:
        return None
    brut = segments[0].get("departure_time_local")
    if not brut:
        return None
    try:
        return datetime.fromisoformat(brut.replace("Z", "+00:00")).time().replace(tzinfo=None)
    except ValueError:
        return None


def assurer_aeroports(cur, donnees):
    codes = {donnees["origin"]: None, donnees["destination"]: None}
    for it in donnees["itineraries"]:
        if contient_non_aerien(it):
            continue
        for sens in ("outbound", "inbound"):
            for seg in (it.get(sens) or {}).get("segments", []):
                codes[seg["departure_airport"]] = seg.get("departure_timezone") or codes.get(seg["departure_airport"])
                codes[seg["arrival_airport"]] = seg.get("arrival_timezone") or codes.get(seg["arrival_airport"])
    for code, fuseau in codes.items():
        cur.execute(
            "INSERT INTO aeroports (code_iata, nom, fuseau) VALUES (%s, %s, %s) "
            "ON CONFLICT (code_iata) DO UPDATE "
            "SET fuseau = COALESCE(aeroports.fuseau, EXCLUDED.fuseau)",
            (code, code, fuseau))


def inserer_segments(cur, vol_id, trajet, sens):
    for ordre, s in enumerate(trajet["segments"], start=1):
        operante = (s.get("operating_carrier_name")
                    or s.get("marketing_carrier_name")
                    or s["marketing_carrier_code"])
        cur.execute(
            """INSERT INTO segments_vol
               (vol_id, sens, ordre, code_compagnie, numero_vol, compagnie_operante, avion,
                aeroport_depart, depart_local, fuseau_depart, depart_utc,
                aeroport_arrivee, arrivee_locale, fuseau_arrivee, arrivee_utc, duree_min)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (vol_id, sens, ordre, s["marketing_carrier_code"], s["flight_number"],
             operante, s.get("aircraft"),
             s["departure_airport"], s["departure_time_local"], s["departure_timezone"],
             s["departure_time_utc"],
             s["arrival_airport"], s["arrival_time_local"], s["arrival_timezone"],
             s["arrival_time_utc"], s["duration_minutes"]))


def coordonnees_aeroports(cur, codes):
    """dict code IATA -> (latitude, longitude), pour les aéroports qui ont des coordonnées."""
    if not codes:
        return {}
    cur.execute("SELECT code_iata, latitude, longitude FROM aeroports "
                "WHERE code_iata = ANY(%s) AND latitude IS NOT NULL AND longitude IS NOT NULL",
                (list(codes),))
    return {code.strip(): (lat, lon) for code, lat, lon in cur.fetchall()}


def normaliser(cur, ingestion_id, donnees):
    """Insère (ou met à jour le prix de) chaque itinéraire aérien. Retourne (nouveaux, mis_a_jour)."""
    assurer_aeroports(cur, donnees)
    nouveaux = maj = 0
    aeriens = [it for it in donnees["itineraries"] if not contient_non_aerien(it)]
    # Prix aberrants (filtre_prix.py) : seuil calculé une seule fois par réponse Ignav.
    seuil = seuil_aberrant(aeriens)
    # Détours aberrants (filtre_detour.py) : coordonnées lues une seule fois par réponse.
    codes = {c for it in aeriens for sens in ("outbound", "inbound") for c in codes_trajet(it.get(sens))}
    coords = coordonnees_aeroports(cur, codes)
    ecartes = detours = inconnus = 0
    for it in aeriens:
        if est_aberrant(it, seuil):
            ecartes += 1
            continue
        detour = detour_aberrant(it, coords)
        if detour:
            detours += 1
            continue
        if detour is None:
            inconnus += 1  # conservée : détour non mesurable
        aller = it["outbound"]
        retour = it.get("inbound")
        cur.execute(
            """INSERT INTO vols
            (signature, ignav_id, ingestion_id, origine, destination, date_depart,
                date_retour, aller_retour, prix, devise, statut_prix, classe, auto_transfert,
                transporteurs_mixtes,
                compagnie_aller, duree_aller_min, escales_aller,
                compagnie_retour, duree_retour_min, escales_retour,
                heure_depart_aller, observe_le)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (signature) DO UPDATE
                SET prix = EXCLUDED.prix, ignav_id = EXCLUDED.ignav_id,
                    statut_prix = EXCLUDED.statut_prix, observe_le = EXCLUDED.observe_le,
                    transporteurs_mixtes = EXCLUDED.transporteurs_mixtes,
                    heure_depart_aller = COALESCE(EXCLUDED.heure_depart_aller, vols.heure_depart_aller)
            RETURNING id, (xmax = 0) AS insere""",
            (calculer_signature(it), it["ignav_id"], ingestion_id,
            donnees["origin"], donnees["destination"], donnees["departure_date"],
            donnees.get("return_date"), retour is not None,
            it["price"]["amount"], it["price"]["currency"], it["price"].get("status"),
            it.get("cabin_class", "economy"), it.get("requires_self_transfer", False),
            it.get("has_mixed_carriers"),
            aller["carrier"], aller["duration_minutes"], len(aller["segments"]) - 1,
            retour["carrier"] if retour else None,
            retour["duration_minutes"] if retour else None,
            len(retour["segments"]) - 1 if retour else None,
            extraire_heure_depart(it),
            donnees["observed_at"]))
        vol_id, insere = cur.fetchone()
        if insere:
            nouveaux += 1
            inserer_segments(cur, vol_id, aller, "aller")
            if retour:
                inserer_segments(cur, vol_id, retour, "retour")
        else:
            maj += 1
    if ecartes:
        print(f"  {ecartes} offre(s) au prix aberrant ignorée(s), seuil {seuil:.0f} USD")
    if detours:
        print(f"  {detours} offre(s) au détour aberrant ignorée(s)")
    if inconnus:
        print(f"  {inconnus} offre(s) conservée(s) sans mesure du détour (coordonnées manquantes)")
    return nouveaux, maj


def stocker_brut(cur, type_req, donnees):
    cur.execute(
        """INSERT INTO ingestions_brutes
           (type, origine, destination, date_depart, date_retour, observe_le,
            nb_itineraires, payload)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (type_req, donnees["origin"], donnees["destination"], donnees["departure_date"],
         donnees.get("return_date"), donnees["observed_at"],
         len(donnees["itineraries"]), Json(donnees)))
    return cur.fetchone()[0]


def deja_collecte(cur, type_req, origine, destination, depart, retour=None):
    """Évite de consommer du quota pour la même recherche dans les dernières 24 h."""
    cur.execute(
        """SELECT 1 FROM ingestions_brutes
           WHERE type = %s AND origine = %s AND destination = %s AND date_depart = %s
             AND date_retour IS NOT DISTINCT FROM %s
             AND observe_le > NOW() - INTERVAL '24 hours' LIMIT 1""",
        (type_req, origine, destination, depart, retour))
    return cur.fetchone() is not None


def collecter(routes=None):
    """routes : liste de (origine, destination) ; par défaut toutes les ROUTES."""
    routes = routes or ROUTES
    conn = psycopg2.connect(DATABASE_URL)
    nb_requetes = 0
    for decalage in DECALAGES_JOURS:
        depart = date.today() + timedelta(days=decalage)
        for origine, destination in routes:
            for type_req in TYPES:
                durees = [None] if type_req == "aller_simple" else DUREES_SEJOUR
                for duree in durees:
                    retour = depart + timedelta(days=duree) if duree is not None else None
                    if nb_requetes >= MAX_REQUETES:
                        print(f"Plafond de {MAX_REQUETES} requêtes atteint, arrêt.")
                        conn.close()
                        return
                    with conn, conn.cursor() as cur:
                        if deja_collecte(cur, type_req, origine, destination, depart, retour):
                            continue
                    corps = {"origin": origine, "destination": destination,
                             "departure_date": depart.isoformat()}
                    if type_req == "aller_simple":
                        chemin = "/api/fares/one-way"
                    else:
                        chemin = "/api/fares/round-trip"
                        corps["return_date"] = retour.isoformat()
                    try:
                        donnees = appeler_api(chemin, corps)
                        nb_requetes += 1
                        sauver_json(type_req, donnees)
                        with conn, conn.cursor() as cur:   # une transaction par requête
                            ingestion_id = stocker_brut(cur, type_req, donnees)
                            n, m = normaliser(cur, ingestion_id, donnees)
                            cur.execute("UPDATE ingestions_brutes SET traite = TRUE WHERE id = %s",
                                        (ingestion_id,))
                        print(f"[{nb_requetes}] {origine}->{destination} {depart} {type_req} "
                              f"retour={retour or '-'}: +{n} nouveaux, {m} mis à jour")
                    except Exception as e:  # on continue avec la recherche suivante
                        print(f"ERREUR {origine}->{destination} {depart} {type_req} "
                              f"retour={retour or '-'}: {e}")
    print(f"Terminé : {nb_requetes} requêtes API utilisées.")
    conn.close()


def rejouer():
    conn = psycopg2.connect(DATABASE_URL)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, payload FROM ingestions_brutes WHERE traite = FALSE ORDER BY observe_le")
        for ingestion_id, payload in cur.fetchall():
            n, m = normaliser(cur, ingestion_id, payload)
            cur.execute("UPDATE ingestions_brutes SET traite = TRUE WHERE id = %s", (ingestion_id,))
            print(f"{ingestion_id}: +{n} nouveaux, {m} mis à jour")
    conn.close()


def importer():
    """Charge en base les fichiers JSON du dossier (sans appeler l'API)."""
    conn = psycopg2.connect(DATABASE_URL)
    for fichier in sorted(DOSSIER_JSON.glob("*.json")):
        with open(fichier, encoding="utf-8") as f:
            donnees = json.load(f)
        type_req = "aller_retour" if donnees.get("return_date") else "aller_simple"
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    """SELECT 1 FROM ingestions_brutes
                       WHERE type = %s AND origine = %s AND destination = %s
                         AND date_depart = %s AND observe_le = %s LIMIT 1""",
                    (type_req, donnees["origin"], donnees["destination"],
                     donnees["departure_date"], donnees["observed_at"]))
                if cur.fetchone():
                    print(f"{fichier.name}: déjà importé, ignoré")
                    continue
                ingestion_id = stocker_brut(cur, type_req, donnees)
                n, m = normaliser(cur, ingestion_id, donnees)
                cur.execute("UPDATE ingestions_brutes SET traite = TRUE WHERE id = %s",
                            (ingestion_id,))
            print(f"{fichier.name}: +{n} nouveaux, {m} mis à jour")
        except Exception as e:
            print(f"ERREUR {fichier.name}: {e}")
    conn.close()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in ("collecter", "rejouer", "importer"):
        sys.exit(__doc__)
    if not DATABASE_URL or (sys.argv[1] == "collecter" and not API_KEY):
        sys.exit("Définis DATABASE_URL (et IGNAV_API_KEY pour collecter).")
    if len(sys.argv) == 3:
        # Ex. : collecter DLA-CDG  -> ne collecte que cette route (économise le quota)
        if sys.argv[1] != "collecter" or sys.argv[2].count("-") != 1:
            sys.exit("Usage : collecter ORIGINE-DESTINATION (ex. collecter DLA-CDG)")
        orig, dest = sys.argv[2].upper().split("-")
        collecter([(orig, dest)])
    else:
        {"collecter": collecter, "rejouer": rejouer, "importer": importer}[sys.argv[1]]()
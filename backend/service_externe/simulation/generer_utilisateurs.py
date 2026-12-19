"""Génère 300 utilisateurs simulés (simule = TRUE) pour tester l'approche B.

Lancement (racine du projet) :
    docker compose exec backend python -m service_externe.simulation.generer_utilisateurs
    docker compose exec backend python -m service_externe.simulation.generer_utilisateurs --reset
    docker compose exec backend python -m service_externe.simulation.generer_utilisateurs supprimer

Comptes : profil<N>.<numéro>@compte.fr, mot de passe Profil<N>!
Exemple : profil1.001@compte.fr / Profil1!
Seuls les utilisateurs simule = TRUE avec ces adresses sont touchés.

Lancé automatiquement au démarrage du backend (docker-compose.yml) :
ne fait rien si ENV != development, s'il n'y a pas de vols, ou si les comptes existent déjà.
"""
import random
import statistics
import sys
from datetime import datetime, timedelta, timezone

import psycopg2
from psycopg2.extras import execute_values

from app.settings import settings
from app.utils.mot_de_passe import hasher_mot_de_passe

GRAINE = 42          # même graine = mêmes utilisateurs à chaque lancement
PART_BRUIT = 0.15    # part des interactions hors profil
PART_MIXTES = 0.10   # part des utilisateurs qui mélangent deux profils
FILTRE_EMAILS = "profil_.%@compte.fr"

PROFILS = {
    1: ("Petit budget Europe", 105),
    2: ("Voyageur d'affaires", 60),
    3: ("Diaspora Afrique", 60),
    4: ("Grand voyageur long-courrier", 45),
    5: ("Aventurier flexible (aller simple)", 30),
}

PRENOMS = [
    "Alice", "Thomas", "Camille", "Lucas", "Emma", "Hugo", "Léa", "Nathan",
    "Chloé", "Louis", "Inès", "Jules", "Sarah", "Adam", "Manon", "Yanis",
    "Aminata", "Moussa", "Fatou", "Ibrahima", "Awa", "Cheikh", "Mariama",
    "Boris", "Christelle", "Junior", "Grâce", "Samuel", "Nadia", "Karim",
    "Sofia", "Paul", "Julie", "Mehdi", "Laura", "Antoine", "Yasmine", "Omar",
]
NOMS = [
    "Martin", "Bernard", "Dubois", "Durand", "Leroy", "Moreau", "Simon",
    "Laurent", "Lefebvre", "Michel", "Garcia", "Roux", "Fournier", "Diallo",
    "Ndiaye", "Diop", "Sow", "Fall", "Mbarga", "Nkoulou", "Etoundi", "Fotso",
    "Kamga", "Benali", "Haddad", "Petit", "Girard", "Bonnet", "Mercier",
]

LOW_COST = ["transavia", "easyjet", "vueling", "ryanair", "volotea", "wizz"]
AFFAIRES = ["air france", "klm", "lufthansa", "swiss", "british airways"]
AFRIQUE = ["air france", "ethiopian", "brussels", "royal air maroc", "turkish", "air senegal"]

PREFS_COMPAGNIES = {
    1: ["Transavia France", "easyJet", "Vueling"],
    2: ["Air France", "KLM", "Lufthansa"],
    3: ["Air France", "Ethiopian Airlines", "Brussels Airlines"],
    4: ["Air France", "Turkish Airlines"],
    5: [],
}


# ---------------------------------------------------------------------------
# Lecture des vols
# ---------------------------------------------------------------------------
REQUETE_VOLS = """
SELECT v.id, v.origine, v.destination, v.prix::float, v.escales_aller,
                     v.aller_retour, lower(v.compagnie_aller), v.heure_depart_aller,
split_part(a.fuseau, '/', 1)
FROM vols v
JOIN aeroports a ON a.code_iata = v.destination
WHERE v.date_depart >= CURRENT_DATE AND v.prix < %s
"""


def charger_vols(cur):
    """Vols à venir, prix sous le p99 (on écarte les prix aberrants)."""
    cur.execute("SELECT percentile_cont(0.99) WITHIN GROUP (ORDER BY prix) FROM vols")
    p99 = float(cur.fetchone()[0])
    cur.execute(REQUETE_VOLS, (p99,))
    cles = ["id", "origine", "destination", "prix", "escales",
            "ar", "compagnie", "heure", "region"]
    vols = [dict(zip(cles, ligne)) for ligne in cur.fetchall()]
    return vols, p99


def contient(compagnie, liste):
    return any(nom in (compagnie or "") for nom in liste)


# ---------------------------------------------------------------------------
# Profils : quels vols intéressent chaque profil
# ---------------------------------------------------------------------------
def vols_du_profil(profil, origine, vols):
    if profil == 1:
        # Europe depuis Paris
        return [v for v in vols
                if v["origine"] == "CDG" and v["region"] == "Europe"]
    if profil == 2:
        # Europe, direct, aller-retour
        return [v for v in vols
                if v["origine"] == "CDG" and v["region"] == "Europe"
                and v["escales"] == 0 and v["ar"]]
    if profil == 3 and origine == "CDG":
        # Paris vers l'Afrique
        return [v for v in vols
                if v["origine"] == "CDG" and v["region"] == "Africa"]
    if profil == 3:
        # Dakar ou Douala vers Paris
        return [v for v in vols if v["origine"] == origine]
    if profil == 4:
        # long-courrier Amérique / Asie
        return [v for v in vols
                if v["origine"] == "CDG" and v["region"] in ("America", "Asia")]
    # profil 5 : aller simple depuis son aéroport
    return [v for v in vols if v["origine"] == origine and not v["ar"]]


def score_affinite(profil, v, budget):
    """Plus le vol colle au profil, plus il a de chances d'être choisi."""
    s = 3.0 if v["prix"] <= budget else 1.0
    if profil == 1:
        s *= 2 if contient(v["compagnie"], LOW_COST) else 1
        s *= 1.5 if v["ar"] else 0.6
    elif profil == 2:
        s *= 3 if contient(v["compagnie"], AFFAIRES) else 1
        matin = v["heure"] is not None and v["heure"].hour < 12
        s *= 2 if matin else 1
    elif profil == 3:
        s *= 2 if contient(v["compagnie"], AFRIQUE) else 1
        s *= 1.5 if v["ar"] else 0.7
    elif profil == 4:
        s *= 2 if v["escales"] <= 1 else 0.7
        s *= 1.5 if v["ar"] else 0.7
    else:
        s *= 1.5 if v["region"] != "Europe" else 1
    return s


def budget_et_escales(profil, prix_segment, rnd):
    """Budget tiré entre les vrais quartiles des prix du segment."""
    q25, q50, q75 = statistics.quantiles(prix_segment, n=4)
    if profil == 1:
        return round(rnd.uniform(q25, q50)), rnd.choice([1, 2])
    if profil == 2:
        return round(rnd.uniform(q75, q75 * 2)), 0
    if profil == 3:
        return round(rnd.uniform(q50, q75)), rnd.choice([1, 2])
    if profil == 4:
        return round(rnd.uniform(q50, q75 * 1.3)), rnd.choice([0, 1])
    return round(rnd.uniform(q50, q75 * 1.5)), 2


def aeroport_de(profil, rnd):
    if profil == 3:
        return rnd.choice(["CDG", "DSS", "DLA"])
    if profil == 5:
        return rnd.choices(["CDG", "DSS", "DLA"], weights=[6, 2, 2])[0]
    return "CDG"


# ---------------------------------------------------------------------------
# Tirage des interactions
# ---------------------------------------------------------------------------
def tirer(rnd, candidats, poids, n, deja):
    """Tire n vols distincts (pondérés), jamais déjà choisis pour cet utilisateur."""
    paires = [(v, p) for v, p in zip(candidats, poids) if v["id"] not in deja]
    n = min(n, len(paires))
    choisis = []
    while len(choisis) < n:
        v = rnd.choices([c for c, _ in paires], weights=[p for _, p in paires])[0]
        if v["id"] in deja:
            continue
        choisis.append(v)
        deja.add(v["id"])
    return choisis


def type_dans_profil(rnd):
    types = ["vue", "favori", "avis_pertinent", "reserver"]
    return rnd.choices(types, weights=[72, 11, 11, 6])[0]


def type_hors_profil(rnd):
    return rnd.choices(["vue", "avis_non_pertinent"], weights=[70, 30])[0]


def generer_interactions(rnd, profil, mixte, origine, budget, vols):
    n = rnd.randint(15, 40)
    n_bruit = round(n * PART_BRUIT)
    n_second = round((n - n_bruit) * 0.35) if mixte else 0
    n_principal = n - n_bruit - n_second
    deja = set()
    resultat = []

    for p, nb in ((profil, n_principal), (mixte, n_second)):
        if not p or nb == 0:
            continue
        orig = origine if p in (3, 5) else "CDG"
        cand = vols_du_profil(p, orig, vols) or vols_du_profil(p, "CDG", vols)
        poids = [score_affinite(p, v, budget) for v in cand]
        for v in tirer(rnd, cand, poids, nb, deja):
            resultat.append((v, type_dans_profil(rnd)))

    # Bruit : vols au hasard depuis le même aéroport
    cand = [v for v in vols if v["origine"] == origine]
    for v in tirer(rnd, cand, [1] * len(cand), n_bruit, deja):
        resultat.append((v, type_hors_profil(rnd)))
    return resultat


# ---------------------------------------------------------------------------
# Écriture en base
# ---------------------------------------------------------------------------
SQL_UTILISATEUR = """
INSERT INTO utilisateurs (nom, prenom, email, mot_de_passe_hash, actif,
            onboarding_termine, simule, cree_le)
VALUES (%s, %s, %s, %s, TRUE, TRUE, TRUE, %s)
RETURNING id
"""

SQL_PREFERENCES = """
INSERT INTO preferences_utilisateur (utilisateur_id, aeroport_habituel, budget_max,
    escales_max, compagnies_preferees, latitude_depart, longitude_depart)
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""


def supprimer(cur):
    cur.execute("DELETE FROM utilisateurs WHERE simule = TRUE AND email LIKE %s",
                (FILTRE_EMAILS,))
    print(f"{cur.rowcount} utilisateurs simulés supprimés (et leurs interactions).")


def creer_utilisateur(cur, rnd, profil, numero, contexte, stats):
    vols, coords, maintenant = contexte
    origine = aeroport_de(profil, rnd)
    segment = vols_du_profil(profil, origine, vols) or vols_du_profil(profil, "CDG", vols)
    budget, escales_max = budget_et_escales(profil, [v["prix"] for v in segment], rnd)
    autres = [p for p in PROFILS if p != profil]
    mixte = rnd.choice(autres) if rnd.random() < PART_MIXTES else None

    email = f"profil{profil}.{numero:03d}@compte.fr"
    inscrit_le = maintenant - timedelta(days=rnd.randint(60, 120))
    mdp_hash = hasher_mot_de_passe(f"Profil{profil}!")
    cur.execute(SQL_UTILISATEUR,
                (rnd.choice(NOMS), rnd.choice(PRENOMS), email, mdp_hash, inscrit_le))
    uid = cur.fetchone()[0]

    consentements = [(uid, "politique", True),
                     (uid, "personnalisation", True),
                     (uid, "localisation", False)]
    execute_values(cur,
            "INSERT INTO consentements (utilisateur_id, type, accorde) VALUES %s",
            consentements, template="(%s, %s::type_consentement, %s)")

    lat, lon = coords.get(origine, (None, None))
    cur.execute(SQL_PREFERENCES,
                (uid, origine, budget, escales_max, PREFS_COMPAGNIES[profil], lat, lon))

    inter, fav, avis = [], [], []
    for vol, type_ in generer_interactions(rnd, profil, mixte, origine, budget, vols):
        date = maintenant - timedelta(days=rnd.randint(0, 50), minutes=rnd.randint(0, 1440))
        if type_ != "vue":
            # on regarde un vol avant de l'aimer ou de le réserver
            avant = date - timedelta(minutes=rnd.randint(1, 30))
            inter.append((uid, vol["id"], "vue", avant))
            stats["vue"] = stats.get("vue", 0) + 1
        inter.append((uid, vol["id"], type_, date))
        stats[type_] = stats.get(type_, 0) + 1
        if type_ == "favori":
            fav.append((uid, vol["id"], date))
        if type_ in ("avis_pertinent", "avis_non_pertinent"):
            avis.append((uid, vol["id"], type_ == "avis_pertinent", date))

    execute_values(cur,
            "INSERT INTO interactions (utilisateur_id, vol_id, type, cree_le) VALUES %s",
            inter, template="(%s, %s, %s::type_interaction, %s)")
    if fav:
        execute_values(cur,
                "INSERT INTO favoris (utilisateur_id, vol_id, cree_le) VALUES %s",
                fav)
    if avis:
        execute_values(cur,
                "INSERT INTO avis_vol (utilisateur_id, vol_id, pertinent, modifie_le) VALUES %s",
                avis)


def generer(cur):
    rnd = random.Random(GRAINE)
    vols, p99 = charger_vols(cur)
    print(f"{len(vols)} vols utilisables (à venir, prix < p99 = {p99:.0f}).")

    cur.execute("SELECT code_iata, latitude, longitude FROM aeroports "
                "WHERE code_iata IN ('CDG', 'DSS', 'DLA')")
    coords = {code: (lat, lon) for code, lat, lon in cur.fetchall()}
    contexte = (vols, coords, datetime.now(timezone.utc))
    stats = {}

    for profil, (nom, nombre) in PROFILS.items():
        for numero in range(1, nombre + 1):
            creer_utilisateur(cur, rnd, profil, numero, contexte, stats)
        print(f"Profil {profil} - {nom} : {nombre} utilisateurs créés")

    total = sum(stats.values())
    print(f"\n{total} interactions :")
    for t, n in sorted(stats.items(), key=lambda x: -x[1]):
        print(f"  {t:<20} {n:>6}  ({100 * n / total:.0f} %)")


def pret(cur):
    """Sécurités : seulement en développement, et seulement s'il y a des vols."""
    if settings.ENV != "development":
        print("Utilisateurs simulés : ENV n'est pas 'development', rien n'est fait.")
        return False
    cur.execute("SELECT count(*) FROM vols WHERE date_depart >= CURRENT_DATE")
    if cur.fetchone()[0] == 0:
        print("Utilisateurs simulés : pas encore de vols, rien n'est créé. "
              "Charge les vols (make donnees) puis lance : make utilisateurs")
        return False
    return True


def main():
    args = sys.argv[1:]
    conn = psycopg2.connect(settings.dsn)
    # Une seule transaction : en cas d'erreur, rien n'est écrit.
    with conn, conn.cursor() as cur:
        if "supprimer" in args:
            supprimer(cur)
            return
        cur.execute("SELECT count(*) FROM utilisateurs WHERE simule = TRUE AND email LIKE %s",
                    (FILTRE_EMAILS,))
        existants = cur.fetchone()[0]
        if not pret(cur):
            return
        if existants and "--reset" not in args:
            print(f"{existants} utilisateurs simulés existent déjà. "
    "Relance avec --reset pour les recréer.")
            return
        if existants:
            supprimer(cur)
        generer(cur)
    conn.close()


if __name__ == "__main__":
    main()

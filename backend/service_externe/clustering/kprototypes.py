"""Approche B : regroupe les utilisateurs avec k-prototypes.

Lancement (racine du projet) :
    docker compose exec -T backend python -m service_externe.clustering.kprototypes analyse
    docker compose exec -T backend python -m service_externe.clustering.kprototypes appliquer --k 4

- analyse   : teste k = 2..8 (coût, silhouette), compare aux profils simulés.
              N'écrit RIEN dans la base.
- appliquer : calcule les groupes pour le k choisi et les enregistre dans
              groupes_utilisateurs et prototypes_groupes (anciens groupes remplacés).

Fiche d'un utilisateur (interactions positives, pondérées par leur poids) :
    nombres    : budget_max, part de vols directs, part d'allers simples
    étiquette  : axe du trajet dominant (europe / afrique / long_courrier)
"""
import re
import sys
from collections import Counter, defaultdict

import numpy as np
import psycopg2
from kmodes.kprototypes import KPrototypes
from psycopg2.extras import execute_values
from sklearn.metrics import silhouette_score

from app.settings import settings

GRAINE = 42
K_MIN, K_MAX = 2, 8
MIN_INTERACTIONS = 3          # en dessous, la fiche n'est pas fiable
NOMS_NUM = ["budget_max", "part_directs", "part_aller_simple"]

# Région d'un aéroport = 1re partie de son fuseau (Europe/Paris -> Europe)
REQUETE_INTERACTIONS = """
SELECT i.utilisateur_id, u.email, i.poids,
              v.escales_aller, v.aller_retour,
              split_part(ao.fuseau, '/', 1) AS region_origine,
              split_part(ad.fuseau, '/', 1) AS region_destination
FROM interactions i
JOIN utilisateurs u ON u.id = i.utilisateur_id
JOIN vols v         ON v.id = i.vol_id
JOIN aeroports ao   ON ao.code_iata = v.origine
JOIN aeroports ad   ON ad.code_iata = v.destination
WHERE i.poids > 0
"""

REQUETE_BUDGETS = "SELECT utilisateur_id, budget_max::float FROM preferences_utilisateur"

CREATION_TABLES = """
CREATE TABLE IF NOT EXISTS groupes_utilisateurs (
    utilisateur_id  UUID PRIMARY KEY REFERENCES utilisateurs(id) ON DELETE CASCADE,
    groupe          SMALLINT NOT NULL,
    calcule_le      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS prototypes_groupes (
    groupe      SMALLINT PRIMARY KEY,
    nb_membres  INTEGER NOT NULL,
    budget_max  NUMERIC(10,2),
    part_directs       NUMERIC(4,3),
    part_aller_simple  NUMERIC(4,3),
    axe         VARCHAR(20) NOT NULL,
    calcule_le  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


# ---------------------------------------------------------------------------
# 1. Fiches utilisateurs
# ---------------------------------------------------------------------------
def axe_du_trajet(region_origine, region_destination):
    regions = {region_origine, region_destination}
    if regions == {"Europe"}:
        return "europe"
    if regions <= {"Europe", "Africa"}:
        return "afrique"   # Paris <-> Dakar, Douala, Alger...
    return "long_courrier"        # Amériques, Asie...


def construire_fiches(cur):
    """Renvoie une liste de fiches : une par utilisateur assez actif."""
    cur.execute(REQUETE_BUDGETS)
    budgets = dict(cur.fetchall())

    cumuls = defaultdict(lambda: {"total": 0, "directs": 0, "simples": 0,
             "axes": Counter(), "n": 0, "email": ""})
    cur.execute(REQUETE_INTERACTIONS)
    for uid, email, poids, escales, aller_retour, reg_o, reg_d in cur.fetchall():
        c = cumuls[uid]
        c["email"] = email
        c["n"] += 1
        c["total"] += poids
        if escales == 0:
            c["directs"] += poids
        if not aller_retour:
            c["simples"] += poids
        c["axes"][axe_du_trajet(reg_o, reg_d)] += poids

    fiches = []
    for uid, c in cumuls.items():
        if c["n"] < MIN_INTERACTIONS or budgets.get(uid) is None:
            continue
        fiches.append({
            "id": uid,
            "email": c["email"],
            "budget_max": budgets[uid],
            "part_directs": c["directs"] / c["total"],
            "part_aller_simple": c["simples"] / c["total"],
            "axe": c["axes"].most_common(1)[0][0],
        })
    return fiches


# ---------------------------------------------------------------------------
# 2. Mise à l'échelle
# ---------------------------------------------------------------------------
def preparer_matrice(fiches):
    """Nombres standardisés (moyenne 0, écart-type 1) + axe en texte.

    Le budget passe d'abord par un logarithme : 200 -> 400 compte autant
    que 1000 -> 2000, sinon quelques très gros budgets écraseraient tout.
    """
    nums = np.array([[f[n] for n in NOMS_NUM] for f in fiches], dtype=float)
    nums[:, 0] = np.log1p(nums[:, 0])
    moyenne, ecart = nums.mean(axis=0), nums.std(axis=0)
    ecart[ecart == 0] = 1
    nums = (nums - moyenne) / ecart
    axes = np.array([[f["axe"]] for f in fiches], dtype=object)
    return np.hstack([nums.astype(object), axes])


# ---------------------------------------------------------------------------
# 3. k-prototypes et silhouette
# ---------------------------------------------------------------------------
def lancer_kprototypes(matrice, k):
    modele = KPrototypes(n_clusters=k, init="Cao", n_init=10,
    random_state=GRAINE, n_jobs=1)
    groupes = modele.fit_predict(matrice, categorical=[len(NOMS_NUM)])
    return modele, groupes


def silhouette(matrice, groupes, gamma):
    """Silhouette avec la même distance que k-prototypes :
    (écarts des nombres)² + gamma × (1 si l'axe est différent)."""
    nums = matrice[:, :len(NOMS_NUM)].astype(float)
    axes = matrice[:, len(NOMS_NUM)]
    d_num = ((nums[:, None, :] - nums[None, :, :]) ** 2).sum(axis=2)
    d_cat = (axes[:, None] != axes[None, :]).astype(float)
    distances = d_num + gamma * d_cat
    if len(set(groupes)) < 2:
        return float("nan")
    return silhouette_score(distances, groupes, metric="precomputed")


def profil_simule(email):
    m = re.match(r"profil(\d)\.", email or "")
    return int(m.group(1)) if m else None


def decrire_groupes(fiches, groupes):
    """Moyennes réelles (non standardisées) de chaque groupe."""
    lignes = []
    for g in sorted(set(groupes)):
        membres = [f for f, gg in zip(fiches, groupes) if gg == g]
        lignes.append({
            "groupe": int(g),
            "nb_membres": len(membres),
            "budget_max": float(np.mean([f["budget_max"] for f in membres])),
            "part_directs": float(np.mean([f["part_directs"] for f in membres])),
            "part_aller_simple": float(np.mean([f["part_aller_simple"] for f in membres])),
            "axe": Counter(f["axe"] for f in membres).most_common(1)[0][0],
        })
    return lignes


def afficher_groupes(fiches, groupes):
    print("\nPrototypes (valeurs réelles) :")
    print(f"{'groupe':>6} {'membres':>7} {'budget':>7} {'directs':>8} {'simples':>8}  axe")
    for d in decrire_groupes(fiches, groupes):
        print(f"{d['groupe']:>6} {d['nb_membres']:>7} {d['budget_max']:>7.0f} "
              f"{d['part_directs']:>8.0%} {d['part_aller_simple']:>8.0%}  {d['axe']}")

    ks = sorted(set(groupes))
    print("\nProfils simulés (lignes) x groupes trouvés (colonnes) :")
    print("        " + "".join(f"{'g' + str(g):>6}" for g in ks))
    table = defaultdict(Counter)
    for f, g in zip(fiches, groupes):
        table[profil_simule(f["email"]) or "autre"][g] += 1
    for p in sorted(table, key=str):
        nom = f"profil{p}" if p != "autre" else "autre"
        print(f"{nom:<8}" + "".join(f"{table[p][g]:>6}" for g in ks))


# ---------------------------------------------------------------------------
# 4. Commandes
# ---------------------------------------------------------------------------
def analyse(cur):
    fiches = construire_fiches(cur)
    print(f"{len(fiches)} utilisateurs avec au moins {MIN_INTERACTIONS} interactions positives.")
    print("Répartition des axes :", dict(Counter(f["axe"] for f in fiches)))
    matrice = preparer_matrice(fiches)

    print(f"\n{'k':>2} {'coût':>9} {'silhouette':>11}")
    resultats = {}
    for k in range(K_MIN, K_MAX + 1):
        modele, groupes = lancer_kprototypes(matrice, k)
        s = silhouette(matrice, groupes, modele.gamma)
        resultats[k] = (modele, groupes, s)
        print(f"{k:>2} {modele.cost_:>9.1f} {s:>11.3f}")

    meilleur = max(resultats, key=lambda k: resultats[k][2])
    print(f"\nMeilleure silhouette : k = {meilleur} (gamma = {resultats[meilleur][0].gamma:.2f})")
    afficher_groupes(fiches, resultats[meilleur][1])
    print("\nRien n'a été écrit dans la base.")


def appliquer(cur, k):
    fiches = construire_fiches(cur)
    matrice = preparer_matrice(fiches)
    modele, groupes = lancer_kprototypes(matrice, k)
    print(f"k = {k} : silhouette = {silhouette(matrice, groupes, modele.gamma):.3f}")
    afficher_groupes(fiches, groupes)

    cur.execute(CREATION_TABLES)
    cur.execute("DELETE FROM groupes_utilisateurs")
    cur.execute("DELETE FROM prototypes_groupes")
    execute_values(cur,
            "INSERT INTO groupes_utilisateurs (utilisateur_id, groupe) VALUES %s",
            [(f["id"], int(g)) for f, g in zip(fiches, groupes)])
    execute_values(cur,
            "INSERT INTO prototypes_groupes (groupe, nb_membres, budget_max, "
            "part_directs, part_aller_simple, axe) VALUES %s",
            [(d["groupe"], d["nb_membres"], d["budget_max"], d["part_directs"],
              d["part_aller_simple"], d["axe"]) for d in decrire_groupes(fiches, groupes)])
    print(f"\n{len(fiches)} utilisateurs enregistrés dans groupes_utilisateurs.")


def main():
    args = sys.argv[1:]
    commande = args[0] if args else "analyse"
    conn = psycopg2.connect(settings.dsn)
    try:
        with conn, conn.cursor() as cur:
            if commande == "analyse":
                analyse(cur)
            elif commande == "appliquer":
                if "--k" not in args:
                    sys.exit("Préciser le nombre de groupes : appliquer --k 4")
                appliquer(cur, int(args[args.index("--k") + 1]))
            else:
                sys.exit("Commandes : analyse | appliquer --k N")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

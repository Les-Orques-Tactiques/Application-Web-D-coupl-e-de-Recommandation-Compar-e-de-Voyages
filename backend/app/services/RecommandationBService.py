"""Approche B : « les voyageurs comme vous aiment aussi ».

1. Groupe de l'utilisateur (k-prototypes). Sans groupe : groupe dont le
   budget du prototype est le plus proche du sien.
2. Trajets (paire de villes, dans les deux sens) notés par les autres membres
   du groupe ; chaque membre compte une fois par trajet.
3. Trajets déjà consultés par l'utilisateur placés après les nouveaux.
4. Vol le moins cher à venir sur chaque trajet, depuis son aéroport
   (un second vol par trajet s'il y a peu de trajets possibles).

Aucun repli sur l'approche A : sans groupe ni candidats, on renvoie [].
"""
import math
from typing import Optional
from uuid import UUID

from app.models.recommandation.Recommandation import Recommandation
from app.models.recommandation.RecommandationBDAO import RecommandationBDAO
from app.models.recommandation.RecommandationInterface import RecommandationInterface
from app.services.PreferenceService import PreferenceService
from app.utils.constantes import DEVISE_REFERENCE  # devise de référence pour le budget (filtré par le DAO)




def nommer_groupe(proto: dict, prototypes: list[dict]) -> str:
    """Nom lisible d'un groupe, déduit de son prototype."""
    if proto["axe"] == "long_courrier":
        return "Grands voyageurs long-courrier"
    if proto["axe"] == "afrique":
        if proto["part_aller_simple"] >= 0.5:
            return "Aventuriers (aller simple)"
        return "Diaspora Afrique"
    budgets_europe = [p["budget_max"] for p in prototypes if p["axe"] == "europe"]
    if len(budgets_europe) > 1 and proto["budget_max"] == min(budgets_europe):
        return "Petits budgets Europe"
    return "Europe confort"


class RecommandationBService:
    def __init__(
        self,
        recommandation_b_dao: RecommandationBDAO,
        recommandation_dao: RecommandationInterface,
        preference_service: PreferenceService,
    ):
        self.dao = recommandation_b_dao
        # Utilisé seulement pour lister les vols à venir (pas pour classer)
        self.recommandation_dao = recommandation_dao
        self.preference_service = preference_service

    def _trouver_groupe(self, utilisateur_id: UUID, budget: Optional[float],
                 prototypes: list[dict]) -> Optional[dict]:
        groupe = self.dao.groupe_de(utilisateur_id)
        if groupe is not None:
            return next((p for p in prototypes if p["groupe"] == groupe), None)
        if not prototypes:
            return None
        if budget and budget > 0:
            return min(prototypes, key=lambda p: abs(math.log(p["budget_max"]) - math.log(budget)))
        return max(prototypes, key=lambda p: p["nb_membres"])

    def recommander_accueil(
        self, utilisateur_id: UUID, limite: int = 6, aller_retour: bool = True
    ) -> list[Recommandation]:
        if not self.dao.groupes_disponibles():
            return []

        preferences = self.preference_service.lire(utilisateur_id)
        budget = float(preferences.budget_max) if preferences.budget_max is not None else None
        prototypes = self.dao.lister_prototypes()
        proto = self._trouver_groupe(utilisateur_id, budget, prototypes)
        if proto is None:
            return []
        nom = nommer_groupe(proto, prototypes)

        notes = self.dao.notes_trajets(proto["groupe"], utilisateur_id)
        if not notes:
            return []
        note_par_trajet = {(n["ville_1"].strip().upper(), n["ville_2"].strip().upper()): n for n in notes}
        note_max = notes[0]["note"]
        connus = self.dao.trajets_connus(utilisateur_id)

        # Vols à venir depuis son aéroport, regroupés par trajet (moins chers d'abord)
        candidats = self.recommandation_dao.lister_candidats_accueil(
            preferences.aeroport_habituel, DEVISE_REFERENCE, aller_retour)
        vols_par_trajet: dict[tuple[str, str], list] = {}
        for vol in candidats:
            o, d = vol.origine.strip().upper(), vol.destination.strip().upper()
            cle = (min(o, d), max(o, d))
            if cle in note_par_trajet:
                vols_par_trajet.setdefault(cle, []).append(vol)
        for vols in vols_par_trajet.values():
            vols.sort(key=lambda v: (v.prix, v.date_depart, str(v.id)))

        # Nouveaux trajets d'abord, puis ceux déjà consultés ; meilleure note d'abord
        ordre = sorted(vols_par_trajet, key=lambda c: (c in connus, -note_par_trajet[c]["note"]))
        nombre_voulu = max(1, min(limite, 12))
        selection: list[Recommandation] = []
        # 1er passage : un vol par trajet ; 2e passage (si peu de trajets) : un second vol
        for passage in (0, 1):
            for cle in ordre:
                if len(selection) >= nombre_voulu or passage >= len(vols_par_trajet[cle]):
                    continue
                vol = vols_par_trajet[cle][passage]
                n = note_par_trajet[cle]
                score = n["note"] / note_max
                membres = n["membres"]
                texte = f"{membres} voyageur{'s' if membres > 1 else ''} comme vous {'ont' if membres > 1 else 'a'} aimé ce trajet"
                if cle in connus:
                    texte += " (déjà consulté)"
                explication = f"Groupe « {nom} » : {texte}"
                selection.append(Recommandation(
                    vol=vol, rang=len(selection) + 1, score=score,
                    score_b=score, explication=explication[:255],
                ))
        return selection

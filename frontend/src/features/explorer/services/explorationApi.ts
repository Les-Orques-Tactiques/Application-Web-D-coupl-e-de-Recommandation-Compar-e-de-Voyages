import { appelerApi } from "@/lib/clientApi";
import type { RechercheHistorique } from "../utils/types";

export type { RechercheHistorique } from "../utils/types";

// --- Types (miroirs des schémas Pydantic) -------------------------------
// UUID, date et datetime sont sérialisés en string (ISO 8601) par FastAPI.
// Les types Aeroport et Pays vivent dans features/referentiel.

// RechercheVolsIn (POST /vols/recherche)
export interface RechercheVols {
  origine: string;                 // code IATA, 3 lettres
  destination: string;
  date_depart: string;             // "YYYY-MM-DD", pas dans le passé
  aller_retour?: boolean;          // défaut backend : true
  date_retour?: string | null;     // requise si aller_retour
  passagers?: number;              // 1..9
  budget?: number | null;          // par personne
  escales_max?: number | null;     // 0..5 (0 = direct)
  compagnies?: string[];           // max 20
  duree_max_min?: number | null;
  tolerance_jours?: number;        // 0..14, défaut 7
  tri?: "prix" | "duree" | "escales" | "pertinence";
  limite?: number;                 // 1..100, défaut 50
  decalage?: number;
}

// VolOut
export interface Vol {
  id: string;
  origine: string;
  destination: string;
  ville_origine: string | null;
  ville_destination: string | null;
  date_depart: string;
  date_retour: string | null;
  aller_retour: boolean;
  prix: number;
  devise: string;
  compagnie_aller: string;
  code_compagnie_aller?: string | null;
  duree_aller_min: number;
  escales_aller: number;
  compagnie_retour: string | null;
  duree_retour_min: number | null;
  escales_retour: number | null;
  heure_depart_aller: string | null;  // "HH:MM:SS", heure locale du 1er segment aller
  simulee: boolean;
  observe_le: string | null;
  depart_aller_local: string | null;
  arrivee_aller_locale: string | null;
  depart_retour_local: string | null;
  arrivee_retour_locale: string | null;
  rang?: number;
  score?: number;
  explication?: string | null;
}

// --- Vols ---------------------------------------------------------------

export const rechercherVols = (criteres: RechercheVols) =>
  appelerApi<Vol[]>("/api/vols/recherche", { methode: "POST", corps: criteres });

export const lireVol = (volId: string) => appelerApi<Vol>(`/api/vols/${volId}`);

// --- Réservation --------------------------------------------------------
// ReservationOut. Le backend ne renvoie que des URL http(s).
export interface LienReservation {
  url: string;
  fournisseur: string;     // nom du vendeur (compagnie ou agence), sinon son domaine
  exact?: boolean;       // false : site de la compagnie, pas la page de l'itinéraire
}

export interface Reservation {
  vol_id: string;
  liens: LienReservation[];
  obtenus_le: string | null;      // ISO 8601
}

/**
 * Demande les liens de réservation d'un vol (POST, avec CSRF : c'est un appel d'écriture).
 * Un vol à venir reçoit toujours un lien : à défaut de page précise (Ignav sans lien, quota,
 * panne), le backend renvoie le site de la compagnie avec exact = false.
 * Erreurs : 404 (vol introuvable ou déjà parti), 429 (20 par minute).
 */
export const obtenirLiensReservation = (volId: string) =>
  appelerApi<Reservation>(`/api/vols/${volId}/reservation`, { methode: "POST" });

// --- Historique ---------------------------------------------------------

export const lireHistorique = (limite = 20, decalage = 0) =>
  appelerApi<RechercheHistorique[]>(
    `/api/utilisateurs/moi/recherches?limite=${limite}&decalage=${decalage}`,
  );

export const relancerRecherche = (id: string) =>
  appelerApi<Vol[]>(`/api/utilisateurs/moi/recherches/${id}/relancer`, { methode: "POST" });

export async function supprimerRecherche(id: string): Promise<void> {
  await appelerApi<void>(`/api/utilisateurs/moi/recherches/${id}`, { methode: "DELETE" });
}

export const viderHistorique = () =>
  appelerApi<{ supprimees: number }>("/api/utilisateurs/moi/recherches", {
    methode: "DELETE",
  });

// --- Favoris -------------------------------------------------------------
// GET : les 50 plus récents par défaut. POST et DELETE sont idempotents (204) :
// rejouer une requête ne produit ni erreur ni doublon.

export const lireFavoris = () => appelerApi<Vol[]>("/api/utilisateurs/moi/favoris");

export async function definirFavori(volId: string, favori: boolean): Promise<void> {
  await appelerApi<void>(`/api/utilisateurs/moi/favoris/${volId}`, {
    methode: favori ? "POST" : "DELETE",
  });
}
export const listerCompagnies = () => appelerApi<string[]>("/api/vols/compagnies");

// DatesDisponiblesOut (GET /vols/dates-disponibles) : jours qui ont au moins un vol en base.
export interface DatesDisponibles {
  departs: string[];   // "YYYY-MM-DD", triés
  retours: string[];   // vide pour un aller simple ; toutes les dates retour disponibles pour la liaison
}

export const lireDatesDisponibles = (
  c: { origine: string; destination: string; aller_retour: boolean; date_depart?: string | null },
  signal?: AbortSignal,
) => {
  const requete = new URLSearchParams({
    origine: c.origine,
    destination: c.destination,
    aller_retour: String(c.aller_retour),
  });
  if (c.date_depart) requete.set("date_depart", c.date_depart);
  return appelerApi<DatesDisponibles>(`/api/vols/dates-disponibles?${requete}`, { signal });
};

// approche : "A" = sélection d'origine, "B" = k-prototypes (bouton de l'en-tête)
export const lireRecommandations = (allerRetour = true, approche: "A" | "B" = "A", signal?: AbortSignal) =>
  appelerApi<Vol[]>(`/api/recommandations?limite=6&aller_retour=${allerRetour}&approche=${approche}`, { signal });
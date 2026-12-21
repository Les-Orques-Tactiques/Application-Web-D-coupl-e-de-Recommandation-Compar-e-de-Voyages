/** Un vol tel qu'affiché sur la page (démo, ou converti depuis l'API). */
export type Vol = {
  id: string;
  compagnie: string;
  code: string;          // 2 lettres affichées dans la pastille
  depart: string; // "09:40"
  arrivee: string;
  duree: number;         // en minutes
  prix: number;
  escale: string | null; // null = vol direct
  message: string;       // explication de la recommandation
  lieuDepart: string;    // "LYS · Lyon"
  lieuArrivee: string;
  dateDepart?: string;     // "2027-06-12"
  dateRetour?: string;      // "2027-06-19"
  departRetour?: string;    // "18:20"
  arriveeRetour?: string;   // "21:05"
  dureeRetour?: number;     // en minutes
  escaleRetour?: string | null; // null = direct
};

/** Ce que la personne tape dans le résumé et le formulaire de modification. */
export type SaisieRecherche = {
  origine: string;       // saisie libre, ex. "Lyon LYS"
  destination: string;
  aller: string;         // "2027-06-12"
  retour: string;
  allerRetour: boolean;
  passagers: number;
};

export type Filtres = {
  budget: number | null; // null = sans limite
  dureeMax: number | null;// en heures, null = sans limite
  directs: boolean;
  escales: boolean;
  // On garde les compagnies DÉCOCHÉES : après une nouvelle recherche,
  // les nouvelles compagnies sont donc cochées automatiquement.
  compagniesExclues: string[];
};

export type Tri = "pertinence" | "prix" | "duree" | "depart";
export type Avis = "oui" | "non";


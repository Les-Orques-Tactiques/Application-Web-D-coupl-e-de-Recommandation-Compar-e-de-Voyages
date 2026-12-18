import type { Vol } from "../services/explorationApi";

// Dernières recommandations reçues, par compte et par type de trajet. On les affiche tout
// de suite, puis on les remplace par la réponse du serveur (rafraîchissement en arrière-plan).
// La clé contient l'identifiant du compte : on ne montre jamais les vols d'une autre personne.
const DUREE_MAX_MS = 30 * 60 * 1000; // au-delà, d'anciens prix passeraient pour actuels
type Entree = { enregistreLe: number; vols: Vol[] };
const memoire = new Map<string, Entree>();

// L'approche (A ou B) fait partie de la clé : en changeant d'algorithme,
// on ne voit jamais, même un instant, les vols de l'autre.
const cle = (utilisateurId: string, allerRetour: boolean, approche: string) =>
  `recommandations:${utilisateurId}:${allerRetour ? "ar" : "as"}:${approche}`;

export function lireCache(utilisateurId: string | undefined, allerRetour: boolean, approche = "A"): Vol[] | null {
  if (!utilisateurId) return null;
  const k = cle(utilisateurId, allerRetour, approche);
  let entree = memoire.get(k);
  if (!entree) {
    try {
      const brut = sessionStorage.getItem(k);
      entree = brut ? (JSON.parse(brut) as Entree) : undefined;
    } catch {
      entree = undefined; // stockage indisponible ou contenu illisible : pas de cache
    }
  }
  if (!entree || !Array.isArray(entree.vols) || Date.now() - entree.enregistreLe > DUREE_MAX_MS) return null;
  memoire.set(k, entree);
  return entree.vols;
}

export function ecrireCache(utilisateurId: string | undefined, allerRetour: boolean, vols: Vol[], approche = "A"): void {
  if (!utilisateurId) return;
  const k = cle(utilisateurId, allerRetour, approche);
  const entree: Entree = { enregistreLe: Date.now(), vols };
  memoire.set(k, entree);
  try {
    sessionStorage.setItem(k, JSON.stringify(entree));
  } catch {
    /* stockage plein ou refusé : le cache mémoire suffit */
  }
}

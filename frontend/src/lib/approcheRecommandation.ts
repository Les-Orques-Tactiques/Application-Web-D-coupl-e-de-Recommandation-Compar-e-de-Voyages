import { useEffect, useState } from "react";

/**
 * Algorithme de recommandation choisi avec le bouton de l'en-tête.
 * A = sélection d'origine (règles) · B = k-prototypes (« voyageurs comme vous »).
 * Le choix est gardé dans le navigateur (localStorage) : il reste actif
 * quand on change de page, recharge l'application ou revient plus tard.
 */
export type Approche = "A" | "B";

const CLE = "orca:approche-recommandation";
const EVENEMENT = "orca:approche-changee";

export function lireApproche(): Approche {
  try {
    return localStorage.getItem(CLE) === "B" ? "B" : "A";
  } catch {
    return "A"; // stockage indisponible : comportement d'origine
  }
}

export function ecrireApproche(approche: Approche): void {
  try {
    localStorage.setItem(CLE, approche);
  } catch {
    /* stockage refusé : le choix vaut seulement pour cette page */
  }
  // Prévient les autres composants (en-tête, page Explorer) du changement
  window.dispatchEvent(new CustomEvent<Approche>(EVENEMENT, { detail: approche }));
}

/** Valeur courante + fonction pour la changer, synchronisées partout (et entre onglets). */
export function useApproche(): [Approche, (a: Approche) => void] {
  const [approche, setApproche] = useState<Approche>(lireApproche);

  useEffect(() => {
    const surChangement = () => setApproche(lireApproche());
    window.addEventListener(EVENEMENT, surChangement);
    window.addEventListener("storage", surChangement); // autre onglet du navigateur
    return () => {
      window.removeEventListener(EVENEMENT, surChangement);
      window.removeEventListener("storage", surChangement);
    };
  }, []);

  return [approche, ecrireApproche];
}

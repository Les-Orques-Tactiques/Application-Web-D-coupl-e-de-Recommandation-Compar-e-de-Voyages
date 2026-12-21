import { useState, type ReactNode } from "react";
import { CalendarRange } from "lucide-react";
import { boutonSecondaire } from "../utils/styles";
import type { Vol } from "../utils/types";

/** Nombre de cartes ajoutées à chaque clic sur « Afficher plus ». */
const PAS_AFFICHAGE = 10;

type PropsBandeDatesProches = {
    /** Vols voisins à afficher (déjà filtrés, triés, groupés par aller si besoin) ; null = pas encore demandés. */
    vols: Vol[] | null;
    enCours: boolean;
    toleranceJours: number;
    onCharger: () => void;
    onMasquer: () => void;
    /** Même carte que la liste principale (étape aller : « Choisir cet aller », prix masqué…). */
    rendreCarte: (vol: Vol, index: number) => ReactNode;
};

/**
 * Sous les résultats : bouton « dates proches », puis une bande séparée
 * avec les vols à ±toleranceJours jours (hors dates exactes), triés par date puis par prix.
 * Les cartes et le parcours (choix de l'aller, puis du retour) sont ceux de la liste principale.
 */
export function BandeDatesProches({ vols, enCours, toleranceJours, onCharger, onMasquer, rendreCarte }: PropsBandeDatesProches) {
    const [nbAffiches, setNbAffiches] = useState(PAS_AFFICHAGE);

    if (vols === null) {
        return (
     <div className="mt-6 flex justify-center">
  <button
      type="button"
      onClick={() => {
          setNbAffiches(PAS_AFFICHAGE);
          onCharger();
      }}
      disabled={enCours}
      className={`${boutonSecondaire} inline-flex items-center gap-2 disabled:opacity-60`}
  >
      <CalendarRange aria-hidden="true" className="size-4" />
      {enCours ? "Recherche des dates proches…" : `Voir les vols à des dates proches (±${toleranceJours} jours)`}
  </button>
     </div>
        );
    }

    const visibles = vols.slice(0, nbAffiches);
    const restants = vols.length - visibles.length;

    return (
        <section aria-labelledby="titre-dates-proches" className="mt-8">
     <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-principal/40 bg-menthe p-4">
         <div>
      <h2 id="titre-dates-proches" className="flex items-center gap-2 text-base text-encre">
   <CalendarRange aria-hidden="true" className="size-4 text-principal" />
          Ces dates pourraient aussi vous intéresser
      </h2>
      <p className="mt-1 text-[11px] text-attenue">
   {vols.length === 0
       ? `Aucun autre vol à ±${toleranceJours} jours de vos dates avec ces filtres.`
       : `${vols.length} proposition${vols.length > 1 ? "s" : ""} à ±${toleranceJours} jours de vos dates, du plus tôt au plus tard, puis du moins cher au plus cher.`}
      </p>
         </div>
  <button type="button" onClick={onMasquer} className="text-[11px] font-medium text-principal hover:underline">
      Masquer
  </button>
     </div>

     <div className="space-y-4">{visibles.map((vol, index) => rendreCarte(vol, index))}</div>

     {restants > 0 && (
         <div className="mt-4 flex justify-center">
      <button type="button" onClick={() => setNbAffiches(n => n + PAS_AFFICHAGE)} className={boutonSecondaire}>
   Afficher {Math.min(PAS_AFFICHAGE, restants)} de plus ({restants} restante{restants > 1 ? "s" : ""})
      </button>
  </div>
            )}
        </section>
    );
}

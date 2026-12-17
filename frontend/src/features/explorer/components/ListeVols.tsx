import type { Vol } from "../services/explorationApi";
import { CarteVol } from "./CarteVol";
import { Encart } from "./Encart";

type Props = {
  vols: Vol[];
  favorisIds: Set<string>;
  favorisEnCours: Set<string>;
  onBasculerFavori: (vol: Vol) => void;
  /** Facultatif : si fourni, chaque carte affiche un bouton « Voir le vol ». */
  onVoir?: (vol: Vol) => void;
  messageSiVide: string;
  /** Chargement en cours et rien à montrer : cartes d'attente au lieu d'un texte. */
  chargement?: boolean;
};

export function ListeVols({ vols, favorisIds, favorisEnCours, onBasculerFavori, onVoir, messageSiVide, chargement = false }: Props) {
  if (vols.length === 0 && chargement) return <CartesAttente />;
  if (vols.length === 0) return <Encart>{messageSiVide}</Encart>;

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {vols.map(vol => (
        <CarteVol
          key={vol.id}
          vol={vol}
          favori={favorisIds.has(vol.id)}
          enCours={favorisEnCours.has(vol.id)}
          onBasculerFavori={onBasculerFavori}
          // ListeVols ne fait que transmettre : c'est la carte qui affiche le bouton
          onVoir={onVoir}
        />
      ))}
    </div>
  );
}

/** Six cartes grisées qui pulsent : la page garde sa forme pendant que les vols arrivent. */
function CartesAttente() {
  return (
    <div
      className="grid gap-4 md:grid-cols-2 lg:grid-cols-3"
      role="status"
      aria-busy="true"
      aria-label="Chargement des recommandations"
    >
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="h-[330px] animate-pulse rounded-2xl border border-trait bg-white p-5">
          <div className="h-4 w-1/3 rounded bg-menthe" />
          <div className="mt-6 h-8 w-2/3 rounded bg-menthe" />
          <div className="mt-8 h-8 w-2/3 rounded bg-menthe" />
          <div className="mt-8 h-16 rounded-xl bg-menthe" />
          <div className="mt-6 h-10 w-1/2 rounded bg-menthe" />
        </div>
      ))}
    </div>
  );
}

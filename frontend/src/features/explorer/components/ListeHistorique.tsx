import { ArrowRight, CalendarDays, Plane, Trash2, Users } from "lucide-react";
import type { RechercheHistorique } from "../services/explorationApi";
import { formaterDate } from "../utils/formatage";
import { Encart } from "./Encart";

type Props = {
  historique: RechercheHistorique[];
  chargement: boolean;
  onReprendre: (recherche: RechercheHistorique) => void;
  selection?: Set<string>;
  onSelection?: (id: string) => void;
  onSupprimer?: (recherche: RechercheHistorique) => void;
  suppressionEnCours?: boolean;
};

export function ListeHistorique({ historique, chargement, onReprendre, selection, onSelection, onSupprimer, suppressionEnCours = false }: Props) {
  if (chargement) return <Encart>Chargement de votre historique…</Encart>;
  if (historique.length === 0) return <Encart>Aucune recherche enregistrée pour le moment.</Encart>;

  return (
    <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {historique.map(recherche => (
        <li key={recherche.id} className="flex min-w-0 flex-col rounded-2xl border border-trait bg-white p-5 text-encre">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2.5 text-[12px] text-attenue">
              <span className="grid size-7 shrink-0 place-items-center rounded-md bg-menthe text-principal">
                <Plane aria-hidden="true" className="size-4" />
              </span>
              {recherche.aller_retour ? "Aller-retour" : "Aller simple"}
            </div>
            {onSelection && selection && (
              <input
                type="checkbox"
                aria-label={`Sélectionner la recherche ${recherche.origine ?? "Départ"} vers ${recherche.destination ?? "Destination"}`}
                checked={selection.has(recherche.id)}
                disabled={suppressionEnCours}
                onChange={() => onSelection(recherche.id)}
                className="size-5 shrink-0 accent-principal"
              />
            )}
          </div>
          <h3 className="mt-5 break-words text-lg font-semibold leading-snug text-encre">
            {recherche.origine ?? "Départ"} → {recherche.ville_destination ?? recherche.destination ?? "Destination"}
          </h3>
          <div className="mt-4 space-y-2 text-[13px] text-attenue">
            <p className="flex items-start gap-2">
              <CalendarDays aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-principal" />
              <span>
                {recherche.date_depart ? formaterDate(recherche.date_depart) : "Date non renseignée"}
                {recherche.aller_retour && recherche.date_retour && ` au ${formaterDate(recherche.date_retour)}`}
              </span>
            </p>
            <p className="flex items-center gap-2">
              <Users aria-hidden="true" className="size-4 shrink-0 text-principal" />
              {recherche.nb_passagers} {recherche.nb_passagers > 1 ? "passagers" : "passager"}
            </p>
          </div>
          {!recherche.relancable && (
            <p className="mt-4 text-xs text-attenue">Recherche indisponible : aéroport supprimé.</p>
          )}
          <div className="mt-auto flex flex-wrap items-center gap-2 pt-5">
            <button
              type="button"
              disabled={!recherche.relancable || suppressionEnCours}
              onClick={() => onReprendre(recherche)}
              className="inline-flex items-center gap-2 rounded-lg bg-principal px-4 py-2 text-[13px] font-medium text-white hover:bg-principal-fonce disabled:cursor-not-allowed disabled:opacity-40"
            >
              Reprendre <ArrowRight aria-hidden="true" className="size-4" />
            </button>
            {onSupprimer && (
              <button
                type="button"
                disabled={suppressionEnCours}
                onClick={() => onSupprimer(recherche)}
                aria-label={`Supprimer la recherche ${recherche.origine ?? "Départ"} vers ${recherche.destination ?? "Destination"}`}
                className="inline-flex items-center gap-2 rounded-lg border border-trait px-3 py-2 text-[13px] font-medium text-encre hover:border-erreur hover:text-erreur disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Trash2 aria-hidden="true" className="size-4" /> Supprimer
              </button>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
import { useEffect, type ReactNode, type SubmitEvent } from "react";
import { ArrowLeft, ArrowRight, Search, User, Wallet, type LucideIcon } from "lucide-react";
import { Bouton } from "@/components/ui/Bouton";
import { SelecteurDate } from "@/components/ui/SelecteurDate";
import { ChampAeroport } from "@/features/referentiel";
import type { CriteresRecherche } from "../hooks/useExplorer";
import { useDatesDisponibles } from "../hooks/useDatesDisponibles";

type Props = {
  criteres: CriteresRecherche;
  onChange: (criteres: CriteresRecherche) => void;
  onRechercher: () => void;
  enCours: boolean;
};

// Classes communes à tous les <input> / <select> du formulaire
const classeSaisie = "w-full min-w-0 bg-transparent py-2.5 text-[13px] text-encre outline-none disabled:opacity-40";

/**
 * Formulaire « contrôlé » : il n'a pas d'état à lui. Il affiche les critères
 * reçus et prévient la page à chaque modification (onChange).
 */
export function FormulaireRecherche({ criteres, onChange, onRechercher, enCours }: Props) {
  // Modifie UN critère en gardant tous les autres.
  // <K extends keyof …> : TypeScript vérifie que la valeur a le bon type pour cette clé.
  function modifier<K extends keyof CriteresRecherche>(cle: K, valeur: CriteresRecherche[K]) {
    onChange({ ...criteres, [cle]: valeur });
  }

  function soumettre(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault(); // empêche le rechargement de la page
    onRechercher();
  }

  // Jours qui ont des vols en base pour cette route et ce type de trajet.
  const dates = useDatesDisponibles(
    criteres.origine || null,
    criteres.destination || null,
    criteres.aller_retour,
    criteres.date_depart || null,
  );

  // Route ou type de trajet modifié : une date devenue impossible est retirée,
  // pour que la personne en choisisse une autre dans le calendrier.
  useEffect(() => {
    if (dates.departs && criteres.date_depart && !dates.departs.has(criteres.date_depart)) {
      onChange({ ...criteres, date_depart: "", date_retour: null });
    } else if (dates.retours && criteres.date_retour && !dates.retours.has(criteres.date_retour)) {
      onChange({ ...criteres, date_retour: null });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- réagit uniquement aux nouvelles disponibilités
  }, [dates.departs, dates.retours]);

  const routeChoisie = Boolean(criteres.origine && criteres.destination);
  const datesCompletes = Boolean(criteres.date_depart) && (!criteres.aller_retour || Boolean(criteres.date_retour));

  return (
    <form onSubmit={soumettre} className="mt-6 bg-white p-5 sm:p-8">
      {/* Type de voyage */}
      <div role="group" aria-label="Type de voyage" className="flex gap-2">
        <BoutonTypeVoyage actif={criteres.aller_retour} onClick={() => modifier("aller_retour", true)} allerRetour>
          <span className="inline-flex items-center gap-2">
            <span>Aller</span>
            <span className="relative inline-block h-7 w-5 shrink-0" aria-hidden="true">
              <ArrowRight className="absolute left-1/2 top-0 size-3.5 -translate-x-1/2" />
              <ArrowLeft className="absolute bottom-0 left-1/2 size-3.5 -translate-x-1/2" />
            </span>
            <span>Retour</span>
          </span>
        </BoutonTypeVoyage>
 <BoutonTypeVoyage actif={!criteres.aller_retour} onClick={() => modifier("aller_retour", false)}>
          Aller simple
 </BoutonTypeVoyage>
      </div>

      {/* Départ et destination */}
      <div className="mt-5 grid gap-5 md:grid-cols-2">
 <ChampAeroport
          libelle="Au départ de"
          code={criteres.origine}
          onChoisir={a => modifier("origine", a.code_iata)}
          onEffacer={() => modifier("origine", "")}
        />
        <ChampAeroport
   libelle="Envie d’aller à"
          code={criteres.destination}
   onChoisir={a => modifier("destination", a.code_iata)}
          onEffacer={() => modifier("destination", "")}
        />
      </div>

      {/* Une colonne sur petit mobile pour préserver les libellés et les champs date. */}
      <div className="mt-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
 <SelecteurDate
          libelle="Date de départ"
   valeur={criteres.date_depart}
   onChoisir={jour => modifier("date_depart", jour)}
   joursDisponibles={dates.departs}
   chargement={dates.chargementDeparts}
   desactive={!routeChoisie}
          indication={routeChoisie ? "Choisir une date" : "Choisissez d’abord départ et destination"}
        />
        <SelecteurDate
   libelle="Date de retour"
   valeur={criteres.date_retour ?? ""}
   onChoisir={jour => modifier("date_retour", jour)}
   joursDisponibles={dates.retours}
          chargement={dates.chargementRetours}
          dateMin={criteres.date_depart || undefined}
          desactive={!criteres.aller_retour || !routeChoisie || !criteres.date_depart}
   indication={criteres.aller_retour ? "Choisissez d’abord l’aller" : "Aller simple : pas de retour"}
 />
        <ChampRecherche libelle="Passagers" icone={User}>
          <select
            className={classeSaisie}
     value={criteres.nb_passagers}
     onChange={e => modifier("nb_passagers", Number(e.target.value))}
          >
     <option value={1}>1 adulte</option>
     <option value={2}>2 adultes</option>
     <option value={3}>3 adultes</option>
          </select>
        </ChampRecherche>
        <ChampRecherche libelle={`Budget max. par personne${criteres.aller_retour ? " (A/R)" : ""} · €`}>
          <input
            type="number"
            min={1}
            placeholder="Sans limite"
            aria-label="Budget maximum par personne"
            className={classeSaisie}
            value={criteres.budget_max ?? ""}
            onChange={e => modifier("budget_max", e.target.value === "" ? null : Number(e.target.value))}
          />
        </ChampRecherche>
      </div>

      {/* Préférences + bouton de recherche */}
      <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap gap-5 text-[13px] text-encre">
   <label className="flex items-center gap-2">
     <input
       type="checkbox"
       className="accent-principal"
       checked={criteres.direct_seulement}
       onChange={e => modifier("direct_seulement", e.target.checked)}
     />
            Vols directs uniquement
          </label>
        </div>
        <Bouton type="submit" disabled={enCours || !routeChoisie || !datesCompletes}>
          {enCours ? "Recherche…" : "Trouver mes vols"}
   <Search aria-hidden="true" className="size-4" />
        </Bouton>
      </div>
    </form>
  );
}

/** Libellé + cadre arrondi avec une icône optionnelle à gauche */
function ChampRecherche({ libelle, icone: Icone, children }: { libelle: string; icone?: LucideIcon; children: ReactNode }) {
  return (
    <label className="block min-w-0">
      <span className="mb-1.5 block text-[11px] font-semibold text-encre">{libelle}</span>
      {/* focus-within : la bordure change de couleur quand le champ intérieur a le focus */}
      <div className="flex min-h-11 items-center gap-2 rounded-lg border border-trait bg-white px-3 focus-within:border-principal">
 {Icone && <Icone aria-hidden="true" className="size-4 shrink-0 text-principal" />}
        {children}
      </div>
    </label>
  );
}

function BoutonTypeVoyage({
  actif,
  onClick,
  children,
  allerRetour = false,
}: {
  actif: boolean;
  onClick: () => void;
  children: ReactNode;
  allerRetour?: boolean;
}) {
  return (
    <button
      type="button"
      aria-pressed={actif}
      onClick={onClick}
      className={`inline-flex min-h-11 items-center justify-center border px-4 py-2 text-[13px] font-semibold transition-all duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-principal ${
        actif
          ? "border-profond bg-profond text-white shadow-sm hover:bg-[#0a4b56]"
          : "border-trait bg-white text-encre hover:border-principal hover:bg-fond hover:text-principal"
      }`}
    >
      {allerRetour ? <span className="inline-flex items-center gap-1.5">{children}</span> : children}
    </button>
  );
}

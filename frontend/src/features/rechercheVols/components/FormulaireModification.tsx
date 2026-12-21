import { SelecteurDate } from "@/components/ui/SelecteurDate";
import { useDatesDisponibles } from "@/features/explorer";
import { NOMBRES_PASSAGERS } from "../utils/constantes";
import { extraireCodeIata } from "../utils/recherche";
import { boutonSecondaire } from "../utils/styles";
import type { SaisieRecherche } from "../utils/types";

type PropsFormulaireModification = {
    saisie: SaisieRecherche;
    budget: number | null;
    enCours: boolean;
    erreur: string | null;
    onModifier: (changements: Partial<SaisieRecherche>) => void;
    onChangerBudget: (budget: number | null) => void;
    onRechercher: () => void;
    onFermer: () => void;
};

const etiquette = "grid gap-2 text-xs text-attenue";
const champ = "rounded-lg border border-trait bg-white p-2 text-encre disabled:opacity-50";
const champDate = "flex w-full items-center rounded-lg border border-trait bg-white p-2 text-left text-[13px] text-encre disabled:opacity-50";

/** Panneau ouvert par « Modifier la recherche ». Un vrai <form> : Entrée lance la recherche. */
export function FormulaireModification({
    saisie, budget, enCours, erreur, onModifier, onChangerBudget, onRechercher, onFermer,
}: PropsFormulaireModification) {
    // Jours qui ont des vols en base pour cette route et ce type de trajet.
    const origine = extraireCodeIata(saisie.origine);
    const destination = extraireCodeIata(saisie.destination);
    const dates = useDatesDisponibles(origine, destination, saisie.allerRetour, saisie.aller || null);

    // Une date déjà saisie mais absente de la base : on ne la retire pas en silence,
    // on l'affiche en rouge et on bloque la recherche jusqu'à ce qu'une autre soit choisie.
    const allerImpossible = Boolean(saisie.aller) && dates.departs !== null && !dates.departs.has(saisie.aller);
    const retourImpossible =
        saisie.allerRetour && Boolean(saisie.retour) && dates.retours !== null && !dates.retours.has(saisie.retour);

    return (
        <form
            onSubmit={e => {
                e.preventDefault(); // empêche le rechargement de la page
                onRechercher();
            }}
            className="mt-3 flex flex-wrap items-end gap-4 rounded-xl border border-trait bg-white p-5"
        >
            <SelecteurDate
                libelle="Aller"
                valeur={saisie.aller}
                onChoisir={jour => onModifier({ aller: jour })}
                joursDisponibles={dates.departs}
                chargement={dates.chargementDeparts}
                classeRacine={`${etiquette} w-44`}
                classeLibelle=""
                classeBouton={champDate}
                avecIcone={false}
            />

            <SelecteurDate
                libelle="Retour"
                valeur={saisie.retour}
                onChoisir={jour => onModifier({ retour: jour })}
                joursDisponibles={dates.retours}
                chargement={dates.chargementRetours}
                dateMin={saisie.aller || undefined}
                desactive={!saisie.allerRetour || !saisie.aller}
                indication={saisie.allerRetour ? "Choisissez d’abord l’aller" : "Aller simple"}
                classeRacine={`${etiquette} w-44`}
                classeLibelle=""
                classeBouton={champDate}
                avecIcone={false}
            />

            <label className={etiquette}>
                Trajet
                <select
                    value={saisie.allerRetour ? "aller-retour" : "aller-simple"}
                    onChange={e => onModifier({ allerRetour: e.target.value === "aller-retour" })}
                    className={champ}
                >
                    <option value="aller-retour">Aller-retour</option>
                    <option value="aller-simple">Aller simple</option>
                </select>
            </label>

            <label className={etiquette}>
                Passagers
                <select
                    value={saisie.passagers}
                    onChange={e => onModifier({ passagers: Number(e.target.value) })}
                    className={champ}
                >
                    {NOMBRES_PASSAGERS.map(n => (
                        <option key={n} value={n}>{n} adulte{n > 1 ? "s" : ""}</option>
                    ))}
                </select>
            </label>

            <label className={etiquette}>
                Budget maximum (€, vide = sans limite)
                <input
                    type="number"
                    min={1}
                    value={budget ?? ""}
                    placeholder="Sans limite"
                    onChange={e => onChangerBudget(e.target.value === "" ? null : Number(e.target.value))}
                    className={`${champ} w-36`}
                />
            </label>

            <button type="submit" className={boutonSecondaire} disabled={enCours || allerImpossible || retourImpossible}>
                {enCours ? "Recherche…" : "Rechercher dans la base"}
            </button>
            <button type="button" className={boutonSecondaire} onClick={onFermer}>
                Fermer
            </button>

            {(allerImpossible || retourImpossible) && (
                <p role="alert" className="w-full rounded-lg bg-erreur-fond px-4 py-3 text-xs text-erreur">
                    Aucun vol n’est enregistré à {allerImpossible ? "cette date d’aller" : "cette date de retour"}{" "}
                    pour cette liaison. Choisissez une date disponible (en noir) dans le calendrier.
                </p>
            )}

            <p className="w-full text-xs text-attenue">
                Pour les villes, indiquez aussi le code IATA à trois lettres (ex. Paris CDG).
                La recherche utilise les vols enregistrés dans la base.
            </p>
            {erreur && (
                <p role="alert" className="w-full rounded-lg bg-erreur-fond px-4 py-3 text-xs text-erreur">
                    {erreur}
                </p>
            )}
        </form>
    );
}
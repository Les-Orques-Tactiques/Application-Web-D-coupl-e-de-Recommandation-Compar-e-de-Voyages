import { ArrowLeft, ArrowRight, Heart, Sparkles, Plane, ThumbsDown, ThumbsUp } from "lucide-react";
import { formaterEuros } from "@/lib/devises";
import { dureeLisible } from "../utils/formats";
import { boutonPrincipal, boutonSecondaire } from "../utils/styles";
import type { Avis, Vol } from "../utils/types";

function dateCourte(iso?: string): string | null {
    if (!iso) return null;
    return new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
}
const BOUTONS_AVIS = [
    { valeur: "oui", Icone: ThumbsUp, libelle: "Ce vol me correspond" },
    { valeur: "non", Icone: ThumbsDown, libelle: "Ce vol ne me correspond pas" },
] as const;

type PropsCarteVol = {
    vol: Vol;
    rang: number;
    meilleur: boolean;
    favori: boolean;
    avis?: Avis;
    dates: string;
    allerRetour: boolean;
    onBasculerFavori: () => void;
    onDonnerAvis: (avis: Avis) => void;
    onVoir: () => void;
    libelleAction?: string;
    /** Texte sous le prix (par défaut : « aller-retour / pers. » ou « aller simple / pers. »). */
    legendePrix?: string;
    /** Étape « aller » d'un aller-retour : le prix n'est connu qu'une fois le retour choisi. */
    masquerPrix?: boolean;
};

export function CarteVol({ vol, rang, meilleur, favori, avis, dates, allerRetour, onBasculerFavori, onDonnerAvis, onVoir, libelleAction, legendePrix, masquerPrix = false }: PropsCarteVol) {
    return (
        <article className={`rounded-lg border bg-white p-5 transition-shadow duration-200 hover:shadow-sm ${meilleur ? "border-principal/40" : "border-trait"}`}>
            {/* Ligne 1 : rang, compagnie, badge, favori */}
            <div className="flex items-center gap-2 text-[11px]">
                <span className="mr-1 text-attenue">{String(rang).padStart(2, "0")}</span>
                <span className="flex size-7 items-center justify-center rounded-md bg-menthe text-[10px] text-principal">{vol.code}</span>
                <h3 className="text-encre">{vol.compagnie}</h3>
                <span className="text-attenue">· {dateCourte(vol.dateDepart) ?? dates}</span>
                {meilleur && (
                    <span className="rounded-full bg-citron px-2 py-1 text-[9px] font-semibold text-profond">Meilleur équilibre</span>
                )}
                <button
                    type="button"
                    aria-label={favori ? `Retirer ${vol.compagnie} des favoris` : `Ajouter ${vol.compagnie} aux favoris`}
                    aria-pressed={favori}
                    onClick={onBasculerFavori}
                    className={`ml-auto rounded p-1 text-principal ${favori ? "bg-menthe" : "hover:bg-fond"}`}
                >
                    <Heart aria-hidden="true" className={`size-4 ${favori ? "fill-principal" : ""}`} />
                </button>
            </div>

            {/* Horaires (à gauche) + prix (à droite, centré verticalement sur l'aller ET le retour) */}
            <div className="mt-4 grid gap-4 sm:grid-cols-[minmax(0,1fr)_115px] sm:items-center">
                {/* Colonnes communes à l'aller et au retour (subgrid) : tout reste aligné */}
                <div className="grid grid-cols-[auto_1fr_auto] items-center gap-x-4 gap-y-3">
                    {/* Aller */}
                    <div className="col-span-full grid grid-cols-subgrid items-center">
                        <span className="col-span-full mb-1 inline-flex items-center gap-1 text-[10px] font-medium uppercase tracking-wide text-principal">
                            Aller <ArrowRight aria-hidden="true" className="size-3" />
                        </span>
                        <div>
                            <p className="text-2xl font-semibold tracking-tight text-encre">{vol.depart}</p>
                            <p className="mt-1 text-[10px] text-attenue">{vol.lieuDepart}</p>
                        </div>
                        <div className="text-center">
                            <p className="mb-2 text-[10px] text-attenue">{dureeLisible(vol.duree)}</p>
                            <div className="relative h-px bg-trait">
                                <span className="absolute -top-0.5 left-0 size-1 rounded-full bg-principal" />
                                <Plane aria-hidden="true" className="absolute -top-1.5 right-0 size-3 bg-white pl-0.5 text-principal" />
                            </div>
                            <p className="mt-2 text-[9px] text-principal">{vol.escale ?? "Direct"}</p>
                        </div>
                        <div>
                            <p className="text-2xl font-semibold tracking-tight text-encre">{vol.arrivee}</p>
                            <p className="mt-1 text-[10px] text-attenue">{vol.lieuArrivee}</p>
                        </div>
                    </div>

                    {/* Retour (aller-retour uniquement) */}
                    {allerRetour && vol.departRetour && (
                        <div className="col-span-full grid grid-cols-subgrid items-center border-t border-trait pt-3">
                            <span className="col-span-full mb-1 inline-flex items-center gap-1 text-[10px] font-medium uppercase tracking-wide text-principal">
                                Retour <ArrowLeft aria-hidden="true" className="size-3" />
                            </span>
                            <div>
                                <p className="text-2xl font-semibold tracking-tight text-encre">{vol.departRetour}</p>
                                <p className="mt-1 text-[10px] text-attenue">{vol.lieuArrivee}</p>
                            </div>
                            <div className="text-center">
                                <p className="mb-2 text-[10px] text-attenue">
                                    {vol.dureeRetour != null ? dureeLisible(vol.dureeRetour) : "--"}
                                </p>
                                <div className="relative h-px bg-trait">
                                    <span className="absolute -top-0.5 left-0 size-1 rounded-full bg-principal" />
                                    <Plane aria-hidden="true" className="absolute -top-1.5 right-0 size-3 rotate-180 bg-white pl-0.5 text-principal" />
                                </div>
                                <p className="mt-2 text-[9px] text-principal">{vol.escaleRetour ?? "Direct"}</p>
                            </div>
                            <div>
                                <p className="text-2xl font-semibold tracking-tight text-encre">{vol.arriveeRetour}</p>
                                <p className="mt-1 text-[10px] text-attenue">{vol.lieuDepart}</p>
                            </div>
                        </div>
                    )}
                </div>

                {/* Prix : sous les horaires sur mobile, à droite et centré sur desktop */}
                <div className="text-right">
                    {masquerPrix ? (
                        <p className="text-[11px] leading-snug text-attenue">Prix affiché au choix du retour</p>
                    ) : (
                        <>
                            <p className="text-2xl tracking-tight text-encre">{formaterEuros(vol.prix)}</p>
                            <p className="text-[9px] text-attenue">{legendePrix ?? `${allerRetour ? "aller-retour" : "aller simple"} / pers.`}</p>
                        </>
                    )}
                </div>
            </div>

            {/* Explication de la recommandation */}
            <div className="mt-3 rounded-md bg-menthe/80 px-3 py-2.5 text-[11px] leading-relaxed text-profond">
                {vol.message}
            </div>

            {/* Avis + bouton détail */}
            <div className="mt-4 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-[10px] text-attenue">
                    <span>Ce vol vous correspond ?</span>
                    {BOUTONS_AVIS.map(({ valeur, Icone, libelle }) => (
                        <button
                            key={valeur}
                            type="button"
                            aria-label={libelle}
                            aria-pressed={avis === valeur}
                            onClick={() => onDonnerAvis(valeur)}
                            className={`rounded p-1 transition-colors ${
    avis !== valeur
        ? valeur === "oui" ? "hover:text-green-600" : "hover:text-red-600"
        : valeur === "oui" ? "bg-green-600 text-white" : "bg-red-600 text-white"
}`}
                        >
                            <Icone aria-hidden="true" className="size-3.5" />
                        </button>
                    ))}
                </div>
                <button type="button" onClick={onVoir} className={meilleur ? boutonPrincipal : boutonSecondaire}>
                    {libelleAction ?? "Voir le vol"} <ArrowRight aria-hidden="true" className="size-3.5" />
                </button>
            </div>
        </article>
    );
}
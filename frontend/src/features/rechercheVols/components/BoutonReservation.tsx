import { useState } from "react";
import { ExternalLink } from "lucide-react";
import { obtenirLiensReservation, type LienReservation } from "@/features/explorer/services/explorationApi";

type PropsBoutonReservation = { volId: string };

/**
 * Bouton « Réserver » : demande au backend les liens de réservation du vol
 * (POST /api/vols/:id/reservation), puis ouvre la page du vendeur.
 * Les liens restent affichés sous le bouton : si le navigateur bloque l'ouverture
 * automatique, ou si le vol est proposé par plusieurs vendeurs, la personne choisit.
 */
export function BoutonReservation({ volId }: PropsBoutonReservation) {
    const [enCours, setEnCours] = useState(false);
    const [liens, setLiens] = useState<LienReservation[]>([]);
    const [erreur, setErreur] = useState<string | null>(null);

    async function reserver() {
        setEnCours(true);
        setErreur(null);
        try {
            const reservation = await obtenirLiensReservation(volId);
            setLiens(reservation.liens);
            // Un seul vendeur : pas de choix à faire, on ouvre directement la page
            if (reservation.liens.length === 1) {
                window.open(reservation.liens[0].url, "_blank", "noopener,noreferrer");
            }
        } catch (e: unknown) {
            setLiens([]);
            // Le message vient du backend (404 : aucun lien ; 502 : service indisponible)
            setErreur(e instanceof Error ? e.message : "Impossible d’obtenir le lien de réservation.");
        } finally {
            setEnCours(false);
        }
    }

    return (
        <div className="mt-5">
            <button
                type="button"
                onClick={() => void reserver()}
                disabled={enCours}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-citron px-4 py-3 text-sm font-medium text-profond hover:brightness-95 disabled:cursor-wait disabled:opacity-70"
            >
                {enCours ? "Recherche du lien…" : "Réserver ce vol"}
                <ExternalLink className="size-4" aria-hidden="true" />
            </button>

            {erreur && (
                <p role="alert" className="mt-3 rounded-lg bg-erreur-fond px-3 py-2 text-xs text-erreur">
                    {erreur}
                </p>
            )}

            {liens.length > 0 && (
                <ul className="mt-3 space-y-2" aria-label="Liens de réservation">
                    {liens.map((lien) => (
                        <li key={lien.url}>
                            <a
                                href={lien.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="flex items-center justify-between gap-2 rounded-lg border border-white/30 px-3 py-2 text-xs text-white hover:bg-white/10"
                            >
                                {lien.exact === false ? `Aller sur le site de ${lien.fournisseur}` : `Réserver sur ${lien.fournisseur}`}
                                <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
                            </a>
                        </li>
                    ))}
                </ul>
            )}
            {liens.some((lien) => lien.exact === false) && (
                <p className="mt-2 text-[11px] leading-snug text-white/70">
                    Ce lien ouvre le site de la compagnie : retrouvez-y votre vol avec vos dates (le prix peut y différer).
                </p>
            )}
        </div>
    );
}

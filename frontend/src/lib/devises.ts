/**
 * Conversion USD ↔ EUR, pour l'AFFICHAGE uniquement (point 8, option 2).
 *
 * Le backend travaille entièrement en USD (prix stockés, budgets filtrés,
 * embeddings). Le frontend :
 *   - affiche les prix reçus (USD) en euros : usdVersEur ;
 *   - convertit le budget saisi (EUR) en USD avant l'envoi : budgetEurVersUsd.
 *
 * Taux fixe et daté : cours de référence BCE du 18/12/2026, 1 EUR = 1,0704 USD.
 * Surcharge possible sans toucher au code, dans frontend/.env :
 *   VITE_TAUX_USD_PAR_EUR=1.0704
 *   VITE_DATE_TAUX=2026-12-18
 */

const TAUX_PAR_DEFAUT = 1.0704;
const DATE_PAR_DEFAUT = "2026-12-18";

function lireTaux(): number {
    const brut = Number(import.meta.env.VITE_TAUX_USD_PAR_EUR);
    return Number.isFinite(brut) && brut > 0 ? brut : TAUX_PAR_DEFAUT;
}

/** Nombre de dollars pour 1 euro. */
export const TAUX_USD_PAR_EUR = lireTaux();
/** Date du taux, au format AAAA-MM-JJ. */
export const DATE_TAUX: string = import.meta.env.VITE_DATE_TAUX || DATE_PAR_DEFAUT;

/** Prix reçu de l'API (USD) → euros, arrondi au centime. 107,04 → 100 */
export function usdVersEur(prixUsd: number): number {
    return Math.round((prixUsd / TAUX_USD_PAR_EUR) * 100) / 100;
}

/**
 * Les prix sont affichés arrondis à l'euro (« 609 € » pour 609,12 €).
 * Un budget de B € doit donc accepter tout prix affiché B € ou moins,
 * c'est-à-dire tout prix (au centime) jusqu'à B + 0,49 €.
 */
export const MARGE_ARRONDI_EUR = 0.49;

/** true si le prix (en euros, au centime) s'affiche au plus au montant du budget. */
export function respecteBudget(prixEur: number, budgetEur: number): boolean {
    return prixEur <= budgetEur + MARGE_ARRONDI_EUR + 1e-9;
}

/**
 * Budget saisi (EUR) → USD envoyé à l'API, marge d'arrondi comprise,
 * arrondi au centime SUPÉRIEUR : un vol affiché à B € n'est jamais écarté
 * par un budget de B €.
 * L'aller-retour reste exact : budgetUsdVersEur(budgetEurVersUsd(300)) === 300.
 * 100 → 107,57 (100,49 × 1,0704)
 */
export function budgetEurVersUsd(budgetEur: number): number {
    // - 1e-9 : évite qu'une imprécision flottante (32112,000000001) ajoute un centime
    return Math.ceil((budgetEur + MARGE_ARRONDI_EUR) * TAUX_USD_PAR_EUR * 100 - 1e-9) / 100;
}

/** Budget stocké côté backend (USD) → euros pour l'affichage, arrondi à l'unité. */
export function budgetUsdVersEur(budgetUsd: number): number {
    return Math.round(budgetUsd / TAUX_USD_PAR_EUR);
}

/** Montant déjà en euros → « 1 234 € » (sans centimes) ou « 1 234,50 € ». */
export function formaterEuros(montant: number, centimes = false): string {
    return new Intl.NumberFormat("fr-FR", {
 style: "currency",
        currency: "EUR",
        ...(centimes ? {} : { maximumFractionDigits: 0 }),
    }).format(montant);
}

/** Mention à afficher près des prix convertis. */
export const MENTION_CONVERSION =
    `Prix indicatifs convertis depuis l’USD (taux BCE du ${new Date(`${DATE_TAUX}T12:00:00`).toLocaleDateString("fr-FR")} : 1 € = ${TAUX_USD_PAR_EUR.toLocaleString("fr-FR")} $US).`;

import { useEffect } from "react";
import {
    ArrowRight,
    ArrowUpRight,
    Check,
    Lightbulb,
    MapPin,
    ShieldCheck,
    SlidersHorizontal,
    Sparkles,
    type LucideIcon,
} from "lucide-react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { classeBouton } from "@/components/ui/Bouton";
import { useAuth } from "@/features/auth/";
import { EcranChargement } from "@/components/ui/EcranChargement";
import { conteneur } from "@/components/ui/Conteneur"; // NOUVEAU : classe commune pour centrer le contenu et limiter sa largeur

/**
 * Page d'accueil publique (/), affichée avant toute connexion.
 *
 * - L'en-tête et le pied de page viennent de MiseEnPagePublique (le routeur place cette page
 *   dans son <Outlet />) : on ne les redéfinit donc pas ici.
 * - Les liens du menu ("/#approche", "/#inspirations", "/#donnees") pointent vers les
 *   sections de cette page, grâce à leurs attributs "id".
 * - Une personne déjà connectée est envoyée directement vers son espace.
 */
// À supprimer :
// const conteneur = "mx-auto w-full max-w-7xl px-6 lg:px-16";

// Bouton secondaire (contour) : Bouton ne propose que le style plein, on le complète ici
const classeBoutonSecondaire =
    "inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-trait bg-white px-6 text-[15px] font-medium text-principal transition-colors hover:bg-menthe focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-principal";

// ----- Données affichées (séparées du rendu pour être faciles à modifier) -----

interface Atout {
    Icone: LucideIcon;
    titre: string;
    texte: string;
}

const ATOUTS: Atout[] = [
    {
        Icone: Sparkles,
        titre: "Des choix qui vous ressemblent",
        texte: "Vos envies, votre budget, vos dates.",
    },
    {
        Icone: Lightbulb,
        titre: "Des raisons, pas une boîte noire",
        texte: "Chaque vol proposé est expliqué.",
    },
    {
        Icone: SlidersHorizontal,
        titre: "Vous gardez la main",
        texte: "Vos préférences restent modifiables à tout moment.",
    },
];

interface Etape {
    titre: string;
    texte: string;
}

const ETAPES: Etape[] = [
    {
        titre: "Précisez votre trajet",
        texte: "Un départ, une destination, quelques dates. Ajoutez vos préférences si vous le souhaitez.",
    },
    {
        titre: "Comparez les vols",
        texte: "Chaque vol est accompagné de ses raisons : prix, durée, escales et préférences.",
    },
    {
        titre: "Gardez vos favoris",
        texte: "Gardez vos favoris, comparez, puis réservez sur le site de votre choix.",
    },
];

interface Inspiration {
    ville: string;
    pays: string;
    trajet: string;
    etiquette: string;
    prix: number; // en euros, aller-retour (montant fictif de démonstration)
    image: string; // fichier placé dans public/images
    description: string; // texte alternatif de l'image
}

const INSPIRATIONS: Inspiration[] = [
    {
        ville: "Lisbonne",
        pays: "Portugal",
        trajet: "Paris CDG → LIS · direct · 2 h 35",
        etiquette: "L’équilibre idéal",
        prix: 168,
        image: "/images/pageAccueil/lisbonne.jpg",
        description: "Toits de Lisbonne au bord du Tage",
    },
    {
        ville: "Porto",
        pays: "Portugal",
        trajet: "Paris ORY → OPO · direct · 2 h 10",
        etiquette: "Le plus court",
        prix: 142,
        image: "/images/pageAccueil/porto.jpg",
        description: "Quais de Porto et le Douro",
    },
    {
        ville: "Barcelone",
        pays: "Espagne",
        trajet: "Paris ORY → BCN · direct · 1 h 50",
        etiquette: "Le petit budget",
        prix: 126,
        image: "/images/pageAccueil/barcelone.jpg",
        description: "Vue sur les toits de Barcelone",
    },
];

// Engagements alignés sur les cases de CasesConsentements (inscription)
const ENGAGEMENTS = [
    "Vous explorez les vols sans accepter aucune autorisation facultative.",
    "La personnalisation (favoris, avis, clics de réservation) et la géolocalisation ponctuelle ne s’activent qu’avec votre accord.",
    "Vous retirez ces autorisations quand vous voulez, depuis Mon compte.",
];

// Affiche "168 €" à la française, sans centimes
const formatPrix = new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
});

// ----- Page -----

export default function PageAccueil() {
    const { utilisateur, chargement } = useAuth();
    const emplacement = useLocation();

    // React Router change l'adresse sans faire défiler la page jusqu'à l'ancre (#approche…).
    // On le fait donc nous-mêmes. "key" change à chaque navigation : un deuxième clic sur
    // le même lien du menu fait aussi défiler.
    useEffect(() => {
        if (!emplacement.hash) return;
        document.getElementById(emplacement.hash.slice(1))?.scrollIntoView({ behavior: "smooth" });
    }, [emplacement.hash, emplacement.key]);

    // Le serveur n'a pas encore dit si la personne est connectée : on attend, au lieu d'afficher
    // l'accueil puis de rediriger (la page restait visible quelques secondes avant le retour au menu).
    if (chargement) return <EcranChargement />;

    // Déjà connecté : même logique que FormulaireConnexion (onboarding d'abord si besoin).
    // Ce retour anticipé est placé APRÈS tous les hooks (règle des hooks de React).
    if (!chargement && utilisateur) {
        return <Navigate to={utilisateur.onboarding_termine ? "/explorer" : "/onboarding"} replace />;
    }

    return (
        <>
            {/* ----- Héros ----- */}
            <section className={`${conteneur} grid items-center gap-12 py-12 lg:grid-cols-[1fr_1.1fr] lg:py-16`}>
                <div>
                    <h1 className="text-[36px] font-semibold leading-tight sm:text-[46px]">
                        Trouvez un vol adapté à votre trajet
                    </h1>
                    <p className="mt-5 max-w-md text-[15px] leading-relaxed text-attenue">
                        Des vols recommandés selon vos envies, votre budget et ce qui compte vraiment pour vous.
                        Chaque choix a sa raison.
                    </p>

                    <div className="mt-8 flex flex-wrap gap-3">
                        <Link to="/connexion" className={classeBouton("moyenne")}>
                            Trouver mon prochain vol
                            <ArrowRight aria-hidden="true" className="size-4" />
                        </Link>
                        <Link to="/#approche" className={classeBoutonSecondaire}>
                            Comment ça marche
                        </Link>
                    </div>

                    <p className="mt-5 flex flex-wrap items-center gap-2 text-[12px] text-attenue">
                        <ShieldCheck aria-hidden="true" className="size-4 shrink-0 text-principal" />
                        Compte gratuit · vos préférences restent facultatives
                    </p>
                </div>

                {/* Carte visuelle : bg-menthe s'affiche si l'image ne charge pas */}
                <figure className="overflow-hidden bg-menthe">
                    <img
                        src="/images/pageAccueil/accueil-lisbonne.jpg"
                        alt="Vue sur les toits de Lisbonne et le Tage"
                        width={1400}
                        height={931}
                        fetchPriority="high"
                        className="aspect-[5/4] w-full object-cover"
                    />
                    <figcaption className="flex flex-wrap items-end justify-between gap-3 bg-white p-5 sm:gap-4 sm:p-6">
                        <div>
                            <span className="inline-block rounded-md bg-citron px-2.5 py-1 text-[11px] font-semibold text-encre">
                                Ça vous ressemble
                            </span>
                            <p className="mt-2 text-lg font-semibold text-encre">
                                Un peu plus près de Lisbonne.
                            </p>
                            <p className="text-[12px] text-attenue">Paris CDG → Lisbonne · direct · 2 h 35</p>
                        </div>
                        <p className="shrink-0 text-right">
                            <span className="block text-2xl font-semibold text-encre">{formatPrix.format(168)}</span>
                            <span className="text-[11px] text-attenue">aller-retour</span>
                        </p>
                    </figcaption>
                </figure>
            </section>

            {/* ----- Bande des atouts ----- */}
            <section aria-label="Nos atouts" className="bg-white">
                <ul className={`${conteneur} grid gap-6 py-6 sm:grid-cols-3`}>
                    {ATOUTS.map(({ Icone, titre, texte }) => (
                        <li key={titre} className="flex items-start gap-3">
                            <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-menthe text-principal">
                                <Icone aria-hidden="true" className="size-[18px]" />
                            </span>
                            <span className="text-[13px] leading-snug">
                                <span className="block font-semibold text-encre">{titre}</span>
                                <span className="text-attenue">{texte}</span>
                            </span>
                        </li>
                    ))}
                </ul>
            </section>

            {/* ----- Notre approche (lien "Notre approche" de l'en-tête) ----- */}
            <section id="approche" className={`${conteneur} scroll-mt-6 py-16`}>
                <h2 className="text-[32px] font-semibold leading-tight">
                    Comment ça marche
                </h2>
                <ol className="mt-10 grid gap-8 md:grid-cols-3">
                    {ETAPES.map((etape) => (
                        <li key={etape.titre} className="pt-5">
                            <h3 className="text-xl font-semibold text-encre">{etape.titre}</h3>
                            <p className="mt-2 text-[14px] leading-relaxed text-attenue">{etape.texte}</p>
                        </li>
                    ))}
                </ol>
            </section>

            {/* ----- Inspirations (lien "Les inspirations" de l'en-tête) ----- */}
            <section id="inspirations" className={`${conteneur} scroll-mt-6 pb-16`}>
                <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
                    <div>
                        <h2 className="text-[32px] font-semibold leading-tight">
                            Exemples de destinations
                        </h2>
                    </div>
                    <p className="text-[12px] text-attenue">Au départ de Paris · exemples de démonstration</p>
                </div>

                <ul className="mt-8 grid gap-6 md:grid-cols-3">
                    {INSPIRATIONS.map((inspiration) => (
                        <li key={inspiration.ville}>
                            <article className="h-full overflow-hidden bg-white">
                                <div className="bg-menthe">
                                    <img
                                        src={inspiration.image}
                                        alt={inspiration.description}
                                        loading="lazy"
                                        decoding="async"
                                        width={800}
                                        height={533}
                                        className="aspect-[4/3] w-full object-cover"
                                    />
                                </div>
                                <div className="p-5">
                                    <span className="inline-block rounded-md bg-menthe px-2.5 py-1 text-[11px] font-semibold text-principal">
                                        {inspiration.etiquette}
                                    </span>
                                    <div className="mt-3 flex items-baseline justify-between gap-3">
                                        <h3 className="text-xl font-semibold tracking-tight text-encre">{inspiration.ville}</h3>
                                        <p className="text-lg font-semibold text-encre">{formatPrix.format(inspiration.prix)}</p>
                                    </div>
                                    <p className="mt-1 flex items-center gap-1.5 text-[12px] text-attenue">
                                        <MapPin aria-hidden="true" className="size-3.5" />
                                        {inspiration.pays} · aller-retour
                                    </p>
                                    <div className="mt-4 flex items-center justify-between gap-3 pt-2">
                                        <p className="text-[12px] text-attenue">{inspiration.trajet}</p>
                                        {/* Explorer est réservé aux comptes : on propose l'inscription */}
                                        <Link
                                            to="/inscription"
                                            aria-label={`Créer un compte pour voir les vols vers ${inspiration.ville}`}
                                            className="grid size-8 shrink-0 place-items-center rounded-lg text-principal transition-colors hover:bg-menthe"
                                        >
                                            <ArrowUpRight aria-hidden="true" className="size-4" />
                                        </Link>
                                    </div>
                                </div>
                            </article>
                        </li>
                    ))}
                </ul>

                <p className="mt-4 text-[11px] text-attenue">
                    Offres et montants fictifs de démonstration : aucune réservation n’est faite sur Orca Flight.
                </p>
            </section>

            {/* ----- Vos données (lien "Vos données" de l'en-tête) ----- */}
            <section id="donnees" className="scroll-mt-6 bg-menthe">
                <div className={`${conteneur} grid gap-10 py-14 lg:grid-cols-2 lg:items-center`}>
                    <div>
                        <h2 className="text-[32px] font-semibold leading-tight text-encre">
                            Choisissez quelles données utiliser
                        </h2>
                    </div>
                    <div>
                        <ul className="space-y-3">
                            {ENGAGEMENTS.map((engagement) => (
                                <li key={engagement} className="flex items-start gap-3 text-[14px] leading-snug text-encre">
                                    <Check aria-hidden="true" strokeWidth={3} className="mt-0.5 size-4 shrink-0 text-principal" />
                                    {engagement}
                                </li>
                            ))}
                        </ul>
                        <Link to="/confidentialite" className="mt-5 inline-block text-[13px] font-semibold text-principal underline">
                            Lire notre politique de confidentialité
                        </Link>
                    </div>
                </div>
            </section>

            {/* ----- Appel final ----- */}
            <section className={`${conteneur} py-16`}>
                <div className="flex flex-col gap-6 bg-profond p-8 text-white sm:p-10 md:flex-row md:items-center md:justify-between">
                    <div>
                        <h2 className="text-[28px] font-semibold leading-tight">
                            Comparez avant de réserver
                        </h2>
                        <p className="mt-2 text-[15px] text-white/80">
                            Créez un compte pour enregistrer vos favoris et comparer les vols.
                        </p>
                    </div>
                    <div className="flex flex-wrap gap-3">
                        <Link
                            to="/inscription"
                            className="inline-flex h-12 items-center gap-2 rounded-xl bg-citron px-6 text-[15px] font-medium text-encre transition hover:brightness-95"
                        >
                            Créer mon compte
                            <ArrowRight aria-hidden="true" className="size-4" />
                        </Link>
                        <Link
                            to="/connexion"
                            className="inline-flex h-12 items-center rounded-xl border border-white/30 px-6 text-[15px] font-medium text-white transition-colors hover:bg-white/10"
                        >
                            Me connecter
                        </Link>
                    </div>
                </div>
            </section>
        </>
    );
}
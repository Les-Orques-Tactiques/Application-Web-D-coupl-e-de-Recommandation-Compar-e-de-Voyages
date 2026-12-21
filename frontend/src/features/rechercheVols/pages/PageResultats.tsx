import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Info } from "lucide-react";
import { SurTitre } from "@/components/ui/SurTitre";
import { depuisParametres } from "@/features/explorer/utils/parametresRecherche";
import { BarreTri } from "../components/BarreTri";
import { BandeDatesProches } from "../components/BandeDatesProches";
import { CarteVol } from "../components/CarteVol";
import { Encart } from "../components/Encart";
import { FormulaireModification } from "../components/FormulaireModification";
import { PanneauFiltres } from "../components/PanneauFiltres";
import { ResumeRecherche } from "../components/ResumeRecherche";
import { correspond, useFiltres } from "../hooks/useFiltres";
import { TOLERANCE_ELARGIE, useResultats } from "../hooks/useResultats";
// Avis (US17) et journal des interactions (US22)
import { definirAvis, journaliserInteraction, listerAvis } from "../services/interactionsApi";
import { boutonSecondaire } from "../utils/styles";
import { formaterDates } from "../utils/formats";
import type { Avis, Filtres, Vol } from "../utils/types";
import type { CriteresRecherche } from "@/features/explorer";
import type { EtatDetailVol } from "../utils/detailVol";

/**
 * Page de résultats (/resultats). Affichée dans MiseEnPagePrivee, qui fournit
 * l'en-tête (onglets, avatar, déconnexion) et le pied de page.
 *
 * Les critères arrivent par l'URL depuis la page Explorer :
 *   /resultats?origine=LYS&destination=LIS&depart=2027-06-12&...
 *
 * key={...} : si l'URL change (nouvelle recherche depuis Explorer),
 * React recrée entièrement le contenu → les hooks repartent de zéro
 * et la nouvelle recherche est lancée automatiquement.
 */
export default function PageResultats() {
    const [searchParams] = useSearchParams();
    const cle = searchParams.toString();
    // null si l'URL ne contient pas de recherche complète (accès direct à /resultats)
    const criteres = useMemo(() => depuisParametres(new URLSearchParams(cle)), [cle]);

    return <ContenuResultats key={cle} criteres={criteres} />;
}

/** Traduit les critères d'Explorer en filtres de départ pour la page Résultats. */
function versFiltresInitiaux(c: CriteresRecherche | null): Partial<Filtres> | undefined {
    if (!c) return undefined; // pas de critères → filtres par défaut
    return {
        budget: c.budget_max,
 escales: !c.direct_seulement, // « direct seulement » → on masque les vols avec escale
    };
}

/** Convertit l'avis de l'interface (« oui » / « non ») vers le format de l'API (true / false). */
function avisVersBooleen(a: Avis): boolean {
    return a === "oui";
}

/** Identifie un même vol aller, proposé avec plusieurs retours différents. */
function cleAller(v: Vol): string {
    return [v.compagnie, v.dateDepart ?? "", v.depart, v.arrivee, v.lieuDepart, v.lieuArrivee].join("|");
}

/** Une carte par vol aller : le premier du groupe garde sa place,
 *  prix A/R minimal gardé pour le tri par prix (non affiché à l'étape aller). */
function grouperParAller(vols: Vol[]): Vol[] {
    const groupes = new Map<string, Vol[]>();
    for (const v of vols) groupes.set(cleAller(v), [...(groupes.get(cleAller(v)) ?? []), v]);
    return [...groupes.values()].map(g => ({ ...g[0], prix: Math.min(...g.map(v => v.prix)) }));
}

/** Présente une offre aller-retour sous l'angle de son trajet retour (pour l'étape « retour »). */
function versTrajetRetour(v: Vol): Vol {
    return {
        ...v,
 depart: v.departRetour ?? "--:--",
        arrivee: v.arriveeRetour ?? "--:--",
        duree: v.dureeRetour ?? v.duree,
        escale: v.escaleRetour ?? null,
        lieuDepart: v.lieuArrivee,
        lieuArrivee: v.lieuDepart,
        dateDepart: v.dateRetour ?? v.dateDepart,
    };
}

/** Construit l'offre finale après le choix séparé de l'aller et du retour. */
function combinerAllerEtRetour(aller: Vol, retour: Vol): Vol {
    return {
        ...aller,
        id: retour.id, // l'offre réellement choisie (cet aller + ce retour)
        prix: retour.prix, // prix aller-retour Ignav : ne pas additionner
        dateRetour: retour.dateDepart,
        departRetour: retour.depart,
        arriveeRetour: retour.arrivee,
        dureeRetour: retour.duree,
        escaleRetour: retour.escale,
    };
}

type ProprietesContenu = {
    criteres: CriteresRecherche | null;
};

/**
 * La page ne fait qu'assembler :
 * - useResultats : saisie, appel au serveur, vols, favoris ;
 * - useFiltres   : filtres et tri appliqués aux vols (classement de l'approche A conservé) ;
 * - les composants s'occupent de l'affichage.
 *
 * Aller-retour : deux étapes sur la même page (choix de l'aller, puis du retour),
 * puis le retour choisi ouvre la page récapitulative habituelle (/vol/:id).
 * Aller simple : « Voir le vol » ouvre directement le détail, sans étape retour.
 */
function ContenuResultats({ criteres }: ProprietesContenu) {
    const recherche = useResultats(criteres);
    // useMemo : même objet à chaque rendu (utile pour « Réinitialiser »)
    const filtresInitiaux = useMemo(() => versFiltresInitiaux(criteres), [criteres]);
    const filtrage = useFiltres(recherche.vols, filtresInitiaux);

    const [edition, setEdition] = useState(false);
    const [avis, setAvis] = useState<Record<string, Avis>>({});
    // Retour affiché après un clic sur un pouce (null = rien à afficher)
    const [messageAvis, setMessageAvis] = useState<string | null>(null);
    // Vol aller retenu (aller-retour uniquement) ; null = étape « choix de l'aller »
    const [allerChoisi, setAllerChoisi] = useState<Vol | null>(null);

    // Recharge les avis déjà donnés : sans ça, les pouces s'éteignent au rechargement
    useEffect(() => {
        if (!recherche.depuisLaBase) return;
        let actif = true;
        listerAvis()
     .then(liste => {
         if (!actif) return;
  const depuisServeur: Record<string, Avis> = {};
         for (const a of liste) depuisServeur[a.vol_id] = a.pertinent ? "oui" : "non";
         // les clics faits pendant le chargement l'emportent
         setAvis(local => ({ ...depuisServeur, ...local }));
            })
     .catch(() => { /* sans avis chargés, les pouces restent éteints */ });
        return () => { actif = false; };
    }, [recherche.depuisLaBase]);

    const etape: "unique" | "aller" | "retour" = !recherche.saisie.allerRetour
 ? "unique"
        : allerChoisi ? "retour" : "aller";

    // Vols des dates proches, soumis aux mêmes filtres (null = pas encore demandés)
    const voisins = useMemo(
        () => recherche.volsVoisins?.filter(v => correspond(v, filtrage.filtres)) ?? null,
        [recherche.volsVoisins, filtrage.filtres],
    );

    // Les vols de l'étape en cours, toujours dans l'ordre du classement (pertinence, prix…)
    const volsEtape = useMemo(() => {
        const classes = filtrage.volsAffiches;
        if (etape === "unique") return classes;
        if (etape === "aller") return grouperParAller(classes);
        // Retours de l'aller choisi : il peut venir de la liste principale ou des dates proches
        const cle = cleAller(allerChoisi as Vol);
        return [...classes, ...(voisins ?? [])].filter(v => cleAller(v) === cle).map(versTrajetRetour);
    }, [filtrage.volsAffiches, voisins, etape, allerChoisi]);

    const dates = formaterDates(recherche.saisie);
    const nb = filtrage.volsAffiches.length;
    const nbEtape = volsEtape.length;
    const navigate = useNavigate();
    const location = useLocation();

    /** Clic sur le bouton d'une carte, selon l'étape. */
    function choisir(volAffiche: Vol) {
        if (etape === "unique") {
     voirVol(volAffiche);
     return;
        }
 // On retrouve l'offre réelle (vrai prix, identifiant, horaires complets)
 const original = [...filtrage.volsAffiches, ...(voisins ?? [])].find(v => v.id === volAffiche.id) ?? volAffiche;
        if (etape === "aller") {
     setAllerChoisi(original);
     window.scrollTo({ top: 0, behavior: "smooth" });
     return;
        }
        // Le retour affiché est déjà inversé pour l'étape de sélection.
        // On reconstitue ensuite une offre complète avec deux trajets distincts.
        if (!allerChoisi) return;
        const offreComplete = combinerAllerEtRetour(allerChoisi, volAffiche);
        voirVol(offreComplete);
    }

    /** Ouvre la page détail en lui transmettant le vol et le contexte de la recherche. */
    function voirVol(vol: Vol) {
        // US22 : journalise la vue (best-effort). Seulement les vrais vols de la base.
        if (recherche.depuisLaBase) void journaliserInteraction(vol.id, "vue");

        const etat: EtatDetailVol = {
            vol,
     // La fiche doit afficher la date du vol cliqué, pas celle saisie (tolérance ±14 jours)
            saisie: {
         ...recherche.saisie,
  aller: vol.dateDepart ?? recherche.saisie.aller,
         retour: vol.dateRetour ?? recherche.saisie.retour,
     },
     budget: filtrage.filtres.budget,
     favori: recherche.favoris.includes(vol.id),
     depuisLaBase: recherche.depuisLaBase,
     nbResultats: nb,
     retour: location.pathname + location.search,
 };
        navigate(`/vol/${encodeURIComponent(vol.id)}`, { state: etat });
    }

    /** Remplace (ou retire, si undefined) l'avis d'un vol dans l'état local. */
    function changerAvisLocal(volId: string, valeur: Avis | undefined) {
        setAvis(p => {
            const copie = { ...p };
     if (valeur === undefined) delete copie[volId];
     else copie[volId] = valeur;
     return copie;
        });
    }

    /**
     * US17 : affiche l'avis tout de suite (mise à jour optimiste),
     * l'envoie au serveur, et remet l'ancien avis si l'appel échoue.
     * Re-cliquer sur l'avis déjà donné le retire (bascule).
     */
    async function donnerAvis(volId: string, valeur: Avis) {
        const precedent = avis[volId];
 const retrait = precedent === valeur;
        changerAvisLocal(volId, retrait ? undefined : valeur);
        if (!recherche.depuisLaBase) {
     // démo : avis seulement local
     setMessageAvis("Mode démonstration : votre avis n’est pas enregistré.");
     return;
        }

 try {
            await definirAvis(volId, retrait ? null : avisVersBooleen(valeur));
     setMessageAvis(retrait
         ? "Avis retiré."
         : "Avis enregistré : il servira à affiner vos prochaines recommandations.");
        } catch {
     changerAvisLocal(volId, precedent);
     setMessageAvis("L’avis n’a pas pu être enregistré. Réessayez.");
        }
    }

    async function rechercher() {
        const reussi = await recherche.lancerRecherche(filtrage.filtres.budget);
 if (reussi) {
     setEdition(false);
     setAllerChoisi(null); // nouvelle recherche → on repart du choix de l'aller
        }
    }

    /** Carte d'un vol, identique dans la liste principale et dans la bande « dates proches ». */
    function rendreCarte(vol: Vol, index: number, meilleur: boolean) {
        return (
       <CarteVol
    key={vol.id}
           vol={vol}
    rang={index + 1}
    // true pour le 1er vol du classement par pertinence (liste principale seulement)
    meilleur={meilleur}
    favori={recherche.favoris.includes(vol.id)}
    avis={avis[vol.id]}
    dates={dates}
    // Aux étapes aller et retour, chaque carte ne montre qu'un trajet
    allerRetour={etape === "unique" ? recherche.saisie.allerRetour : false}
           legendePrix={
 etape === "retour" ? "aller-retour / pers." : undefined
           }
           libelleAction={
        etape === "aller" ? "Choisir cet aller" : etape === "retour" ? "Choisir ce retour" : undefined
           }
           onBasculerFavori={() => void recherche.basculerFavori(vol.id)}
    onDonnerAvis={valeur => void donnerAvis(vol.id, valeur)}
    masquerPrix={etape === "aller"}
                    onVoir={() => choisir(vol)}
       />
        );
    }

    function titre(): string {
 if (recherche.enCours) return "Recherche des vols en cours…";
        if (etape === "aller") return `${nbEtape} vol${nbEtape > 1 ? "s" : ""} aller. Choisissez le vôtre.`;
 if (etape === "retour") return `${nbEtape} retour${nbEtape > 1 ? "s" : ""}.`;
        return `${nb} vol${nb > 1 ? "s" : ""}.`;
    }

    return (
        <section className="mx-auto w-full max-w-7xl px-6 py-8 lg:px-16">
     <ResumeRecherche
  saisie={recherche.saisie}
  budget={filtrage.filtres.budget}
         edition={edition}
         onModifier={recherche.modifierSaisie}
  onBasculerEdition={() => setEdition(!edition)}
            />

     {edition && (
         <FormulaireModification
      saisie={recherche.saisie}
      budget={filtrage.filtres.budget}
      enCours={recherche.enCours}
      erreur={recherche.erreur}
      onModifier={recherche.modifierSaisie}
      onChangerBudget={budget => filtrage.modifierFiltre("budget", budget)}
      onRechercher={() => void rechercher()}
      onFermer={() => setEdition(false)}
  />
     )}

     {/* Erreur visible même quand le formulaire est fermé */}
     {!edition && recherche.erreur && (
         <p role="alert" className="mt-6 rounded-lg bg-erreur-fond px-4 py-3 text-[13px] text-erreur">
      {recherche.erreur}
         </p>
     )}

            <header className="mb-5 mt-6">
  <SurTitre>
      {etape === "aller" ? "Étape 1 sur 2 · Vol aller" : etape === "retour" ? "Étape 2 sur 2 · Vol retour" : "Votre sélection, expliquée"}
         </SurTitre>
         <h1 aria-live="polite" className="mt-2 text-[32px] font-normal leading-tight tracking-tight text-encre sm:text-[40px]">
      {titre()}
  </h1>
         <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
      <p className="text-xs text-attenue">
   {recherche.depuisLaBase
       ? "Résultats de la base de données · Prix par personne."
       : "Exemples de démonstration · Prix A/R par personne, taxes incluses."}
      </p>
      <Link to="/historique" className="text-[10px] font-medium text-principal hover:underline">
          Voir mon historique <span aria-hidden="true">↗</span>
      </Link>
         </div>
     </header>

            <div className="grid items-start gap-6 lg:grid-cols-[220px_minmax(0,1fr)]">
         <aside className="space-y-4" aria-label="Filtres de recherche">
      <PanneauFiltres
   filtres={filtrage.filtres}
   vols={recherche.vols}
   compagnies={filtrage.compagnies}
   onModifier={filtrage.modifierFiltre}
   onBasculerCompagnie={filtrage.basculerCompagnie}
          onReinitialiser={filtrage.reinitialiser}
      />
      <Encart titre="Pourquoi cet ordre ?">
          Vos critères et les choix de profils proches sont combinés. Les raisons restent visibles sur chaque vol.
      </Encart>
      <Encart titre="Première connexion ?" icone={Info}>
   Sans historique, l’approche A s’appuie déjà sur vos critères. Les découvertes collaboratives viendront ensuite.
      </Encart>
  </aside>

  <div className="min-w-0">
      {etape === "retour" && allerChoisi && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-principal/40 bg-menthe p-4 text-xs text-encre">
       <p className="flex flex-wrap items-center gap-2">
    <span className="rounded-full bg-profond px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-white">
        Aller choisi
           </span>
           {allerChoisi.compagnie} · {allerChoisi.depart} → {allerChoisi.arrivee} ·{" "}
           {allerChoisi.lieuDepart.split(" · ")[0]} → {allerChoisi.lieuArrivee.split(" · ")[0]}
       </p>
       <button
    type="button"
    onClick={() => setAllerChoisi(null)}
    className="inline-flex items-center gap-1.5 font-medium text-principal hover:underline"
       >
    <ArrowLeft className="size-3.5" aria-hidden="true" />
    Changer d’aller
       </button>
          </div>
      )}

      <BarreTri tri={filtrage.tri} onChanger={filtrage.setTri} />

      <div className="space-y-4">
   {volsEtape.map((vol, index) => rendreCarte(vol, index, index === 0 && filtrage.tri === "pertinence"))}

          {nbEtape === 0 && !recherche.enCours && (
<div role="status" className="rounded-xl border border-trait bg-white p-8 text-center">
           <h2 className="text-xl text-encre">Aucun vol avec ces critères.</h2>
           <p className="my-3 text-sm text-attenue">Augmentez votre budget ou assouplissez vos filtres.</p>
    <button type="button" onClick={filtrage.reinitialiser} className={boutonSecondaire}>
        Réinitialiser les filtres
           </button>
       </div>
          )}
      </div>

      {/* Dates proches : bande séparée, à l'étape aller (ou pour un aller simple) */}
      {recherche.depuisLaBase && !recherche.enCours && etape !== "retour" && (
          <BandeDatesProches
              vols={voisins === null ? null : etape === "aller" ? grouperParAller(voisins) : voisins}
              enCours={recherche.voisinsEnCours}
              toleranceJours={TOLERANCE_ELARGIE}
              onCharger={() => void recherche.chargerVoisins(filtrage.filtres.budget)}
              onMasquer={recherche.masquerVoisins}
              rendreCarte={(vol, index) => rendreCarte(vol, index, false)}
          />
      )}

      <p aria-live="polite" className="mt-4 min-h-4 text-center text-xs text-principal">
   {messageAvis}
      </p>

      <p className="mt-5 text-center text-[10px] text-attenue">
          Vous avez vu {nbEtape} offre{nbEtape > 1 ? "s" : ""}{" "}
   {recherche.depuisLaBase ? "correspondant à votre recherche en base." : "de cette sélection de démonstration."}
      </p>
  </div>
            </div>

     
        </section>
    );
}

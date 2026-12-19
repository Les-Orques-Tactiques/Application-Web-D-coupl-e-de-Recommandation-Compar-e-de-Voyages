import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { History, Plane } from "lucide-react";
import { useAuth } from "@/features/auth";
import { useApproche } from "@/lib/approcheRecommandation";
import { lirePreferences } from "@/features/preferences";
import { versParametres } from "@/features/explorer/utils/parametresRecherche";
import { convertirVolExplorer } from "@/features/rechercheVols/utils/recherche";
import { budgetUsdVersEur } from "@/lib/devises";
import type { EtatPageDetailVol } from "@/features/rechercheVols/pages/PageDetailVol";
import {
  BandeauExplorer,
  FormulaireRecherche,
  ListeHistorique,
  ListeVols,
  useExplorer,
  useOnglet,
  type CriteresRecherche,
  type Onglet,
  type RechercheHistorique,
  type Vol,
} from "@/features/explorer";

// Date au format YYYY-MM-DD, décalée de n jours à partir d'aujourd'hui (heure locale)
function dateDans(jours: number): string {
  const d = new Date();
  d.setDate(d.getDate() + jours);
  const mois = String(d.getMonth() + 1).padStart(2, "0");
  const jour = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${mois}-${jour}`;
}

// Valeurs du formulaire à l'ouverture de la page
function criteresParDefaut(): CriteresRecherche {
  return {
    origine: "",              // rempli par aeroport_habituel
    destination: "",
    date_depart: dateDans(30),
    date_retour: dateDans(37),
    aller_retour: true,
    nb_passagers: 1,
    budget_max: null, // sans limite si aucun budget en préférences
    direct_seulement: false,  // remplacé par escales_max si renseigné
  };
}

// "satisfies" : TypeScript vérifie qu'il y a bien un titre pour CHAQUE onglet.
const TITRES = {
  explorer: "Où souhaitez-vous partir ?",
  historique: "Vos dernières recherches",
  comparateur: "Comparer les vols",
} satisfies Record<Onglet, string>;

export default function PageExplorer() {
  const { utilisateur } = useAuth();
  const { onglet, changerOnglet } = useOnglet();
  // useExplorer sert pour les favoris, l'historique et les recommandations.
  // La recherche, elle, se fait sur la page Résultats.
  const navigate = useNavigate();

  // Les critères sont gardés ici (et pas dans le formulaire) pour que
  // « Reprendre » dans l'historique puisse les modifier.
  const [criteres, setCriteres] = useState(criteresParDefaut);  // Message affiché si le formulaire est incomplet
  // La sélection de départ suit le choix « aller-retour / aller simple » du formulaire
  // Algorithme choisi avec le bouton de l'en-tête (A = d'origine, B = k-prototypes)
  const [approche] = useApproche();
  const explorer = useExplorer(criteres.aller_retour, utilisateur?.id, approche);
  const [erreurSaisie, setErreurSaisie] = useState<string | null>(null);
  const [selectionHistorique, setSelectionHistorique] = useState<Set<string>>(new Set());
  // Passe à true dès qu'une action de la personne a touché au formulaire
  const modifieParUtilisateur = useRef(false);

  // Toute modification manuelle du formulaire passe par ici
  function changerCriteres(nouveaux: CriteresRecherche) {
    modifieParUtilisateur.current = true;
    setErreurSaisie(null);
    setCriteres(nouveaux);
  }

  // Préremplit le formulaire avec les préférences enregistrées
  useEffect(() => {
    let actif = true;
    lirePreferences()
      .then((p) => {
        // Si la personne a déjà touché au formulaire, on ne l'écrase pas
        if (!actif || modifieParUtilisateur.current) return;
        setCriteres((c) => ({
          ...c,
          origine: p.aeroport_habituel ?? c.origine,
          // préférences stockées en USD → formulaire en euros
          budget_max: p.budget_max !== null ? budgetUsdVersEur(p.budget_max) : c.budget_max,
          direct_seulement: p.escales_max === null ? c.direct_seulement : p.escales_max === 0,
        }));
      })
      .catch(() => {
        /* sans préférences, on garde les valeurs par défaut */
      });
    return () => {
      actif = false;
    };
  }, []);

  /**
   * Ouvre la page Résultats avec les critères placés dans l'URL.
   * Exemple : /resultats?origine=LYS&destination=LIS&depart=2027-06-12&...
   * Avantage de l'URL : la page Résultats peut être rechargée ou partagée.
   */
  function lancerRecherche() {
    // Même vérification que depuisParametres() côté Résultats
    if (!criteres.origine || !criteres.destination || !criteres.date_depart) {
      setErreurSaisie("Renseignez l’origine, la destination et la date de départ.");
      return;
    }
    if (criteres.aller_retour && !criteres.date_retour) {
      setErreurSaisie("Renseignez la date de retour pour un aller-retour.");
      return;
    }
    navigate(`/resultats?${versParametres(criteres).toString()}`);
  }

  // Recharge une ancienne recherche dans le formulaire.
  // Action explicite : elle gagne sur le préremplissage, même si celui-ci arrive après.
  function reprendre(recherche: RechercheHistorique) {
    modifieParUtilisateur.current = true;
    setErreurSaisie(null);
    // Forme "fonction" de setCriteres : on part toujours de l'état le plus récent
    setCriteres((c) => ({
      ...c,
      origine: recherche.origine ?? c.origine,
      destination: recherche.destination ?? c.destination,
      date_depart: recherche.date_depart ?? c.date_depart,
      date_retour: recherche.date_retour ?? c.date_retour,
      aller_retour: recherche.aller_retour,
      nb_passagers: recherche.nb_passagers,
      // historique enregistré en USD → formulaire en euros
      budget_max: recherche.budget_max !== null ? budgetUsdVersEur(recherche.budget_max) : null,
    }));
    changerOnglet("explorer");
  }

  function basculerSelection(id: string) {
    setSelectionHistorique(selection => {
      const suivante = new Set(selection);
      if (suivante.has(id)) suivante.delete(id);
      else suivante.add(id);
      return suivante;
    });
  }

  function confirmerSuppression(ids: string[]) {
    if (ids.length === 0 || explorer.suppressionEnCours) return;
    const message = ids.length === 1
      ? "Supprimer cette recherche de votre historique ? Cette action est irréversible."
      : `Supprimer ${ids.length} recherches de votre historique ? Cette action est irréversible.`;
    if (!window.confirm(message)) return;
    void explorer.supprimerRecherches(ids).then(supprimees => {
      setSelectionHistorique(selection => {
        const suivante = new Set(selection);
        supprimees.forEach(id => suivante.delete(id));
        return suivante;
      });
    });
  }

  // Sur l'onglet « explorer », on montre les recommandations.
  const afficherRecommandations = onglet === "explorer";

  // Message affiché quand il n'y a aucun vol à montrer
  function messageSiVide(): string {
    if (afficherRecommandations) {
      if (explorer.chargementRecommandations) return "Préparation de vos recommandations…";
      if (explorer.erreurRecommandations) return explorer.erreurRecommandations;
      if (approche === "B") return "Pas encore de recommandation « voyageurs comme vous » : le regroupement des voyageurs n’a pas encore été calculé, ou aucun vol à venir ne part de votre aéroport habituel.";
      return `Aucun ${criteres.aller_retour ? "aller-retour" : "aller simple"} à venir en USD n’est disponible pour votre aéroport habituel dans le catalogue. Vous pouvez lancer une recherche avec un autre départ.`;
    }
    return "Lancez une recherche : les vols s’afficheront sur la page Résultats.";
  }

  const vols = afficherRecommandations ? explorer.recommandations : [];

  /**
   * Ouvre la page détail (/vol/:id) avec EXACTEMENT l'état attendu par PageDetailVol.
   * "satisfies" fait vérifier l'objet par TypeScript : une clé oubliée
   * devient une erreur de compilation au lieu d'un plantage dans le navigateur.
   */
  function voirVol(vol: Vol) {
    const etat = {
      vol: convertirVolExplorer(vol),
      // Sur Explorer, il n'y a pas de recherche saisie : on la reconstruit à partir du vol
      saisie: {
        origine: vol.origine,
        destination: vol.destination,
        aller: vol.date_depart ?? "",
        retour: vol.date_retour ?? "",
        allerRetour: vol.aller_retour,
        passagers: 1, // les recommandations sont calculées pour 1 personne
      },
      budget: criteres.budget_max,
      depuisLaBase: true,
      nbResultats: vols.length,
      retour: "/explorer",
      favori: explorer.favorisIds.has(vol.id),
      // Les recommandations sont en USD : la page détail affichera la bonne devise
      devise: vol.devise,
    } satisfies EtatPageDetailVol;

    navigate(`/vol/${vol.id}`, { state: etat });
  }

  const titreResultats = afficherRecommandations
    ? (approche === "B" ? "Les voyageurs comme vous aiment aussi" : "Votre sélection de départ")
    : TITRES[onglet];

  let sousTitre: string;
  if (afficherRecommandations) {
    sousTitre = approche === "B"
      ? `Selon les voyageurs qui vous ressemblent (k-prototypes) · ${criteres.aller_retour ? "aller-retour" : "aller simple"} · USD · prix du catalogue non revérifiés en direct`
      : `Selon vos préférences enregistrées, si renseignées · ${criteres.aller_retour ? "aller-retour" : "aller simple"} · USD · prix du catalogue non revérifiés en direct`;
  } else {
    sousTitre = "Remplissez le formulaire puis lancez la recherche.";
  }

  // On affiche d'abord l'erreur de saisie, sinon celle venant de l'API (favoris, historique)
  const erreur = erreurSaisie ?? explorer.erreur;

  // L'historique a sa propre présentation, comme Mes favoris. La reprise conserve
  // le formulaire et le changement d'onglet existants via reprendre().
  if (onglet === "historique") {
    return (
      <section className="mx-auto w-full max-w-7xl px-6 py-8 lg:px-16">
        <header className="relative isolate mb-8 overflow-hidden rounded-3xl bg-profond px-6 py-7 text-white md:px-10 md:py-9">
          <Plane aria-hidden="true" className="pointer-events-none absolute -right-4 top-1/2 size-48 -translate-y-1/2 rotate-12 text-white/[0.06]" />
          <div className="relative flex flex-col justify-between gap-6 sm:flex-row sm:items-end">
            <div>
              <p className="text-[10px] font-semibold tracking-[0.18em] text-citron">VOTRE CARNET DE VOYAGE</p>
              <h1 className="mt-2 text-3xl font-semibold tracking-tight md:text-4xl">Historique</h1>
              <p className="mt-2 max-w-md text-sm text-white/70">Retrouvez vos recherches et reprenez un trajet en un clic.</p>
            </div>
            <div className="inline-flex w-fit items-center gap-3 rounded-2xl border border-white/15 bg-white/10 px-4 py-3">
              <History aria-hidden="true" className="size-5 text-citron" />
              <span className="text-2xl font-semibold">{explorer.historique.length}</span>
              <span className="text-xs text-white/75">recherches enregistrées</span>
            </div>
          </div>
        </header>

        {explorer.erreur && (
          <p role="alert" className="mb-6 rounded-lg bg-erreur-fond px-4 py-3 text-[13px] text-erreur">{explorer.erreur}</p>
        )}
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span aria-hidden="true" className="size-2 rounded-full bg-principal" />
            <h2 className="text-xs font-semibold tracking-[0.14em] text-encre">VOS RECHERCHES</h2>
          </div>
          {!explorer.chargement && explorer.historique.length > 0 && (
            <div className="flex flex-wrap items-center gap-3 text-[13px]">
              <label className="inline-flex cursor-pointer items-center gap-2 text-encre">
                <input
                  type="checkbox"
                  checked={explorer.historique.every(recherche => selectionHistorique.has(recherche.id))}
                  disabled={explorer.suppressionEnCours}
                  onChange={() => {
                    const ids = explorer.historique.map(recherche => recherche.id);
                    setSelectionHistorique(selection =>
                      ids.every(id => selection.has(id)) ? new Set() : new Set(ids),
                    );
                  }}
                  className="size-4 accent-principal"
                />
                Tout sélectionner
              </label>
              {selectionHistorique.size > 0 && (
                <button
                  type="button"
                  disabled={explorer.suppressionEnCours}
                  onClick={() => confirmerSuppression([...selectionHistorique])}
                  className="rounded-lg border border-trait px-3 py-2 font-medium text-encre hover:border-erreur hover:text-erreur disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {explorer.suppressionEnCours ? "Suppression…" : `Supprimer la sélection (${selectionHistorique.size})`}
                </button>
              )}
            </div>
          )}
        </div>
        <ListeHistorique
          historique={explorer.historique}
          chargement={explorer.chargement}
          onReprendre={reprendre}
          selection={selectionHistorique}
          onSelection={basculerSelection}
          onSupprimer={recherche => confirmerSuppression([recherche.id])}
          suppressionEnCours={explorer.suppressionEnCours}
        />
      </section>
    );
  }

  return (
    <section className="mx-auto w-full max-w-7xl px-6 py-8 lg:px-16">
      <BandeauExplorer prenom={utilisateur?.prenom} />

      <FormulaireRecherche
        criteres={criteres}
        onChange={changerCriteres}
        onRechercher={lancerRecherche}
        // La navigation est immédiate : pas d'état « en cours » sur cette page
        enCours={false}
      />

      {erreur && (
        <p role="alert" className="mt-6 rounded-lg bg-erreur-fond px-4 py-3 text-[13px] text-erreur">
          {erreur}
        </p>
      )}

      <div className="mt-10">
        <h2 className="text-2xl font-semibold tracking-tight text-encre">{titreResultats}</h2>
        <p className="mt-1 mb-5 text-[13px] text-attenue">{sousTitre}</p>

        <ListeVols
          vols={vols}
          favorisIds={explorer.favorisIds}
          favorisEnCours={explorer.favorisEnCours}
          onBasculerFavori={(vol) => void explorer.basculerFavori(vol)}
          // Chaque carte affiche « Voir le vol », qui ouvre la page détail
          onVoir={voirVol}
          messageSiVide={messageSiVide()}
          chargement={afficherRecommandations && explorer.chargementRecommandations}
        />
      </div>

      {/* 🆕 Repris de complete-front : résumé de ce qui est lié au compte.
          Les compteurs viennent de useExplorer (plus besoin de useState dédiés). */}
      <aside className="mt-10 flex flex-wrap items-center gap-4 rounded-xl bg-menthe p-5">
        <div className="min-w-[200px] flex-1">
          <h2 className="text-base font-semibold text-encre">Votre activité</h2>
          <p className="mt-1 text-[13px] text-attenue">
            {explorer.favoris.length} vol(s) favori(s) et {explorer.historique.length} recherche(s)
            sont associés à votre compte.
          </p>
        </div>
        <Link
          to="/mon-compte"
          className="rounded-lg border border-principal px-4 py-2 text-[13px] font-medium text-principal hover:bg-white"
        >
          Gérer mon profil
        </Link>
      </aside>
    </section>
  );
}
import { useEffect, useMemo, useState } from "react";
import {
  lireRecommandations,
  definirFavori,
  lireFavoris,
  lireHistorique,
  supprimerRecherche,
  rechercherVols,
  type RechercheHistorique,
  type RechercheVols,
  type Vol,
} from "../services/explorationApi";
import { messageErreur } from "../utils/formatage";
import { budgetEurVersUsd } from "@/lib/devises";
import { ecrireCache, lireCache } from "../utils/cacheRecommandations";

// Jamais d'attente sans fin sur la sélection de départ
const DELAI_RECOMMANDATIONS_MS = 15_000;

/**
 * Critères tels que le formulaire les manipule (modèle d'UI).
 * La traduction vers le contrat de l'API se fait à un seul endroit : versRequeteApi.
 */
export type CriteresRecherche = {
  origine: string; // code IATA
  destination: string;
  aller_retour: boolean;
  date_depart: string;
  date_retour: string | null;
  nb_passagers: number;
  budget_max: number | null; // en EUROS (converti en USD par versRequeteApi) ; null = sans limite
  direct_seulement: boolean;
};

export function versRequeteApi(c: CriteresRecherche): RechercheVols {
  return {
    origine: c.origine,
    destination: c.destination,
    date_depart: c.date_depart,
    aller_retour: c.aller_retour,
    date_retour: c.aller_retour ? c.date_retour : null,
    passagers: c.nb_passagers,
    budget: c.budget_max === null ? null : budgetEurVersUsd(c.budget_max), // saisi en euros, l'API attend des USD
    escales_max: c.direct_seulement ? 0 : null,
    tri: "pertinence",
    tolerance_jours: 14,
  };
}

/**
 * @param allerRetour type de trajet des recommandations (true par défaut) :
 * la sélection est rechargée quand il change.
 * @param utilisateurId compte connecté : clé du cache (vols affichés tout de suite au retour).
 */
export function useExplorer(allerRetour: boolean = true, utilisateurId?: string, approche: "A" | "B" = "A") {
  const [vols, setVols] = useState<Vol[]>([]);
  const [favoris, setFavoris] = useState<Vol[]>([]);
  const [historique, setHistorique] = useState<RechercheHistorique[]>([]);
  const [chargement, setChargement] = useState(true);
  
  const [rechercheEnCours, setRechercheEnCours] = useState(false);
  const [aRecherche, setARecherche] = useState(false);
  const [favorisEnCours, setFavorisEnCours] = useState<Set<string>>(new Set());
  const [suppressionEnCours, setSuppressionEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [recommandations, setRecommandations] = useState<Vol[]>(() => lireCache(utilisateurId, allerRetour, approche) ?? []);
  const [chargementRecommandations, setChargementRecommandations] = useState(() => lireCache(utilisateurId, allerRetour, approche) === null);
  const [erreurRecommandations, setErreurRecommandations] = useState<string | null>(null);



  // Source de vérité unique : la liste des favoris. Les cartes lisent cet ensemble.
  const favorisIds = useMemo(() => new Set(favoris.map(v => v.id)), [favoris]);

  useEffect(() => {
    // "actif" évite de modifier l'état si la page a été quittée entre-temps
    let actif = true;
    // allSettled : l'échec d'un appel n'empêche pas d'afficher l'autre
    Promise.allSettled([lireFavoris(), lireHistorique()])
      .then(([resFavoris, resHistorique]) => {
        if (!actif) return;
        if (resFavoris.status === "fulfilled") setFavoris(resFavoris.value);
        if (resHistorique.status === "fulfilled") setHistorique(resHistorique.value);
        const echec = [resFavoris, resHistorique].find(r => r.status === "rejected");
        if (echec) setErreur(`Impossible de charger vos données : ${messageErreur(echec.reason)}`);
      })
      .finally(() => {
        if (actif) setChargement(false);
      });
    return () => {
      actif = false;
    };
  }, []);

  // La recherche est déjà enregistrée côté serveur.
  // Un échec du rafraîchissement ne doit pas faire croire que la recherche a échoué.
  async function rafraichirHistorique() {
    try {
      setHistorique(await lireHistorique());
    } catch {
      /* l'historique sera rechargé au prochain affichage */
    }
  }

  useEffect(() => {
    let actif = true;
    const controleur = new AbortController();
    const minuteur = window.setTimeout(() => controleur.abort(), DELAI_RECOMMANDATIONS_MS);

    // Vols déjà connus pour ce type de trajet : affichés tout de suite, puis remplacés
    // par la réponse du serveur (sans vider la liste pendant le chargement).
    const enCache = lireCache(utilisateurId, allerRetour, approche);
    setRecommandations(enCache ?? []);
    setErreurRecommandations(null);
    setChargementRecommandations(enCache === null);

    lireRecommandations(allerRetour, approche, controleur.signal)
      .then((liste) => {
        ecrireCache(utilisateurId, allerRetour, liste, approche);
        if (actif) setRecommandations(liste);
      })
      .catch((e: unknown) => {
        // Des vols sont déjà affichés : un échec du rafraîchissement ne les remplace pas par une erreur
        if (!actif || enCache !== null) return;
        const delaiDepasse = e instanceof DOMException && e.name === "AbortError";
        setErreurRecommandations(
          `Impossible de charger les recommandations : ${delaiDepasse ? "le serveur met trop de temps à répondre." : messageErreur(e)}`,
        );
      })
      .finally(() => {
        window.clearTimeout(minuteur);
        if (actif) setChargementRecommandations(false);
      });

    return () => {
      actif = false;
      window.clearTimeout(minuteur);
      controleur.abort();
    };
  }, [allerRetour, utilisateurId, approche]);


  async function rechercher(criteres: CriteresRecherche) {
    setARecherche(true)
    setRechercheEnCours(true);
    setErreur(null);
    setVols([]);
    try {
      setVols(await rechercherVols(versRequeteApi(criteres)));
      setARecherche(true);
    } catch (e: unknown) {
      setErreur(`La recherche n’a pas abouti : ${messageErreur(e)}`);
      return;
    } finally {
      setRechercheEnCours(false);
    }
    await rafraichirHistorique();
  }

  async function basculerFavori(vol: Vol) {
    if (favorisEnCours.has(vol.id)) return; // évite le double clic
    const nouveauStatut = !favorisIds.has(vol.id);
    setFavorisEnCours(ids => new Set(ids).add(vol.id));
    setErreur(null);
    try {
      await definirFavori(vol.id, nouveauStatut);
      setFavoris(liste =>
        nouveauStatut ? [vol, ...liste.filter(v => v.id !== vol.id)] : liste.filter(v => v.id !== vol.id),
      );
    } catch (e: unknown) {
      setErreur(`Impossible de modifier ce favori : ${messageErreur(e)}`);
    } finally {
      setFavorisEnCours(ids => {
        const suivant = new Set(ids);
        suivant.delete(vol.id);
        return suivant;
      });
    }
  }

  // Un seul appel à la fois : la sélection reste stable pendant la suppression.
  // Les succès sont retirés même si une autre suppression échoue.
  async function supprimerRecherches(ids: string[]): Promise<string[]> {
    if (suppressionEnCours || ids.length === 0) return [];
    setSuppressionEnCours(true);
    setErreur(null);
    const resultats = await Promise.allSettled(ids.map(id => supprimerRecherche(id)));
    const supprimees = ids.filter((_, index) => resultats[index].status === "fulfilled");
    const erreurs = resultats.filter((resultat): resultat is PromiseRejectedResult => resultat.status === "rejected");
    if (supprimees.length > 0) {
      const ensemble = new Set(supprimees);
      setHistorique(liste => liste.filter(recherche => !ensemble.has(recherche.id)));
    }
    if (erreurs.length > 0) {
      setErreur(`Impossible de supprimer ${erreurs.length} recherche(s) : ${messageErreur(erreurs[0].reason)}`);
    }
    setSuppressionEnCours(false);
    return supprimees;
  }

  return {
    vols,
    favoris,
    favorisIds,
    historique,
    chargement,
    rechercheEnCours,
    aRecherche,
    favorisEnCours,
    suppressionEnCours,
    supprimerRecherches,
    erreur,
    rechercher,
    basculerFavori,
    recommandations,
    chargementRecommandations,
    erreurRecommandations,
  };
}
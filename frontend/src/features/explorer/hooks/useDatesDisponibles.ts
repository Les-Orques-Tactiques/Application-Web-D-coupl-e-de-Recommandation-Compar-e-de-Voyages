import { useEffect, useMemo, useState } from "react";
import { lireDatesDisponibles } from "../services/explorationApi";

type Reponse = {
  routeCle: string;        // route + type de trajet
  cle: string;      // routeCle + date de départ (les retours en dépendent)
  departs: Set<string> | null;    // null : requête en échec → on ne bloque rien
  retours: Set<string> | null;
};

/**
 * Jours qui ont au moins un vol en base pour une route et un type de trajet.
 *
 * - departs : à utiliser dans le calendrier de départ ;
 * - retours : jours de retour des vols qui partent à `dateDepart` (aller-retour).
 *
 * Les deux valent null tant qu'on ne sait pas (route incomplète, chargement, erreur) :
 * le calendrier ne bloque alors que les jours passés.
 */
export function useDatesDisponibles(
  origine: string | null,
  destination: string | null,
  allerRetour: boolean,
  dateDepart: string | null,
) {
  const pret = origine?.length === 3 && destination?.length === 3 && origine !== destination;
  const routeCle = pret ? `${origine}|${destination}|${allerRetour}` : "";
  // Les dates retour sont globales à la liaison : elles ne doivent pas être
  // limitées au mois ou à la date du vol aller sélectionné.
  const cle = pret ? `${routeCle}` : "";

  const [reponse, setReponse] = useState<Reponse | null>(null);

  useEffect(() => {
    if (!pret || !origine || !destination) return;
    const controleur = new AbortController();
    lireDatesDisponibles(
      { origine, destination, aller_retour: allerRetour, date_depart: null },
      controleur.signal,
    )
      .then((d) =>
 setReponse({ routeCle, cle, departs: new Set(d.departs), retours: new Set(d.retours) }),
      )
      .catch(() => {
        if (!controleur.signal.aborted) setReponse({ routeCle, cle, departs: null, retours: null });
      });
    return () => controleur.abort(); // changement de route : la réponse précédente est ignorée
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `cle` résume toutes les entrées
  }, [cle]);

  return useMemo(() => {
    // Les départs restent valables quand seule la date de départ change (pas de clignotement).
    const departs = pret && reponse?.routeCle === routeCle ? reponse.departs : null;
    const retoursPrets = pret && reponse?.cle === cle;
    return {
      departs,
      retours: retoursPrets ? reponse.retours : null,
      /** Les retours sont en cours de chargement lors d'un changement de route. */
      chargementRetours: Boolean(pret && allerRetour && !retoursPrets),
      /** La liste des départs est en cours de chargement. */
      chargementDeparts: Boolean(pret && reponse?.routeCle !== routeCle),
    };
  }, [pret, reponse, routeCle, cle, allerRetour]);
}

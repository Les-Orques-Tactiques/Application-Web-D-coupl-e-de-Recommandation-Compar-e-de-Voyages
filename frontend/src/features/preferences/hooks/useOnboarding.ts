import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ErreurApi } from "@/lib/clientApi";
import { useAuth } from "@/features/auth";
import { passerOnboarding } from "../services/preferenceServices";

/** Traduit les codes d'erreur du contrôleur en messages lisibles. */
function messagePourErreurPreferences(erreur: unknown): string {
  if (erreur instanceof ErreurApi) {
    switch (erreur.statut) {
      case 400: return "Cet aéroport n'est plus disponible. Choisissez-en un autre dans la liste.";
      case 401: return "Votre session a expiré. Reconnectez-vous.";
      case 422: return "Une des valeurs a été refusée. Vérifiez vos choix.";
      case 429: return "Trop de tentatives. Patientez une minute avant de réessayer.";
    }
  }
  return "Impossible d'enregistrer vos préférences pour le moment. Réessayez plus tard.";
}

/**
 * Fin de l'onboarding, partagée par la page (lien du haut) et le formulaire (boutons du bas).
 * À appeler UNE seule fois, dans PageOnboarding, puis à passer au formulaire en props :
 * deux appels donneraient deux états séparés (un bouton pourrait envoyer pendant que l'autre reste actif).
 */
export function useOnboarding() {
  const navigate = useNavigate();
  const { utilisateur, setUtilisateur } = useAuth();
  const [envoiEnCours, setEnvoiEnCours] = useState(false);
  const [messageErreur, setMessageErreur] = useState("");

  /**
   * Le back passe onboarding_termine à TRUE, mais l'utilisateur gardé dans le contexte
   * n'est pas mis à jour tout seul. Sans cette ligne, la garde renverrait vers /onboarding.
   */
  function terminerOnboarding() {
    if (utilisateur) setUtilisateur({ ...utilisateur, onboarding_termine: true });
    navigate("/explorer", { replace: true });
  }

  // Envoie la saisie (ou un corps vide pour « Passer »), puis termine l'onboarding
  async function envoyer(appel: () => Promise<unknown>) {
    setMessageErreur("");
    setEnvoiEnCours(true);
    try {
      await appel();
      terminerOnboarding();
    } catch (erreur) {
      // 409 : onboarding déjà terminé (double clic, deuxième onglet). Rien à corriger : on continue.
      if (erreur instanceof ErreurApi && erreur.statut === 409) {
        terminerOnboarding();
        return;
      }
      setMessageErreur(messagePourErreurPreferences(erreur));
    } finally {
      setEnvoiEnCours(false);
    }
  }

  // « Passer » : corps vide, le back met quand même onboarding_termine à TRUE
  function passer() {
    void envoyer(passerOnboarding);
  }

  return { envoiEnCours, messageErreur, envoyer, passer };
}

/** Ce que renvoie useOnboarding, pour typer la prop du formulaire. */
export type EtatOnboarding = ReturnType<typeof useOnboarding>;

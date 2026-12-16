import { ArrowRight } from "lucide-react";
import { SurTitre } from "@/components/ui/SurTitre";
import { useAuth } from "@/features/auth/contexte/useAuth";
import { FormulairePreferences } from "@/features/preferences";
import { useOnboarding } from "../hooks/useOnboarding";

export default function PageOnboarding() {
  const { utilisateur } = useAuth();
  // Un seul appel ici, partagé avec le formulaire : le lien du haut et les boutons du bas
  // sont grisés ensemble pendant l'envoi.
  const onboarding = useOnboarding();

  return (
    <section className="mx-auto w-full max-w-7xl px-6 py-12 lg:px-16 lg:py-14">
      <div className="flex items-start justify-between gap-6">
        <div>
          <SurTitre>Bienvenue, {utilisateur?.prenom}</SurTitre>
          <h1 className="mt-3 text-[40px] font-normal leading-tight tracking-tight">
            Votre voyage commence par vous.
          </h1>
          <p className="mt-3 text-[15px] text-attenue">
            Quelques repères pour mieux recommander vos vols. Cette étape est facultative.
          </p>
        </div>
        {/* Bouton et non <Link to="/explorer"> : un lien changeait seulement l'adresse,
            onboarding_termine restait faux et RouteOnboarding renvoyait aussitôt ici. */}
        <button
          type="button"
          onClick={onboarding.passer}
          disabled={onboarding.envoiEnCours}
          className="flex shrink-0 items-center gap-2 text-sm font-medium text-principal disabled:opacity-60"
        >
          Passer cette étape <ArrowRight className="size-4" aria-hidden="true" />
        </button>
      </div>

      <FormulairePreferences onboarding={onboarding} />
    </section>
  );
}

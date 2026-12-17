// RouteOnboarding.tsx
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../contexte/useAuth";
import { EcranChargement } from "@/components/ui/EcranChargement";

export function RouteOnboarding() {
  const { utilisateur, chargement } = useAuth();
  const emplacement = useLocation();

  if (chargement) {
    return <EcranChargement />;
  }

  if (!utilisateur) {
    return <Navigate to="/connexion" replace />;
  }

  if (!utilisateur.onboarding_termine) {
    return (
      <Navigate
        to="/onboarding"
        replace
        state={{ depuis: emplacement.pathname + emplacement.search }}
      />
    );
  }

  return <Outlet />;
}
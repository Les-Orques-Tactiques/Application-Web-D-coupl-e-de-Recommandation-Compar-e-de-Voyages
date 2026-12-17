// RouteDejaOnboarde.tsx — autour de la page /onboarding uniquement
import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../contexte/useAuth";
import { EcranChargement } from "@/components/ui/EcranChargement";

export function RouteDejaOnboarde() {
  const { utilisateur, chargement } = useAuth();

  if (chargement) {
    return <EcranChargement />;
  }

  if (utilisateur?.onboarding_termine) {
    return <Navigate to="/explorer" replace />;
  }

  return <Outlet />;
}
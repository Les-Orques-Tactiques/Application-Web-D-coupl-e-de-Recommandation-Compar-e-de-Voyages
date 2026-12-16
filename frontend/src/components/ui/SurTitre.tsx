import type { ReactNode } from "react";

/**
 * Libellé secondaire au-dessus d'un titre de page ; casse naturelle pour la lisibilité.
 */
export function SurTitre({ children }: { children: ReactNode }) {
  return <p className="text-[13px] font-semibold text-principal">{children}</p>;
}

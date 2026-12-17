/**
 * Écran d'attente plein écran : même rond, mêmes couleurs que celui d'index.html,
 * pour que le passage de l'un à l'autre ne se voie pas.
 */
export function EcranChargement() {
  return (
    <div role="status" aria-live="polite" className="grid min-h-[80vh] place-items-center bg-fond">
      <div className="size-9 animate-spin rounded-full border-[3px] border-trait border-t-principal motion-reduce:animate-[spin_3s_linear_infinite]" />
      <span className="sr-only">Chargement…</span>
    </div>
  );
}

/**
 * Logo de l'application : pastille ronde (avion-orque) puis le nom "Orca Flight"
 * et le nom du groupe en petit. L'image est dans public/images/logo-orca-flight.jpeg.
 */
export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      {/* L'image a des marges blanches : on la zoome dans un cercle pour ne garder que la pastille.
   alt="" : l'image est décorative, le nom est écrit juste à côté */}
      <span className="block size-[34px] shrink-0 overflow-hidden rounded-full">
        <img
          src="/images/logo-orca-flight.jpeg"
          alt=""
   className="size-full scale-[1.32] object-cover"
        />
      </span>
      <span className="leading-none">
        <span className="block text-xl font-semibold tracking-tight text-encre">Orca Flight</span>
        <span className="mt-0.5 block text-[8px] font-semibold uppercase tracking-[0.14em] text-attenue">
          Les Orques tactiques
        </span>
      </span>
    </span>
  );
}

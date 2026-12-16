/** Grand bandeau d'accueil : texte à gauche, photo de Lisbonne à droite (sur ordinateur). */
export function BandeauExplorer({ prenom }: { prenom?: string }) {
  return (
    <section className="grid overflow-hidden bg-profond text-white md:grid-cols-[58%_42%]">
      <div className="flex flex-col justify-center px-6 py-10 sm:px-10 lg:py-14">
        <h1 className="max-w-xl text-[30px] font-semibold leading-tight sm:text-[38px]">
          Bonjour {prenom ?? "voyageur"}, où souhaitez-vous partir ?
        </h1>
        <p className="mt-4 max-w-md text-[15px] leading-relaxed text-white/80">
          Saisissez votre trajet et comparez les vols disponibles.
        </p>
      </div>
      <img
        src="/images/lisbonne.jpg"
        alt="Lisbonne et le Tage au coucher du soleil"
        loading="lazy"
        decoding="async"
        width={1920}
        height={1080}
        className="max-h-72 w-full object-cover md:max-h-none md:h-full"
      />
    </section>
  );
}
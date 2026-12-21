import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";

type Props = {
  libelle: string;
  /** "YYYY-MM-DD", ou "" si rien n'est choisi. */
  valeur: string;
  onChoisir: (jour: string) => void;
  /**
   * Jours pour lesquels la base contient au moins un vol.
   * Tout autre jour est affiché en rouge et ne peut pas être choisi.
   * null = liste inconnue (route pas encore choisie, erreur réseau) : seuls les jours passés sont bloqués.
   */
  joursDisponibles: ReadonlySet<string> | null;
  desactive?: boolean;
  chargement?: boolean;
  /** Texte du bouton quand aucune date n'est choisie (ex. « Choisissez d'abord l'aller »). */
  indication?: string;
  /** Date minimale sélectionnable, utile notamment pour empêcher un retour avant l'aller. */
  dateMin?: string;
  classeRacine?: string;
  classeLibelle?: string;
  classeBouton?: string;
  avecIcone?: boolean;
};

const JOURS_SEMAINE = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."];

const CLASSE_BOUTON_DEFAUT =
  "flex min-h-11 w-full min-w-0 items-center gap-2 rounded-lg border border-trait bg-white px-3 text-left text-[13px] text-encre outline-none focus-visible:border-principal disabled:opacity-40";

function enIso(annee: number, mois: number, jour: number): string {
  return `${annee}-${String(mois + 1).padStart(2, "0")}-${String(jour).padStart(2, "0")}`;
}

function aujourdhuiIso(): string {
  const d = new Date();
  return enIso(d.getFullYear(), d.getMonth(), d.getDate());
}

function moisDe(iso: string) {
  const [annee, mois] = iso.split("-").map(Number);
  return { annee, mois: mois - 1 };
}

// Midi : évite un décalage d'un jour à cause du fuseau horaire.
function enDate(iso: string): Date {
  return new Date(`${iso}T12:00:00`);
}

function dateCourte(iso: string): string {
  return enDate(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

function dateLongue(iso: string): string {
  return enDate(iso).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
}

/**
 * Calendrier qui n'autorise que les jours présents en base.
 * Un <input type="date"> natif ne peut pas désactiver des jours précis : d'où ce composant.
 */
export function SelecteurDate({
  libelle,
  valeur,
  onChoisir,
  joursDisponibles,
  desactive = false,
  chargement = false,
  indication,
  dateMin,
  classeRacine = "block min-w-0",
  classeLibelle = "mb-1.5 block text-[11px] font-semibold text-encre",
  classeBouton = CLASSE_BOUTON_DEFAUT,
  avecIcone = true,
}: Props) {
  const idLibelle = useId();
  const idValeur = useId();
  const racine = useRef<HTMLDivElement>(null);
  const declencheur = useRef<HTMLButtonElement>(null);
  const [ouvert, setOuvert] = useState(false);
  const [vue, setVue] = useState(() => moisDe(aujourdhuiIso()));

  const aujourdhui = aujourdhuiIso();

  // Jours à venir, après la date minimale éventuelle, triés (le format ISO se trie comme du texte).
  const avenir = useMemo(
    () =>
      (joursDisponibles
        ? [...joursDisponibles]
            .filter((j) => j >= aujourdhui && (!dateMin || j >= dateMin))
            .sort()
        : null),
    [joursDisponibles, aujourdhui, dateMin],
  );

  // Bornes de navigation : de la date minimale au dernier mois qui contient un vol.
  const indexMois = (m: { annee: number; mois: number }) => m.annee * 12 + m.mois;
  const debutNavigation = dateMin && dateMin > aujourdhui ? dateMin : aujourdhui;
  const moisMin = indexMois(moisDe(debutNavigation));
  const dernier = avenir && avenir.length > 0 ? avenir[avenir.length - 1] : null;
  const dernierMoisDisponible = dernier ? indexMois(moisDe(dernier)) : moisMin;
  // Pour un retour, l'utilisateur doit pouvoir consulter les mois suivants même
  // si aucun vol n'est enregistré dans le mois actuellement affiché. Les jours
  // restent désactivés tant qu'ils ne figurent pas dans joursDisponibles.
  const moisMax = dateMin
    ? Math.max(dernierMoisDisponible, moisMin + 12)
    : dernier
      ? dernierMoisDisponible
      : moisMin + 24;
  const moisVue = indexMois(vue);

  // Fermeture : clic à l'extérieur ou touche Échap.
  useEffect(() => {
    if (!ouvert) return;
    const clicExterieur = (e: MouseEvent) => {
      if (!racine.current?.contains(e.target as Node)) setOuvert(false);
    };
    const echap = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
 setOuvert(false);
 declencheur.current?.focus();
      }
    };
    document.addEventListener("mousedown", clicExterieur);
    document.addEventListener("keydown", echap);
    return () => {
      document.removeEventListener("mousedown", clicExterieur);
      document.removeEventListener("keydown", echap);
    };
  }, [ouvert]);

  function ouvrirOuFermer() {
    if (ouvert) {
      setOuvert(false);
      return;
    }
    // On ouvre sur le mois de la date choisie, sinon sur le premier mois qui a des vols.
    const valide = valeur && (joursDisponibles === null || joursDisponibles.has(valeur));
    setVue(moisDe(valide ? valeur : (avenir?.[0] ?? aujourdhui)));
    setOuvert(true);
  }

  function changerMois(delta: number) {
    const total = moisVue + delta;
    setVue({ annee: Math.floor(total / 12), mois: total % 12 });
  }

  function choisir(jour: string) {
    onChoisir(jour);
    setOuvert(false);
    declencheur.current?.focus();
  }

  const disponible = (iso: string) =>
    !chargement &&
    iso >= aujourdhui &&
    (!dateMin || iso >= dateMin) &&
    (joursDisponibles === null || joursDisponibles.has(iso));

  const invalide =
    Boolean(valeur) &&
    ((joursDisponibles !== null && !joursDisponibles.has(valeur)) || Boolean(dateMin && valeur < dateMin));
  const affiche = ouvert && !desactive;

  const decalage = (new Date(vue.annee, vue.mois, 1).getDay() + 6) % 7; // semaine commençant le lundi
  const nbJours = new Date(vue.annee, vue.mois + 1, 0).getDate();
  const titreMois = new Date(vue.annee, vue.mois, 1).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });

  return (
    <div ref={racine} className={`relative ${classeRacine}`}>
      <span id={idLibelle} className={classeLibelle}>{libelle}</span>

      <button
        ref={declencheur}
        type="button"
 className={classeBouton}
        disabled={desactive}
 aria-haspopup="dialog"
 aria-expanded={affiche}
        aria-labelledby={`${idLibelle} ${idValeur}`}
        onClick={ouvrirOuFermer}
      >
        {avecIcone && <Calendar aria-hidden="true" className="size-4 shrink-0 text-principal" />}
        <span id={idValeur} className={invalide ? "text-erreur" : valeur ? "" : "text-attenue"}>
   {valeur ? dateCourte(valeur) : (indication ?? "Choisir une date")}
          {invalide && " · aucun vol ce jour"}
        </span>
      </button>

      {affiche && (
        <div
   role="dialog"
   aria-label={`Calendrier : ${libelle}`}
   className="absolute left-0 top-full z-20 mt-1 w-[19rem] max-w-[calc(100vw-3rem)] rounded-xl border border-trait bg-white p-3 text-encre shadow-lg"
        >
          <div className="mb-2 flex items-center justify-between">
            <button
       type="button"
       aria-label="Mois précédent"
disabled={moisVue <= moisMin}
       onClick={() => changerMois(-1)}
       className="grid size-8 place-items-center rounded-md hover:bg-menthe disabled:opacity-30"
     >
       <ChevronLeft aria-hidden="true" className="size-4" />
     </button>
     <span aria-live="polite" className="text-[13px] font-semibold capitalize">{titreMois}</span>
     <button
type="button"
       aria-label="Mois suivant"
       disabled={moisVue >= moisMax}
onClick={() => changerMois(1)}
       className="grid size-8 place-items-center rounded-md hover:bg-menthe disabled:opacity-30"
     >
<ChevronRight aria-hidden="true" className="size-4" />
     </button>
   </div>

   <div className="grid grid-cols-7 gap-1 text-center">
            {JOURS_SEMAINE.map((j) => (
<span key={j} className="py-1 text-[11px] text-attenue">{j}</span>
     ))}

     {Array.from({ length: decalage }, (_, i) => <span key={`vide-${i}`} />)}

     {Array.from({ length: nbJours }, (_, i) => {
       const iso = enIso(vue.annee, vue.mois, i + 1);
       const libre = disponible(iso);
const choisi = iso === valeur;
       const classe = choisi && libre
         ? "bg-principal font-semibold text-white"
  : libre
    ? "font-semibold text-encre hover:bg-menthe"
    // Rouge + barré : l'information ne repose pas sur la seule couleur.
    : "cursor-not-allowed text-erreur line-through decoration-erreur/60";
       return (
  <button
    key={iso}
    type="button"
    disabled={!libre}
    aria-pressed={choisi}
    aria-label={libre ? dateLongue(iso) : `${dateLongue(iso)}, aucun vol`}
    onClick={() => choisir(iso)}
    className={`h-9 rounded-md text-[13px] ${classe}`}
         >
           {i + 1}
  </button>
       );
     })}
   </div>

   <p className="mt-2 text-[11px] text-attenue" aria-live="polite">
            {chargement
       ? "Chargement des dates disponibles…"
       : avenir === null
         ? "Les jours passés ne sont pas sélectionnables."
         : avenir.length === 0
    ? "Aucun vol enregistré pour cette liaison."
           : `${avenir.length} date${avenir.length > 1 ? "s" : ""} avec des vols. En rouge : aucun vol enregistré.`}
   </p>
 </div>
      )}
    </div>
  );
}

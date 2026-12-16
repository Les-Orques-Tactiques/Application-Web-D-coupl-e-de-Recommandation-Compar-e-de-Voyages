import { Link } from "react-router-dom";

/** Pages de structure uniquement : ne pas publier comme mentions juridiques définitives. */
const informations = {
  "/mentions-legales": {
    titre: "Mentions légales",
    points: ["Identité et coordonnées de l’éditeur (raison sociale, adresse et contact)", "Directeur de publication et coordonnées de l’hébergeur", "Propriété intellectuelle et modalités de contact"],
  },
  "/confidentialite": {
    titre: "Politique de confidentialité",
    points: ["Responsable du traitement et coordonnées de contact", "Données collectées, finalités, bases légales et durées de conservation", "Destinataires, transferts éventuels et exercice des droits", "Fonctionnement des préférences, de la géolocalisation et des cookies"],
  },
  "/conditions": {
    titre: "Conditions d’utilisation",
    points: ["Description du service, comptes et conditions d’accès", "Règles d’utilisation et responsabilités", "Nature des offres affichées et modalités de réservation sur les sites tiers"],
  },
  "/cookies": {
    titre: "Cookies et traceurs",
    points: ["Cookies nécessaires à la connexion et à la sécurité", "Liste des autres traceurs, si installés, et leurs finalités", "Durée de conservation, consentement et moyen de le retirer"],
  },
} as const;

export type CheminInformations = keyof typeof informations;

export function PageInformations({ chemin }: { chemin: CheminInformations }) {
  const page = informations[chemin];
  return (
    <section className="mx-auto w-full max-w-3xl px-6 py-12 lg:py-16">
      <h1 className="text-3xl font-semibold">{page.titre}</h1>
      <p className="mt-5 text-attenue">Cette page est en préparation. Son contenu juridique doit être rédigé et validé par le responsable du site avant la mise en ligne. Elle ne constitue pas un document légal définitif.</p>
      <h2 className="mt-8 text-xl font-semibold">Informations à publier</h2>
      <ul className="mt-4 list-disc space-y-3 pl-6 text-attenue">
        {page.points.map((point) => <li key={point}>{point}</li>)}
      </ul>
      <Link to="/" className="mt-8 inline-block font-medium text-principal underline">Retour à l’accueil</Link>
    </section>
  );
}

export function PageIntrouvable() {
  return (
    <section className="mx-auto w-full max-w-3xl px-6 py-16">
      <h1 className="text-3xl font-semibold">Page introuvable</h1>
      <p className="mt-4 text-attenue">Cette adresse ne correspond à aucune page du site.</p>
      <Link to="/" className="mt-6 inline-block font-medium text-principal underline">Revenir à l’accueil</Link>
    </section>
  );
}

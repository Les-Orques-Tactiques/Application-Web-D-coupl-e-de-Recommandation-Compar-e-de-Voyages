# Audit frontend — avant mise en ligne

## Corrigé dans le code

- Accueil : retrait des numéros artificiels, des surtitres redondants et du titre bicolore ; cartes et photo sans encart flottant, CTA et libellés rendus plus explicites, sans changement des variables de couleur.
- Espace connecté : bandeau Explorer sans badge ni texte tout en capitales, image de fond remplacée par une vraie image avec texte alternatif ; formulaire de recherche plus aéré avec champs sur une colonne sur petit mobile, boutons de trajet moins arrondis. Titres du comparateur et carte de préférences simplifiés. Le rendu mobile réel reste à vérifier sur appareil.
- Routes publiques ajoutées pour les mentions légales, la confidentialité, les CGU et les cookies ; liens de pied de page et d'inscription accessibles. **Les pages sont des structures à compléter, pas des documents juridiques valides.** Route inconnue : page « Page introuvable » au lieu d'une redirection silencieuse.
- Redirection d'accueil d'un utilisateur non onboardé corrigée (`/onboarding` au lieu de `/bienvenue`, route inexistante).
- Images visibles : texte alternatif déjà présent ; dimensions explicites, chargement différé des images secondaires. Favicon SVG, titre, description, balises Open Graph et fichier robots.txt ajoutés.
- Suppression du reste de `console.log` commenté. Le client API utilise des chemins relatifs `/api` avec cookies et CSRF ; aucune clé d'API frontale n'a été identifiée dans les sources consultées. **La présence de clés dans les variables du backend et les bundles déployés doit être contrôlée séparément.**

## Bloquant / à décider avant ouverture publique

- Renseigner et faire valider **par le responsable du site** les quatre textes juridiques (éditeur, hébergeur, contact, traitements réels, droits RGPD, durées, tiers et conditions). Ne pas demander l'acceptation de CGU provisoires sur une plateforme publique.
- Cookies : auditer les traceurs réellement posés. Si des traceurs non nécessaires (notamment analytics) sont ajoutés, mettre en place un vrai bandeau de choix avec refus aussi simple que l'acceptation et blocage préalable ; ne pas injecter d'analytics tant que ce consentement et une politique exacte ne sont pas en place. Les cookies nécessaires à l'authentification ne justifient pas un faux bandeau.
- Vérifier que le serveur valide et limite les soumissions de formulaires (inscription, connexion, réinitialisation) : un anti-spam uniquement React ne sécurise pas le backend. À traiter côté serveur/infrastructure, hors périmètre de cet audit.
- Configurer au niveau de l'hébergeur HTTPS + redirection HTTP → HTTPS, certificat, cookies sécurisés et en-têtes de sécurité adaptés. Le proxy `/api` du Vite dev server n'existe **pas** dans `dist` : le reverse proxy de production doit servir `/api` vers FastAPI et renvoyer `index.html` pour les routes SPA ; les vraies réponses HTTP 404 nécessitent une configuration serveur ou du rendu côté serveur.
- Planifier des sauvegardes **automatiques chiffrées** de PostgreSQL, hors machine de production, avec rétention et tests réguliers de restauration ; sauvegarder aussi les médias et secrets via gestionnaire dédié. Aucune sauvegarde BDD n'est activable depuis le seul frontend.
- SEO : définir le domaine canonique final, rendre les pages publiques côté serveur ou via prérendu testé (la page React initiale est un `#root` vide). Générer `sitemap.xml` avec les seules pages publiques définitives, ajouter son URL absolue dans `robots.txt` et déclarer/vérifier le domaine dans Search Console. Ne pas indexer les pages de compte et de recherche personnelle.
- Partage : les métadonnées OG de `index.html` sont globales ; ajouter `og:url` et une image OG publique avec URL absolue après choix du domaine, tester un aperçu de partage réel. Le favicon SVG ajouté est provisoire si un logo officiel existe.
- Performance : convertir/compresser la photo principale (JPEG actuel ~1 Mo) et proposer WebP/AVIF après contrôle visuel ; les dimensions du HTML limitent le décalage, mais ne réduisent pas le poids réseau.
- Analytics : choisir un outil et une base légale, puis intégrer après validation des cookies ; aucun outil n'a été activé sans consentement. Contrôler les erreurs navigateur et l'accessibilité sur navigateurs et appareils réels.
- Les prix des destinations de la page d'accueil sont des **exemples fictifs** (mention explicite dans la page) : les remplacer par des offres vérifiées ou retirer les montants avant une promotion commerciale réelle.

## Limites de vérification

Le build TypeScript/Vite vérifie la compilation, pas les flux d'inscription, les paiements/réservations externes, les liens tiers en temps réel, la sécurité du serveur ou le rendu responsive sur appareil réel. Refaire une recette manuelle à 320 px, 768 px et sur bureau, avec et sans session, avant ouverture.

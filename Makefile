# Makefile — attention : les lignes de commande commencent par une TABULATION, pas des espaces
.PHONY: build up init donnees utilisateurs actualiser logs down delete_all db

build:
	docker compose build

up:
	docker compose up -d db backend

donnees:
	docker compose exec backend python -m service_externe.api.collecte_ignav_2 importer
	docker compose exec backend python -m service_externe.api.charger_referentiel
	docker compose exec backend python -m service_externe.embedding.calculer_embeddings
# Rafraîchit les prix des routes prioritaires (ROUTES dans collecte_ignav_2.py).
# Consomme du quota Ignav : au plus 100 requêtes par lancement (un passage complet = 96).
actualiser:
	docker exec sae_backend python -m service_externe.api.collecte_ignav_2 collecter

# Tout d'un coup : build + démarrage + import
init: build up donnees utilisateurs

db:
	docker compose exec db psql -U sae_user -d sae

logs:
	docker compose logs -f backend

down:
	docker compose down

delete_all:
	docker compose down -v

# Crée les 300 utilisateurs simulés (profil1.001@compte.fr / Profil1!). --reset pour les recréer.
utilisateurs:
	docker compose exec backend python -m service_externe.simulation.generer_utilisateurs

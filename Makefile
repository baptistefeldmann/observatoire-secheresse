.PHONY: help install classes crue crue-mois composites composites-controle satellite satellite-maj dvc-auth up down db-roles referentiels ingest reference indices validation hebdo qgis site pages db-rebuild config test test-db lint format

PIPELINE = uv run python -m pipeline

help:  ## Liste des commandes
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

install:  ## Installe l'environnement Python (avec les bibliothèques raster de la V2)
	uv sync --extra raster

dvc-auth:  ## Copie les identifiants DagsHub de .env dans .dvc/config.local (non versionné)
	@test -f .env || { echo ".env manquant (voir .env.example)"; exit 1; }
	@set -a; . ./.env; set +a; \
	test -n "$$DAGSHUB_USER" -a -n "$$DAGSHUB_TOKEN" || { echo "DAGSHUB_USER ou DAGSHUB_TOKEN vide dans .env"; exit 1; }; \
	uv run dvc remote modify --local origin auth basic && \
	uv run dvc remote modify --local origin user "$$DAGSHUB_USER" && \
	uv run dvc remote modify --local origin password "$$DAGSHUB_TOKEN" && \
	echo "Identifiants DagsHub configurés pour le remote DVC « origin »"

up:  ## Démarre PostGIS et l'API (port 8010) ; reconstruit l'image de l'API si le code a changé
	docker compose up -d --build --wait

down:  ## Arrête PostGIS et l'API (le volume de la base est conservé)
	docker compose down

db-roles:  ## (Re)crée le rôle en lecture seule pour QGIS et le dashboard
	docker compose exec -T postgis /docker-entrypoint-initdb.d/20_role_lecteur.sh

config:  ## Valide et affiche la configuration du territoire
	$(PIPELINE) config

referentiels:  ## Communes, mailles SIM et stations -> data/referentiels/
	$(PIPELINE) referentiels

ingest:  ## Ingestion complète de l'historique
	$(PIPELINE) ingest

reference:  ## Calcul des normales
	$(PIPELINE) reference

classes:  ## [V2] Classes de la brique satellite mises à la grille -> rasters/classes/
	$(PIPELINE) classes

crue:  ## [V2] Surface de crue Sentinel-1 par passage -> data/satellite/crue_passages.parquet (réseau, plusieurs heures)
	$(PIPELINE) crue

crue-mois:  ## [V2] Crue par mois et tendance d'hiver -> data/satellite/ (sans réseau)
	$(PIPELINE) crue-mois

composites:  ## [V2] NDVI et NDMI mensuels de Sentinel-2 -> rasters/mensuel/ (réseau, de 11 à 20 h, reprenable)
	$(PIPELINE) composites

composites-controle:  ## [V2] Qualité et dérive radiométrique des composites -> data/satellite/ (sans réseau)
	$(PIPELINE) composites-controle

satellite:  ## [V2.3, V2.5] Agrégats zone x classe x mois et indice de stress par zone -> data/satellite/satellite_mois.parquet, satellite_zone.parquet (sans réseau)
	$(PIPELINE) satellite

satellite-maj:  ## [V2] Mise à jour mensuelle du satellite : crue, composites, contrôle, agrégats (réseau, reprenable)
	$(PIPELINE) crue
	$(PIPELINE) crue-mois
	$(PIPELINE) composites
	$(PIPELINE) composites-controle
	$(PIPELINE) satellite
	@echo ""
	@echo "Satellite à jour dans data/satellite/. Reste, à lancer vous-même :"
	@echo "  dvc add data/satellite   puis   git add data/satellite.dvc data/.gitignore   et commit"
	@echo "  make up && make db-rebuild   (PostGIS et API)"
	@echo "  make pages                   (site public)"

indices:  ## Indices hebdomadaires de tout l'historique -> data/indices/
	$(PIPELINE) indices

validation:  ## Confronte les indices aux arrêtés sécheresse (VigiEau) -> docs/validation.md
	$(PIPELINE) validation

hebdo:  ## Job hebdomadaire : ingestion, indices, DVC + Git (commit, tag, push), PostGIS
	$(PIPELINE) hebdo

# QGIS en Docker, de la même version que les postes qui ouvrent le projet
QGIS_IMAGE = qgis/qgis:3.44.8
qgis:  ## Génère le projet QGIS (QGIS en Docker, rôle lecteur) et le charge dans PostGIS
	@set -a; . ./.env; set +a; \
	docker run --rm --network host --user $$(id -u):$$(id -g) -v "$(CURDIR)":/depot -w /depot \
		-e HOME=/tmp -e QT_QPA_PLATFORM=offscreen \
		-e PGSERVICEFILE=/depot/qgis/pg_service.conf.example \
		-e PGPASSWORD="$$POSTGRES_LECTEUR_PASSWORD" \
		$(QGIS_IMAGE) python3 qgis/construire_projet.py
	$(PIPELINE) projet-qgis

site:  ## Dashboard statique (GitHub Pages) dans build/pages, depuis PostGIS
	uv run python -W ignore::DeprecationWarning -m api.export build/pages  # avertissement interne à Starlette

# Une seule version sur gh-pages : la branche est remplacée (commit orphelin), pour que
# l'historique ne garde pas chaque export (environ 80 Mo).
pages: site  ## Publie le dashboard statique sur la branche gh-pages de GitHub
	@cd build/pages && git init -q -b gh-pages && git add -A && \
	git commit -q -m "Dashboard statique du $$(date +%F)" && \
	git push -q -f "$$(git -C ../.. remote get-url origin)" gh-pages && \
	echo "Publié sur gh-pages. Première fois : GitHub › Settings › Pages › Branch : gh-pages, / (root)."

db-rebuild:  ## Reconstruit PostGIS depuis data/
	$(PIPELINE) db-rebuild

test:  ## Tests (sans réseau)
	uv run pytest

BASE_TEST = secheresse_test_db
test-db:  ## Test d'intégration PostGIS sur une base jetable (Docker, port 55433)
	@docker run -d --rm --name $(BASE_TEST) -e POSTGRES_PASSWORD=test -e POSTGRES_DB=test \
		-p 127.0.0.1:55433:5432 postgis/postgis:16-3.4 >/dev/null
	@until docker exec $(BASE_TEST) pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1; do sleep 1; done
	@SECHERESSE_TEST_POSTGRES_URL=postgresql+psycopg://postgres:test@localhost:55433/test \
		uv run pytest -q tests/test_db.py tests/test_api.py; statut=$$?; docker stop $(BASE_TEST) >/dev/null; exit $$statut

lint:  ## ruff + mypy
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy pipeline api tests

format:  ## Formate le code
	uv run ruff check --fix .
	uv run ruff format .

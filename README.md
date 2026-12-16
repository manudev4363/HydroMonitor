 
<div align="center">
  <img src="docs/logo-hydromonitor-43.png" alt="Logo HydroMonitor 43" width="720" />
  <h1>HydroMonitor 43</h1>
  <p><strong>Plateforme de supervision hydrologique de la Haute-Loire (43)</strong></p>
  <p>Centraliser, visualiser, analyser et synchroniser les données hydrométriques issues de l'API Hub'Eau.</p>
</div>

---

## Présentation

**HydroMonitor 43** est une application web de supervision hydrologique consacrée au département de la Haute-Loire.

Elle exploite les données publiques de l'API **Hub'Eau – Hydrométrie** pour centraliser les stations de mesure et leurs observations dans une base de données PostgreSQL, puis les restituer dans une interface web interactive.

L'application repose sur une architecture séparant un backend REST développé avec FastAPI et un frontend React / TypeScript.

Le projet poursuit plusieurs objectifs :

- Centraliser les stations hydrométriques du département.
- Consulter les mesures de hauteur d'eau et de débit.
- Visualiser géographiquement les stations et les cours d'eau.
- Analyser l'évolution des observations dans le temps.
- Constituer et conserver un historique local des mesures.
- Automatiser et superviser les synchronisations avec Hub'Eau.
- Contrôler la disponibilité des services externes.

**Application en ligne :**  
https://hydromonitor-43-frontend.onrender.com

**Dépôt GitHub :**  
https://github.com/manudev4363/HydroMonitor

> HydroMonitor 43 est un projet indépendant exploitant des données publiques. Il ne constitue pas un service officiel de Vigicrues ou de l'administration.

## Fonctionnalités

### 1. Tableau de bord

- Vue synthétique de l'application.
- Accès aux principales fonctionnalités.
- Lancement d'une synchronisation globale des observations.
- Suivi de la progression des imports pendant leur exécution.
- Affichage du nombre de stations traitées et du nombre total de stations.
- Chronométrage de la durée de synchronisation.
- Consultation des statistiques du dernier import.
- Affichage des observations reçues, insérées, mises à jour et inchangées.
- Visualisation de l'état et de la disponibilité des services externes.

### 2. Gestion des stations hydrométriques

- Import des stations depuis l'API Hub'Eau.
- Conservation d'un référentiel local dans PostgreSQL.
- Consultation de la liste des stations.
- Accès aux fiches détaillées des stations.
- Affichage des informations géographiques : coordonnées, commune, cours d'eau et site de mesure.
- Consultation des stations actives.

### 3. Cartographie interactive

- Localisation géographique des stations hydrométriques.
- Visualisation des stations sur une carte interactive.
- Affichage des cours d'eau à partir des services cartographiques WFS de l'IGN.
- Exploitation des données géographiques pour contextualiser les stations.
- Navigation géographique et consultation des stations depuis la carte.

### 4. Consultation des observations

Les observations sont lues directement depuis PostgreSQL, sans solliciter Hub'Eau à chaque consultation.

Deux grandeurs hydrologiques sont prises en charge :

- **H :** hauteur d'eau.
- **Q :** débit.

Fonctionnalités disponibles :

- Consultation des observations d'une station.
- Filtrage par grandeur hydrologique (H, Q ou H,Q).
- Filtrage par période avec dates de début et de fin.
- Pagination des résultats avec `size` et `offset`.
- Validation des paramètres de requête.
- Conservation des horodatages normalisés en UTC.

### 5. Visualisation et analyse

- Graphiques d'évolution des hauteurs d'eau et des débits.
- Sélection de la grandeur hydrologique.
- Filtrage temporel des données affichées.
- Consultation des séries historiques depuis les fiches des stations.
- Exploitation des données persistées en base de données.

### 6. Synchronisation et import des données

Le système de synchronisation constitue une fonctionnalité centrale du projet.

Il permet de récupérer les observations hydrométriques de l'ensemble des stations enregistrées.

**Traitement parallèle**

- Traitement concurrent des stations avec `asyncio`.
- Limitation configurable du nombre de stations traitées simultanément (`MAX_CONCURRENT_STATIONS`).
- Utilisation d'un sémaphore pour maîtriser la concurrence.
- Réutilisation d'un client HTTP asynchrone `httpx.AsyncClient`.
- Gestion des erreurs individuelles pour éviter qu'une station défaillante interrompe toute la synchronisation.

**Sécurisation des imports**

- Verrou PostgreSQL consultatif (`pg_try_advisory_lock`).
- Prévention des synchronisations globales simultanées côté serveur.
- Libération systématique du verrou à la fin du traitement.
- Gestion des erreurs et des interruptions afin de garantir la cohérence du traitement.

**Arrêt manuel d'une synchronisation**

- Possibilité de demander l'arrêt d'un import en cours.
- Persistance de la demande d'arrêt en base de données.
- Surveillance asynchrone de la demande.
- Utilisation d'`asyncio.Event` pour signaler l'arrêt aux tâches concurrentes.
- Interruption des récupérations HTTP en cours.
- Finalisation des sauvegardes déjà engagées.
- Nettoyage des tâches asynchrones.
- Enregistrement d'un statut spécifique `stopped` dans l'historique.

**Suivi et historique**

Chaque synchronisation dispose d'un identifiant et d'un historique comprenant notamment :

- Le statut de l'import.
- Le nombre total de stations.
- Le nombre de stations traitées.
- Le nombre de stations en erreur.
- Les observations reçues.
- Les observations insérées.
- Les observations mises à jour.
- Les observations inchangées.
- Les éventuels messages d'erreur.
- Les dates de début et de fin.

Les statuts de synchronisation pris en charge sont :

| Statut | Signification |
|---|---|
| `running` | Synchronisation en cours |
| `stopping` | Demande d'arrêt enregistrée |
| `stopped` | Synchronisation interrompue manuellement |
| `success` | Synchronisation terminée avec succès |
| `partial` | Synchronisation partiellement réussie |
| `failed` | Synchronisation échouée |

### 7. Supervision des services

L'application intègre des contrôles de disponibilité pour surveiller ses dépendances externes.

- Vérification de la disponibilité de l'API Hub'Eau.
- Restitution de l'état du service dans l'interface.
- Gestion des erreurs de communication.
- Affichage des différents états : chargement, disponible, indisponible ou erreur.

### 8. Qualité logicielle et intégration continue

Le projet intègre une démarche de qualité logicielle reposant sur :

- Tests automatisés avec Pytest.
- Tests des routes et des services backend.
- Simulation des appels HTTP externes avec Respx.
- Utilisation de SQLite pour isoler les tests de la base de production.
- Mesure de la couverture de code avec Coverage.
- Analyse statique du code avec les outils de linting.
- Vérification de la compilation du frontend.
- Analyse de la qualité du code avec SonarQube.

**Intégration continue avec GitHub Actions**

Le workflow CI exécute deux jobs indépendants :

1. **Backend – Tests pytest**
   - Installation des dépendances Python.
   - Installation des dépendances verrouillées avec vérification des hashes.
   - Exécution des tests automatisés.
   - Mesure de la couverture de code.

2. **Frontend – Build**
   - Installation reproductible des dépendances avec `npm ci`.
   - Vérification du lint.
   - Compilation de l'application avec Vite.

Les workflows sont déclenchés lors des push sur `main` et des pull requests ciblant cette branche.

---

## Architecture technique

L'application repose sur une architecture frontend / backend séparée.

```text
                    API Hub'Eau – Hydrométrie
                               |
                               v
                    Backend FastAPI / Python
                               |
                 +-------------+-------------+
                 |                           |
          Import asynchrone            Contrôle santé
          et parallèle                 des services
                 |
                 v
             PostgreSQL
                 |
       +---------+----------+
       |         |          |
    Stations Observations Imports
                 |
                 v
          API REST FastAPI
                 |
                 v
       Frontend React / TypeScript
                 |
       +---------+----------+
       |         |          |
   Dashboard  Stations   Cartographie
       |         |          |
       +---------+----------+
                 |
          Observations
           et graphiques
```

### Technologies utilisées

| Couche | Technologies |
|---|---|
| Langage backend | Python 3.13 |
| Framework backend | FastAPI |
| ORM | SQLAlchemy 2 |
| Base de données | PostgreSQL |
| Migrations | Alembic |
| Communication HTTP | HTTPX |
| Programmation asynchrone | asyncio |
| Validation | Pydantic |
| Langage frontend | TypeScript |
| Framework frontend | React |
| Bundler | Vite |
| Requêtes HTTP frontend | Axios |
| Graphiques | Recharts |
| Cartographie | Leaflet |
| Données géographiques | Services WFS de l'IGN |
| Tests backend | Pytest, Respx |
| Qualité du code | Coverage, SonarQube |
| CI/CD | GitHub Actions |
| Hébergement | Render |
| PostgreSQL hébergé | Neon |

### Optimisation des performances frontend

Le frontend utilise notamment :

- Le chargement différé des pages avec `React.lazy`.
- `Suspense` pour gérer les états de chargement.
- La séparation du bundle en plusieurs fichiers JavaScript.
- Le chargement à la demande de certaines fonctionnalités pour limiter le poids initial de l'application.

---

## Base de données

Le stockage repose sur PostgreSQL avec SQLAlchemy pour la gestion des entités et Alembic pour les migrations du schéma.

Trois entités principales structurent les données :

| Table | Rôle |
|---|---|
| `stations` | Référentiel des stations hydrométriques |
| `observations` | Historique des mesures hydrologiques |
| `observation_imports` | Historique et suivi des synchronisations |

### Gestion des observations

Les observations sont identifiées par une contrainte d'unicité associant :

- L'identifiant de la station.
- L'horodatage de la mesure.
- Le type de grandeur hydrologique.

Cette contrainte permet d'éviter les doublons lors des synchronisations successives.

Les dates sont normalisées en UTC afin de garantir la cohérence temporelle des données.

À titre indicatif, la base a déjà accueilli plus de **470 000 observations** lors des imports de développement.

---

## API REST

Le backend expose une API REST versionnée avec le préfixe `/api/v1`.

### Principales routes

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/api/v1/stations` | Liste des stations |
| `POST` | `/api/v1/stations/import` | Import des stations depuis Hub'Eau |
| `GET` | `/api/v1/stations/{code}/observations` | Consultation des observations |
| `POST` | `/api/v1/stations/{code}/observations/import` | Import des observations d'une station |
| `POST` | `/api/v1/stations/observations/import-all` | Synchronisation globale |
| `GET` | `/api/v1/stations/observations/import-status` | Consultation du statut de synchronisation |

La gestion de l'arrêt manuel d'une synchronisation est également prise en charge par le backend.

### Paramètres de consultation

La route de consultation des observations accepte notamment :

| Paramètre | Description |
|---|---|
| `grandeur_hydro` | Grandeur recherchée : H, Q ou H,Q |
| `size` | Nombre maximal de résultats |
| `offset` | Décalage de pagination |
| `date_debut` | Date de début |
| `date_fin` | Date de fin |

### Documentation interactive

FastAPI génère automatiquement une documentation OpenAPI accessible depuis Swagger UI :

- Local : http://localhost:8000/docs
- Production : https://hydromonitor-dyfw.onrender.com/docs

---

## Déploiement

L'application est déployée sur Render avec une base de données PostgreSQL hébergée sur Neon.

| Composant | Hébergement |
|---|---|
| Frontend React | Render |
| Backend FastAPI | Render |
| Base PostgreSQL | Neon |
| Dépôt source | GitHub |

**Application publique :**

https://hydromonitor-43-frontend.onrender.com

Le backend communique avec PostgreSQL via une variable d'environnement `DATABASE_URL`.

La configuration CORS autorise les origines frontend nécessaires au fonctionnement de l'application.

Les paramètres sensibles et les informations de connexion ne sont pas stockés dans le dépôt Git.

---

## Installation et lancement en local

### Prérequis

- Python 3.13.
- Node.js et npm.
- PostgreSQL.
- Git.

### 1. Cloner le dépôt

```bash
git clone https://github.com/manudev4363/HydroMonitor.git
cd HydroMonitor
```

### 2. Configurer le backend

```bash
cd backend

python -m venv .venv
```

Activation sous Windows :

```powershell
.venv\Scripts\Activate.ps1
```

Activation sous Linux/macOS :

```bash
source .venv/bin/activate
```

Installer les dépendances :

```bash
pip install -r requirements.txt
```

Configurer les variables d'environnement nécessaires, notamment la connexion PostgreSQL via `DATABASE_URL`.

Appliquer les migrations :

```bash
alembic upgrade head
```

Démarrer FastAPI :

```bash
uvicorn app.main:app --reload
```

Le backend est accessible sur :

http://localhost:8000

### 3. Configurer le frontend

Dans un autre terminal :

```bash
cd frontend

npm install
```

Créer ou compléter le fichier `.env` avec l'adresse du backend :

```env
VITE_API_URL=http://localhost:8000
```

Démarrer Vite :

```bash
npm run dev
```

Le frontend est accessible sur :

http://localhost:5173

### 4. Vérifier le fonctionnement

- Vérifier l'accès à Swagger UI.
- Vérifier la connexion à PostgreSQL.
- Vérifier la disponibilité de Hub'Eau.
- Consulter la liste des stations.
- Tester la consultation des observations.
- Vérifier l'affichage de la carte.
- Effectuer une synchronisation de test.

---

## Tests et qualité

### Backend

Les tests sont exécutés avec Pytest.

```bash
cd backend

pytest
```

Pour mesurer la couverture :

```bash
pytest --cov=app --cov-report=term-missing
```

Les dépendances de développement sont gérées séparément des dépendances applicatives.

### Frontend

```bash
cd frontend

npm ci
npm run lint
npm run build
```

### Intégration continue

Les workflows GitHub Actions assurent les vérifications automatiques lors des modifications du dépôt.

Ils permettent notamment de détecter les régressions backend, les erreurs de lint et les problèmes de compilation frontend avant l'intégration des changements.

---

## Organisation du dépôt

```text
HydroMonitor/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   │
│   ├── alembic/
│   ├── tests/
│   ├── requirements.in
│   ├── requirements-dev.txt
│   └── ...
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── ...
│   ├── package.json
│   └── ...
│
├── docs/
│   └── logo-hydromonitor-43.png
│
├── .github/
│   └── workflows/
│
└── README.md
```

---

## Sources des données

### Hub'Eau – Hydrométrie

Les données hydrométriques proviennent de l'API publique Hub'Eau :

- Documentation : https://hubeau.eaufrance.fr/page/api-hydrometrie
- Portail : https://hubeau.eaufrance.fr/

### IGN – Services cartographiques

Les données géographiques relatives aux cours d'eau sont exploitées à partir des services WFS de l'IGN :

- Portail géographique : https://www.geoportail.gouv.fr/
- Services géographiques : https://data.geopf.fr/

La disponibilité des données affichées dépend des services externes et de leur fréquence de mise à jour.

---

## Perspectives d'évolution

Plusieurs évolutions peuvent enrichir le projet :

- Automatisation planifiée des synchronisations.
- Supervision renforcée de PostgreSQL et des services externes.
- Comparaison graphique de plusieurs stations.
- Système d'alertes configurable sur les seuils hydrologiques.
- Historisation et analyse des événements hydrologiques.
- Enrichissement des tests automatisés et amélioration continue de la couverture.
- Renforcement de la sécurité des endpoints de gestion.

---

## Licence

Aucune licence de distribution n'est actuellement définie.

Toute réutilisation du code doit tenir compte de cette absence de licence explicite.

---

<div align="center">
  <p><strong>HydroMonitor 43</strong></p>
  <p>Un projet personnel de développement et de supervision des données hydrométriques de la Haute-Loire.</p>
</div>

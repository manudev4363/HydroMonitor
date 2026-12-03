<div align="center">
  <img src="docs/logo-hydromonitor-43.png" alt="Logo HydroMonitor 43" width="720" />
  <h1>HydroMonitor 43</h1>
  <p><strong>Application de supervision hydrologique des stations de mesure de la Haute-Loire (43)</strong></p>
  <p>Visualiser, consulter et synchroniser les données hydrométriques issues de l'API Hub'Eau.</p>
</div>

---

## Présentation

**HydroMonitor 43** est une application web de suivi hydrologique consacrée au département de la Haute-Loire. Elle exploite les données publiques de l'API **Hub'Eau – Hydrométrie** afin de centraliser les stations de mesure et leurs observations dans une base PostgreSQL, puis de les présenter dans une interface de consultation.

Le projet a notamment pour objectifs de :

- consulter les stations hydrométriques du département ;
- suivre les mesures de hauteur d'eau et de débit ;
- visualiser l'évolution des mesures dans le temps ;
- conserver un historique local des observations ;
- piloter et suivre les synchronisations de données depuis le tableau de bord.

> Les données hydrométriques sont fournies par Hub'Eau. HydroMonitor 43 est un projet indépendant et n'est pas un service officiel de Vigicrues ou de l'administration.

## Fonctionnalités

### Tableau de bord

- Vue d'ensemble de l'application et accès aux principales rubriques.
- Accès au lancement de la synchronisation globale des observations.
- Suivi de la progression de l'import pendant son exécution.
- Affichage du temps écoulé grâce au chronomètre d'import.
- Consultation de l'état et du bilan de la dernière synchronisation lorsque ces informations sont disponibles.
- Désactivation du déclenchement côté interface pendant une synchronisation en cours afin d'éviter les lancements accidentels depuis le même écran.

### Gestion des stations

- Récupération des stations hydrométriques du département 43 depuis Hub'Eau.
- Enregistrement des stations dans PostgreSQL pour disposer d'un référentiel local.
- Consultation de la liste des stations.
- Accès à une fiche détaillée à partir du code d'une station.

### Consultation des observations

- Lecture des observations enregistrées en base de données, sans solliciter Hub'Eau à chaque consultation.
- Consultation des deux grandeurs hydrologiques prises en charge :
  - **H** : hauteur d'eau ;
  - **Q** : débit.
- Filtrage par grandeur, avec possibilité de consulter H, Q ou les deux.
- Filtrage par période grâce aux dates de début et de fin.
- Pagination des résultats avec paramètres de taille (`size`) et de décalage (`offset`).
- Consultation des observations d'une station donnée.

### Visualisation des données

- Graphiques d'évolution des observations sur une période sélectionnée.
- Sélection de la grandeur affichée (hauteur ou débit).
- Consultation des mesures depuis la page de détail d'une station.

### Synchronisation des données

- Import des stations et import des observations depuis l'API Hub'Eau.
- Synchronisation globale des observations des stations enregistrées.
- Traitement parallèle des opérations d'import afin de réduire la durée de synchronisation.
- Persistance des observations dans PostgreSQL.
- Suivi de l'historique des imports et de leurs statistiques : observations reçues, insérées, mises à jour ou déjà présentes.
- Verrou PostgreSQL consultatif (`pg_try_advisory_lock`) pour empêcher plusieurs synchronisations globales de s'exécuter simultanément côté serveur.
- Gestion de la progression et du statut de l'import afin que le frontend puisse actualiser son affichage.

**À noter :** le verrou PostgreSQL constitue la protection côté backend. Le blocage du bouton dans React améliore l'expérience utilisateur, mais ne remplace pas ce verrou : une requête peut également être déclenchée depuis Swagger ou un autre client HTTP.

## Technologies

| Couche | Technologies |
|---|---|
| Backend | Python 3.13, FastAPI |
| Accès aux données | SQLAlchemy |
| Base de données | PostgreSQL |
| Gestion des migrations | Alembic |
| Frontend | React, TypeScript, Vite |
| Graphiques | Recharts |
| Conteneurisation | Docker |
| Source des données | API Hub'Eau – Hydrométrie |

## Architecture fonctionnelle

```text
                  API Hub'Eau – Hydrométrie
                             |
                             v
                  Backend FastAPI / Python
                             |
                Import et synchronisation
                  (traitement parallèle)
                             |
                             v
                       PostgreSQL
                 Stations / Observations
                    / Historique imports
                             ^
                             |
                  API REST FastAPI
                             |
                             v
                Frontend React / TypeScript
                             |
          Dashboard – Stations – Détail station
                   Observations – Graphiques
```

Le backend assure la communication avec Hub'Eau, le traitement des réponses et leur persistance. Le frontend consomme l'API REST du backend pour afficher les stations, les observations, les graphiques et l'état des synchronisations.

## API – principales routes

Les routes ci-dessous correspondent aux fonctionnalités actuellement développées. Le préfixe éventuel `/api/v1` dépend de la configuration du routeur dans le projet.

| Méthode | Route | Rôle |
|---|---|---|
| `GET` | `/stations` | Récupérer la liste des stations enregistrées. |
| `POST` | `/stations/import` | Importer ou actualiser les stations depuis Hub'Eau. |
| `GET` | `/stations/{code}/observations` | Consulter les observations d'une station. |
| `POST` | `/stations/{code}/observations/import` | Importer les observations d'une station. |
| `POST` | `/stations/observations/import-all` | Lancer la synchronisation globale des observations. |

La consultation des observations accepte notamment des paramètres de filtrage et de pagination tels que `grandeur_hydro`, `size`, `offset`, `date_debut` et `date_fin`, selon la route et sa configuration.

La documentation interactive générée par FastAPI est accessible, en environnement local, à l'adresse habituelle : `http://localhost:8000/docs`.

## Données et stockage

Les données sont stockées dans PostgreSQL. Le projet utilise notamment :

- un référentiel de stations hydrométriques ;
- une table d'observations pour conserver les mesures importées ;
- une table d'historique des imports pour suivre les synchronisations et leurs résultats.

Les observations sont identifiées de manière à éviter les doublons pour une même station, un même horodatage et une même grandeur. Les dates sont normalisées en UTC lors du traitement afin de garantir la cohérence temporelle des données.

À titre indicatif, la base a déjà accueilli un historique de plus de **470 000 observations** lors des imports de développement. Le volume évolue selon les données disponibles auprès de Hub'Eau et les synchronisations réalisées.

## Installation et lancement en local

Les commandes ci-dessous donnent le déroulement général. Adaptez les chemins et les noms de variables à votre fichier de configuration (`.env`, `docker-compose.yml` ou équivalent).

### Prérequis

- Python 3.13 ;
- Node.js et npm ;
- Docker et Docker Compose ;
- Git ;
- une instance PostgreSQL (locale ou conteneurisée).

### 1. Récupérer le projet

```bash
git clone <URL_DU_DEPOT>
cd hydromonitor43
```

### 2. Démarrer PostgreSQL

Si le projet contient un fichier `docker-compose.yml` configuré pour PostgreSQL :

```bash
docker compose up -d
```

Vérifiez ensuite que les paramètres de connexion à PostgreSQL correspondent à la configuration du backend.

### 3. Installer et démarrer le backend

Depuis le répertoire du backend, créez un environnement virtuel et installez les dépendances du projet :

```bash
python -m venv .venv
```

Sous Windows :

```powershell
.venv\Scripts\Activate.ps1
```

Sous Linux/macOS :

```bash
source .venv/bin/activate
```

Installez les dépendances à partir du fichier de dépendances présent dans le dépôt, puis appliquez les migrations Alembic si elles sont configurées :

```bash
pip install -r requirements.txt
alembic upgrade head
```

Lancez ensuite FastAPI depuis le répertoire où le module `app` est importable (à adapter si le point d'entrée diffère) :

```bash
uvicorn app.main:app --reload
```

Le backend est alors généralement disponible sur `http://localhost:8000`.

### 4. Installer et démarrer le frontend

Depuis le répertoire du frontend :

```bash
npm install
npm run dev
```

Avec la configuration Vite habituelle, l'application est accessible sur `http://localhost:5173`.

### 5. Configurer la connexion à l'API

Le frontend doit pointer vers l'URL du backend local. Vérifiez la variable de configuration utilisée par le service Axios et la configuration CORS de FastAPI. En développement, l'origine frontend `http://localhost:5173` doit être autorisée par le backend.

## Synchronisation : précautions

- Ne lancez pas plusieurs imports globaux simultanément pour un test manuel.
- Conservez le verrou consultatif PostgreSQL côté backend : le verrouillage du bouton React ne suffit pas à garantir l'exclusivité.
- Vérifiez que le pool de connexions SQLAlchemy est dimensionné pour le niveau de parallélisme configuré.
- Après un import, contrôlez les statistiques et l'historique d'import en base.
- Une station peut ne pas fournir de nouvelles observations sur la période demandée ; cela ne signifie pas nécessairement que la synchronisation a échoué.

## Tests et vérifications

Les routes de consultation et les cas courants ont été vérifiés pendant le développement, notamment :

- consultation d'une station existante ;
- réponse `404` pour une station inconnue ;
- filtrage des observations par grandeur hydrologique (`H`, `Q` ou `H,Q`) ;
- limitation et pagination des résultats ;
- consultation des observations persistées dans PostgreSQL.

Pour lancer les tests automatisés, si la suite Pytest est présente dans le dépôt :

```bash
pytest
```

## Organisation indicative du dépôt

L'arborescence exacte dépend de l'organisation retenue dans le dépôt. Le projet est structuré autour de deux parties :

```text
hydromonitor43/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── db/
│   ├── alembic/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── services/
│   └── package.json
├── docs/
│   └── logo-hydromonitor-43.png
└── README.md
```

## Source des données

Les données hydrométriques proviennent de l'API publique **Hub'Eau – Hydrométrie**, mise à disposition par les services publics français :

- Documentation : <https://hubeau.eaufrance.fr/page/api-hydrometrie>
- Portail Hub'Eau : <https://hubeau.eaufrance.fr/>

Les données affichées dépendent de la disponibilité, de la fréquence de mise à jour et des éventuelles limites de l'API source.

## Pistes d'évolution

Les évolutions suivantes peuvent être envisagées selon les besoins du projet :

- déploiement public du frontend, du backend et de la base de données ;
- automatisation planifiée des synchronisations ;
- carte interactive des stations ;
- comparaison de plusieurs stations ;
- alertes configurables sur des seuils hydrologiques ;
- enrichissement des tests automatisés et mise en place d'une intégration continue.

Ces éléments sont des pistes d'évolution et ne sont pas présentés comme des fonctionnalités déjà disponibles.

## Licence

Aucune licence n'est indiquée à ce stade. Ajoutez un fichier `LICENSE` et précisez ici les conditions de réutilisation si vous souhaitez distribuer le projet.

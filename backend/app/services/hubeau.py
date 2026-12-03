
import logging

import httpx


logger = logging.getLogger(__name__)

HUBEAU_BASE_URL = "https://hubeau.eaufrance.fr/api/v2/hydrometrie"

TIMEOUT = httpx.Timeout(
    timeout=60.0,
    connect=15.0,
)


async def get_stations(department_code: str = "43"):
    """
    Récupère les stations hydrométriques du département.
    """

    url = f"{HUBEAU_BASE_URL}/referentiel/stations"

    params = {
        "code_departement": department_code,
        "en_service": 1,
        "format": "json",
        "size": 100,
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()

        data = response.json()

        return data.get("data", [])

    except httpx.HTTPError:
        logger.exception(
            "Erreur HTTP lors de la récupération des stations du département %s.",
            department_code,
        )
        raise

    except ValueError:
        logger.exception(
            "Réponse JSON invalide lors de la récupération des stations."
        )
        raise


async def get_observations(
    station_code: str,
    grandeur_hydro: str = "H,Q",
    size: int = 100,
    date_debut_obs: str | None = None,
    client: httpx.AsyncClient | None = None,
):
    """
    Récupère toutes les pages d'observations d'une station.

    Un client HTTPX partagé peut être fourni pour réutiliser
    les connexions pendant un import global.
    """

    if client is None:
        async with httpx.AsyncClient(timeout=TIMEOUT) as own_client:
            return await get_observations(
                station_code=station_code,
                grandeur_hydro=grandeur_hydro,
                size=size,
                date_debut_obs=date_debut_obs,
                client=own_client,
            )

    url = f"{HUBEAU_BASE_URL}/observations_tr"

    params = {
        "code_entite": station_code,
        "grandeur_hydro": grandeur_hydro,
        "sort": "desc",
        "size": size,
        "format": "json",
    }

    if date_debut_obs is not None:
        params["date_debut_obs"] = date_debut_obs

    observations = []
    visited_urls = set()

    while url:

        if url in visited_urls:
            raise RuntimeError(
                f"Pagination Hub'Eau bloquée : URL déjà visitée "
                f"pour la station {station_code}."
            )

        visited_urls.add(url)

        try:
            response = await client.get(
                url,
                params=params,
            )

            response.raise_for_status()

            data = response.json()

        except httpx.TimeoutException:
            logger.exception(
                "Timeout Hub'Eau pour la station %s.",
                station_code,
            )
            raise

        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Erreur Hub'Eau HTTP {error.response.status_code} "
                f"pour la station {station_code}. "
                f"Réponse : {error.response.text[:1000]}"
            ) from error

        except httpx.HTTPError:
            logger.exception(
                "Erreur réseau Hub'Eau pour la station %s.",
                station_code,
            )
            raise

        except ValueError:
            logger.exception(
                "Réponse JSON invalide pour la station %s.",
                station_code,
            )
            raise

        if not isinstance(data, dict):
            raise RuntimeError(
                f"Réponse Hub'Eau inattendue pour la station {station_code}."
            )

        observations.extend(data.get("data", []))

        url = data.get("next")

        # L'URL suivante contient déjà ses paramètres.
        params = None

    return observations


import httpx

HUBEAU_BASE_URL = "https://hubeau.eaufrance.fr/api/v2/hydrometrie"


async def get_stations(department_code: str = "43"):
    """Récupère les stations hydrométriques du département."""

    url = f"{HUBEAU_BASE_URL}/referentiel/stations"

    params = {
        "code_departement": department_code,
        "en_service": 1,
        "format": "json",
        "size": 100
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()

    return response.json().get("data", [])


async def get_observations(
    station_code: str,
    grandeur_hydro: str = "H,Q",
    size: int = 100,
    date_debut_obs: str | None = None,
    client: httpx.AsyncClient | None = None
):
    """
    Récupère toutes les pages d'observations d'une station.

    Un client HTTPX partagé peut être fourni pour réutiliser
    les connexions pendant un import global.
    """

    if client is None:
        async with httpx.AsyncClient(timeout=60.0) as own_client:
            return await get_observations(
                station_code=station_code,
                grandeur_hydro=grandeur_hydro,
                size=size,
                date_debut_obs=date_debut_obs,
                client=own_client
            )

    url = f"{HUBEAU_BASE_URL}/observations_tr"

    params = {
        "code_entite": station_code,
        "grandeur_hydro": grandeur_hydro,
        "sort": "desc",
        "size": size,
        "format": "json"
    }

    if date_debut_obs is not None:
        params["date_debut_obs"] = date_debut_obs

    observations = []

    while url:

        response = await client.get(
            url,
            params=params
        )

        try:
            response.raise_for_status()

        except httpx.HTTPStatusError as error:
            raise RuntimeError(
                f"Erreur Hub'Eau HTTP {error.response.status_code} "
                f"pour la station {station_code}. "
                f"Réponse : {error.response.text[:1000]}"
            ) from error

        data = response.json()

        observations.extend(data.get("data", []))

        url = data.get("next")

        # L'URL suivante contient déjà ses paramètres.
        params = None

    return observations

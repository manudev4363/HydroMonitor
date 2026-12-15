import logging
import time

import httpx

from app.services.hubeau import HUBEAU_BASE_URL

logger = logging.getLogger(__name__)

HUBEAU_HEALTH_TIMEOUT = 5.0

async def check_hubeau_availability() -> dict:
    """
    Vérifie la disponibilité de l'API Hub'Eau.

    Effectue une requête légère sur le référentiel
    des stations hydrométriques.
    """

    url = f"{HUBEAU_BASE_URL}/referentiel/stations"

    params = {
        "format": "json",
        "size": 1,
    }

    start_time = time.perf_counter()

    try:
        async with httpx.AsyncClient(
            timeout=HUBEAU_HEALTH_TIMEOUT
        ) as client:

            response = await client.get(
                url,
                params=params,
            )

            response.raise_for_status()

        response_time = round(
            (time.perf_counter() - start_time) * 1000,
            2,
        )

        return {
            "service": "Hub'Eau",
            "status": "available",
            "response_time_ms": response_time,
        }

    except httpx.HTTPError as error:
        logger.warning(
            "API Hub'Eau indisponible : %s",
            error,
        )

        return {
            "service": "Hub'Eau",
            "status": "unavailable",
            "response_time_ms": None,
        }
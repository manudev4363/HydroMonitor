import asyncio

from app.services.hubeau import get_observations
from app.services.observation_persistence import (
    get_latest_observation_dates
)
from app.schemas.observation import Observation


async def main():

    observations = await get_observations(
        station_code="K004551001",
        date_debut_obs="2026-11-20T00:00:00"
    )

    print("Nombre d'observations :", len(observations))
    print(
        "Observation la plus ancienne :",
        observations[-1]["date_obs"] if observations else None
    )

    if observations:
        observation = Observation.model_validate(observations[0])

        print("Observation convertie :")
        print(observation)
        print("Date :", observation.observed_at)
        print("Unité :", observation.unit)

    if observations:
        print("Première observation :", observations[0])

    latest_dates = get_latest_observation_dates()

    print("Nombre de stations :", len(latest_dates))

    for station_code, latest_date in list(latest_dates.items())[:5]:
        print(station_code, ":", latest_date)


if __name__ == "__main__":
    asyncio.run(main())
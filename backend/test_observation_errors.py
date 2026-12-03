import asyncio
from datetime import timedelta

from app.services.hubeau import get_observations
from app.services.observation_persistence import (
    get_latest_observation_dates
)


async def main():

    latest_dates = get_latest_observation_dates()

    stations = [
        "K230081001",
        "K043303001"
    ]

    for station_code in stations:

        print(f"\nTest station : {station_code}")

        latest_date = latest_dates[station_code]

        if latest_date is not None:
            date_debut_obs = (
                latest_date - timedelta(hours=24)
            ).isoformat()
        else:
            date_debut_obs = None

        try:

            observations = await get_observations(
                station_code=station_code,
                date_debut_obs=date_debut_obs
            )

            print(
                "Observations récupérées :",
                len(observations)
            )

        except Exception as e:

            print("Type :", type(e).__name__)
            print("Erreur :", repr(e))


if __name__ == "__main__":
    asyncio.run(main())
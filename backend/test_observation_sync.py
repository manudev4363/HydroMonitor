import asyncio

from app.services.observation_sync import (
    synchronize_observations
)


async def main():

    print("=== DÉBUT DE LA SYNCHRONISATION ===")

    result = await synchronize_observations()

    print("\n=== BILAN DE LA SYNCHRONISATION ===")

    print("Stations traitées :", result["total_stations"])
    print("Stations réussies :", result["successful_stations"])
    print("Stations en erreur :", len(result["failed_stations"]))

    print("Observations insérées :", result["inserted"])
    print("Observations actualisées :", result["updated"])
    print("Observations inchangées :", result["unchanged"])
    print("Total traité :", result["total_processed"])

    if result["failed_stations"]:
        print("\n=== ERREURS ===")

        for error in result["failed_stations"]:
            print(error)


if __name__ == "__main__":
    asyncio.run(main())
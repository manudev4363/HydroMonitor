import asyncio
import logging

import httpx

from sqlalchemy import select
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.db.database import engine

from app.db.database import SessionLocal
from app.models.station import Station
from app.schemas.observation import Observation

from app.services.hubeau import get_observations

from app.services.observation_persistence import (
    save_observations,
    create_observation_import,
    update_observation_import,
    finish_observation_import
)

logger = logging.getLogger(__name__)

# Nombre maximal de stations traitées simultanément.
MAX_CONCURRENT_STATIONS = 5

# Identifiant unique du verrou de synchronisation globale.
IMPORT_LOCK_ID = 20261203

def acquire_global_import_lock() -> Connection | None:
    """
    Tente d'acquérir le verrou PostgreSQL de synchronisation globale.

    Retourne la connexion dédiée si le verrou est obtenu.
    Retourne None si une autre synchronisation est déjà en cours.
    """

    connection = engine.connect()

    try:
        acquired = connection.execute(
            text("SELECT pg_try_advisory_lock(:lock_id)"),
            {"lock_id": IMPORT_LOCK_ID}
        ).scalar_one()

        connection.commit()

        if not acquired:
            connection.close()
            return None

        logger.info("Verrou PostgreSQL de synchronisation acquis.")

        return connection

    except Exception:
        connection.invalidate()
        connection.close()
        raise


def release_global_import_lock(connection: Connection) -> None:
    """
    Libère le verrou PostgreSQL et ferme la connexion dédiée.
    """

    try:
        released = connection.execute(
            text("SELECT pg_advisory_unlock(:lock_id)"),
            {"lock_id": IMPORT_LOCK_ID}
        ).scalar_one()

        connection.commit()

        if released:
            logger.info("Verrou PostgreSQL de synchronisation libéré.")
        else:
            logger.warning(
                "Le verrou PostgreSQL n'était plus détenu par cette connexion."
            )

    except Exception:
        logger.exception(
            "Erreur lors de la libération du verrou PostgreSQL."
        )

        # Ne pas remettre en circulation une connexion
        # susceptible de conserver le verrou.
        connection.invalidate()

    finally:
        connection.close()


async def run_import_with_lock(
    connection: Connection,
    import_id: int
) -> dict:
    """
    Exécute la synchronisation et garantit la libération du verrou.
    """

    try:
        return await import_all_observations(
            import_id=import_id
        )

    finally:
        release_global_import_lock(connection)


async def import_all_observations(
    grandeur_hydro: str = "H,Q",
    size: int = 100,
    import_id: int | None = None
) -> dict:
    """
    Importe les observations de toutes les stations
    avec traitement parallèle et suivi de progression.
    """

    if import_id is None:
        import_id = await asyncio.to_thread(
            create_observation_import
        )

    total_received = 0
    total_inserted = 0
    total_updated = 0
    total_unchanged = 0

    stations_processed = 0
    total_stations = 0

    errors = []

    try:

        # 1. Récupération des stations
        with SessionLocal() as db:
            station_codes = db.scalars(
                select(Station.code)
            ).all()

        total_stations = len(station_codes)

        logger.info(
            "Début de l'import : %s stations à traiter",
            total_stations
        )

        # 2. Création du sémaphore
        semaphore = asyncio.Semaphore(
            MAX_CONCURRENT_STATIONS
        )

        # 3. Traitement individuel d'une station
        async def process_station(
            station_code: str,
            client: httpx.AsyncClient
        ) -> dict:

            async with semaphore:

                try:

                    # Récupération des observations
                    raw_observations = await get_observations(
                        station_code=station_code,
                        grandeur_hydro=grandeur_hydro,
                        size=size,
                        client=client
                    )

                    # Validation Pydantic
                    observations = [
                        Observation.model_validate(item)
                        for item in raw_observations
                    ]

                    logger.info(
                        "Station %s : %s observations reçues",
                        station_code,
                        len(observations)
                    )

                    # Écriture PostgreSQL dans un thread
                    result = await asyncio.to_thread(
                        save_observations,
                        observations
                    )

                    return {
                        "station_code": station_code,
                        "received": len(observations),
                        "inserted": result["inserted"],
                        "updated": result["updated"],
                        "unchanged": result["unchanged"],
                        "error": None
                    }

                except Exception as error:

                    logger.exception(
                        "Erreur pendant l'import de la station %s",
                        station_code
                    )

                    return {
                        "station_code": station_code,
                        "received": 0,
                        "inserted": 0,
                        "updated": 0,
                        "unchanged": 0,
                        "error": (
                            f"{type(error).__name__}: {error!r}"
                        )
                    }

        # 4. Configuration du client HTTP partagé
        timeout = httpx.Timeout(
            60.0,
            connect=15.0
        )

        limits = httpx.Limits(
            max_connections=MAX_CONCURRENT_STATIONS,
            max_keepalive_connections=MAX_CONCURRENT_STATIONS
        )

        async with httpx.AsyncClient(
            timeout=timeout,
            limits=limits
        ) as client:

            # Création des tâches
            tasks = [
                asyncio.create_task(
                    process_station(code, client)
                )
                for code in station_codes
            ]

            # Traitement dès qu'une station termine
            for completed_task in asyncio.as_completed(tasks):

                station_result = await completed_task

                stations_processed += (
                    1 if station_result["error"] is None else 0
                )

                total_received += station_result["received"]
                total_inserted += station_result["inserted"]
                total_updated += station_result["updated"]
                total_unchanged += station_result["unchanged"]

                if station_result["error"] is not None:
                    errors.append({
                        "station_code": station_result["station_code"],
                        "error": station_result["error"]
                    })

                # Mise à jour de la progression
                result = {
                    "stations_processed": stations_processed,
                    "total_stations": total_stations,
                    "failed_stations": len(errors),
                    "total_received": total_received,
                    "inserted": total_inserted,
                    "updated": total_updated,
                    "unchanged": total_unchanged
                }

                error_message = "\n".join(
                    f"Station {item['station_code']} : {item['error']}"
                    for item in errors
                ) or None

                await asyncio.to_thread(
                    update_observation_import,
                    import_id,
                    result,
                    error_message
                )

        # 5. Détermination du statut final
        if errors and stations_processed > 0:
            status = "partial"

        elif errors:
            status = "failed"

        else:
            status = "success"

        result = {
            "stations_processed": stations_processed,
            "total_stations": total_stations,
            "failed_stations": len(errors),
            "total_received": total_received,
            "inserted": total_inserted,
            "updated": total_updated,
            "unchanged": total_unchanged
        }

        error_message = "\n".join(
            f"Station {item['station_code']} : {item['error']}"
            for item in errors
        ) or None

        # 6. Finalisation
        await asyncio.to_thread(
            finish_observation_import,
            import_id,
            status,
            result,
            error_message
        )

        logger.info(
            "Import terminé : statut=%s, stations=%s/%s",
            status,
            stations_processed,
            total_stations
        )

        return {
            "import_id": import_id,
            "status": status,
            **result,
            "errors": errors
        }

    except Exception as error:

        logger.exception(
            "Erreur générale pendant la synchronisation"
        )

        status = (
            "partial"
            if stations_processed > 0
            else "failed"
        )

        result = {
            "stations_processed": stations_processed,
            "total_stations": total_stations,
            "failed_stations": len(errors),
            "total_received": total_received,
            "inserted": total_inserted,
            "updated": total_updated,
            "unchanged": total_unchanged
        }

        error_message = "\n".join(
            f"Station {item['station_code']} : {item['error']}"
            for item in errors
        )

        if error_message:
            error_message += f"\nErreur générale : {error}"
        else:
            error_message = str(error)

        try:
            await asyncio.to_thread(
                finish_observation_import,
                import_id,
                status,
                result,
                error_message
            )

        except Exception:
            logger.exception(
                "Impossible d'enregistrer le statut final de l'import"
            )

        raise

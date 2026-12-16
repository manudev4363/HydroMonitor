
import asyncio
import logging

import httpx

from sqlalchemy import select, text
from sqlalchemy.engine import Connection

from app.db.database import engine, SessionLocal
from app.models.station import Station
from app.schemas.observation import Observation

from app.services.hubeau import get_observations

from app.services.observation_persistence import (
    save_observations,
    create_observation_import,
    update_observation_import,
    finish_observation_import,
    is_observation_import_stopping
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

logger.info("Module de synchronisation des observations chargé.")

MAX_CONCURRENT_STATIONS = 5
IMPORT_LOCK_ID = 20261203


def acquire_global_import_lock() -> Connection | None:
    """Acquiert un verrou PostgreSQL dédié à la synchronisation."""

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

        logger.info("Verrou PostgreSQL acquis.")
        return connection

    except Exception:
        connection.invalidate()
        connection.close()
        raise


def release_global_import_lock(connection: Connection) -> None:
    """Libère le verrou PostgreSQL et ferme sa connexion."""

    try:
        released = connection.execute(
            text("SELECT pg_advisory_unlock(:lock_id)"),
            {"lock_id": IMPORT_LOCK_ID}
        ).scalar_one()

        connection.commit()

        if released:
            logger.info("Verrou PostgreSQL libéré.")
        else:
            logger.warning("Verrou PostgreSQL déjà libéré.")

    except Exception:
        logger.exception("Erreur de libération du verrou.")
        connection.invalidate()

    finally:
        connection.close()


async def run_import_with_lock(
    connection: Connection,
    import_id: int
) -> dict:
    """Exécute l'import et garantit la libération du verrou."""

    try:
        return await import_all_observations(
            import_id=import_id
        )
    finally:
        await asyncio.to_thread(
            release_global_import_lock,
            connection
        )

async def import_all_observations(
    grandeur_hydro: str = "H,Q",
    size: int = 100,
    import_id: int | None = None
) -> dict:
    """Synchronise les observations de toutes les stations."""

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

    tasks = []
    stop_monitor_task = None
    stop_event = asyncio.Event()
    monitor_shutdown_event = asyncio.Event()

    # Compteurs de concurrence
    active_stations = 0
    max_active_stations = 0

    async def monitor_stop_request():
        """Surveille la demande d'arrêt en base jusqu'à l'arrêt du moniteur."""

        while True:
            try:
                stopping = await asyncio.to_thread(
                    is_observation_import_stopping,
                    import_id
                )

                if stopping:
                    logger.warning(
                        "Demande d'arrêt détectée pour l'import %s.",
                        import_id
                    )
                    stop_event.set()
                    return

            except Exception:
                logger.exception(
                    "Erreur lors de la surveillance de l'arrêt."
                )

            # Attend jusqu'à une seconde, mais peut être réveillé
            # immédiatement lorsque le traitement principal se termine.
            try:
                await asyncio.wait_for(
                    monitor_shutdown_event.wait(),
                    timeout=1.0
                )
                return
            except asyncio.TimeoutError:
                continue

    try:
        # Récupération des stations
        with SessionLocal() as db:
            station_codes = db.scalars(
                select(Station.code).order_by(Station.code)
            ).all()

        total_stations = len(station_codes)

        logger.info(
            "Début de synchronisation : %s stations.",
            total_stations
        )

        if total_stations == 0:
            raise RuntimeError("Aucune station disponible.")

        semaphore = asyncio.Semaphore(
            MAX_CONCURRENT_STATIONS
        )

        
        async def process_station(
            station_code: str,
            client: httpx.AsyncClient
        ) -> dict:

            nonlocal active_stations
            nonlocal max_active_stations

            async with semaphore:

                # Une station en attente ne démarre pas
                # si une demande d'arrêt a été détectée.
                if stop_event.is_set():
                    return {
                        "station_code": station_code,
                        "received": 0,
                        "inserted": 0,
                        "updated": 0,
                        "unchanged": 0,
                        "error": None,
                        "stopped": True
                    }

                active_stations += 1

                max_active_stations = max(
                    max_active_stations,
                    active_stations
                )

                logger.info(
                    "[PARALLEL] Démarrage station %s | "
                    "Actives : %s/%s | Maximum observé : %s",
                    station_code,
                    active_stations,
                    MAX_CONCURRENT_STATIONS,
                    max_active_stations
                )

                fetch_task = None
                stop_wait_task = None

                try:
                    # Récupération HTTP interruptible.
                    fetch_task = asyncio.create_task(
                        get_observations(
                            station_code=station_code,
                            grandeur_hydro=grandeur_hydro,
                            size=size,
                            client=client
                        )
                    )

                    stop_wait_task = asyncio.create_task(
                        stop_event.wait()
                    )

                    done, _ = await asyncio.wait(
                        {fetch_task, stop_wait_task},
                        return_when=asyncio.FIRST_COMPLETED
                    )

                    # L'arrêt est prioritaire si les deux événements
                    # se produisent simultanément.
                    if stop_wait_task in done and stop_event.is_set():

                        logger.info(
                            "Récupération interrompue pour la station %s.",
                            station_code
                        )

                        return {
                            "station_code": station_code,
                            "received": 0,
                            "inserted": 0,
                            "updated": 0,
                            "unchanged": 0,
                            "error": None,
                            "stopped": True
                        }

                    raw_observations = await fetch_task

                    observations = [
                        Observation.model_validate(item)
                        for item in raw_observations
                    ]

                    # Si l'arrêt arrive juste après la récupération,
                    # on ne démarre pas une nouvelle sauvegarde.
                    if stop_event.is_set():
                        return {
                            "station_code": station_code,
                            "received": 0,
                            "inserted": 0,
                            "updated": 0,
                            "unchanged": 0,
                            "error": None,
                            "stopped": True
                        }

                    # Une sauvegarde déjà engagée va jusqu'au bout.
                    result = await asyncio.to_thread(
                        save_observations,
                        observations
                    )

                    logger.info(
                        "[PARALLEL] Station %s terminée | "
                        "Observations : %s",
                        station_code,
                        len(observations)
                    )

                    return {
                        "station_code": station_code,
                        "received": len(observations),
                        "inserted": result["inserted"],
                        "updated": result["updated"],
                        "unchanged": result["unchanged"],
                        "error": None,
                        "stopped": False
                    }

                except Exception as error:
                    logger.exception(
                        "Erreur station %s",
                        station_code
                    )

                    return {
                        "station_code": station_code,
                        "received": 0,
                        "inserted": 0,
                        "updated": 0,
                        "unchanged": 0,
                        "error": f"{type(error).__name__}: {error}",
                        "stopped": False
                    }

                finally:
                    # Nettoyage systématique des tâches enfants,
                    # y compris en cas d'annulation de la tâche parente.
                    child_tasks = [
                        task
                        for task in (fetch_task, stop_wait_task)
                        if task is not None and not task.done()
                    ]

                    for task in child_tasks:
                        task.cancel()

                    if child_tasks:
                        await asyncio.gather(
                            *child_tasks,
                            return_exceptions=True
                        )

                    active_stations -= 1

                    logger.info(
                        "[PARALLEL] Fin traitement station %s | "
                        "Stations encore actives : %s",
                        station_code,
                        active_stations
                    )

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

            # Démarrage de la surveillance de l'arrêt.
            stop_monitor_task = asyncio.create_task(
                monitor_stop_request()
            )

            tasks = [
                asyncio.create_task(
                    process_station(code, client),
                    name=f"station-{code}"
                )
                for code in station_codes
            ]

            for completed_task in asyncio.as_completed(tasks):

                station_result = await completed_task

                # Les stations interrompues ne sont pas
                # comptabilisées comme des échecs.
                if station_result["stopped"]:
                    continue

                stations_processed += 1

                total_received += station_result["received"]
                total_inserted += station_result["inserted"]
                total_updated += station_result["updated"]
                total_unchanged += station_result["unchanged"]

                if station_result["error"]:
                    errors.append({
                        "station_code": station_result["station_code"],
                        "error": station_result["error"]
                    })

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

            # Toutes les tâches sont terminées : réveil et arrêt du moniteur.
            monitor_shutdown_event.set()

            await asyncio.gather(
                stop_monitor_task,
                return_exceptions=True
            )

            stop_monitor_task = None

        # Vérification finale pour ne pas manquer
        # une demande d'arrêt arrivée juste avant la fin.
        stop_requested = (
            stop_event.is_set()
            or await asyncio.to_thread(
                is_observation_import_stopping,
                import_id
            )
        )

        if stop_requested:
            status = "stopped"
            error_message = "Synchronisation arrêtée manuellement."

        elif errors and stations_processed > len(errors):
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

        if errors:
            error_details = "\n".join(
                f"Station {item['station_code']} : {item['error']}"
                for item in errors
            )

            error_message = (
                f"{error_message}\n{error_details}"
                if error_message
                else error_details
            )

        await asyncio.to_thread(
            finish_observation_import,
            import_id,
            status,
            result,
            error_message
        )

        logger.info(
            "Synchronisation terminée : %s, %s/%s stations.",
            status,
            stations_processed,
            total_stations
        )

        logger.info(
            "[PARALLEL] Bilan : maximum de %s stations "
            "traitées simultanément (limite configurée : %s).",
            max_active_stations,
            MAX_CONCURRENT_STATIONS
        )

        return {
            "import_id": import_id,
            "status": status,
            **result,
            "errors": errors
        }

    except Exception as error:
        logger.exception("Erreur générale de synchronisation.")

        if stop_monitor_task and not stop_monitor_task.done():
            monitor_shutdown_event.set()

            await asyncio.gather(
                stop_monitor_task,
                return_exceptions=True
            )

        for task in tasks:
            if not task.done():
                task.cancel()

        if tasks:
            await asyncio.gather(
                *tasks,
                return_exceptions=True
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

        status = (
            "partial"
            if stations_processed > 0
            else "failed"
        )

        error_message = (
            "\n".join(
                f"Station {item['station_code']} : {item['error']}"
                for item in errors
            )
            + f"\nErreur générale : {error}"
        )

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
                "Impossible de finaliser l'historique."
            )

        raise

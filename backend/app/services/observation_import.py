
import logging

from sqlalchemy import select
from tqdm import tqdm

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


async def import_all_observations(
    grandeur_hydro: str = "H,Q",
    size: int = 100, 
    import_id: int | None = None
) -> dict:
    """
    Importe les observations de toutes les stations
    enregistrées dans PostgreSQL.

    Enregistre l'historique et la progression de l'import.
    """

    # 1. Création de l'historique
    if import_id is None:
        import_id = create_observation_import()

    total_received = 0
    total_inserted = 0
    total_updated = 0
    total_unchanged = 0

    stations_processed = 0
    total_stations = 0

    errors = []

    try:

        # 2. Récupération des stations
        with SessionLocal() as db:
            station_codes = db.scalars(
                select(Station.code)
            ).all()

        total_stations = len(station_codes)

        logger.info(
            "Début de l'import : %s stations à traiter",
            total_stations
        )

        # 3. Import station par station
        for station_code in tqdm(
            station_codes,
            desc="Import des observations",
            unit="station"
        ):

            try:
                raw_observations = await get_observations(
                    station_code=station_code,
                    grandeur_hydro=grandeur_hydro,
                    size=size
                )

                observations = [
                    Observation.model_validate(item)
                    for item in raw_observations
                ]

                logger.info(
                    "Station %s : %s observations reçues",
                    station_code,
                    len(observations)
                )

                result = save_observations(observations)

                total_received += len(observations)
                total_inserted += result["inserted"]
                total_updated += result["updated"]
                total_unchanged += result["unchanged"]

                stations_processed += 1

            except Exception as error:

                logger.exception(
                    "Erreur pendant l'import de la station %s",
                    station_code
                )

                error_detail = (
                    f"{type(error).__name__}: {error!r}"
                )

                errors.append({
                    "station_code": station_code,
                    "error": error_detail
                })

            # 4. Mise à jour de la progression
            error_message = "\n".join(
                f"Station {item['station_code']} : {item['error']}"
                for item in errors
            ) or None

            update_observation_import(
                import_id=import_id,
                result={
                    "stations_processed": stations_processed,
                    "total_stations": total_stations,
                    "failed_stations": len(errors),
                    "total_received": total_received,
                    "inserted": total_inserted,
                    "updated": total_updated,
                    "unchanged": total_unchanged
                },
                error_message=error_message
            )

        # 5. Détermination du statut final
        if errors and stations_processed > 0:
            status = "partial"

        elif errors:
            status = "failed"

        else:
            status = "success"

        # 6. Construction du résultat final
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

        # 7. Finalisation de l'import
        finish_observation_import(
            import_id=import_id,
            status=status,
            result=result,
            error_message=error_message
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
            finish_observation_import(
                import_id=import_id,
                status=status,
                result=result,
                error_message=error_message
            )

        except Exception:
            logger.exception(
                "Impossible d'enregistrer le statut final de l'import"
            )

        raise


import logging
import httpx

from datetime import date

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.observation_import import ObservationImport

from app.services.hubeau import get_observations
from app.services.observation_persistence import (
    save_observations,
    get_observations_by_station,
    get_observation_statistics,
    get_observations_last_24h,
    create_observation_import,
    request_observation_import_stop,
)

from app.schemas.observation import (
    Observation,
    ObservationPaginated,
)

from app.services.observation_import import (
    acquire_global_import_lock,
    release_global_import_lock,
    run_import_with_lock,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/stations",
    tags=["Observations hydrométriques"],
)


@router.get(
    "/{station_code}/observations",
    response_model=ObservationPaginated,
    response_model_by_alias=False,
)
async def list_observations(
    station_code: str,
    grandeur_hydro: str = Query(
        default="H,Q",
        pattern="^(H|Q|H,Q|Q,H)$",
    ),
    size: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    date_debut: date | None = Query(
        default=None,
        description="Date de début au format YYYY-MM-DD",
    ),
    date_fin: date | None = Query(
        default=None,
        description="Date de fin au format YYYY-MM-DD",
    ),
):
    """
    Retourne les observations hydrométriques
    d'une station depuis PostgreSQL.
    """

    if (
        date_debut is not None
        and date_fin is not None
        and date_debut > date_fin
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "La date de début doit être antérieure "
                "ou égale à la date de fin."
            ),
        )

    try:
        return get_observations_by_station(
            station_code=station_code,
            grandeur_hydro=grandeur_hydro,
            size=size,
            offset=offset,
            date_debut=date_debut,
            date_fin=date_fin,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )


@router.post("/{station_code}/observations/import")
async def import_observations(
    station_code: str,
    grandeur_hydro: str = Query(
        default="H,Q",
        pattern="^(H|Q|H,Q|Q,H)$",
    ),
    size: int = Query(default=100, ge=1, le=200),
):
    """
    Récupère les observations depuis Hub'Eau
    et les enregistre dans PostgreSQL.
    """

    try:
        raw_observations = await get_observations(
            station_code=station_code,
            grandeur_hydro=grandeur_hydro,
            size=size,
        )

        observations = [
            Observation.model_validate(item)
            for item in raw_observations
        ]

        result = save_observations(observations)

        return {
            "station_code": station_code,
            "total_received": len(observations),
            **result,
        }

    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Erreur Hub'Eau : {error}",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )


@router.post("/observations/import-all")
async def import_all_stations_observations(
    background_tasks: BackgroundTasks,
):
    """
    Lance la synchronisation globale uniquement
    si aucune autre synchronisation n'est en cours.
    """

    lock_connection = acquire_global_import_lock()

    if lock_connection is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "Une synchronisation globale est déjà en cours. "
                "Veuillez patienter avant de relancer un import."
            ),
        )

    try:
        import_id = create_observation_import()

        background_tasks.add_task(
            run_import_with_lock,
            lock_connection,
            import_id,
        )

        return {
            "import_id": import_id,
            "status": "running",
            "message": "Synchronisation des observations lancée.",
        }

    except Exception:
        logger.exception(
            "Impossible de lancer la synchronisation globale."
        )

        try:
            release_global_import_lock(lock_connection)
        except Exception:
            logger.exception(
                "Impossible de libérer le verrou PostgreSQL."
            )

        raise


@router.get("/observations/statistics")
async def get_global_observation_statistics():
    """
    Retourne les statistiques globales
    des observations enregistrées dans PostgreSQL.
    """

    return get_observation_statistics()


@router.get("/observations/statistics/last-24h")
async def get_last_24h_observations():
    """
    Retourne le nombre d'observations enregistrées
    au cours des dernières 24 heures.
    """

    return {
        "observations_last_24h": get_observations_last_24h(),
    }


@router.get("/observations/import-status")
async def get_observation_import_status():
    """
    Retourne les informations de la dernière synchronisation.
    """

    with SessionLocal() as db:
        latest_import = db.scalars(
            select(ObservationImport).order_by(
                ObservationImport.started_at.desc(),
                ObservationImport.id.desc(),
            )
        ).first()

        if latest_import is None:
            return {
                "last_import": None,
                "message": "Aucune synchronisation enregistrée.",
            }

        return {
            "last_import": {
                "id": latest_import.id,
                "started_at": latest_import.started_at,
                "finished_at": latest_import.finished_at,
                "status": latest_import.status,
                "stations_processed": latest_import.stations_processed,
                "total_stations": latest_import.total_stations,
                "failed_stations": latest_import.failed_stations,
                "total_received": latest_import.total_received,
                "inserted": latest_import.inserted,
                "updated": latest_import.updated,
                "unchanged": latest_import.unchanged,
                "error_message": latest_import.error_message,
            }
        }
    
@router.post("/observations/import/{import_id}/stop")
async def stop_observation_import(import_id: int):
    """
    Demande l'arrêt d'une synchronisation globale.
    """

    try:
        status = request_observation_import_stop(import_id)

        return {
            "import_id": import_id,
            "status": status,
            "message": (
                "Demande d'arrêt enregistrée."
                if status == "stopping"
                else f"Synchronisation déjà dans l'état : {status}."
            ),
        }

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )
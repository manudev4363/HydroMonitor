
import logging

from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo

from sqlalchemy import select, tuple_, func

from app.db.database import SessionLocal
from app.models.station import Station
from app.models.observation import Observation as ObservationModel
from app.schemas.observation import Observation as ObservationSchema
from app.models.observation_import import ObservationImport


logger = logging.getLogger(__name__)


def normalize_datetime(value: datetime) -> datetime:
    """
    Normalise une date avec fuseau horaire en UTC.
    """
    if value.tzinfo is None:
        raise ValueError(
            "Une observation possède une date sans fuseau horaire."
        )

    return value.astimezone(timezone.utc)


def save_observations(
    observations: list[ObservationSchema]
) -> dict:
    """
    Enregistre les observations hydrométriques dans PostgreSQL.

    Une observation est identifiée par :
    - sa station ;
    - sa date et heure ;
    - sa grandeur hydrologique.
    """

    if not observations:
        return {
            "inserted": 0,
            "updated": 0,
            "unchanged": 0,
        }

    inserted = 0
    updated = 0
    unchanged = 0

    with SessionLocal() as db:
        try:
            # 1. Récupération des stations concernées

            station_codes = {
                observation.station_code
                for observation in observations
            }

            stations = db.scalars(
                select(Station).where(
                    Station.code.in_(station_codes)
                )
            ).all()

            stations_by_code = {
                station.code: station
                for station in stations
            }

            missing_stations = (
                station_codes - stations_by_code.keys()
            )

            if missing_stations:
                raise ValueError(
                    f"Stations inconnues : {sorted(missing_stations)}"
                )

            # 2. Déduplication des observations entrantes.
            # En cas de doublon, la dernière valeur reçue est conservée.

            observations_by_key = {}

            for item in observations:
                station = stations_by_code[item.station_code]

                key = (
                    station.id,
                    normalize_datetime(item.observed_at),
                    item.grandeur,
                )

                observations_by_key[key] = item

            # 3. Recherche des observations existantes par lots de 500

            observation_keys = list(observations_by_key.keys())
            existing_observations = []

            batch_size = 500

            for i in range(0, len(observation_keys), batch_size):
                batch = observation_keys[i:i + batch_size]

                batch_observations = db.scalars(
                    select(ObservationModel).where(
                        tuple_(
                            ObservationModel.station_id,
                            ObservationModel.timestamp,
                            ObservationModel.measurement_type,
                        ).in_(batch)
                    )
                ).all()

                existing_observations.extend(batch_observations)

            existing_by_key = {
                (
                    item.station_id,
                    normalize_datetime(item.timestamp),
                    item.measurement_type,
                ): item
                for item in existing_observations
            }

            # 4. Insertion ou actualisation

            for key, item in observations_by_key.items():
                station = stations_by_code[item.station_code]

                normalized_timestamp = normalize_datetime(
                    item.observed_at
                )

                data = {
                    "site_code": item.site_code,
                    "timestamp": normalized_timestamp,
                    "result": item.value,
                    "unit": item.unit,
                    "measurement_type": item.grandeur,
                    "method": item.method,
                    "qualification": item.qualification,
                }

                existing = existing_by_key.get(key)

                if existing is None:
                    new_observation = ObservationModel(
                        station_id=station.id,
                        **data,
                    )

                    db.add(new_observation)

                    # Évite de traiter à nouveau cette clé comme une insertion
                    existing_by_key[key] = new_observation

                    inserted += 1

                else:
                    changed = False

                    for field, value in data.items():
                        if getattr(existing, field) != value:
                            setattr(existing, field, value)
                            changed = True

                    if changed:
                        updated += 1
                    else:
                        unchanged += 1

            # 5. Validation de la transaction

            db.commit()

        except Exception:
            db.rollback()
            logger.exception(
                "Erreur lors de l'enregistrement des observations."
            )
            raise

    return {
        "inserted": inserted,
        "updated": updated,
        "unchanged": unchanged,
    }


def get_latest_observation_dates() -> dict:
    """
    Retourne la dernière date d'observation enregistrée
    pour chaque station.
    """

    with SessionLocal() as db:
        results = db.execute(
            select(
                Station.code,
                func.max(ObservationModel.timestamp),
            )
            .outerjoin(
                ObservationModel,
                Station.id == ObservationModel.station_id,
            )
            .group_by(Station.code)
        ).all()

        return {
            station_code: normalize_datetime(latest_timestamp)
            if latest_timestamp is not None
            else None
            for station_code, latest_timestamp in results
        }


def get_observations_by_station(
    station_code: str,
    grandeur_hydro: str = "H,Q",
    size: int = 100,
    offset: int = 0,
    date_debut: date | None = None,
    date_fin: date | None = None,
) -> dict:
    """
    Récupère les observations d'une station depuis PostgreSQL.

    Les dates sont interprétées dans le fuseau Europe/Paris.
    """

    paris_timezone = ZoneInfo("Europe/Paris")

    conditions_temporelles = []

    if date_debut is not None:
        debut = datetime.combine(
            date_debut,
            datetime.min.time(),
            tzinfo=paris_timezone,
        ).astimezone(timezone.utc)

        conditions_temporelles.append(
            ObservationModel.timestamp >= debut
        )

    if date_fin is not None:
        lendemain = date_fin + timedelta(days=1)

        fin_exclusive = datetime.combine(
            lendemain,
            datetime.min.time(),
            tzinfo=paris_timezone,
        ).astimezone(timezone.utc)

        conditions_temporelles.append(
            ObservationModel.timestamp < fin_exclusive
        )

    with SessionLocal() as db:
        station = db.scalar(
            select(Station).where(
                Station.code == station_code
            )
        )

        if station is None:
            raise ValueError(
                f"Station inconnue : {station_code}"
            )

        grandeurs = grandeur_hydro.split(",")

        conditions = [
            ObservationModel.station_id == station.id,
            ObservationModel.measurement_type.in_(grandeurs),
            *conditions_temporelles,
        ]

        observations = db.scalars(
            select(ObservationModel)
            .where(*conditions)
            .order_by(ObservationModel.timestamp.desc())
            .limit(size)
            .offset(offset)
        ).all()

        total = db.scalar(
            select(func.count(ObservationModel.id))
            .where(*conditions)
        ) or 0

        return {
            "station_code": station.code,
            "total": total,
            "size": size,
            "offset": offset,
            "observations": [
                ObservationSchema(
                    station_code=station.code,
                    site_code=item.site_code,
                    grandeur=item.measurement_type,
                    observed_at=item.timestamp,
                    value=item.result,
                    method=item.method,
                    qualification=item.qualification,
                )
                for item in observations
            ],
        }


def get_observation_statistics() -> dict:
    """
    Retourne les statistiques globales des observations stockées.
    """

    with SessionLocal() as db:
        total = db.scalar(
            select(func.count()).select_from(ObservationModel)
        ) or 0

        latest = db.scalar(
            select(func.max(ObservationModel.timestamp))
        )

        return {
            "total_observations": total,
            "last_observation_at": latest,
        }


def get_observations_last_24h() -> int:
    """
    Retourne le nombre d'observations enregistrées
    au cours des dernières 24 heures.
    """

    now = datetime.now(timezone.utc)
    last_24h = now - timedelta(hours=24)

    with SessionLocal() as db:
        total = db.scalar(
            select(func.count())
            .select_from(ObservationModel)
            .where(
                ObservationModel.timestamp >= last_24h
            )
        )

        return total or 0


def create_observation_import() -> int:
    """
    Crée une nouvelle entrée dans l'historique
    au démarrage d'une synchronisation.
    """

    with SessionLocal() as db:
        try:
            import_record = ObservationImport(
                started_at=datetime.now(timezone.utc),
                status="running",
            )

            db.add(import_record)
            db.commit()
            db.refresh(import_record)

            return import_record.id

        except Exception:
            db.rollback()
            logger.exception(
                "Erreur lors de la création de l'historique d'import."
            )
            raise


def update_observation_import(
    import_id: int,
    result: dict,
    error_message: str | None = None,
) -> None:
    """
    Met à jour la progression d'un import en cours.
    """

    with SessionLocal() as db:
        try:
            import_record = db.get(
                ObservationImport,
                import_id,
            )

            if import_record is None:
                raise ValueError(
                    f"Import introuvable : {import_id}"
                )

            import_record.stations_processed = result.get(
                "stations_processed", 0
            )
            import_record.total_stations = result.get(
                "total_stations", 0
            )
            import_record.failed_stations = result.get(
                "failed_stations", 0
            )
            import_record.total_received = result.get(
                "total_received", 0
            )
            import_record.inserted = result.get(
                "inserted", 0
            )
            import_record.updated = result.get(
                "updated", 0
            )
            import_record.unchanged = result.get(
                "unchanged", 0
            )
            import_record.error_message = error_message

            db.commit()

        except Exception:
            db.rollback()
            logger.exception(
                "Erreur lors de la mise à jour de la progression "
                "de l'import %s.",
                import_id,
            )
            raise


def request_observation_import_stop(import_id: int) -> str:
    """Demande l'arrêt d'une synchronisation."""

    with SessionLocal() as db:
        try:
            import_record = db.get(
                ObservationImport,
                import_id
            )

            if import_record is None:
                raise ValueError(
                    f"Import introuvable : {import_id}"
                )

            if import_record.status == "running":
                import_record.status = "stopping"
                db.commit()

                logger.info(
                    "Arrêt demandé pour l'import %s.",
                    import_id
                )

            return import_record.status

        except Exception:
            db.rollback()
            logger.exception(
                "Erreur lors de la demande d'arrêt de l'import %s.",
                import_id
            )
            raise

def is_observation_import_stopping(import_id: int) -> bool:
    """Vérifie si une synchronisation doit être arrêtée."""

    with SessionLocal() as db:
        import_record = db.get(
            ObservationImport,
            import_id
        )

        if import_record is None:
            return True

        return import_record.status in ("stopping", "stopped")

def finish_observation_import(
    import_id: int,
    status: str,
    result: dict | None = None,
    error_message: str | None = None,
) -> None:
    """
    Termine une synchronisation et enregistre son résultat.
    """

    if status not in ("success", "partial", "failed", "stopped"):
        raise ValueError(f"Statut invalide : {status}")

    result = result or {}

    with SessionLocal() as db:
        try:
            import_record = db.get(
                ObservationImport,
                import_id,
            )

            if import_record is None:
                raise ValueError(
                    f"Import introuvable : {import_id}"
                )

            import_record.finished_at = datetime.now(timezone.utc)
            import_record.status = status

            import_record.stations_processed = result.get(
                "stations_processed", 0
            )
            import_record.total_stations = result.get(
                "total_stations", 0
            )
            import_record.failed_stations = result.get(
                "failed_stations", 0
            )
            import_record.total_received = result.get(
                "total_received", 0
            )
            import_record.inserted = result.get(
                "inserted", 0
            )
            import_record.updated = result.get(
                "updated", 0
            )
            import_record.unchanged = result.get(
                "unchanged", 0
            )
            import_record.error_message = error_message

            db.commit()

        except Exception:
            db.rollback()
            logger.exception(
                "Erreur lors de la finalisation de l'import %s.",
                import_id,
            )
            raise

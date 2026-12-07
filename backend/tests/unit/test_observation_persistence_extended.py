"""Tests complémentaires de la persistance et des lectures d'observations."""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.observation import Observation as ObservationModel
from app.models.station import Station
from app.schemas.observation import Observation
from app.services import observation_persistence as service


STATION_CODE = "K123456001"


def make_observation(
    *,
    station_code=STATION_CODE,
    value=1250,
    date_obs="2026-01-01T12:00:00+00:00",
    grandeur="H",
    site_code="K1234560",
    method="Mesurée",
    qualification="Validée",
):
    return Observation.model_validate({
        "code_station": station_code,
        "code_site": site_code,
        "grandeur_hydro": grandeur,
        "date_obs": date_obs,
        "resultat_obs": value,
        "libelle_methode_obs": method,
        "libelle_qualification_obs": qualification,
    })


def add_station(code, name=None):
    with SessionLocal() as db:
        station = Station(code=code, name=name or f"Station {code}")
        db.add(station)
        db.commit()
        db.refresh(station)
        return station.id


def saved_observations():
    with SessionLocal() as db:
        return db.scalars(
            select(ObservationModel).order_by(ObservationModel.timestamp)
        ).all()


def test_normalize_datetime_converts_offset_to_utc():
    value = datetime.fromisoformat("2026-01-01T13:30:00+01:00")
    result = service.normalize_datetime(value)
    assert result == datetime(2026, 1, 1, 12, 30, tzinfo=timezone.utc)


def test_normalize_datetime_rejects_naive_datetime():
    with pytest.raises(ValueError, match="sans fuseau horaire"):
        service.normalize_datetime(datetime(2026, 1, 1, 12, 0))


def test_save_observations_processes_more_than_one_batch(station):
    observations = [
        make_observation(date_obs=f"2026-01-{1 + index // 24:02d}T{index % 24:02d}:00:00+00:00", value=index)
        for index in range(501)
    ]
    result = service.save_observations(observations)
    assert result == {"inserted": 501, "updated": 0, "unchanged": 0}
    assert len(saved_observations()) == 501


def test_save_observations_updates_metadata_and_unit(station):
    service.save_observations([make_observation(method="Ancienne méthode", qualification="Brute")])
    result = service.save_observations([
        make_observation(method="Nouvelle méthode", qualification="Validée", site_code="SITE-2")
    ])
    assert result == {"inserted": 0, "updated": 1, "unchanged": 0}
    saved = saved_observations()[0]
    assert saved.method == "Nouvelle méthode"
    assert saved.qualification == "Validée"
    assert saved.site_code == "SITE-2"
    assert saved.unit == "mm"


def test_save_observations_keeps_different_measurement_types(station):
    result = service.save_observations([
        make_observation(grandeur="H"),
        make_observation(grandeur="Q"),
    ])
    assert result == {"inserted": 2, "updated": 0, "unchanged": 0}
    assert {item.measurement_type for item in saved_observations()} == {"H", "Q"}


def test_get_latest_observation_dates_returns_none_for_station_without_data(station):
    assert service.get_latest_observation_dates() == {STATION_CODE: None}


def test_get_latest_observation_dates_normalizes_database_values(monkeypatch):
    latest = datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    session = MagicMock()
    session.__enter__.return_value.execute.return_value.all.return_value = [
        (STATION_CODE, latest),
        ("K123456002", None),
    ]
    monkeypatch.setattr(service, "SessionLocal", lambda: session)

    result = service.get_latest_observation_dates()
    assert result == {
        STATION_CODE: datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc),
        "K123456002": None,
    }


def test_get_observations_by_station_filters_grandeur_and_paginates(station):
    service.save_observations([
        make_observation(grandeur="H", date_obs="2026-01-01T10:00:00Z", value=1),
        make_observation(grandeur="Q", date_obs="2026-01-01T11:00:00Z", value=2),
        make_observation(grandeur="H", date_obs="2026-01-01T12:00:00Z", value=3),
    ])

    result = service.get_observations_by_station(
        station_code=STATION_CODE, grandeur_hydro="H", size=1, offset=1
    )
    assert result["station_code"] == STATION_CODE
    assert result["total"] == 2
    assert result["size"] == 1
    assert result["offset"] == 1
    assert len(result["observations"]) == 1
    assert result["observations"][0].value == 1


def test_get_observations_by_station_includes_full_paris_calendar_day(station):
    # Le 1er janvier 2026 à Paris commence à 23:00 UTC la veille.
    service.save_observations([
        make_observation(date_obs="2025-12-31T22:59:00Z", value=1),
        make_observation(date_obs="2025-12-31T23:00:00Z", value=2),
        make_observation(date_obs="2026-01-01T22:59:00Z", value=3),
        make_observation(date_obs="2026-01-01T23:00:00Z", value=4),
    ])
    result = service.get_observations_by_station(
        station_code=STATION_CODE,
        date_debut=date(2026, 1, 1),
        date_fin=date(2026, 1, 1),
    )
    assert result["total"] == 2
    assert {item.value for item in result["observations"]} == {2, 3}


def test_get_observations_by_station_rejects_unknown_station():
    with pytest.raises(ValueError, match="Station inconnue"):
        service.get_observations_by_station("UNKNOWN")


def test_get_observation_statistics_returns_empty_values():
    assert service.get_observation_statistics() == {
        "total_observations": 0,
        "last_observation_at": None,
    }


def test_get_observation_statistics_counts_and_returns_latest(station):
    service.save_observations([
        make_observation(date_obs="2026-01-01T10:00:00Z"),
        make_observation(date_obs="2026-01-01T12:00:00Z", value=2),
    ])
    result = service.get_observation_statistics()
    assert result["total_observations"] == 2
    assert result["last_observation_at"] == datetime(2026, 1, 1, 12, 0)


def test_get_observations_last_24h_counts_recent_records(station):
    now = datetime.now(timezone.utc)
    service.save_observations([
        make_observation(date_obs=(now - timedelta(hours=23)).isoformat(), value=1),
        make_observation(date_obs=(now - timedelta(hours=25)).isoformat(), value=2),
    ])
    assert service.get_observations_last_24h() == 1


def test_create_observation_import_persists_running_record():
    import_id = service.create_observation_import()
    with SessionLocal() as db:
        from app.models.observation_import import ObservationImport
        record = db.get(ObservationImport, import_id)
        assert record is not None
        assert record.status == "running"
        assert record.finished_at is None


def test_update_observation_import_persists_all_progress_fields():
    import_id = service.create_observation_import()
    result = {
        "stations_processed": 12,
        "total_stations": 54,
        "failed_stations": 2,
        "total_received": 1200,
        "inserted": 100,
        "updated": 20,
        "unchanged": 1080,
    }
    service.update_observation_import(import_id, result, "Station A indisponible")
    with SessionLocal() as db:
        from app.models.observation_import import ObservationImport
        record = db.get(ObservationImport, import_id)
        assert record.stations_processed == 12
        assert record.total_stations == 54
        assert record.failed_stations == 2
        assert record.total_received == 1200
        assert record.inserted == 100
        assert record.updated == 20
        assert record.unchanged == 1080
        assert record.error_message == "Station A indisponible"


def test_update_observation_import_rejects_unknown_id():
    with pytest.raises(ValueError, match="Import introuvable : 999"):
        service.update_observation_import(999, {})


@pytest.mark.parametrize("status", ["success", "partial", "failed"])
def test_finish_observation_import_persists_final_status(status):
    import_id = service.create_observation_import()
    result = {
        "stations_processed": 54,
        "total_stations": 54,
        "failed_stations": 0 if status == "success" else 2,
        "total_received": 500,
        "inserted": 100,
        "updated": 50,
        "unchanged": 350,
    }
    service.finish_observation_import(import_id, status, result, "Import terminé")
    with SessionLocal() as db:
        from app.models.observation_import import ObservationImport
        record = db.get(ObservationImport, import_id)
        assert record.status == status
        assert record.finished_at is not None
        assert record.stations_processed == 54
        assert record.total_stations == 54
        assert record.error_message == "Import terminé"


def test_finish_observation_import_uses_zero_defaults_when_result_is_none():
    import_id = service.create_observation_import()
    service.finish_observation_import(import_id, "success")
    with SessionLocal() as db:
        from app.models.observation_import import ObservationImport
        record = db.get(ObservationImport, import_id)
        assert record.status == "success"
        assert record.stations_processed == 0
        assert record.total_stations == 0


def test_finish_observation_import_rejects_invalid_status():
    import_id = service.create_observation_import()
    with pytest.raises(ValueError, match="Statut invalide"):
        service.finish_observation_import(import_id, "running")


def test_finish_observation_import_rejects_unknown_id():
    with pytest.raises(ValueError, match="Import introuvable : 999"):
        service.finish_observation_import(999, "failed")


def test_create_observation_import_rolls_back_when_commit_fails(monkeypatch):
    db = MagicMock()
    db.__enter__.return_value = db
    db.commit.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(service, "SessionLocal", lambda: db)

    with pytest.raises(RuntimeError, match="database unavailable"):
        service.create_observation_import()

    db.rollback.assert_called_once()

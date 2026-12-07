import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.models.station import Station as StationModel
from app.schemas.station import Station as StationSchema
from app.services.stations_persistence import get_all_stations, save_stations


def make_station(code: str, name: str, **kwargs):
    payload = {
        "code": code,
        "name": name,
        "river": "La Loire",
        "site_name": f"{name} - site",
        "municipality_code": "43157",
        "municipality": "LE PUY-EN-VELAY",
        "longitude": 3.88,
        "latitude": 45.04,
        "is_active": True,
    }
    payload.update(kwargs)
    return StationSchema.model_validate(payload)


def test_get_all_stations_returns_empty_list_when_database_is_empty():
    assert get_all_stations() == []


def test_get_all_stations_returns_stations_sorted_by_name():
    with SessionLocal() as db:
        db.add_all([
            StationModel(code="K2", name="Zèbre"),
            StationModel(code="K1", name="Aigle"),
        ])
        db.commit()

    stations = get_all_stations()

    assert [station.name for station in stations] == ["Aigle", "Zèbre"]


def test_save_stations_inserts_new_stations():
    result = save_stations([
        make_station("K1", "Station A"),
        make_station("K2", "Station B"),
    ])

    assert result == {"inserted": 2, "updated": 0, "unchanged": 0}
    with SessionLocal() as db:
        assert db.scalar(select(StationModel).where(StationModel.code == "K1")) is not None
        assert db.scalar(select(StationModel).where(StationModel.code == "K2")) is not None


def test_save_stations_updates_existing_station_fields():
    with SessionLocal() as db:
        db.add(StationModel(code="K1", name="Ancien nom", river="Ancienne rivière"))
        db.commit()

    result = save_stations([make_station("K1", "Nouveau nom", river="Allier")])

    assert result == {"inserted": 0, "updated": 1, "unchanged": 0}
    with SessionLocal() as db:
        station = db.scalar(select(StationModel).where(StationModel.code == "K1"))
        assert station.name == "Nouveau nom"
        assert station.river == "Allier"
        assert station.latitude == 45.04


def test_save_stations_counts_unchanged_station():
    station = make_station("K1", "Station A")
    save_stations([station])

    result = save_stations([station])

    assert result == {"inserted": 0, "updated": 0, "unchanged": 1}


def test_save_stations_handles_mixed_insert_update_and_unchanged():
    unchanged = make_station("K1", "Station A")
    save_stations([unchanged])
    with SessionLocal() as db:
        db.add(StationModel(code="K2", name="Ancien nom"))
        db.commit()

    result = save_stations([
        unchanged,
        make_station("K2", "Nouveau nom"),
        make_station("K3", "Station C"),
    ])

    assert result == {"inserted": 1, "updated": 1, "unchanged": 1}


def test_save_stations_empty_input_returns_zero_counters():
    assert save_stations([]) == {"inserted": 0, "updated": 0, "unchanged": 0}


def test_save_stations_rolls_back_on_database_error(monkeypatch):
    original_commit_method = Session.commit

    def failing_commit(session):
        raise RuntimeError("commit failure")

    monkeypatch.setattr(Session, "commit", failing_commit)

    with pytest.raises(RuntimeError, match="commit failure"):
        save_stations([make_station("K1", "Station A")])

    monkeypatch.setattr(Session, "commit", original_commit_method)
    with SessionLocal() as db:
        assert db.scalar(select(StationModel).where(StationModel.code == "K1")) is None

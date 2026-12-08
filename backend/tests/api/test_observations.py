"""Tests HTTP des endpoints d'observations hydrométriques."""

from datetime import datetime, timezone

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import observations as observation_routes
from app.db.database import SessionLocal
from app.models.observation_import import ObservationImport

client = TestClient(app)


def paginated_payload():
    return {
        "station_code": "K123456001",
        "total": 1,
        "size": 100,
        "offset": 0,
        "observations": [{
            "code_station": "K123456001",
            "grandeur_hydro": "H",
            "date_obs": "2026-12-01T10:00:00Z",
            "resultat_obs": 1250,
        }],
    }


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "application": "HydroMonitor",
        "status": "running",
        "version": "1.0.0",
    }


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_list_observations_returns_paginated_data(monkeypatch):
    captured = {}

    def fake_get_observations_by_station(**kwargs):
        captured.update(kwargs)
        return paginated_payload()

    monkeypatch.setattr(
        observation_routes,
        "get_observations_by_station",
        fake_get_observations_by_station,
    )

    response = client.get(
        "/api/v1/stations/K123456001/observations",
        params={"grandeur_hydro": "H", "size": 50, "offset": 10},
    )

    assert response.status_code == 200
    assert response.json()["station_code"] == "K123456001"
    assert response.json()["observations"][0]["unit"] == "mm"
    assert captured["station_code"] == "K123456001"
    assert captured["grandeur_hydro"] == "H"
    assert captured["size"] == 50
    assert captured["offset"] == 10


def test_list_observations_forwards_date_filters(monkeypatch):
    captured = {}

    def fake_get_observations_by_station(**kwargs):
        captured.update(kwargs)
        return {"station_code": "K123456001", "total": 0, "size": 100, "offset": 0, "observations": []}

    monkeypatch.setattr(observation_routes, "get_observations_by_station", fake_get_observations_by_station)

    response = client.get(
        "/api/v1/stations/K123456001/observations",
        params={"date_debut": "2026-01-01", "date_fin": "2026-01-31"},
    )

    assert response.status_code == 200
    assert str(captured["date_debut"]) == "2026-01-01"
    assert str(captured["date_fin"]) == "2026-01-31"


def test_list_observations_rejects_invalid_grandeur():
    response = client.get(
        "/api/v1/stations/K123456001/observations",
        params={"grandeur_hydro": "X"},
    )

    assert response.status_code == 422


def test_list_observations_rejects_size_out_of_range():
    response = client.get(
        "/api/v1/stations/K123456001/observations",
        params={"size": 1001},
    )

    assert response.status_code == 422


def test_list_observations_rejects_negative_offset():
    response = client.get(
        "/api/v1/stations/K123456001/observations",
        params={"offset": -1},
    )

    assert response.status_code == 422


def test_list_observations_rejects_reversed_date_range():
    response = client.get(
        "/api/v1/stations/K123456001/observations",
        params={"date_debut": "2026-02-01", "date_fin": "2026-01-01"},
    )

    assert response.status_code == 422
    assert "date de début" in response.json()["detail"]


def test_list_observations_returns_404_for_unknown_station(monkeypatch):
    def fail(**kwargs):
        raise ValueError("Station inconnue : UNKNOWN")

    monkeypatch.setattr(observation_routes, "get_observations_by_station", fail)

    response = client.get("/api/v1/stations/UNKNOWN/observations")

    assert response.status_code == 404
    assert "Station inconnue" in response.json()["detail"]


def test_import_station_observations_returns_summary(monkeypatch):
    async def fake_get_observations(**kwargs):
        assert kwargs["station_code"] == "K123456001"
        return [{
            "code_station": "K123456001",
            "grandeur_hydro": "H",
            "date_obs": "2026-12-01T10:00:00Z",
            "resultat_obs": 1250,
        }]

    def fake_save_observations(observations):
        assert len(observations) == 1
        assert observations[0].grandeur == "H"
        return {"inserted": 1, "updated": 0, "unchanged": 0}

    monkeypatch.setattr(observation_routes, "get_observations", fake_get_observations)
    monkeypatch.setattr(observation_routes, "save_observations", fake_save_observations)

    response = client.post("/api/v1/stations/K123456001/observations/import")

    assert response.status_code == 200
    assert response.json() == {
        "station_code": "K123456001",
        "total_received": 1,
        "inserted": 1,
        "updated": 0,
        "unchanged": 0,
    }


def test_import_station_observations_returns_502_on_hubeau_error(monkeypatch):
    async def fail(**kwargs):
        request = httpx.Request("GET", "https://hubeau.example/observations")
        response = httpx.Response(503, request=request)
        raise httpx.HTTPStatusError("Hub'Eau unavailable", request=request, response=response)

    monkeypatch.setattr(observation_routes, "get_observations", fail)

    response = client.post("/api/v1/stations/K123456001/observations/import")

    assert response.status_code == 502
    assert "Erreur Hub'Eau" in response.json()["detail"]


def test_import_station_observations_returns_404_on_unknown_station(monkeypatch):
    async def fake_get_observations(**kwargs):
        return [{
            "code_station": "UNKNOWN",
            "grandeur_hydro": "H",
            "date_obs": "2026-12-01T10:00:00Z",
            "resultat_obs": 1250,
        }]

    def fail(observations):
        raise ValueError("Station inconnue : UNKNOWN")

    monkeypatch.setattr(observation_routes, "get_observations", fake_get_observations)
    monkeypatch.setattr(observation_routes, "save_observations", fail)

    response = client.post("/api/v1/stations/UNKNOWN/observations/import")

    assert response.status_code == 404
    assert "Station inconnue" in response.json()["detail"]


def test_global_statistics_endpoint(monkeypatch):
    monkeypatch.setattr(observation_routes, "get_observation_statistics", lambda: {
        "total_observations": 123,
        "total_stations": 4,
    })

    response = client.get("/api/v1/stations/observations/statistics")

    assert response.status_code == 200
    assert response.json() == {"total_observations": 123, "total_stations": 4}


def test_last_24h_statistics_endpoint(monkeypatch):
    monkeypatch.setattr(observation_routes, "get_observations_last_24h", lambda: 42)

    response = client.get("/api/v1/stations/observations/statistics/last-24h")

    assert response.status_code == 200
    assert response.json() == {"observations_last_24h": 42}


def test_import_status_returns_empty_state():
    response = client.get("/api/v1/stations/observations/import-status")

    assert response.status_code == 200
    assert response.json() == {
        "last_import": None,
        "message": "Aucune synchronisation enregistrée.",
    }


def test_import_status_returns_latest_import():
    with SessionLocal() as db:
        db.add(ObservationImport(
            started_at=datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc),
            status="completed",
            stations_processed=54,
            total_stations=54,
            failed_stations=0,
            total_received=1000,
            inserted=100,
            updated=20,
            unchanged=880,
        ))
        db.commit()

    response = client.get("/api/v1/stations/observations/import-status")

    assert response.status_code == 200
    latest = response.json()["last_import"]
    assert latest["status"] == "completed"
    assert latest["stations_processed"] == 54
    assert latest["total_stations"] == 54
    assert latest["total_received"] == 1000
    assert latest["inserted"] == 100


def test_import_all_returns_409_when_lock_is_unavailable(monkeypatch):
    monkeypatch.setattr(observation_routes, "acquire_global_import_lock", lambda: None)

    response = client.post("/api/v1/stations/observations/import-all")

    assert response.status_code == 409
    assert "déjà en cours" in response.json()["detail"]


def test_import_all_schedules_background_task(monkeypatch):
    fake_connection = object()
    monkeypatch.setattr(observation_routes, "acquire_global_import_lock", lambda: fake_connection)
    monkeypatch.setattr(observation_routes, "create_observation_import", lambda: 123)
    scheduled = {}

    def fake_run_import_with_lock(connection, import_id):
        scheduled["connection"] = connection
        scheduled["import_id"] = import_id

    monkeypatch.setattr(observation_routes, "run_import_with_lock", fake_run_import_with_lock)

    response = client.post("/api/v1/stations/observations/import-all")

    assert response.status_code == 200
    assert response.json() == {
        "import_id": 123,
        "status": "running",
        "message": "Synchronisation des observations lancée.",
    }
    assert scheduled == {"connection": fake_connection, "import_id": 123}


def test_import_all_releases_lock_if_import_record_creation_fails(monkeypatch):
    fake_connection = object()
    released = []

    monkeypatch.setattr(observation_routes, "acquire_global_import_lock", lambda: fake_connection)

    def fail_create_import():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(observation_routes, "create_observation_import", fail_create_import)
    monkeypatch.setattr(observation_routes, "release_global_import_lock", lambda connection: released.append(connection))

    error_client = TestClient(app, raise_server_exceptions=False)
    response = error_client.post("/api/v1/stations/observations/import-all")

    assert response.status_code == 500
    assert released == [fake_connection]


def test_import_all_logs_error_when_releasing_lock_also_fails(monkeypatch, caplog):
    fake_connection = object()
    monkeypatch.setattr(
        observation_routes,
        "acquire_global_import_lock",
        lambda: fake_connection,
    )

    def fail_create_import():
        raise RuntimeError("database unavailable")

    def fail_release_lock(connection):
        assert connection is fake_connection
        raise RuntimeError("unlock failed")

    monkeypatch.setattr(observation_routes, "create_observation_import", fail_create_import)
    monkeypatch.setattr(observation_routes, "release_global_import_lock", fail_release_lock)

    error_client = TestClient(app, raise_server_exceptions=False)
    response = error_client.post("/api/v1/stations/observations/import-all")

    assert response.status_code == 500
    assert "Impossible de lancer la synchronisation globale." in caplog.text
    assert "Impossible de libérer le verrou PostgreSQL." in caplog.text

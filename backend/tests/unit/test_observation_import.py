"""Tests unitaires de la synchronisation globale des observations.

Les appels Hub'Eau, les écritures métier et les verrous PostgreSQL sont simulés :
aucune API externe ni base PostgreSQL de production n'est utilisée.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.station import Station
from app.services import observation_import as service

@pytest.fixture(autouse=True)
def no_stop_requested(monkeypatch):
    """Simule une synchronisation qui n'a pas reçu de demande d'arrêt."""
    monkeypatch.setattr(
        service,
        "is_observation_import_stopping",
        lambda import_id: False
    )

def add_stations(*codes):
    """Ajoute des stations minimales dans la base SQLite de test."""
    with SessionLocal() as db:
        db.add_all([
            Station(code=code, name=f"Station {code}")
            for code in codes
        ])
        db.commit()


def observation_payload(station_code):
    return {
        "code_station": station_code,
        "grandeur_hydro": "H",
        "date_obs": "2026-01-01T10:00:00+00:00",
        "resultat_obs": 1.25,
    }


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one(self):
        return self.value


class FakeConnection:
    def __init__(self, result=True, raises=None):
        self.result = result
        self.raises = raises
        self.commits = 0
        self.closed = False
        self.invalidated = False
        self.statements = []

    def execute(self, statement, params=None):
        self.statements.append((str(statement), params))
        if self.raises:
            raise self.raises
        return FakeResult(self.result)

    def commit(self):
        self.commits += 1

    def close(self):
        self.closed = True

    def invalidate(self):
        self.invalidated = True


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        return self.connection


def test_acquire_global_import_lock_success(monkeypatch):
    connection = FakeConnection(result=True)
    monkeypatch.setattr(service, "engine", FakeEngine(connection))

    result = service.acquire_global_import_lock()

    assert result is connection
    assert connection.commits == 1
    assert connection.closed is False
    assert "pg_try_advisory_lock" in connection.statements[0][0]
    assert connection.statements[0][1] == {
        "lock_id": service.IMPORT_LOCK_ID
    }


def test_acquire_global_import_lock_already_taken(monkeypatch):
    connection = FakeConnection(result=False)
    monkeypatch.setattr(service, "engine", FakeEngine(connection))

    result = service.acquire_global_import_lock()

    assert result is None
    assert connection.commits == 1
    assert connection.closed is True


def test_acquire_global_import_lock_invalidates_on_error(monkeypatch):
    connection = FakeConnection(raises=RuntimeError("database unavailable"))
    monkeypatch.setattr(service, "engine", FakeEngine(connection))

    with pytest.raises(RuntimeError, match="database unavailable"):
        service.acquire_global_import_lock()

    assert connection.invalidated is True
    assert connection.closed is True


def test_release_global_import_lock_success():
    connection = FakeConnection(result=True)

    service.release_global_import_lock(connection)

    assert connection.commits == 1
    assert connection.closed is True
    assert connection.invalidated is False
    assert "pg_advisory_unlock" in connection.statements[0][0]


def test_release_global_import_lock_when_lock_already_released():
    connection = FakeConnection(result=False)

    service.release_global_import_lock(connection)

    assert connection.commits == 1
    assert connection.closed is True


def test_release_global_import_lock_invalidates_on_error():
    connection = FakeConnection(raises=RuntimeError("unlock failed"))

    service.release_global_import_lock(connection)

    assert connection.invalidated is True
    assert connection.closed is True


@pytest.mark.asyncio
async def test_run_import_with_lock_releases_lock_after_success(monkeypatch):
    connection = FakeConnection()
    expected = {"import_id": 12, "status": "success"}
    import_mock = AsyncMock(return_value=expected)
    release_mock = MagicMock()
    monkeypatch.setattr(service, "import_all_observations", import_mock)
    monkeypatch.setattr(service, "release_global_import_lock", release_mock)

    result = await service.run_import_with_lock(connection, 12)

    assert result == expected
    import_mock.assert_awaited_once_with(import_id=12)
    release_mock.assert_called_once_with(connection)


@pytest.mark.asyncio
async def test_run_import_with_lock_releases_lock_after_failure(monkeypatch):
    connection = FakeConnection()
    import_mock = AsyncMock(side_effect=RuntimeError("import failed"))
    release_mock = MagicMock()
    monkeypatch.setattr(service, "import_all_observations", import_mock)
    monkeypatch.setattr(service, "release_global_import_lock", release_mock)

    with pytest.raises(RuntimeError, match="import failed"):
        await service.run_import_with_lock(connection, 12)

    release_mock.assert_called_once_with(connection)


@pytest.mark.asyncio
async def test_import_all_observations_creates_import_when_id_missing(monkeypatch):
    add_stations("STATION-A")
    create_mock = lambda: 101
    monkeypatch.setattr(service, "create_observation_import", create_mock)

    async def fake_get_observations(**kwargs):
        return [observation_payload(kwargs["station_code"])]

    monkeypatch.setattr(service, "get_observations", fake_get_observations)
    monkeypatch.setattr(
        service, "save_observations",
        lambda observations: {"inserted": 1, "updated": 0, "unchanged": 0}
    )
    updates = []
    finished = []
    monkeypatch.setattr(
        service, "update_observation_import",
        lambda import_id, result, error: updates.append((import_id, result, error))
    )
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((import_id, status, result, error))
    )

    result = await service.import_all_observations()

    assert result["import_id"] == 101
    assert result["status"] == "success"
    assert result["stations_processed"] == 1
    assert result["total_stations"] == 1
    assert result["total_received"] == 1
    assert result["inserted"] == 1
    assert result["errors"] == []
    assert updates[-1][0] == 101
    assert finished[0][0:2] == (101, "success")


@pytest.mark.asyncio
async def test_import_all_observations_success_with_existing_import_id(monkeypatch):
    add_stations("STATION-A", "STATION-B")
    monkeypatch.setattr(
        service, "create_observation_import",
        lambda: pytest.fail("Ne doit pas créer un nouvel import")
    )

    async def fake_get_observations(**kwargs):
        return [observation_payload(kwargs["station_code"])]

    monkeypatch.setattr(service, "get_observations", fake_get_observations)
    monkeypatch.setattr(
        service, "save_observations",
        lambda observations: {"inserted": 1, "updated": 2, "unchanged": 3}
    )
    updates = []
    finished = []
    monkeypatch.setattr(
        service, "update_observation_import",
        lambda import_id, result, error: updates.append(result.copy())
    )
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((status, result.copy(), error))
    )

    result = await service.import_all_observations(import_id=55)

    assert result["import_id"] == 55
    assert result["status"] == "success"
    assert result["stations_processed"] == 2
    assert result["total_received"] == 2
    assert result["inserted"] == 2
    assert result["updated"] == 4
    assert result["unchanged"] == 6
    assert len(updates) == 2
    assert finished[0][0] == "success"


@pytest.mark.asyncio
async def test_import_all_observations_partial_when_one_station_fails(monkeypatch):
    add_stations("STATION-A", "STATION-B")

    async def fake_get_observations(**kwargs):
        if kwargs["station_code"] == "STATION-A":
            raise httpx_error()
        return [observation_payload(kwargs["station_code"])]

    monkeypatch.setattr(service, "get_observations", fake_get_observations)
    monkeypatch.setattr(
        service, "save_observations",
        lambda observations: {"inserted": 1, "updated": 0, "unchanged": 0}
    )
    finished = []
    monkeypatch.setattr(service, "update_observation_import", lambda *args: None)
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((status, result.copy(), error))
    )

    result = await service.import_all_observations(import_id=56)

    assert result["status"] == "partial"
    assert result["stations_processed"] == 2
    assert result["failed_stations"] == 1
    assert result["inserted"] == 1
    assert len(result["errors"]) == 1
    assert result["errors"][0]["station_code"] == "STATION-A"
    assert finished[0][0] == "partial"
    assert "STATION-A" in finished[0][2]


@pytest.mark.asyncio
async def test_import_all_observations_failed_when_all_stations_fail(monkeypatch):
    add_stations("STATION-A", "STATION-B")

    async def fake_get_observations(**kwargs):
        raise RuntimeError(f"API error for {kwargs['station_code']}")

    monkeypatch.setattr(service, "get_observations", fake_get_observations)
    finished = []
    monkeypatch.setattr(service, "update_observation_import", lambda *args: None)
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((status, result.copy(), error))
    )

    result = await service.import_all_observations(import_id=57)

    assert result["status"] == "failed"
    assert result["stations_processed"] == 2
    assert result["failed_stations"] == 2
    assert result["inserted"] == 0
    assert len(result["errors"]) == 2
    assert finished[0][0] == "failed"


@pytest.mark.asyncio
async def test_import_all_observations_fails_when_no_stations(monkeypatch):
    finished = []
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((import_id, status, result.copy(), error))
    )

    with pytest.raises(RuntimeError, match="Aucune station disponible"):
        await service.import_all_observations(import_id=58)

    assert finished[0][0] == 58
    assert finished[0][1] == "failed"
    assert finished[0][2]["total_stations"] == 0
    assert "Aucune station disponible" in finished[0][3]


@pytest.mark.asyncio
async def test_import_all_observations_records_general_error(monkeypatch):
    monkeypatch.setattr(
        service, "SessionLocal",
        lambda: (_ for _ in ()).throw(RuntimeError("database read failed"))
    )
    finished = []
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((status, error))
    )

    with pytest.raises(RuntimeError, match="database read failed"):
        await service.import_all_observations(import_id=59)

    assert finished[0][0] == "failed"
    assert "database read failed" in finished[0][1]


@pytest.mark.asyncio
async def test_import_all_observations_marks_progress_after_each_station(monkeypatch):
    add_stations("STATION-A", "STATION-B", "STATION-C")
    progress = []
    monkeypatch.setattr(
        service, "get_observations",
        AsyncMock(return_value=[])
    )
    monkeypatch.setattr(
        service, "save_observations",
        lambda observations: {"inserted": 0, "updated": 0, "unchanged": 0}
    )
    monkeypatch.setattr(
        service, "update_observation_import",
        lambda import_id, result, error: progress.append(result.copy())
    )
    monkeypatch.setattr(service, "finish_observation_import", lambda *args: None)

    result = await service.import_all_observations(import_id=60)

    assert result["stations_processed"] == 3
    assert [item["stations_processed"] for item in progress] == [1, 2, 3]
    assert all(item["total_stations"] == 3 for item in progress)


@pytest.mark.asyncio
async def test_import_all_observations_records_update_failure(monkeypatch):
    add_stations("STATION-A")
    monkeypatch.setattr(
        service, "get_observations",
        AsyncMock(return_value=[])
    )
    monkeypatch.setattr(
        service, "save_observations",
        lambda observations: {"inserted": 0, "updated": 0, "unchanged": 0}
    )

    def fail_update(*args):
        raise RuntimeError("progress write failed")

    finished = []
    monkeypatch.setattr(service, "update_observation_import", fail_update)
    monkeypatch.setattr(
        service, "finish_observation_import",
        lambda import_id, status, result, error:
            finished.append((status, error))
    )

    with pytest.raises(RuntimeError, match="progress write failed"):
        await service.import_all_observations(import_id=61)

    assert finished[0][0] == "partial"
    assert "progress write failed" in finished[0][1]


def httpx_error():
    import httpx
    return httpx.HTTPStatusError(
        "Hub'Eau indisponible",
        request=httpx.Request("GET", "https://hubeau.example"),
        response=httpx.Response(503)
    )


@pytest.mark.asyncio
async def test_import_all_observations_respects_concurrency_limit(monkeypatch):
    add_stations(*(f"STATION-{index}" for index in range(7)))
    active = 0
    peak = 0

    async def fake_get_observations(**kwargs):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return []

    monkeypatch.setattr(service, "get_observations", fake_get_observations)
    monkeypatch.setattr(
        service, "save_observations",
        lambda observations: {"inserted": 0, "updated": 0, "unchanged": 0}
    )
    monkeypatch.setattr(service, "update_observation_import", lambda *args: None)
    monkeypatch.setattr(service, "finish_observation_import", lambda *args: None)

    result = await service.import_all_observations(import_id=62)

    assert result["stations_processed"] == 7
    assert peak <= service.MAX_CONCURRENT_STATIONS
    assert peak == service.MAX_CONCURRENT_STATIONS


@pytest.mark.asyncio
async def test_import_all_observations_cancels_pending_tasks_and_logs_finalize_error(monkeypatch):
    add_stations(*(f"STATION-{index}" for index in range(6)))
    cancelled = []

    async def fake_get_observations(**kwargs):
        try:
            if kwargs["station_code"] == "STATION-0":
                await asyncio.sleep(0.01)
            else:
                await asyncio.sleep(0.2)
            return []
        except asyncio.CancelledError:
            cancelled.append(kwargs["station_code"])
            raise

    monkeypatch.setattr(service, "get_observations", fake_get_observations)
    monkeypatch.setattr(
        service,
        "save_observations",
        lambda observations: {"inserted": 0, "updated": 0, "unchanged": 0},
    )

    def fail_update(*args):
        raise RuntimeError("progress write failed")

    def fail_finish(*args):
        raise RuntimeError("history finalize failed")

    monkeypatch.setattr(service, "update_observation_import", fail_update)
    monkeypatch.setattr(service, "finish_observation_import", fail_finish)

    with pytest.raises(RuntimeError, match="progress write failed"):
        await service.import_all_observations(import_id=63)

    assert cancelled

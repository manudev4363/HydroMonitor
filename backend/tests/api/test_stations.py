"""Tests HTTP des endpoints de stations hydrométriques."""

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import stations as stations_routes
from app.schemas.station import Station

client = TestClient(app)


def station_schema():
    return Station.model_validate({
        "code_station": "K123456001",
        "libelle_station": "Station de test",
        "libelle_cours_eau": "La Loire",
        "libelle_commune": "LE PUY-EN-VELAY",
        "longitude_station": 3.88,
        "latitude_station": 45.04,
        "en_service": True,
    })


def test_list_stations_returns_stations(monkeypatch):
    monkeypatch.setattr(stations_routes, "get_all_stations", lambda: [station_schema()])

    response = client.get("/api/v1/stations")

    assert response.status_code == 200
    assert response.json() == [{
        "code": "K123456001",
        "name": "Station de test",
        "river": "La Loire",
        "site_name": None,
        "municipality_code": None,
        "municipality": "LE PUY-EN-VELAY",
        "longitude": 3.88,
        "latitude": 45.04,
        "is_active": True,
    }]


def test_list_stations_returns_empty_list_when_no_station(monkeypatch):
    monkeypatch.setattr(stations_routes, "get_all_stations", lambda: [])

    response = client.get("/api/v1/stations")

    assert response.status_code == 200
    assert response.json() == []


def test_import_stations_returns_import_summary(monkeypatch):
    async def fake_get_stations(department_code):
        assert department_code == "43"
        return [{
            "code_station": "K123456001",
            "libelle_station": "Station de test",
        }]

    def fake_save_stations(stations):
        assert len(stations) == 1
        assert stations[0].code == "K123456001"
        return {"inserted": 1, "updated": 0, "unchanged": 0}

    monkeypatch.setattr(stations_routes, "get_stations", fake_get_stations)
    monkeypatch.setattr(stations_routes, "save_stations", fake_save_stations)

    response = client.post("/api/v1/stations/import")

    assert response.status_code == 200
    assert response.json() == {
        "department_code": "43",
        "total_received": 1,
        "inserted": 1,
        "updated": 0,
        "unchanged": 0,
    }


def test_import_stations_accepts_custom_department(monkeypatch):
    received = {}

    async def fake_get_stations(department_code):
        received["department_code"] = department_code
        return []

    monkeypatch.setattr(stations_routes, "get_stations", fake_get_stations)
    monkeypatch.setattr(stations_routes, "save_stations", lambda stations: {
        "inserted": 0, "updated": 0, "unchanged": 0
    })

    response = client.post("/api/v1/stations/import?department_code=63")

    assert response.status_code == 200
    assert received["department_code"] == "63"
    assert response.json()["department_code"] == "63"


def test_import_stations_returns_502_on_hubeau_http_error(monkeypatch):
    async def failing_get_stations(department_code):
        request = httpx.Request("GET", "https://hubeau.example/stations")
        response = httpx.Response(503, request=request)
        raise httpx.HTTPStatusError("Service unavailable", request=request, response=response)

    monkeypatch.setattr(stations_routes, "get_stations", failing_get_stations)

    response = client.post("/api/v1/stations/import")

    assert response.status_code == 502
    assert "Erreur Hub'Eau" in response.json()["detail"]

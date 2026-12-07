import httpx
import pytest

from app.services import hubeau


@pytest.mark.asyncio
async def test_get_stations_returns_data_from_hubeau(monkeypatch):
    requests = []

    def handler(request: httpx.Request):
        requests.append(request)
        return httpx.Response(200, json={"data": [{"code_station": "K1"}]}, request=request)

    real_async_client = httpx.AsyncClient

    def client_factory(*args, **kwargs):
        return real_async_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(hubeau.httpx, "AsyncClient", client_factory)

    result = await hubeau.get_stations("43")

    assert result == [{"code_station": "K1"}]
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/referentiel/stations")
    assert requests[0].url.params["code_departement"] == "43"
    assert requests[0].url.params["en_service"] == "1"
    assert requests[0].url.params["size"] == "100"


@pytest.mark.asyncio
async def test_get_stations_returns_empty_list_when_data_key_is_missing(monkeypatch):
    def handler(request: httpx.Request):
        return httpx.Response(200, json={"count": 0}, request=request)

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        hubeau.httpx,
        "AsyncClient",
        lambda *args, **kwargs: real_async_client(
            transport=httpx.MockTransport(handler), **kwargs
        ),
    )

    assert await hubeau.get_stations() == []


@pytest.mark.asyncio
async def test_get_stations_propagates_http_error_and_logs(monkeypatch):
    def handler(request: httpx.Request):
        return httpx.Response(503, text="Unavailable", request=request)

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        hubeau.httpx,
        "AsyncClient",
        lambda *args, **kwargs: real_async_client(
            transport=httpx.MockTransport(handler), **kwargs
        ),
    )

    with pytest.raises(httpx.HTTPStatusError):
        await hubeau.get_stations("43")


@pytest.mark.asyncio
async def test_get_stations_propagates_invalid_json(monkeypatch):
    def handler(request: httpx.Request):
        return httpx.Response(200, content=b"not-json", request=request)

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        hubeau.httpx,
        "AsyncClient",
        lambda *args, **kwargs: real_async_client(
            transport=httpx.MockTransport(handler), **kwargs
        ),
    )

    with pytest.raises(ValueError):
        await hubeau.get_stations("43")


@pytest.mark.asyncio
async def test_get_observations_uses_owned_client_when_none_is_passed(monkeypatch):
    calls = []

    def handler(request: httpx.Request):
        calls.append(request)
        return httpx.Response(200, json={"data": [{"id": 1}], "next": None}, request=request)

    real_async_client = httpx.AsyncClient
    monkeypatch.setattr(
        hubeau.httpx,
        "AsyncClient",
        lambda *args, **kwargs: real_async_client(
            transport=httpx.MockTransport(handler), **kwargs
        ),
    )

    result = await hubeau.get_observations("K1", grandeur_hydro="H", size=10)

    assert result == [{"id": 1}]
    assert len(calls) == 1
    assert calls[0].url.params["grandeur_hydro"] == "H"
    assert calls[0].url.params["size"] == "10"


@pytest.mark.asyncio
async def test_get_observations_logs_and_propagates_timeout():
    def handler(request: httpx.Request):
        raise httpx.ReadTimeout("read timeout", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(httpx.TimeoutException):
            await hubeau.get_observations("K1", client=client)


@pytest.mark.asyncio
async def test_get_observations_propagates_network_error():
    def handler(request: httpx.Request):
        raise httpx.ConnectError("connection failed", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(httpx.ConnectError):
            await hubeau.get_observations("K1", client=client)


@pytest.mark.asyncio
async def test_get_observations_http_status_error_contains_response_excerpt():
    body = "X" * 1200

    def handler(request: httpx.Request):
        return httpx.Response(502, text=body, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError) as error:
            await hubeau.get_observations("K1", client=client)

    assert "Erreur Hub'Eau HTTP 502" in str(error.value)
    assert len(str(error.value)) < 1200


@pytest.mark.asyncio
async def test_get_observations_rejects_non_object_response_on_second_page():
    next_url = f"{hubeau.HUBEAU_BASE_URL}/observations_tr?page=2"

    def handler(request: httpx.Request):
        if request.url.params.get("page") is None:
            return httpx.Response(200, json={"data": [], "next": next_url}, request=request)
        return httpx.Response(200, json=[1, 2], request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError, match="Réponse Hub'Eau inattendue"):
            await hubeau.get_observations("K1", client=client)

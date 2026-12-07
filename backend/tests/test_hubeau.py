import httpx
import pytest

from app.services.hubeau import HUBEAU_BASE_URL, get_observations


@pytest.mark.asyncio
async def test_get_observations_reads_all_pages():
    first_url = f"{HUBEAU_BASE_URL}/observations_tr"
    second_url = f"{first_url}?page=2"
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path.endswith("observations_tr") and request.url.params.get("page") is None:
            return httpx.Response(
                200,
                json={"data": [{"id": 1}], "next": second_url},
                request=request,
            )
        return httpx.Response(
            200,
            json={"data": [{"id": 2}], "next": None},
            request=request,
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await get_observations(
            station_code="K123456001",
            size=1,
            date_debut_obs="2026-01-01T00:00:00Z",
            client=client,
        )

    assert result == [{"id": 1}, {"id": 2}]
    assert len(calls) == 2
    assert calls[0].url.params["code_entite"] == "K123456001"
    assert calls[0].url.params["date_debut_obs"] == "2026-01-01T00:00:00Z"


@pytest.mark.asyncio
async def test_get_observations_raises_runtime_error_on_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service unavailable", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError, match="Erreur Hub'Eau HTTP 503"):
            await get_observations("K123456001", client=client)


@pytest.mark.asyncio
async def test_get_observations_raises_on_invalid_json():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError):
            await get_observations("K123456001", client=client)


@pytest.mark.asyncio
async def test_get_observations_detects_pagination_loop():
    repeated_url = f"{HUBEAU_BASE_URL}/observations_tr"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": [], "next": repeated_url},
            request=request,
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError, match="Pagination Hub'Eau bloquée"):
            await get_observations("K123456001", client=client)


@pytest.mark.asyncio
async def test_get_observations_rejects_unexpected_json_shape():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"id": 1}], request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError, match="Réponse Hub'Eau inattendue"):
            await get_observations("K123456001", client=client)

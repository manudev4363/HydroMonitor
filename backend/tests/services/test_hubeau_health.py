
import httpx
import pytest
import respx

from app.services.hubeau import HUBEAU_BASE_URL
from app.services.health import check_hubeau_availability


URL = f"{HUBEAU_BASE_URL}/referentiel/stations"


@pytest.mark.asyncio
@respx.mock
async def test_hubeau_available():

    respx.get(URL).mock(
        return_value=httpx.Response(
            200,
            json={"data": []},
        )
    )

    result = await check_hubeau_availability()

    assert result["service"] == "Hub'Eau"
    assert result["status"] == "available"
    assert result["response_time_ms"] is not None


@pytest.mark.asyncio
@respx.mock
async def test_hubeau_http_error():

    respx.get(URL).mock(
        return_value=httpx.Response(500)
    )

    result = await check_hubeau_availability()

    assert result["status"] == "unavailable"
    assert result["response_time_ms"] is None


@pytest.mark.asyncio
@respx.mock
async def test_hubeau_timeout():

    respx.get(URL).mock(
        side_effect=httpx.TimeoutException(
            "Connection timeout"
        )
    )

    result = await check_hubeau_availability()

    assert result["status"] == "unavailable"
    assert result["response_time_ms"] is None


@pytest.mark.asyncio
@respx.mock
async def test_hubeau_connection_error():

    respx.get(URL).mock(
        side_effect=httpx.ConnectError(
            "Connection failed"
        )
    )

    result = await check_hubeau_availability()

    assert result["status"] == "unavailable"
    assert result["response_time_ms"] is None

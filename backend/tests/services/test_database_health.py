
from unittest.mock import MagicMock

from sqlalchemy.exc import SQLAlchemyError

from app.services import database_health


def test_database_available(monkeypatch):
    connection = MagicMock()
    context_manager = MagicMock()
    context_manager.__enter__.return_value = connection

    monkeypatch.setattr(
        database_health.engine,
        "connect",
        MagicMock(return_value=context_manager),
    )

    result = database_health.check_database_availability()

    assert result["service"] == "PostgreSQL Neon"
    assert result["status"] == "available"
    assert isinstance(result["response_time_ms"], float)
    connection.execute.assert_called_once()


def test_database_unavailable(monkeypatch):
    monkeypatch.setattr(
        database_health.engine,
        "connect",
        MagicMock(side_effect=SQLAlchemyError("Connection failed")),
    )

    result = database_health.check_database_availability()

    assert result["service"] == "PostgreSQL Neon"
    assert result["status"] == "unavailable"
    assert result["response_time_ms"] is None

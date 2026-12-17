
import logging
import time

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.database import engine

logger = logging.getLogger(__name__)


def check_database_availability() -> dict:
    """Vérifie la disponibilité de PostgreSQL via SQLAlchemy."""
    start_time = time.perf_counter()

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        response_time = round(
            (time.perf_counter() - start_time) * 1000,
            2,
        )

        return {
            "service": "PostgreSQL Neon",
            "status": "available",
            "response_time_ms": response_time,
        }

    except SQLAlchemyError:
        logger.exception("Impossible de joindre la base de données PostgreSQL")

        return {
            "service": "PostgreSQL Neon",
            "status": "unavailable",
            "response_time_ms": None,
        }

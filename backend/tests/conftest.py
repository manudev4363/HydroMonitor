"""Fixtures communes aux tests du backend.

IMPORTANT : l'URL de base est forcée AVANT l'import de l'application.
Les tests ne peuvent donc pas se connecter à Neon ou à PostgreSQL de production.
"""

import os
import tempfile
from pathlib import Path
from datetime import timezone


TEST_DATABASE_DIR = Path(tempfile.mkdtemp(prefix="hydromonitor-pytest-"))
TEST_DATABASE_PATH = TEST_DATABASE_DIR / "hydromonitor-pytest.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DATABASE_PATH.as_posix()}"

import pytest  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.database import engine, SessionLocal  # noqa: E402
from app.models.observation import Observation  # noqa: F401,E402
from app.models.observation_import import ObservationImport  # noqa: F401,E402
from app.models.station import Station  # noqa: F401,E402


@event.listens_for(Observation, "load")
def restore_sqlite_utc_timezone(target, _context):
    """SQLite ne restitue pas le fuseau des DateTime(timezone=True).

    PostgreSQL conserve ce fuseau. Pour que les tests SQLite reproduisent
    le comportement attendu par le code métier, on réinterprète ici les
    dates naïves relues depuis SQLite comme étant en UTC.
    """
    if target.timestamp.tzinfo is None:
        target.timestamp = target.timestamp.replace(tzinfo=timezone.utc)


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    """Active les contraintes de clés étrangères dans SQLite."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture(autouse=True)
def reset_database():
    """Recrée un schéma propre avant chaque test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def station_data():
    return {
        "code_station": "K123456001",
        "libelle_station": "Station de test",
        "libelle_cours_eau": "La Loire",
        "libelle_site": "La Loire à Exemple",
        "code_commune_station": "43157",
        "libelle_commune": "LE PUY-EN-VELAY",
        "longitude_station": 3.88,
        "latitude_station": 45.04,
        "en_service": True,
    }


@pytest.fixture
def station(station_data):
    """Crée et retourne une station de test persistée."""
    from app.schemas.station import Station as StationSchema

    station_schema = StationSchema.model_validate(station_data)
    with SessionLocal() as db:
        db.add(Station(**station_schema.model_dump()))
        db.commit()
        return db.query(Station).filter_by(code=station_schema.code).one()

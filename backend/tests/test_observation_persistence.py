from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.observation import Observation as ObservationModel
from app.schemas.observation import Observation
from app.services.observation_persistence import save_observations


STATION_CODE = "K123456001"


def make_observation(*, value=1250, date_obs="2026-12-01T10:00:00+01:00"):
    return Observation.model_validate(
        {
            "code_station": STATION_CODE,
            "code_site": "K1234560",
            "grandeur_hydro": "H",
            "date_obs": date_obs,
            "resultat_obs": value,
            "libelle_methode_obs": "Mesurée",
            "libelle_qualification_obs": "Non qualifiée",
        }
    )


def get_saved_observations():
    with SessionLocal() as db:
        return db.scalars(select(ObservationModel)).all()


def test_save_empty_observations_returns_zero_counts():
    assert save_observations([]) == {
        "inserted": 0,
        "updated": 0,
        "unchanged": 0,
    }


def test_save_observations_inserts_and_normalizes_timestamp(station):
    result = save_observations([make_observation()])

    assert result == {"inserted": 1, "updated": 0, "unchanged": 0}

    saved = get_saved_observations()
    assert len(saved) == 1
    assert saved[0].result == 1250
    assert saved[0].measurement_type == "H"
    # 10:00 à UTC+1 correspond à 09:00 UTC.
    assert saved[0].timestamp == datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def test_save_observations_updates_existing_value(station):
    save_observations([make_observation(value=1250)])

    result = save_observations([make_observation(value=1300)])

    assert result == {"inserted": 0, "updated": 1, "unchanged": 0}
    assert get_saved_observations()[0].result == 1300


def test_save_observations_counts_unchanged_record(station):
    observation = make_observation()
    save_observations([observation])

    result = save_observations([observation])

    assert result == {"inserted": 0, "updated": 0, "unchanged": 1}
    assert len(get_saved_observations()) == 1


def test_save_observations_deduplicates_input_and_keeps_last_value(station):
    first = make_observation(value=1200)
    last = make_observation(value=1400)

    result = save_observations([first, last])

    assert result == {"inserted": 1, "updated": 0, "unchanged": 0}
    saved = get_saved_observations()
    assert len(saved) == 1
    assert saved[0].result == 1400


def test_save_observations_rejects_unknown_station_without_inserting(station):
    unknown_observation = Observation.model_validate(
        {
            "code_station": "UNKNOWN",
            "grandeur_hydro": "H",
            "date_obs": "2026-12-01T10:00:00Z",
            "resultat_obs": 1250,
        }
    )

    with pytest.raises(ValueError, match="Stations inconnues"):
        save_observations([unknown_observation])

    assert get_saved_observations() == []


def test_save_observations_rejects_naive_datetime(station):
    observation = make_observation().model_copy(
        update={"observed_at": datetime(2026, 12, 1, 10, 0)}
    )

    with pytest.raises(ValueError, match="sans fuseau horaire"):
        save_observations([observation])

    assert get_saved_observations() == []

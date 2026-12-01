
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ObservationImport(Base):
    __tablename__ = "observation_imports"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    stations_processed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

    total_stations: Mapped[int] = mapped_column(
    Integer,
    nullable=False,
    default=0
    )

    failed_stations: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

    total_received: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

    inserted: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

    updated: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

    unchanged: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

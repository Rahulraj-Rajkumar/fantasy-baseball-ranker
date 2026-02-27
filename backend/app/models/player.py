from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mlb_player_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    team: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    bats: Mapped[str | None] = mapped_column(String(4), nullable=True)
    throws: Mapped[str | None] = mapped_column(String(4), nullable=True)
    positions: Mapped[list[str]] = mapped_column(ARRAY(String(8)), nullable=False, default=list)
    player_type: Mapped[str] = mapped_column(String(16), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    stats: Mapped[list["PlayerStatsWide"]] = relationship(
        "PlayerStatsWide",
        back_populates="player",
        cascade="all, delete-orphan",
    )

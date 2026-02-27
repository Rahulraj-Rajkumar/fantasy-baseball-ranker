from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PlayerStatsWide(Base):
    __tablename__ = "player_stats_wide"
    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "season",
            "time_window",
            "player_type",
            name="uq_player_stats_wide_player_season_window_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id", ondelete="CASCADE"), nullable=False)
    season: Mapped[int] = mapped_column(Integer, nullable=False)
    time_window: Mapped[str] = mapped_column(String(16), nullable=False)
    player_type: Mapped[str] = mapped_column(String(16), nullable=False)
    team: Mapped[str] = mapped_column(String(8), nullable=False)

    # Hitter stats
    r: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    hr: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    rbi: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    sb: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    avg: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    obp: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    slg: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    ops: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    woba: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    bb_pct: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    k_pct: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    pa: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)

    # Pitcher stats
    w: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    sv: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    hld: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    qs: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    k9: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    bb9: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    era: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    whip: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    kbb_pct: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    gb_pct: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    ip: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)

    # Optional advanced placeholders
    xwoba: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    barrel_pct: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)
    launch_angle_tendency: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)

    source_version: Mapped[str] = mapped_column(String(64), nullable=False, default="sample-v1")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    player: Mapped["Player"] = relationship("Player", back_populates="stats")

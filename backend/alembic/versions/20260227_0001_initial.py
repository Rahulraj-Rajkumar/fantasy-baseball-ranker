"""initial schema

Revision ID: 20260227_0001
Revises:
Create Date: 2026-02-27 00:00:00.000000

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260227_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "players",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("mlb_player_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("team", sa.String(length=8), nullable=False),
        sa.Column("bats", sa.String(length=4), nullable=True),
        sa.Column("throws", sa.String(length=4), nullable=True),
        sa.Column("positions", postgresql.ARRAY(sa.String(length=8)), nullable=False),
        sa.Column("player_type", sa.String(length=16), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mlb_player_id"),
    )
    op.create_index("ix_players_mlb_player_id", "players", ["mlb_player_id"], unique=True)
    op.create_index("ix_players_team", "players", ["team"], unique=False)
    op.create_index("ix_players_positions_gin", "players", ["positions"], unique=False, postgresql_using="gin")

    op.create_table(
        "player_stats_wide",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False),
        sa.Column("time_window", sa.String(length=16), nullable=False),
        sa.Column("player_type", sa.String(length=16), nullable=False),
        sa.Column("team", sa.String(length=8), nullable=False),
        sa.Column("r", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("hr", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("rbi", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("sb", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("avg", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("obp", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("slg", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("ops", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("woba", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("bb_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("k_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("pa", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("w", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("sv", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("hld", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("qs", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("k9", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("bb9", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("era", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("whip", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("kbb_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("gb_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("ip", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("xwoba", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("barrel_pct", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("launch_angle_tendency", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("source_version", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "player_id",
            "season",
            "time_window",
            "player_type",
            name="uq_player_stats_wide_player_season_window_type",
        ),
    )

    op.create_index(
        "ix_player_stats_wide_season_window_type",
        "player_stats_wide",
        ["season", "time_window", "player_type"],
        unique=False,
    )
    op.create_index("ix_player_stats_wide_team", "player_stats_wide", ["team"], unique=False)
    op.create_index("ix_player_stats_wide_pa", "player_stats_wide", ["pa"], unique=False)
    op.create_index("ix_player_stats_wide_ip", "player_stats_wide", ["ip"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_player_stats_wide_ip", table_name="player_stats_wide")
    op.drop_index("ix_player_stats_wide_pa", table_name="player_stats_wide")
    op.drop_index("ix_player_stats_wide_team", table_name="player_stats_wide")
    op.drop_index("ix_player_stats_wide_season_window_type", table_name="player_stats_wide")
    op.drop_table("player_stats_wide")

    op.drop_index("ix_players_positions_gin", table_name="players")
    op.drop_index("ix_players_team", table_name="players")
    op.drop_index("ix_players_mlb_player_id", table_name="players")
    op.drop_table("players")

from __future__ import annotations

from datetime import UTC, datetime
from itertools import islice
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingestion.bref_scraper import BaseballReferenceScraper
from app.ingestion.cleaning import normalize_records
from app.ingestion.mlb_api_client import MLBStatsApiClient
from app.models import Player, PlayerStatsWide
from app.services.ranking import clear_player_pool_cache

TIME_WINDOWS = ("season", "last30", "last14")
SOURCE_VERSION = "ingest-v1"
DEFAULT_INGESTION_SEASON = 2025

_scheduler: BackgroundScheduler | None = None


class RefreshSummary(dict[str, Any]):
    pass


def _chunked(rows: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    iterator = iter(rows)
    chunks: list[list[dict[str, Any]]] = []
    while True:
        chunk = list(islice(iterator, size))
        if not chunk:
            break
        chunks.append(chunk)
    return chunks


def _player_payload(records: list[dict]) -> list[dict[str, Any]]:
    players_by_mlb_id: dict[int, dict[str, Any]] = {}

    for record in records:
        players_by_mlb_id[record["mlb_player_id"]] = {
            "mlb_player_id": record["mlb_player_id"],
            "name": record["name"],
            "team": record["team"],
            "bats": record["bats"],
            "throws": record["throws"],
            "positions": record["positions"],
            "player_type": record["player_type"],
            "updated_at": datetime.now(UTC),
        }

    return list(players_by_mlb_id.values())


def _stat_payload(records: list[dict], player_ids_by_mlb_id: dict[int, int]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    for record in records:
        stats = record["stats"]
        rows.append(
            {
                "player_id": player_ids_by_mlb_id[record["mlb_player_id"]],
                "season": record["season"],
                "time_window": record["time_window"],
                "player_type": record["player_type"],
                "team": record["team"],
                "r": stats.get("r"),
                "hr": stats.get("hr"),
                "rbi": stats.get("rbi"),
                "sb": stats.get("sb"),
                "avg": stats.get("avg"),
                "obp": stats.get("obp"),
                "slg": stats.get("slg"),
                "ops": stats.get("ops"),
                "woba": stats.get("woba"),
                "bb_pct": stats.get("bb_pct"),
                "k_pct": stats.get("k_pct"),
                "pa": stats.get("pa"),
                "w": stats.get("w"),
                "sv": stats.get("sv"),
                "hld": stats.get("hld"),
                "qs": stats.get("qs"),
                "k9": stats.get("k9"),
                "bb9": stats.get("bb9"),
                "era": stats.get("era"),
                "whip": stats.get("whip"),
                "kbb_pct": stats.get("kbb_pct"),
                "gb_pct": stats.get("gb_pct"),
                "ip": stats.get("ip"),
                "xwoba": stats.get("xwoba"),
                "barrel_pct": stats.get("barrel_pct"),
                "launch_angle_tendency": stats.get("launch_angle_tendency"),
                "source_version": SOURCE_VERSION,
                "updated_at": datetime.now(UTC),
            }
        )

    return rows


def run_refresh(session: Session, season: int = DEFAULT_INGESTION_SEASON) -> RefreshSummary:
    core_source = MLBStatsApiClient()
    supplemental_source = BaseballReferenceScraper()

    cleaned_records: list[dict] = []
    for time_window in TIME_WINDOWS:
        core_records = core_source.fetch_player_stats(season=season, time_window=time_window)
        if not core_records:
            continue
        supplemental = supplemental_source.fetch_supplemental(
            season=season,
            time_window=time_window,
            core_records=core_records,
        )
        cleaned_records.extend(normalize_records(core_records, supplemental))

    if not cleaned_records:
        return RefreshSummary({"season": season, "players": 0, "stat_rows": 0})

    # Replace the target season/windows on each refresh so stale fixture/live-mix
    # rows do not persist and create duplicate-name entries in ranking results.
    session.execute(
        delete(PlayerStatsWide).where(
            PlayerStatsWide.season == season,
            PlayerStatsWide.time_window.in_(TIME_WINDOWS),
        )
    )

    player_rows = _player_payload(cleaned_records)
    for player_chunk in _chunked(player_rows, size=500):
        player_insert = insert(Player).values(player_chunk)
        session.execute(
            player_insert.on_conflict_do_update(
                index_elements=[Player.mlb_player_id],
                set_={
                    "name": player_insert.excluded.name,
                    "team": player_insert.excluded.team,
                    "bats": player_insert.excluded.bats,
                    "throws": player_insert.excluded.throws,
                    "positions": player_insert.excluded.positions,
                    "player_type": player_insert.excluded.player_type,
                    "updated_at": player_insert.excluded.updated_at,
                },
            )
        )
    session.flush()

    player_id_rows = session.execute(select(Player.id, Player.mlb_player_id)).all()
    player_ids_by_mlb_id = {mlb_id: internal_id for internal_id, mlb_id in player_id_rows}

    stat_rows = _stat_payload(cleaned_records, player_ids_by_mlb_id)
    for stat_chunk in _chunked(stat_rows, size=400):
        stat_insert = insert(PlayerStatsWide).values(stat_chunk)
        session.execute(
            stat_insert.on_conflict_do_update(
                constraint="uq_player_stats_wide_player_season_window_type",
                set_={
                    "team": stat_insert.excluded.team,
                    "r": stat_insert.excluded.r,
                    "hr": stat_insert.excluded.hr,
                    "rbi": stat_insert.excluded.rbi,
                    "sb": stat_insert.excluded.sb,
                    "avg": stat_insert.excluded.avg,
                    "obp": stat_insert.excluded.obp,
                    "slg": stat_insert.excluded.slg,
                    "ops": stat_insert.excluded.ops,
                    "woba": stat_insert.excluded.woba,
                    "bb_pct": stat_insert.excluded.bb_pct,
                    "k_pct": stat_insert.excluded.k_pct,
                    "pa": stat_insert.excluded.pa,
                    "w": stat_insert.excluded.w,
                    "sv": stat_insert.excluded.sv,
                    "hld": stat_insert.excluded.hld,
                    "qs": stat_insert.excluded.qs,
                    "k9": stat_insert.excluded.k9,
                    "bb9": stat_insert.excluded.bb9,
                    "era": stat_insert.excluded.era,
                    "whip": stat_insert.excluded.whip,
                    "kbb_pct": stat_insert.excluded.kbb_pct,
                    "gb_pct": stat_insert.excluded.gb_pct,
                    "ip": stat_insert.excluded.ip,
                    "xwoba": stat_insert.excluded.xwoba,
                    "barrel_pct": stat_insert.excluded.barrel_pct,
                    "launch_angle_tendency": stat_insert.excluded.launch_angle_tendency,
                    "source_version": stat_insert.excluded.source_version,
                    "updated_at": stat_insert.excluded.updated_at,
                },
            )
        )

    session.commit()
    clear_player_pool_cache()

    return RefreshSummary(
        {
            "season": season,
            "players": len(player_rows),
            "stat_rows": len(stat_rows),
        }
    )


def run_refresh_now(season: int = DEFAULT_INGESTION_SEASON) -> RefreshSummary:
    with SessionLocal() as session:
        return run_refresh(session, season=season)


def ensure_seed_data(season: int = DEFAULT_INGESTION_SEASON) -> RefreshSummary:
    with SessionLocal() as session:
        settings = get_settings()
        count = session.scalar(select(func.count(PlayerStatsWide.id)))
        if count and int(count) > 0:
            # If live ingestion is enabled but the table only has tiny fixture data,
            # refresh once on startup to replace it with live MLB data.
            if settings.mlb_use_live_api and int(count) < 200:
                return run_refresh(session, season=season)
            return RefreshSummary({"season": season, "players": 0, "stat_rows": 0})
        return run_refresh(session, season=season)


def start_scheduler() -> None:
    global _scheduler

    settings = get_settings()
    if not settings.enable_scheduler:
        return

    if _scheduler and _scheduler.running:
        return

    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        func=run_refresh_now,
        trigger="cron",
        hour=settings.scheduler_hour_utc,
        minute=settings.scheduler_minute_utc,
        kwargs={"season": DEFAULT_INGESTION_SEASON},
        id="daily_stats_refresh",
        replace_existing=True,
    )
    _scheduler.start()


def stop_scheduler() -> None:
    global _scheduler

    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None

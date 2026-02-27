from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any

from sqlalchemy import and_, or_, select

from app.db.session import SessionLocal
from app.models import Player, PlayerStatsWide
from app.schemas.rankings import RankedPlayerResult, RankingRequest, RankingResponse
from app.services.normalization import normalize
from app.services.presets import (
    ALL_STAT_DEFINITIONS,
    HITTER_STAT_DEFINITIONS,
    PITCHER_STAT_DEFINITIONS,
    StatDefinition,
    default_weights_for_player_type,
)


STAT_COLUMNS: tuple[str, ...] = tuple(
    sorted({definition.column for definition in ALL_STAT_DEFINITIONS} | {"pa", "ip", "xwoba", "barrel_pct", "launch_angle_tendency"})
)


def clear_player_pool_cache() -> None:
    _cached_player_pool.cache_clear()


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _cache_key_for_request(request: RankingRequest) -> str:
    payload = {
        "player_type": request.player_type,
        "season": request.season,
        "time_window": request.time_window,
        "positions": sorted({position.upper() for position in request.filters.positions}),
        "teams": sorted({team.upper() for team in request.filters.teams}),
        "min_pa": request.filters.min_pa,
        "min_ip": request.filters.min_ip,
    }
    return json.dumps(payload, sort_keys=True)


@lru_cache(maxsize=128)
def _cached_player_pool(cache_key: str) -> tuple[dict[str, Any], ...]:
    params = json.loads(cache_key)

    columns = [
        Player.id.label("id"),
        Player.mlb_player_id.label("mlb_player_id"),
        Player.name.label("name"),
        Player.team.label("team"),
        Player.positions.label("positions"),
        PlayerStatsWide.player_type.label("player_type"),
    ]
    columns.extend(getattr(PlayerStatsWide, column).label(column) for column in STAT_COLUMNS)

    stmt = (
        select(*columns)
        .join(PlayerStatsWide, Player.id == PlayerStatsWide.player_id)
        .where(
            and_(
                PlayerStatsWide.season == params["season"],
                PlayerStatsWide.time_window == params["time_window"],
            )
        )
    )

    player_type = params["player_type"]
    if player_type != "both":
        stmt = stmt.where(PlayerStatsWide.player_type == player_type)

    if params["teams"]:
        stmt = stmt.where(Player.team.in_(params["teams"]))

    if params["positions"]:
        stmt = stmt.where(Player.positions.overlap(params["positions"]))

    min_pa = params.get("min_pa")
    if min_pa is not None:
        if player_type == "hitters":
            stmt = stmt.where(PlayerStatsWide.pa >= min_pa)
        elif player_type == "both":
            stmt = stmt.where(or_(PlayerStatsWide.player_type == "pitchers", PlayerStatsWide.pa >= min_pa))

    min_ip = params.get("min_ip")
    if min_ip is not None:
        if player_type == "pitchers":
            stmt = stmt.where(PlayerStatsWide.ip >= min_ip)
        elif player_type == "both":
            stmt = stmt.where(or_(PlayerStatsWide.player_type == "hitters", PlayerStatsWide.ip >= min_ip))

    with SessionLocal() as session:
        rows = session.execute(stmt).mappings().all()

    records: list[dict[str, Any]] = []
    for row in rows:
        item = {
            "id": int(row["id"]),
            "mlb_player_id": int(row["mlb_player_id"]),
            "name": str(row["name"]),
            "team": str(row["team"]),
            "positions": list(row["positions"] or []),
            "player_type": str(row["player_type"]),
        }
        for column in STAT_COLUMNS:
            item[column] = _to_float(row[column])
        records.append(item)

    return tuple(records)


def _definitions_for(player_type: str) -> tuple[StatDefinition, ...]:
    if player_type == "hitters":
        return HITTER_STAT_DEFINITIONS
    if player_type == "pitchers":
        return PITCHER_STAT_DEFINITIONS
    return (*HITTER_STAT_DEFINITIONS, *PITCHER_STAT_DEFINITIONS)


def _rank_for_player_type(
    records: list[dict[str, Any]],
    definitions: tuple[StatDefinition, ...],
    method: str,
    weights: dict[str, float],
) -> list[dict[str, Any]]:
    if not records:
        return []

    transformed_by_stat: dict[str, list[float | None]] = {}
    normalized_by_stat: dict[str, list[float]] = {}

    for definition in definitions:
        transformed: list[float | None] = []
        for record in records:
            raw = record.get(definition.column)
            if raw is None:
                transformed.append(None)
                continue
            value = float(raw)
            transformed.append(-value if definition.inverse else value)

        transformed_by_stat[definition.key] = transformed

        present_values = [value for value in transformed if value is not None]
        normalized_present = normalize(present_values, method) if present_values else []

        aligned: list[float] = []
        iterator = iter(normalized_present)
        for value in transformed:
            if value is None:
                aligned.append(0.0)
            else:
                aligned.append(float(next(iterator)))
        normalized_by_stat[definition.key] = aligned

    ranked: list[dict[str, Any]] = []

    for index, record in enumerate(records):
        stats_payload: dict[str, float | None] = {}
        normalized_payload: dict[str, float] = {}
        contributions_payload: dict[str, float] = {}
        missing_stats: list[str] = []

        composite = 0.0

        for definition in definitions:
            raw_value = record.get(definition.column)
            stats_payload[definition.key] = float(raw_value) if raw_value is not None else None

            normalized_value = normalized_by_stat[definition.key][index]
            weight = float(weights.get(definition.key, definition.default_weight))
            contribution = weight * normalized_value

            normalized_payload[definition.key] = round(normalized_value, 6)
            contributions_payload[definition.key] = round(contribution, 6)
            composite += contribution

            if raw_value is None:
                missing_stats.append(definition.key)

        ranked.append(
            {
                "id": record["id"],
                "mlb_player_id": record["mlb_player_id"],
                "name": record["name"],
                "team": record["team"],
                "positions": record["positions"],
                "composite_score": composite,
                "stats": stats_payload,
                "normalized": normalized_payload,
                "contributions": contributions_payload,
                "missing_stats": missing_stats,
            }
        )

    ranked.sort(key=lambda item: (item["composite_score"], item["name"]), reverse=True)

    for position, item in enumerate(ranked, start=1):
        item["rank"] = position
        item["composite_score"] = round(float(item["composite_score"]), 6)

    return ranked


def rank_records(
    records: list[dict[str, Any]],
    player_type: str,
    method: str,
    weights: dict[str, float],
) -> list[dict[str, Any]]:
    if player_type in {"hitters", "pitchers"}:
        definitions = _definitions_for(player_type)
        return _rank_for_player_type(records, definitions, method, weights)

    hitters = [record for record in records if record["player_type"] == "hitters"]
    pitchers = [record for record in records if record["player_type"] == "pitchers"]

    hitter_rankings = _rank_for_player_type(hitters, HITTER_STAT_DEFINITIONS, method, weights)
    pitcher_rankings = _rank_for_player_type(pitchers, PITCHER_STAT_DEFINITIONS, method, weights)

    combined = hitter_rankings + pitcher_rankings
    combined.sort(key=lambda item: (item["composite_score"], item["name"]), reverse=True)

    for position, item in enumerate(combined, start=1):
        item["rank"] = position

    return combined


def generate_rankings(request: RankingRequest) -> RankingResponse:
    cache_key = _cache_key_for_request(request)
    cached_records = _cached_player_pool(cache_key)
    records = [record.copy() for record in cached_records]

    weights = default_weights_for_player_type(request.player_type)
    weights.update(request.weights)

    ranked_rows = rank_records(
        records=records,
        player_type=request.player_type,
        method=request.normalization,
        weights=weights,
    )

    results = [
        RankedPlayerResult(
            rank=item["rank"],
            playerId=item["mlb_player_id"],
            name=item["name"],
            team=item["team"],
            positions=item["positions"],
            compositeScore=item["composite_score"],
            stats=item["stats"],
            normalized=item["normalized"],
            contributions=item["contributions"],
            missingStats=item["missing_stats"],
        )
        for item in ranked_rows
    ]

    return RankingResponse(
        generatedAt=datetime.now(UTC),
        playerType=request.player_type,
        season=request.season,
        timeWindow=request.time_window,
        count=len(results),
        results=results,
    )

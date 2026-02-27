from __future__ import annotations

from app.ingestion.interfaces import RawPlayerRecord


def _coalesce(*values: float | None) -> float | None:
    for value in values:
        if value is not None:
            return value
    return None


def normalize_records(
    records: list[RawPlayerRecord],
    supplemental: dict[int, dict[str, float | None]],
) -> list[dict]:
    cleaned: list[dict] = []

    for record in records:
        stats = dict(record.stats)
        extras = supplemental.get(record.mlb_player_id, {})

        if stats.get("ops") is None and stats.get("obp") is not None and stats.get("slg") is not None:
            stats["ops"] = float(stats["obp"]) + float(stats["slg"])

        stats["woba"] = _coalesce(stats.get("woba"), extras.get("woba"))
        stats["kbb_pct"] = _coalesce(stats.get("kbb_pct"), extras.get("kbb_pct"))
        stats["gb_pct"] = _coalesce(stats.get("gb_pct"), extras.get("gb_pct"))

        stats["xwoba"] = extras.get("xwoba")
        stats["barrel_pct"] = extras.get("barrel_pct")
        stats["launch_angle_tendency"] = extras.get("launch_angle_tendency")

        cleaned.append(
            {
                "mlb_player_id": record.mlb_player_id,
                "name": record.name,
                "team": record.team,
                "positions": record.positions,
                "bats": record.bats,
                "throws": record.throws,
                "player_type": record.player_type,
                "season": record.season,
                "time_window": record.time_window,
                "stats": stats,
            }
        )

    return cleaned

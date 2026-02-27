from __future__ import annotations

import json
from pathlib import Path

from app.services.presets import HITTER_STAT_DEFINITIONS, PITCHER_STAT_DEFINITIONS
from app.services.ranking import rank_records

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "ranking_records.json"


def _load_hitter_fixture() -> list[dict]:
    return list(json.loads(FIXTURE_PATH.read_text(encoding="utf-8")))


def _zero_weights(stat_keys: list[str]) -> dict[str, float]:
    return {key: 0.0 for key in stat_keys}


def test_ranking_deterministic_with_fixed_dataset() -> None:
    records = _load_hitter_fixture()
    stat_keys = [definition.key for definition in HITTER_STAT_DEFINITIONS]
    weights = _zero_weights(stat_keys)
    weights.update({"HR": 3.0, "RBI": 2.0})

    first_pass = rank_records(records=records, player_type="hitters", method="zscore", weights=weights)
    second_pass = rank_records(records=records, player_type="hitters", method="zscore", weights=weights)

    assert [row["mlb_player_id"] for row in first_pass] == [1002, 1001, 1003]
    assert [row["mlb_player_id"] for row in first_pass] == [row["mlb_player_id"] for row in second_pass]


def test_inverse_stat_behavior_for_pitchers() -> None:
    records = [
        {
            "id": 11,
            "mlb_player_id": 201,
            "name": "Low ERA",
            "team": "SEA",
            "positions": ["SP"],
            "player_type": "pitchers",
            "w": 10,
            "sv": 0,
            "hld": 0,
            "qs": 15,
            "k9": 9.0,
            "bb9": 2.0,
            "era": 2.5,
            "whip": 1.0,
            "kbb_pct": 20.0,
            "gb_pct": 44.0,
        },
        {
            "id": 12,
            "mlb_player_id": 202,
            "name": "High ERA",
            "team": "LAD",
            "positions": ["SP"],
            "player_type": "pitchers",
            "w": 10,
            "sv": 0,
            "hld": 0,
            "qs": 15,
            "k9": 9.0,
            "bb9": 2.0,
            "era": 4.4,
            "whip": 1.0,
            "kbb_pct": 20.0,
            "gb_pct": 44.0,
        },
    ]

    stat_keys = [definition.key for definition in PITCHER_STAT_DEFINITIONS]
    weights = _zero_weights(stat_keys)
    weights["ERA"] = 1.0

    ranked = rank_records(records=records, player_type="pitchers", method="zscore", weights=weights)

    assert ranked[0]["name"] == "Low ERA"
    assert ranked[0]["normalized"]["ERA"] > ranked[1]["normalized"]["ERA"]


def test_missing_stat_is_neutral_and_reported() -> None:
    records = _load_hitter_fixture()
    stat_keys = [definition.key for definition in HITTER_STAT_DEFINITIONS]
    weights = _zero_weights(stat_keys)
    weights["wOBA"] = 1.0

    ranked = rank_records(records=records, player_type="hitters", method="zscore", weights=weights)
    beta = next(row for row in ranked if row["mlb_player_id"] == 1002)

    assert "wOBA" in beta["missing_stats"]
    assert beta["normalized"]["wOBA"] == 0.0
    assert beta["contributions"]["wOBA"] == 0.0

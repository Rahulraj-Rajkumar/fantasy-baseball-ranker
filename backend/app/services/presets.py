from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StatDefinition:
    key: str
    label: str
    column: str
    player_type: str
    inverse: bool = False
    default_weight: float = 1.0


HITTER_STAT_DEFINITIONS: tuple[StatDefinition, ...] = (
    StatDefinition("R", "Runs", "r", "hitters", default_weight=1.0),
    StatDefinition("HR", "Home Runs", "hr", "hitters", default_weight=1.3),
    StatDefinition("RBI", "Runs Batted In", "rbi", "hitters", default_weight=1.1),
    StatDefinition("SB", "Stolen Bases", "sb", "hitters", default_weight=1.2),
    StatDefinition("AVG", "Batting Average", "avg", "hitters", default_weight=1.0),
    StatDefinition("OBP", "On Base Percentage", "obp", "hitters", default_weight=0.8),
    StatDefinition("SLG", "Slugging", "slg", "hitters", default_weight=0.9),
    StatDefinition("OPS", "OPS", "ops", "hitters", default_weight=1.0),
    StatDefinition("wOBA", "wOBA", "woba", "hitters", default_weight=1.1),
    StatDefinition("BB%", "Walk Rate", "bb_pct", "hitters", default_weight=0.7),
    StatDefinition("K%", "Strikeout Rate", "k_pct", "hitters", inverse=True, default_weight=0.6),
)

PITCHER_STAT_DEFINITIONS: tuple[StatDefinition, ...] = (
    StatDefinition("W", "Wins", "w", "pitchers", default_weight=1.0),
    StatDefinition("SV", "Saves", "sv", "pitchers", default_weight=1.1),
    StatDefinition("HLD", "Holds", "hld", "pitchers", default_weight=0.8),
    StatDefinition("QS", "Quality Starts", "qs", "pitchers", default_weight=1.2),
    StatDefinition("K/9", "Strikeouts Per 9", "k9", "pitchers", default_weight=1.0),
    StatDefinition("BB/9", "Walks Per 9", "bb9", "pitchers", inverse=True, default_weight=0.8),
    StatDefinition("ERA", "ERA", "era", "pitchers", inverse=True, default_weight=1.3),
    StatDefinition("WHIP", "WHIP", "whip", "pitchers", inverse=True, default_weight=1.2),
    StatDefinition("K-BB%", "K minus BB%", "kbb_pct", "pitchers", default_weight=1.0),
    StatDefinition("GB%", "Ground Ball Rate", "gb_pct", "pitchers", default_weight=0.7),
)

ALL_STAT_DEFINITIONS: tuple[StatDefinition, ...] = (
    *HITTER_STAT_DEFINITIONS,
    *PITCHER_STAT_DEFINITIONS,
)


def _weights_for(definitions: tuple[StatDefinition, ...], overrides: dict[str, float] | None = None) -> dict[str, float]:
    values = {item.key: item.default_weight for item in definitions}
    if overrides:
        values.update(overrides)
    return values


HITTER_PRESETS: dict[str, dict[str, float]] = {
    "Balanced": _weights_for(HITTER_STAT_DEFINITIONS),
    "Power": _weights_for(
        HITTER_STAT_DEFINITIONS,
        {"HR": 2.5, "RBI": 2.1, "SLG": 2.0, "OPS": 1.8, "SB": 0.5, "K%": 0.4},
    ),
    "Speed": _weights_for(
        HITTER_STAT_DEFINITIONS,
        {"SB": 3.0, "R": 1.8, "AVG": 1.4, "OBP": 1.2, "HR": 0.7, "RBI": 0.7},
    ),
    "5x5": _weights_for(
        HITTER_STAT_DEFINITIONS,
        {"R": 1.6, "HR": 1.7, "RBI": 1.7, "SB": 1.6, "AVG": 1.7, "OBP": 0.2, "SLG": 0.2, "OPS": 0.2, "wOBA": 0.2, "BB%": 0.1, "K%": 0.1},
    ),
    "Points": _weights_for(
        HITTER_STAT_DEFINITIONS,
        {"HR": 2.1, "RBI": 1.8, "BB%": 1.4, "K%": 0.2, "SB": 0.6},
    ),
}

PITCHER_PRESETS: dict[str, dict[str, float]] = {
    "Balanced": _weights_for(PITCHER_STAT_DEFINITIONS),
    "Pitching": _weights_for(
        PITCHER_STAT_DEFINITIONS,
        {"ERA": 2.2, "WHIP": 2.0, "K/9": 1.8, "BB/9": 1.6, "QS": 1.4},
    ),
    "5x5": _weights_for(
        PITCHER_STAT_DEFINITIONS,
        {"W": 1.8, "SV": 1.8, "K/9": 1.6, "ERA": 1.8, "WHIP": 1.8, "HLD": 0.2, "QS": 0.2, "K-BB%": 0.2, "GB%": 0.2},
    ),
    "Points": _weights_for(
        PITCHER_STAT_DEFINITIONS,
        {"K/9": 2.0, "K-BB%": 1.8, "QS": 1.5, "ERA": 1.2, "WHIP": 1.2, "SV": 0.9, "HLD": 0.8},
    ),
}

DEFAULT_NORMALIZATION_OPTIONS = ("zscore", "minmax")


def default_weights_for_player_type(player_type: str) -> dict[str, float]:
    if player_type == "hitters":
        return HITTER_PRESETS["Balanced"].copy()
    if player_type == "pitchers":
        return PITCHER_PRESETS["Balanced"].copy()

    weights = HITTER_PRESETS["Balanced"].copy()
    weights.update(PITCHER_PRESETS["Balanced"])
    return weights

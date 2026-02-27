from app.schemas.stats_schema import StatDescriptor, StatsSchemaResponse
from app.services.presets import (
    ALL_STAT_DEFINITIONS,
    DEFAULT_NORMALIZATION_OPTIONS,
    HITTER_PRESETS,
    PITCHER_PRESETS,
)


def get_stats_schema() -> StatsSchemaResponse:
    stats = [
        StatDescriptor(
            key=definition.key,
            label=definition.label,
            playerType=definition.player_type,
            inverse=definition.inverse,
            defaultWeight=definition.default_weight,
        )
        for definition in ALL_STAT_DEFINITIONS
    ]

    presets: dict[str, dict[str, dict[str, float]]] = {
        "hitters": HITTER_PRESETS,
        "pitchers": PITCHER_PRESETS,
    }

    return StatsSchemaResponse(
        normalizationOptions=list(DEFAULT_NORMALIZATION_OPTIONS),
        presets=presets,
        stats=stats,
    )

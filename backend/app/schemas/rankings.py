from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RankingFilters(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    positions: list[str] = Field(default_factory=list)
    teams: list[str] = Field(default_factory=list)
    min_pa: float | None = Field(default=None, alias="minPA")
    min_ip: float | None = Field(default=None, alias="minIP")


class RankingRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    player_type: Literal["hitters", "pitchers", "both"] = Field(alias="playerType")
    season: int = Field(ge=2000, le=2100)
    time_window: Literal["season", "last30", "last14"] = Field(alias="timeWindow")
    filters: RankingFilters = Field(default_factory=RankingFilters)
    normalization: Literal["zscore", "minmax"] = "zscore"
    weights: dict[str, float] = Field(default_factory=dict)


class RankedPlayerResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    rank: int
    player_id: int = Field(alias="playerId")
    name: str
    team: str
    positions: list[str]
    composite_score: float = Field(alias="compositeScore")
    stats: dict[str, float | None]
    normalized: dict[str, float]
    contributions: dict[str, float]
    missing_stats: list[str] = Field(alias="missingStats")


class RankingResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    generated_at: datetime = Field(alias="generatedAt")
    player_type: Literal["hitters", "pitchers", "both"] = Field(alias="playerType")
    season: int
    time_window: Literal["season", "last30", "last14"] = Field(alias="timeWindow")
    count: int
    results: list[RankedPlayerResult]

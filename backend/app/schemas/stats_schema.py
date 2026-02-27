from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StatDescriptor(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    key: str
    label: str
    player_type: str = Field(alias="playerType")
    inverse: bool
    default_weight: float = Field(alias="defaultWeight")


class StatsSchemaResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    normalization_options: list[str] = Field(alias="normalizationOptions")
    presets: dict[str, dict[str, dict[str, float]]]
    stats: list[StatDescriptor]

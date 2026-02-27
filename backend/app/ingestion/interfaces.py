from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class RawPlayerRecord:
    mlb_player_id: int
    name: str
    team: str
    positions: list[str]
    bats: str | None
    throws: str | None
    player_type: str
    season: int
    time_window: str
    stats: dict[str, float | None]


class CoreStatsSource(Protocol):
    def fetch_player_stats(self, season: int, time_window: str) -> list[RawPlayerRecord]: ...


class SupplementalStatsSource(Protocol):
    def fetch_supplemental(
        self,
        season: int,
        time_window: str,
        core_records: list[RawPlayerRecord] | None = None,
    ) -> dict[int, dict[str, float | None]]: ...

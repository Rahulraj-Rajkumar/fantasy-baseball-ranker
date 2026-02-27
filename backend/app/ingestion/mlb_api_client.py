from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings
from app.ingestion.interfaces import CoreStatsSource, RawPlayerRecord

LOGGER = logging.getLogger(__name__)

MLB_API_BASE_URL = "https://statsapi.mlb.com/api/v1"

WINDOW_DAYS: dict[str, int] = {
    "last30": 30,
    "last14": 14,
}

POSITION_MAP: dict[str, str] = {
    "LF": "OF",
    "CF": "OF",
    "RF": "OF",
}


@dataclass(frozen=True)
class PlayerProfile:
    bats: str | None
    throws: str | None
    position_abbr: str | None


class MLBStatsApiClient(CoreStatsSource):
    """
    Core MLB datasource module.

    Live MLB Stats API is used by default. Fixture fallback is retained for local
    resiliency when upstream calls fail.
    """

    def __init__(self, fixture_path: str | None = None) -> None:
        settings = get_settings()
        self.use_live_api = settings.mlb_use_live_api
        self.fixture_path = self._resolve_fixture_path(fixture_path)

    @staticmethod
    def _resolve_fixture_path(fixture_path: str | None) -> Path:
        if fixture_path is None:
            return Path(__file__).resolve().parent / "fixtures" / "mlb_sample_stats.json"

        candidate = Path(fixture_path)
        if candidate.is_absolute() or candidate.exists():
            return candidate

        backend_root = Path(__file__).resolve().parents[2]
        rooted_candidate = backend_root / fixture_path
        if rooted_candidate.exists():
            return rooted_candidate

        return Path(__file__).resolve().parent / "fixtures" / candidate.name

    @lru_cache(maxsize=1)
    def _load_fixture(self) -> list[dict]:
        raw = self.fixture_path.read_text(encoding="utf-8")
        return list(json.loads(raw))

    @staticmethod
    def _parse_float(value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)

        text = str(value).strip()
        if not text:
            return None

        # MLB values frequently use strings like ".287".
        if text.startswith("."):
            text = f"0{text}"

        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _parse_ip(value: Any) -> float | None:
        if value is None:
            return None

        text = str(value).strip()
        if not text:
            return None

        if "." not in text:
            try:
                return float(text)
            except ValueError:
                return None

        whole_text, fraction_text = text.split(".", 1)
        try:
            whole = int(whole_text)
            outs = int(fraction_text)
        except ValueError:
            return None

        if outs not in {0, 1, 2}:
            return None

        return whole + outs / 3.0

    @staticmethod
    def _normalize_position(position: str | None) -> str:
        if not position:
            return "UTIL"

        normalized = position.strip().upper()
        return POSITION_MAP.get(normalized, normalized)

    @staticmethod
    def _safe_team_abbreviation(split: dict[str, Any], team_map: dict[int, str]) -> str:
        team = split.get("team") or {}
        team_id = team.get("id")
        if isinstance(team_id, int) and team_id in team_map:
            return team_map[team_id]

        name = str(team.get("name") or "").strip()
        if not name:
            return "UNK"

        return name[:3].upper()

    @lru_cache(maxsize=8)
    def _team_map(self, season: int) -> dict[int, str]:
        with httpx.Client(base_url=MLB_API_BASE_URL, timeout=30.0) as client:
            response = client.get("/teams", params={"sportId": 1, "season": season})
            response.raise_for_status()
            payload = response.json()

        result: dict[int, str] = {}
        for team in payload.get("teams", []):
            team_id = team.get("id")
            if not isinstance(team_id, int):
                continue

            abbreviation = team.get("abbreviation") or team.get("fileCode") or "UNK"
            result[team_id] = str(abbreviation).upper()

        return result

    @lru_cache(maxsize=8)
    def _season_bounds(self, season: int) -> tuple[date, date] | None:
        with httpx.Client(base_url=MLB_API_BASE_URL, timeout=30.0) as client:
            response = client.get(
                "/schedule",
                params={
                    "sportId": 1,
                    "gameType": "R",
                    "season": season,
                    "fields": "dates,date",
                },
            )
            response.raise_for_status()
            payload = response.json()

        raw_dates = [item.get("date") for item in payload.get("dates", []) if item.get("date")]
        if not raw_dates:
            return None

        parsed = [date.fromisoformat(raw) for raw in raw_dates]
        return min(parsed), max(parsed)

    def _window_date_range(self, season: int, time_window: str) -> tuple[date, date] | None:
        days = WINDOW_DAYS.get(time_window)
        if days is None:
            return None

        bounds = self._season_bounds(season)
        if bounds is None:
            return None

        season_start, season_end = bounds
        today = datetime.now(UTC).date()

        if season > today.year:
            return None

        effective_end = min(today, season_end) if season == today.year else season_end
        if effective_end < season_start:
            return None

        effective_start = max(season_start, effective_end - timedelta(days=days - 1))
        return effective_start, effective_end

    def _fetch_stats_splits(
        self,
        *,
        season: int,
        group: str,
        time_window: str,
        advanced: bool,
    ) -> list[dict[str, Any]]:
        if time_window == "season":
            stat_type = "seasonAdvanced" if advanced else "season"
            date_range: tuple[date, date] | None = None
        else:
            stat_type = "byDateRangeAdvanced" if advanced else "byDateRange"
            date_range = self._window_date_range(season, time_window)
            if date_range is None:
                return []

        splits: list[dict[str, Any]] = []
        offset = 0
        limit = 1000

        with httpx.Client(base_url=MLB_API_BASE_URL, timeout=30.0) as client:
            while True:
                params: dict[str, Any] = {
                    "stats": stat_type,
                    "group": group,
                    "sportIds": 1,
                    "season": season,
                    "gameType": "R",
                    "playerPool": "ALL",
                    "limit": limit,
                    "offset": offset,
                }

                if date_range is not None:
                    start_date, end_date = date_range
                    params["startDate"] = start_date.isoformat()
                    params["endDate"] = end_date.isoformat()

                response = client.get("/stats", params=params)
                response.raise_for_status()
                payload = response.json()

                stats_entries = payload.get("stats", [])
                if not stats_entries:
                    break

                chunk = stats_entries[0].get("splits", [])
                if not chunk:
                    break

                splits.extend(chunk)

                total = int(stats_entries[0].get("totalSplits") or 0)
                if len(splits) >= total:
                    break

                offset += limit

        return splits

    def _fetch_player_profiles(self, player_ids: list[int]) -> dict[int, PlayerProfile]:
        if not player_ids:
            return {}

        profiles: dict[int, PlayerProfile] = {}
        chunk_size = 100

        with httpx.Client(base_url=MLB_API_BASE_URL, timeout=30.0) as client:
            for start in range(0, len(player_ids), chunk_size):
                batch = player_ids[start : start + chunk_size]
                params = {"personIds": ",".join(str(player_id) for player_id in batch)}
                response = client.get("/people", params=params)
                response.raise_for_status()
                payload = response.json()

                for person in payload.get("people", []):
                    person_id = person.get("id")
                    if not isinstance(person_id, int):
                        continue

                    bat_side = (person.get("batSide") or {}).get("code")
                    pitch_hand = (person.get("pitchHand") or {}).get("code")
                    position_abbr = (person.get("primaryPosition") or {}).get("abbreviation")

                    profiles[person_id] = PlayerProfile(
                        bats=str(bat_side).upper() if bat_side else None,
                        throws=str(pitch_hand).upper() if pitch_hand else None,
                        position_abbr=str(position_abbr).upper() if position_abbr else None,
                    )

        return profiles

    @staticmethod
    def _infer_pitcher_position(stat: dict[str, Any]) -> str:
        games_started = MLBStatsApiClient._parse_float(stat.get("gamesStarted")) or 0.0
        games_played = MLBStatsApiClient._parse_float(stat.get("gamesPlayed")) or 0.0

        if games_started > 0 and (games_played == 0 or games_started / max(games_played, 1.0) >= 0.4):
            return "SP"
        return "RP"

    def _build_hitter_records(
        self,
        *,
        season: int,
        time_window: str,
        team_map: dict[int, str],
        profiles: dict[int, PlayerProfile],
        basic_splits: list[dict[str, Any]],
        advanced_splits: list[dict[str, Any]],
    ) -> list[RawPlayerRecord]:
        advanced_by_id = {
            split.get("player", {}).get("id"): split for split in advanced_splits if split.get("player", {}).get("id")
        }

        records: list[RawPlayerRecord] = []
        for split in basic_splits:
            player = split.get("player") or {}
            player_id = player.get("id")
            if not isinstance(player_id, int):
                continue

            stat = split.get("stat") or {}
            pa = self._parse_float(stat.get("plateAppearances"))
            if pa is None or pa <= 0:
                continue

            adv_stat = (advanced_by_id.get(player_id) or {}).get("stat") or {}
            profile = profiles.get(player_id)

            walks_per_pa = self._parse_float(adv_stat.get("walksPerPlateAppearance"))
            strikeouts_per_pa = self._parse_float(adv_stat.get("strikeoutsPerPlateAppearance"))

            bb_pct = walks_per_pa * 100.0 if walks_per_pa is not None else None
            k_pct = strikeouts_per_pa * 100.0 if strikeouts_per_pa is not None else None

            if bb_pct is None:
                bb = self._parse_float(stat.get("baseOnBalls"))
                if bb is not None and pa > 0:
                    bb_pct = bb / pa * 100.0

            if k_pct is None:
                so = self._parse_float(stat.get("strikeOuts"))
                if so is not None and pa > 0:
                    k_pct = so / pa * 100.0

            split_position = ((split.get("position") or {}).get("abbreviation") or "").upper()
            position = self._normalize_position(split_position or (profile.position_abbr if profile else None))

            records.append(
                RawPlayerRecord(
                    mlb_player_id=player_id,
                    name=str(player.get("fullName") or "Unknown").strip(),
                    team=self._safe_team_abbreviation(split, team_map),
                    positions=[position],
                    bats=profile.bats if profile else None,
                    throws=profile.throws if profile else None,
                    player_type="hitters",
                    season=season,
                    time_window=time_window,
                    stats={
                        "r": self._parse_float(stat.get("runs")),
                        "hr": self._parse_float(stat.get("homeRuns")),
                        "rbi": self._parse_float(stat.get("rbi")),
                        "sb": self._parse_float(stat.get("stolenBases")),
                        "avg": self._parse_float(stat.get("avg")),
                        "obp": self._parse_float(stat.get("obp")),
                        "slg": self._parse_float(stat.get("slg")),
                        "ops": self._parse_float(stat.get("ops")),
                        "woba": None,
                        "bb_pct": bb_pct,
                        "k_pct": k_pct,
                        "pa": pa,
                    },
                )
            )

        return records

    def _build_pitcher_records(
        self,
        *,
        season: int,
        time_window: str,
        team_map: dict[int, str],
        profiles: dict[int, PlayerProfile],
        basic_splits: list[dict[str, Any]],
        advanced_splits: list[dict[str, Any]],
    ) -> list[RawPlayerRecord]:
        advanced_by_id = {
            split.get("player", {}).get("id"): split for split in advanced_splits if split.get("player", {}).get("id")
        }

        records: list[RawPlayerRecord] = []
        for split in basic_splits:
            player = split.get("player") or {}
            player_id = player.get("id")
            if not isinstance(player_id, int):
                continue

            stat = split.get("stat") or {}
            ip = self._parse_ip(stat.get("inningsPitched"))
            if ip is None or ip <= 0:
                continue

            adv_stat = (advanced_by_id.get(player_id) or {}).get("stat") or {}
            profile = profiles.get(player_id)

            kbb_rate = self._parse_float(adv_stat.get("strikeoutsMinusWalksPercentage"))
            kbb_pct = kbb_rate * 100.0 if kbb_rate is not None else None

            records.append(
                RawPlayerRecord(
                    mlb_player_id=player_id,
                    name=str(player.get("fullName") or "Unknown").strip(),
                    team=self._safe_team_abbreviation(split, team_map),
                    positions=[self._infer_pitcher_position(stat)],
                    bats=profile.bats if profile else None,
                    throws=profile.throws if profile else None,
                    player_type="pitchers",
                    season=season,
                    time_window=time_window,
                    stats={
                        "w": self._parse_float(stat.get("wins")),
                        "sv": self._parse_float(stat.get("saves")),
                        "hld": self._parse_float(stat.get("holds")),
                        "qs": self._parse_float(adv_stat.get("qualityStarts")),
                        "k9": self._parse_float(stat.get("strikeoutsPer9Inn")),
                        "bb9": self._parse_float(stat.get("walksPer9Inn")),
                        "era": self._parse_float(stat.get("era")),
                        "whip": self._parse_float(stat.get("whip")),
                        "kbb_pct": kbb_pct,
                        "gb_pct": None,
                        "ip": ip,
                    },
                )
            )

        return records

    def _fetch_live_player_stats(self, season: int, time_window: str) -> list[RawPlayerRecord]:
        team_map = self._team_map(season)

        hitting_basic = self._fetch_stats_splits(
            season=season,
            group="hitting",
            time_window=time_window,
            advanced=False,
        )
        hitting_advanced = self._fetch_stats_splits(
            season=season,
            group="hitting",
            time_window=time_window,
            advanced=True,
        )
        pitching_basic = self._fetch_stats_splits(
            season=season,
            group="pitching",
            time_window=time_window,
            advanced=False,
        )
        pitching_advanced = self._fetch_stats_splits(
            season=season,
            group="pitching",
            time_window=time_window,
            advanced=True,
        )

        player_ids = sorted(
            {
                split.get("player", {}).get("id")
                for split in [*hitting_basic, *pitching_basic]
                if isinstance(split.get("player", {}).get("id"), int)
            }
        )
        profiles = self._fetch_player_profiles(player_ids)

        hitters = self._build_hitter_records(
            season=season,
            time_window=time_window,
            team_map=team_map,
            profiles=profiles,
            basic_splits=hitting_basic,
            advanced_splits=hitting_advanced,
        )
        pitchers = self._build_pitcher_records(
            season=season,
            time_window=time_window,
            team_map=team_map,
            profiles=profiles,
            basic_splits=pitching_basic,
            advanced_splits=pitching_advanced,
        )

        return [*hitters, *pitchers]

    def _fetch_fixture_player_stats(self, season: int, time_window: str) -> list[RawPlayerRecord]:
        rows = [
            row
            for row in self._load_fixture()
            if row["season"] == season and row["time_window"] == time_window
        ]

        return [
            RawPlayerRecord(
                mlb_player_id=int(row["mlb_player_id"]),
                name=str(row["name"]),
                team=str(row["team"]),
                positions=list(row.get("positions", [])),
                bats=row.get("bats"),
                throws=row.get("throws"),
                player_type=str(row["player_type"]),
                season=int(row["season"]),
                time_window=str(row["time_window"]),
                stats={key: value for key, value in row.get("stats", {}).items()},
            )
            for row in rows
        ]

    def fetch_player_stats(self, season: int, time_window: str) -> list[RawPlayerRecord]:
        if self.use_live_api:
            try:
                live_records = self._fetch_live_player_stats(season=season, time_window=time_window)
                if live_records:
                    return live_records
                LOGGER.warning(
                    "MLB live fetch returned no records for season=%s window=%s. Falling back to fixture.",
                    season,
                    time_window,
                )
            except Exception:
                LOGGER.exception(
                    "MLB live fetch failed for season=%s window=%s. Falling back to fixture.",
                    season,
                    time_window,
                )

        return self._fetch_fixture_player_stats(season=season, time_window=time_window)

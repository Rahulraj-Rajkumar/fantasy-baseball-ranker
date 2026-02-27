from __future__ import annotations

import logging
import re
import threading
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, Tag

from app.core.config import get_settings
from app.ingestion.interfaces import RawPlayerRecord, SupplementalStatsSource

LOGGER = logging.getLogger(__name__)

BREF_BASE_URL = "https://www.baseball-reference.com"


class BaseballReferenceScraper(SupplementalStatsSource):
    """
    Supplemental Baseball Reference module.

    Live scrape is used for season-level supplemental stats when enabled. The local
    HTML fixture is retained as a fallback to keep ingestion resilient.
    """

    def __init__(self, fixture_path: str | None = None, min_interval_seconds: float = 0.7) -> None:
        settings = get_settings()
        self.fixture_path = self._resolve_fixture_path(fixture_path or settings.bref_fixture_path)
        self.use_live_scrape = settings.bref_use_live_scrape
        self.min_interval_seconds = min_interval_seconds
        self._lock = threading.Lock()
        self._last_call_ts = 0.0

    @staticmethod
    def _resolve_fixture_path(fixture_path: str) -> Path:
        candidate = Path(fixture_path)
        if candidate.is_absolute() or candidate.exists():
            return candidate

        backend_root = Path(__file__).resolve().parents[2]
        rooted_candidate = backend_root / fixture_path
        if rooted_candidate.exists():
            return rooted_candidate

        return Path(__file__).resolve().parent / "fixtures" / candidate.name

    def _rate_limit(self) -> None:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_call_ts
            if elapsed < self.min_interval_seconds:
                time.sleep(self.min_interval_seconds - elapsed)
            self._last_call_ts = time.monotonic()

    @staticmethod
    def _to_float(text: str | None) -> float | None:
        if text is None:
            return None

        value = text.strip().replace(",", "")
        if not value:
            return None

        # Percent signs in BR tables represent percentage points.
        value = value.replace("%", "")
        if value.startswith("."):
            value = f"0{value}"

        try:
            return float(value)
        except ValueError:
            return None

    @staticmethod
    def _normalize_name(name: str) -> str:
        ascii_name = (
            unicodedata.normalize("NFKD", name)
            .encode("ascii", "ignore")
            .decode("ascii")
            .lower()
        )
        return re.sub(r"[^a-z0-9]+", "", ascii_name)

    @staticmethod
    def _row_text(row: Tag, data_stat: str) -> str:
        cell = row.find("td", {"data-stat": data_stat})
        if cell is None:
            return ""
        return cell.get_text(" ", strip=True)

    @staticmethod
    def _is_data_row(row: Tag) -> bool:
        classes = set(row.get("class", []))
        if "thead" in classes or "partial_table" in classes:
            return False

        player_cell = row.find("td", {"data-stat": "name_display"})
        if player_cell is None:
            return False

        return bool(player_cell.get_text(strip=True))

    @staticmethod
    def _player_index(core_records: list[RawPlayerRecord] | None) -> dict[str, list[tuple[int, str]]]:
        index: dict[str, list[tuple[int, str]]] = {}
        if not core_records:
            return index

        seen: set[tuple[int, str]] = set()
        for record in core_records:
            key = (record.mlb_player_id, record.team)
            if key in seen:
                continue
            seen.add(key)

            normalized = BaseballReferenceScraper._normalize_name(record.name)
            index.setdefault(normalized, []).append((record.mlb_player_id, record.team.upper()))

        return index

    @staticmethod
    def _resolve_player_id(
        *,
        name: str,
        team: str,
        player_index: dict[str, list[tuple[int, str]]],
    ) -> int | None:
        normalized = BaseballReferenceScraper._normalize_name(name)
        candidates = player_index.get(normalized, [])
        if not candidates:
            return None

        if len(candidates) == 1:
            return candidates[0][0]

        team_upper = team.upper()
        if team_upper and team_upper not in {"2TM", "TOT", "MLB"}:
            for candidate_id, candidate_team in candidates:
                if candidate_team == team_upper:
                    return candidate_id

        return None

    def _load_html(self, path: Path) -> BeautifulSoup:
        return BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")

    def _fetch_live_html(self, url_path: str) -> BeautifulSoup:
        self._rate_limit()
        with httpx.Client(base_url=BREF_BASE_URL, timeout=30.0, follow_redirects=True) as client:
            response = client.get(
                url_path,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36"
                    ),
                    "Accept": (
                        "text/html,application/xhtml+xml,application/xml;q=0.9,"
                        "image/avif,image/webp,*/*;q=0.8"
                    ),
                    "Accept-Language": "en-US,en;q=0.9",
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                    "Referer": "https://www.baseball-reference.com/",
                },
            )
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")

    @lru_cache(maxsize=12)
    def _parse_fixture(self, path: str) -> dict[int, dict[str, float | None]]:
        soup = self._load_html(Path(path))
        table = soup.find("table", {"id": "supplemental-stats"})
        if table is None:
            return {}

        body = table.find("tbody")
        if body is None:
            return {}

        supplemental: dict[int, dict[str, float | None]] = {}
        for row in body.find_all("tr"):
            cells = [cell.get_text(strip=True) for cell in row.find_all("td")]
            if len(cells) < 7:
                continue

            player_id_text = cells[0]
            if not player_id_text.isdigit():
                continue

            player_id = int(player_id_text)
            supplemental[player_id] = {
                "woba": self._to_float(cells[1]),
                "xwoba": self._to_float(cells[2]),
                "barrel_pct": self._to_float(cells[3]),
                "launch_angle_tendency": self._to_float(cells[4]),
                "kbb_pct": self._to_float(cells[5]),
                "gb_pct": self._to_float(cells[6]),
            }

        return supplemental

    def _parse_live_supplemental(
        self,
        *,
        season: int,
        core_records: list[RawPlayerRecord],
    ) -> dict[int, dict[str, float | None]]:
        player_index = self._player_index(core_records)
        if not player_index:
            return {}

        batting_soup = self._fetch_live_html(f"/leagues/majors/{season}-advanced-batting.shtml")
        pitching_soup = self._fetch_live_html(f"/leagues/majors/{season}-advanced-pitching.shtml")

        supplemental: dict[int, dict[str, float | None]] = {}

        batting_table = batting_soup.find("table", {"id": "players_advanced_batting"})
        if batting_table is not None:
            body = batting_table.find("tbody")
            if body is not None:
                for row in body.find_all("tr"):
                    if not self._is_data_row(row):
                        continue

                    name = self._row_text(row, "name_display")
                    team = self._row_text(row, "team_name_abbr")
                    player_id = self._resolve_player_id(name=name, team=team, player_index=player_index)
                    if player_id is None:
                        continue

                    woba = self._to_float(self._row_text(row, "b_roba"))
                    hard_hit_pct = self._to_float(self._row_text(row, "b_hard_hit_perc"))

                    current = supplemental.setdefault(player_id, {})
                    if woba is not None:
                        current["woba"] = woba
                    if hard_hit_pct is not None:
                        # Barrel% is not directly in this BR table; HardHit% is used as a
                        # supplemental proxy in v1 and surfaced as optional.
                        current["barrel_pct"] = hard_hit_pct

        pitching_table = pitching_soup.find("table", {"id": "players_advanced_pitching"})
        if pitching_table is not None:
            body = pitching_table.find("tbody")
            if body is not None:
                for row in body.find_all("tr"):
                    if not self._is_data_row(row):
                        continue

                    name = self._row_text(row, "name_display")
                    team = self._row_text(row, "team_name_abbr")
                    player_id = self._resolve_player_id(name=name, team=team, player_index=player_index)
                    if player_id is None:
                        continue

                    gb_pct = self._to_float(self._row_text(row, "p_gb_perc"))
                    k_pct = self._to_float(self._row_text(row, "p_strikeout_perc"))
                    bb_pct = self._to_float(self._row_text(row, "p_base_on_balls_perc"))

                    current = supplemental.setdefault(player_id, {})
                    if gb_pct is not None:
                        current["gb_pct"] = gb_pct
                    if k_pct is not None and bb_pct is not None:
                        current["kbb_pct"] = k_pct - bb_pct

        return supplemental

    def fetch_supplemental(
        self,
        season: int,
        time_window: str,
        core_records: list[RawPlayerRecord] | None = None,
    ) -> dict[int, dict[str, float | None]]:
        # Baseball Reference seasonal tables are season aggregates; keep non-season windows
        # empty to avoid introducing inaccurate split-level supplementals.
        if time_window != "season":
            return {}

        if self.use_live_scrape and core_records:
            try:
                live = self._parse_live_supplemental(season=season, core_records=core_records)
                if live:
                    return live
                LOGGER.warning(
                    "Baseball Reference live scrape returned no mapped rows for season=%s. Falling back to fixture.",
                    season,
                )
            except Exception:
                LOGGER.exception(
                    "Baseball Reference live scrape failed for season=%s. Falling back to fixture.",
                    season,
                )

        return self._parse_fixture(str(self.fixture_path)).copy()

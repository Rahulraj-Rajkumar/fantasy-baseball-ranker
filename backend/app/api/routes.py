from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.ingestion.refresh_job import run_refresh_now
from app.schemas.health import HealthResponse
from app.schemas.rankings import RankingRequest, RankingResponse
from app.schemas.stats_schema import StatsSchemaResponse
from app.services.ranking import generate_rankings
from app.services.stats_schema_service import get_stats_schema

router = APIRouter()


class RefreshResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    generated_at: datetime = Field(alias="generatedAt")
    season: int
    players: int
    stat_rows: int = Field(alias="statRows")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/api/stats/schema", response_model=StatsSchemaResponse)
def stats_schema() -> StatsSchemaResponse:
    return get_stats_schema()


@router.post("/api/rankings", response_model=RankingResponse)
def rankings(request: RankingRequest) -> RankingResponse:
    return generate_rankings(request)


@router.post("/api/admin/refresh", response_model=RefreshResponse)
def refresh() -> RefreshResponse:
    settings = get_settings()
    if not settings.enable_admin_refresh:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Admin refresh endpoint is disabled.",
        )

    summary = run_refresh_now()
    return RefreshResponse(
        generatedAt=datetime.now(UTC),
        season=summary.get("season", 0),
        players=summary.get("players", 0),
        statRows=summary.get("stat_rows", 0),
    )

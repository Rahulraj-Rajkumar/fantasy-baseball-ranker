from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Fantasy Baseball Rankings"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

    database_url: str = Field(
        default="postgresql+psycopg://fantasy:fantasy@db:5432/fantasy_rankings",
        alias="DATABASE_URL",
    )

    enable_admin_refresh: bool = Field(default=True, alias="ENABLE_ADMIN_REFRESH")
    enable_scheduler: bool = Field(default=True, alias="ENABLE_SCHEDULER")
    scheduler_hour_utc: int = Field(default=9, alias="SCHEDULER_HOUR_UTC")
    scheduler_minute_utc: int = Field(default=0, alias="SCHEDULER_MINUTE_UTC")

    cors_origins: str = Field(default="http://localhost:5173", alias="CORS_ORIGINS")

    mlb_use_live_api: bool = Field(default=True, alias="MLB_USE_LIVE_API")
    bref_use_live_scrape: bool = Field(default=True, alias="BREF_USE_LIVE_SCRAPE")
    bref_fixture_path: str = Field(
        default="app/ingestion/fixtures/bref_sample.html",
        alias="BREF_FIXTURE_PATH",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

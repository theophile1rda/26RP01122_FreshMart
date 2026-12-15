from functools import lru_cache
import secrets
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "FreshMart Supermarket Management System"
    app_version: str = "1.1.0"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://freshmart:freshmart@localhost:5432/freshmart"
    cors_origins: str = "http://localhost:5173,http://localhost:8080,http://localhost:8088,http://localhost:3000"
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    token_ttl_minutes: int = 480
    loyalty_earn_rate_rwf: int = 1000
    loyalty_point_value_rwf: int = 50

    model_config = SettingsConfigDict(env_prefix="FRESHMART_", env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

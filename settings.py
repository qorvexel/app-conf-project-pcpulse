"""Настройки приложения из окружения и локального .env."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["dev", "prod"] = "dev"
    database_url: str = Field(min_length=1)
    db_connect_timeout: int = 3


settings = Settings()

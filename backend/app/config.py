from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    photos_dir: Path = Path("../photos")
    data_dir: Path = Path("../data")
    static_dir: Path = Path("../frontend/dist")


@lru_cache
def get_settings() -> Settings:
    return Settings()

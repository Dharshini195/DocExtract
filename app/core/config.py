from pydantic_settings import BaseSettings,SettingsConfigDict
from pydantic import Field
from functools import lru_cache


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    app_name : str = "DocExtract"
    debug : bool = False
    max_repair_attempts : int = 2

    api_prefix : str = "/api/"

    google_api_key : str = Field(..., repr=False)
    primary_model : str = "gemini-2.5-flash"


@lru_cache
def get_settings():
    return Settings()

settings = get_settings()
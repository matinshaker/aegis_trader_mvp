from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Aegis Trader API"
    app_env: str = "development"
    app_debug: bool = True
    database_url: str
    redis_url: str
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

@lru_cache
def get_settings():
    return Settings()

settings = get_settings()

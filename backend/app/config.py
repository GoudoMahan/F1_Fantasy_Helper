from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_PATH = Path(__file__).parents[1] / "data" / "f1_fantasy.db"
DEFAULT_DATABASE_URL = f"sqlite+pysqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="F1FH_", env_file=".env", extra="ignore")

    app_name: str = "F1 Fantasy Helper"
    host: str = "127.0.0.1"
    api_port: int = 8000
    web_port: int = 5173
    database_url: str = DEFAULT_DATABASE_URL


settings = Settings()

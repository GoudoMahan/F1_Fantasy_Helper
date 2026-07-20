from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="F1FH_", env_file=".env", extra="ignore")

    app_name: str = "F1 Fantasy Helper"
    host: str = "127.0.0.1"
    api_port: int = 8000
    web_port: int = 5173


settings = Settings()


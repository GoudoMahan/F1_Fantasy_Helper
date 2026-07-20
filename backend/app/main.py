from pathlib import Path
from typing import Literal

from fastapi import FastAPI, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session, sessionmaker

from app.api.ingestion import build_ingestion_router
from app.config import settings
from app.db import SessionFactory

IMPORT_ROOT = Path(__file__).parents[1] / "imports"


class HealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: Literal["ok"]


def create_app(
    *,
    session_factory: sessionmaker[Session] = SessionFactory,
    import_root: Path = IMPORT_ROOT,
) -> FastAPI:
    application = FastAPI(title=settings.app_name)
    application.include_router(build_ingestion_router(session_factory, import_root))

    @application.get(
        "/api/health",
        response_model=HealthResponse,
        status_code=status.HTTP_200_OK,
    )
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return application


app = create_app()

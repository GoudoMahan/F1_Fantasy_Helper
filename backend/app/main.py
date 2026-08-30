from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session, sessionmaker

from app.api.assets import build_assets_router
from app.api.events import build_events_router
from app.api.forecasts import build_forecasts_router
from app.api.ingestion import build_ingestion_router
from app.api.meta import build_meta_router
from app.api.personal_teams import build_personal_teams_router
from app.api.recommendations import build_recommendations_router
from app.api.rules import build_rules_router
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
    clock: Callable[[], datetime] | None = None,
) -> FastAPI:
    application = FastAPI(title=settings.app_name)
    application.include_router(
        build_ingestion_router(session_factory, import_root, clock or _utc_now)
    )
    application.include_router(build_assets_router(session_factory, clock or _utc_now))
    application.include_router(build_meta_router(session_factory, clock or _utc_now))
    application.include_router(build_events_router(session_factory, clock or _utc_now))
    application.include_router(build_forecasts_router(session_factory, clock or _utc_now))
    application.include_router(build_recommendations_router(session_factory, clock or _utc_now))
    application.include_router(build_personal_teams_router(session_factory, clock or _utc_now))
    application.include_router(build_rules_router())

    @application.get(
        "/api/health",
        response_model=HealthResponse,
        status_code=status.HTTP_200_OK,
    )
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    return application


def _utc_now() -> datetime:
    return datetime.now(UTC)


app = create_app()

from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import SeasonStatusSchema, season_status_schema
from app.services.season import SeasonQueryService


def build_meta_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/meta", tags=["meta"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.get("/status", response_model=SeasonStatusSchema, status_code=status.HTTP_200_OK)
    def meta_status(
        session: Annotated[Session, Depends(get_session)],
        season: Annotated[int, Query(ge=2023, le=2100)] = 2026,
    ) -> SeasonStatusSchema:
        value = SeasonQueryService(session, clock).status(season)
        return season_status_schema(value)

    return router

from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import EventCollectionSchema, event_collection_schema
from app.services.season import SeasonQueryService


def build_events_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/events", tags=["events"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.get("", response_model=EventCollectionSchema, status_code=status.HTTP_200_OK)
    def list_events(
        session: Annotated[Session, Depends(get_session)],
        season: Annotated[int, Query(ge=2023, le=2100)] = 2026,
    ) -> EventCollectionSchema:
        value = SeasonQueryService(session, clock).events(season)
        return event_collection_schema(value)

    return router

import logging
from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.season_run_schemas import (
    SUPPORTED_SEASON,
    SeasonRunPageSchema,
    SeasonRunRequest,
    SeasonRunSchema,
)
from app.persistence.models import Season
from app.persistence.season_run_models import SeasonRunRecord
from app.services.season_cycle import SeasonCycleConflict, SeasonCycleService

CycleFactory = Callable[[Session], SeasonCycleService]
logger = logging.getLogger(__name__)


def build_season_runs_router(
    session_factory: sessionmaker[Session], cycle_factory: CycleFactory
) -> APIRouter:
    router = APIRouter(prefix="/api/season-runs", tags=["season-runs"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.post("", response_model=SeasonRunSchema, status_code=status.HTTP_201_CREATED)
    def create_run(
        request: SeasonRunRequest, session: Annotated[Session, Depends(get_session)]
    ) -> SeasonRunSchema:
        _require_season(session, request.season)
        try:
            return _schema(session, cycle_factory(session).start(request.season, request.trigger))
        except SeasonCycleConflict as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Season run is active"
            ) from error
        except Exception as error:
            logger.exception("Season run creation failed")
            raise HTTPException(status_code=500, detail="Season run unavailable") from error

    @router.get("", response_model=SeasonRunPageSchema, status_code=status.HTTP_200_OK)
    def list_runs(
        session: Annotated[Session, Depends(get_session)],
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> SeasonRunPageSchema:
        records = session.scalars(
            select(SeasonRunRecord).order_by(SeasonRunRecord.id.desc()).limit(limit)
        ).all()
        total = session.scalar(select(func.count()).select_from(SeasonRunRecord)) or 0
        return SeasonRunPageSchema(
            items=tuple(_schema(session, record) for record in records), total=total
        )

    @router.get("/{run_id}", response_model=SeasonRunSchema, status_code=status.HTTP_200_OK)
    def get_run(run_id: int, session: Annotated[Session, Depends(get_session)]) -> SeasonRunSchema:
        return _schema(session, _require_run(session, run_id))

    @router.post("/{run_id}/retry", response_model=SeasonRunSchema, status_code=status.HTTP_200_OK)
    def retry_run(
        run_id: int, session: Annotated[Session, Depends(get_session)]
    ) -> SeasonRunSchema:
        run = _require_run(session, run_id)
        season = session.scalar(select(Season.year).where(Season.id == run.season_id))
        _require_season(session, season)
        try:
            return _schema(session, cycle_factory(session).retry(run_id))
        except SeasonCycleConflict as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Season run is active"
            ) from error
        except Exception as error:
            logger.exception("Season run retry failed")
            raise HTTPException(status_code=500, detail="Season run unavailable") from error

    return router


def _require_season(session: Session, season: int | None) -> None:
    if season != SUPPORTED_SEASON:
        raise HTTPException(status_code=422, detail="Season is unsupported")
    if session.scalar(select(Season.id).where(Season.year == season)) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Season is unavailable"
        )


def _require_run(session: Session, run_id: int) -> SeasonRunRecord:
    record = session.get(SeasonRunRecord, run_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Season run not found")
    return record


def _schema(session: Session, record: SeasonRunRecord) -> SeasonRunSchema:
    season = session.scalar(select(Season.year).where(Season.id == record.season_id))
    return SeasonRunSchema.model_validate(
        {
            "id": record.id,
            "season": season,
            "round_number": record.round_number,
            "status": record.status,
            "trigger": record.trigger,
            "started_at": record.started_at,
            "finished_at": record.finished_at,
            "error": record.error,
            "retry_count": record.retry_count,
            "next_retry_at": record.next_retry_at,
            "steps": tuple(record.steps),
        }
    )

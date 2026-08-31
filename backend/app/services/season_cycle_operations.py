from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.persistence.forecast_review_repositories import ForecastReviewRepository
from app.seed.import_2026 import load_event_calendar, load_manifest
from app.services.backtesting import BacktestQueryService
from app.services.forecast_generation import ForecastGenerationService
from app.services.ingestion import IngestionService, IngestionStatus
from app.services.official_results import OfficialResultsIngestionService
from app.services.score_breakdowns import ScoreBreakdownService
from app.services.season_cycle import CycleOperations, SeasonCycleService
from app.sources.base import SourceContext
from app.sources.fantasy_public import FantasyPublicAdapter
from app.sources.official_results import OfficialResultsAdapter


def due_rounds(clock: Callable[[], datetime]) -> tuple[int, ...]:
    return tuple(
        event.round_number for event in load_manifest().events if event.race_date < clock().date()
    )


def production_operations(
    session: Session,
    clock: Callable[[], datetime],
    fantasy: FantasyPublicAdapter | None = None,
    results: OfficialResultsAdapter | None = None,
) -> CycleOperations:
    return CycleOperations(
        fantasy_snapshot=lambda number: _refresh_fantasy(
            session, number, fantasy or FantasyPublicAdapter()
        ),
        official_results=lambda number: _refresh_results(
            session, number, results or OfficialResultsAdapter()
        ),
        score_breakdown=lambda number: ScoreBreakdownService(session).rebuild(2026, number),
        forecast_review=lambda _number: ForecastReviewRepository(session).review_completed(clock()),
        backtest_cache=lambda _number: BacktestQueryService(session, clock).run(
            ForecastStrategy.BALANCED
        ),
        next_forecasts=lambda _number: ForecastGenerationService(session, clock).generate(
            ForecastStrategy.BALANCED
        ),
    )


def production_cycle(session: Session, clock: Callable[[], datetime]) -> SeasonCycleService:
    return SeasonCycleService(
        session=session,
        clock=clock,
        planner=lambda: due_rounds(clock),
        operations=production_operations(session, clock),
        sleeper=lambda minutes: __import__("time").sleep(minutes * 60),
        notifier=lambda message: print(f"Season cycle failed: {message}"),
    )


def _refresh_fantasy(session: Session, round_number: int, adapter: FantasyPublicAdapter) -> None:
    event = next(item for item in load_manifest().events if item.round_number == round_number)
    result = IngestionService(session).refresh(
        adapter,
        SourceContext(
            season=2026,
            round_number=round_number,
            event_name=event.event_name,
            snapshot_phase=event.snapshot_phase,
        ),
    )
    if result.status is IngestionStatus.FETCH_FAILED:
        raise ConnectionError("fantasy source unavailable")
    if result.status is IngestionStatus.REJECTED:
        raise ValueError("fantasy snapshot validation failed")


def _refresh_results(session: Session, round_number: int, adapter: OfficialResultsAdapter) -> None:
    event = next(item for item in load_event_calendar().events if item.round_number == round_number)
    OfficialResultsIngestionService(session, adapter).refresh(event)

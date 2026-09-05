import time
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.persistence.forecast_review_repositories import ForecastReviewRepository
from app.persistence.models import Event, Season, SourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.services.backtesting import BacktestQueryService
from app.services.cycle_fantasy import refresh_cycle_fantasy
from app.services.cycle_planner import due_rounds as due_rounds
from app.services.forecast_generation import ForecastGenerationService
from app.services.next_event import next_unfinished_event
from app.services.official_results import OfficialResultsIngestionService
from app.services.score_breakdowns import ScoreBreakdownService
from app.services.season_cycle import SeasonCycleService
from app.services.season_cycle_policy import CycleOperations, SkipCycleStep


class ProductionStages:
    def __init__(self, session: Session, clock: Callable[[], datetime], adapters: tuple) -> None:
        self.session, self.clock = session, clock
        self.fantasy, self.results = adapters

    def fantasy_snapshot(self, number: int) -> None:
        refresh_cycle_fantasy(self.session, number, (self.fantasy, self.clock()))

    def official_results(self, number: int) -> None:
        self._require_final(number)
        event = next(item for item in load_event_calendar().events if item.round_number == number)
        OfficialResultsIngestionService(self.session, self.results).refresh(event)

    def score_breakdown(self, number: int) -> None:
        self._require_final(number)
        ScoreBreakdownService(self.session).rebuild(2026, number)

    def forecast_review(self, _: int) -> None:
        ForecastReviewRepository(self.session).review_completed(self.clock())

    def backtest_cache(self, _: int) -> None:
        for strategy in ForecastStrategy:
            report = BacktestQueryService(self.session, self.clock).run(strategy)
            if report is not None and report.stale:
                raise RuntimeError("backtest recalculation failed; previous cache retained")

    def next_forecasts(self, _: int) -> None:
        calendar = load_event_calendar()
        event = next_unfinished_event(self.session, self.clock())
        if event is None:
            raise SkipCycleStep()
        season = self.session.scalar(select(Season).where(Season.year == calendar.season))
        target = self.session.scalar(
            select(Event).where(
                Event.season_id == season.id, Event.round_number == event.round_number
            )
        )
        if target is None:
            self.session.add(
                Event(season_id=season.id, round_number=event.round_number, name=event.event_name)
            )
            self.session.commit()
        for strategy in ForecastStrategy:
            if ForecastGenerationService(self.session, self.clock).generate(strategy) is None:
                raise RuntimeError("forecast input unavailable")

    def _require_final(self, number: int) -> None:
        source = self.session.scalar(
            select(SourceSnapshot.id)
            .join(Event)
            .where(
                Event.round_number == number,
                SourceSnapshot.snapshot_phase == "final",
                SourceSnapshot.parse_status == "complete",
            )
            .limit(1)
        )
        if source is None:
            raise SkipCycleStep()


def production_operations(
    session: Session, clock: Callable[[], datetime], fantasy=None, results=None
) -> CycleOperations:
    from app.sources.fantasy_public import FantasyPublicAdapter
    from app.sources.official_results import OfficialResultsAdapter

    stages = ProductionStages(
        session, clock, (fantasy or FantasyPublicAdapter(), results or OfficialResultsAdapter())
    )
    return CycleOperations(
        **{name: getattr(stages, name) for name in CycleOperations.__annotations__}
    )


def production_cycle(session: Session, clock: Callable[[], datetime]) -> SeasonCycleService:
    from app.jobs.notifications import windows_notifier

    return SeasonCycleService(
        session=session,
        clock=clock,
        planner=lambda: due_rounds(clock, session),
        operations=production_operations(session, clock),
        sleeper=lambda minutes: time.sleep(minutes * 60),
        notifier=windows_notifier,
    )

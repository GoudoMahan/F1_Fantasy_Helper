import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import Season
from app.persistence.season_run_models import SeasonRunRecord
from app.persistence.season_run_repositories import (
    SeasonLeaseRepository,
    SeasonRunCreate,
    SeasonRunRepository,
    SeasonRunUpdate,
)
from app.services.cycle_inputs import cycle_input_fingerprint
from app.services.next_event import next_unfinished_event
from app.services.season_cycle_plan import DurableCyclePlan
from app.services.season_cycle_policy import (
    STEP_NAMES,
    CycleOperations,
    SeasonCycleConflict,
    merge_outcome,
    safe_error,
)
from app.services.season_cycle_steps import CycleStepExecutor
from app.services.season_lease_heartbeat import LeaseHeartbeat, LeaseIdentity, LeaseLostError

logger = logging.getLogger(__name__)


class SeasonCycleService:
    lease_duration = timedelta(minutes=10)

    def __init__(
        self,
        *,
        session: Session,
        clock: Callable[[], datetime],
        planner: Callable[[], tuple[int, ...]],
        operations: CycleOperations,
        owner_id: str | None = None,
        sleeper: Callable[[int], None],
        notifier: Callable[[str], None],
    ) -> None:
        self._runs, self._leases = SeasonRunRepository(session), SeasonLeaseRepository(session)
        self._session, self._clock, self._planner = session, clock, planner
        self._owner_id, self._notifier = owner_id or str(uuid4()), notifier
        self._plan = DurableCyclePlan(session, clock)
        self._executor = CycleStepExecutor(
            runs=self._runs,
            clock=clock,
            operations=operations,
            renew=self._renew,
            sleeper=sleeper,
            guard=self._guard,
        )

    def _guard(self, season: int) -> LeaseHeartbeat:
        identity = LeaseIdentity(
            season=season, owner_id=self._owner_id, duration=self.lease_duration
        )
        return LeaseHeartbeat(self._session, identity, self._clock)

    def start(self, season: int, trigger: str) -> SeasonRunRecord:
        self._acquire(season)
        try:
            with self._guard(season):
                run = self._runs.create_run(
                    SeasonRunCreate(
                        season=season,
                        round_number=None,
                        status="running",
                        trigger=trigger,
                        started_at=self._clock(),
                        input_fingerprint=cycle_input_fingerprint(self._session, season),
                    )
                )
        except Exception:
            self._leases.release(season, self._owner_id)
            raise
        return self._execute(run, season, self._planner)

    def retry(self, run_id: int) -> SeasonRunRecord:
        run = self._runs.get_run(run_id)
        if run is None:
            raise LookupError("season run not found")
        if run.status in ("succeeded", "skipped"):
            return run
        season = self._session.scalar(select(Season.year).where(Season.id == run.season_id))
        if season is None:
            raise LookupError("season not found")
        self._acquire(season)
        try:
            with self._guard(season):
                self._runs.update_run(SeasonRunUpdate(run_id=run.id, status="running"))
        except Exception:
            self._leases.release(season, self._owner_id)
            raise
        rounds = tuple(sorted({step.round_number for step in run.steps}))
        return self._execute(run, season, lambda: rounds or self._planner())

    def get(self, run_id: int) -> SeasonRunRecord | None:
        return self._runs.get_run(run_id)

    def _acquire(self, season: int) -> None:
        self._renew(season, 0)

    def _renew(self, season: int, waiting_minutes: int) -> None:
        duration = self.lease_duration + timedelta(minutes=waiting_minutes)
        if not self._leases.acquire(season, self._owner_id, self._clock(), duration):
            raise SeasonCycleConflict("another season cycle is running")

    def _execute(
        self, run: SeasonRunRecord, season: int, planner: Callable[[], tuple[int, ...]]
    ) -> SeasonRunRecord:
        outcome, message = "skipped", None
        lease_lost = False
        try:
            with self._guard(season):
                rounds = planner()
                self._plan.persist(run, rounds)
            # Only the unlocked feed has a deadline. Capture it before a historical
            # round can stall the scan, but keep downstream work chronological.
            blocked = None
            if len(rounds) > 1:
                upcoming = next_unfinished_event(self._session, self._clock())
                if upcoming and upcoming.round_number in rounds[1:]:
                    number = upcoming.round_number
                    step = self._plan.step(run, number, "fantasy_snapshot")
                    if step.status not in ("succeeded", "skipped"):
                        outcome, message = self._executor.execute(step, season)
                        if outcome != "succeeded":
                            blocked = number
            for round_number in rounds:
                if round_number == blocked:
                    continue
                result, error = self._run_round(run, round_number, season)
                outcome, message = merge_outcome(outcome, result, message, error)
                if result == "waiting":
                    break
        except LeaseLostError:
            lease_lost = True
            self._session.rollback()
            raise
        except Exception as error:
            self._session.rollback()
            outcome, message = "failed", safe_error(error)
            logger.exception("Season run %s interrupted", run.id)
        finally:
            try:
                if not lease_lost:
                    with self._guard(season):
                        self._finish(run, outcome, message)
            finally:
                self._leases.release(season, self._owner_id)
        if outcome == "failed":
            self._notify(message or "赛季任务失败")
        self._session.expire_all()
        return self._runs.get_run(run.id) or run

    def _run_round(
        self, run: SeasonRunRecord, round_number: int, season: int
    ) -> tuple[str, str | None]:
        for name in STEP_NAMES:
            step = self._plan.step(run, round_number, name)
            if step.status in ("succeeded", "skipped"):
                continue
            result, message = self._executor.execute(step, season)
            if result != "succeeded":
                return result, message
        return "succeeded", None

    def _finish(self, run: SeasonRunRecord, outcome: str, error: str | None) -> None:
        self._session.expire(run, ["steps"])
        retries = sum(step.retry_count for step in run.steps)
        self._runs.update_run(
            SeasonRunUpdate(
                run_id=run.id,
                status=outcome,
                error=error,
                retry_count=retries,
                finished_at=self._clock(),
            )
        )

    def _notify(self, message: str) -> None:
        try:
            self._notifier(message)
        except Exception:
            logger.exception("Windows notification unavailable; run remains recorded")

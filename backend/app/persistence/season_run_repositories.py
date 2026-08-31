from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.persistence.models import Season
from app.persistence.season_run_models import (
    SeasonLeaseRecord,
    SeasonRunRecord,
    SeasonRunStepRecord,
)


@dataclass(frozen=True, kw_only=True)
class SeasonRunCreate:
    season: int
    round_number: int | None
    status: str
    trigger: str
    started_at: datetime
    input_fingerprint: str


@dataclass(frozen=True, kw_only=True)
class SeasonRunUpdate:
    run_id: int
    status: str
    error: str | None = None
    retry_count: int | None = None
    next_retry_at: datetime | None = None
    finished_at: datetime | None = None


@dataclass(frozen=True, kw_only=True)
class SeasonStepCreate:
    run_id: int
    round_number: int
    name: str
    status: str
    started_at: datetime


@dataclass(frozen=True, kw_only=True)
class SeasonStepUpdate:
    step_id: int
    status: str
    error: str | None = None
    error_kind: str | None = None
    retry_count: int | None = None
    next_retry_at: datetime | None = None
    finished_at: datetime | None = None


class SeasonRunRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create_run(self, value: SeasonRunCreate) -> SeasonRunRecord:
        run = SeasonRunRecord(season_id=self._season_id(value.season), **_run_values(value))
        self._session.add(run)
        self._commit()
        return run

    def create_step(self, value: SeasonStepCreate) -> SeasonRunStepRecord:
        step = SeasonRunStepRecord(
            season_run_id=value.run_id,
            round_number=value.round_number,
            step_name=value.name,
            status=value.status,
            started_at=value.started_at,
        )
        self._session.add(step)
        self._commit()
        return step

    def get_run(self, run_id: int) -> SeasonRunRecord | None:
        return self._session.get(SeasonRunRecord, run_id)

    def update_run(self, value: SeasonRunUpdate) -> SeasonRunRecord:
        run = self._required_run(value.run_id)
        run.status = value.status
        run.error = value.error
        run.retry_count = value.retry_count if value.retry_count is not None else run.retry_count
        run.next_retry_at = value.next_retry_at
        run.finished_at = value.finished_at
        self._commit()
        return run

    def update_step(self, value: SeasonStepUpdate) -> SeasonRunStepRecord:
        step = self._session.get(SeasonRunStepRecord, value.step_id)
        if step is None:
            raise ValueError("season run step must exist")
        step.status = value.status
        step.error = value.error
        step.error_kind = value.error_kind
        step.retry_count = value.retry_count if value.retry_count is not None else step.retry_count
        step.next_retry_at = value.next_retry_at
        step.finished_at = value.finished_at
        self._commit()
        return step

    def _season_id(self, year: int) -> int:
        season_id = self._session.scalar(select(Season.id).where(Season.year == year))
        if season_id is None:
            raise ValueError("season must exist")
        return season_id

    def _required_run(self, run_id: int) -> SeasonRunRecord:
        run = self.get_run(run_id)
        if run is None:
            raise ValueError("season run must exist")
        return run

    def _commit(self) -> None:
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise


class SeasonLeaseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def acquire(self, season: int, owner_id: str, now: datetime, duration: timedelta) -> bool:
        season_id = self._season_id(season)
        expires_at = now + duration
        statement = insert(SeasonLeaseRecord).values(
            season_id=season_id,
            owner_id=owner_id,
            acquired_at=now,
            expires_at=expires_at,
        )
        statement = statement.on_conflict_do_update(
            index_elements=["season_id"],
            set_={"owner_id": owner_id, "acquired_at": now, "expires_at": expires_at},
            where=or_(
                SeasonLeaseRecord.expires_at <= now,
                SeasonLeaseRecord.owner_id == owner_id,
            ),
        )
        return self._execute(statement)

    def release(self, season: int, owner_id: str) -> bool:
        statement = delete(SeasonLeaseRecord).where(
            SeasonLeaseRecord.season_id == self._season_id(season),
            SeasonLeaseRecord.owner_id == owner_id,
        )
        return self._execute(statement)

    def _season_id(self, year: int) -> int:
        season_id = self._session.scalar(select(Season.id).where(Season.year == year))
        if season_id is None:
            raise ValueError("season must exist")
        return season_id

    def _execute(self, statement) -> bool:
        try:
            changed = self._session.execute(statement).rowcount == 1
            self._session.commit()
            return changed
        except Exception:
            self._session.rollback()
            raise


def _run_values(value: SeasonRunCreate) -> dict[str, object]:
    return {
        "round_number": value.round_number,
        "status": value.status,
        "trigger": value.trigger,
        "started_at": value.started_at,
        "input_fingerprint": value.input_fingerprint,
    }

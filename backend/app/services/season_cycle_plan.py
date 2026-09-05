from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from app.persistence.season_run_models import SeasonRunRecord, SeasonRunStepRecord
from app.persistence.season_run_repositories import (
    SeasonRunRepository,
    SeasonStepCreate,
)
from app.services.season_cycle_policy import STEP_NAMES


class DurableCyclePlan:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._session = session
        self._clock = clock
        self._runs = SeasonRunRepository(session)

    def persist(self, run: SeasonRunRecord, rounds: tuple[int, ...]) -> None:
        existing = {(step.round_number, step.step_name) for step in run.steps}
        self._session.add_all(
            [
                SeasonRunStepRecord(
                    season_run_id=run.id,
                    round_number=number,
                    step_name=name,
                    status="waiting",
                    started_at=self._clock(),
                )
                for number in rounds
                for name in STEP_NAMES
                if (number, name) not in existing
            ]
        )
        self._session.commit()
        self._session.expire(run, ["steps"])

    def step(self, run: SeasonRunRecord, round_number: int, name: str) -> SeasonRunStepRecord:
        self._session.expire(run, ["steps"])
        existing = next(
            (
                item
                for item in run.steps
                if item.round_number == round_number and item.step_name == name
            ),
            None,
        )
        if existing is not None:
            return existing
        return self._runs.create_step(
            SeasonStepCreate(
                run_id=run.id,
                round_number=round_number,
                name=name,
                status="running",
                started_at=self._clock(),
            )
        )

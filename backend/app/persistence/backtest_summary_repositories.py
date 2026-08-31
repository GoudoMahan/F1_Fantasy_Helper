import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.persistence.backtest_models import BacktestSummaryRecord


@dataclass(frozen=True, kw_only=True)
class BacktestSummaryKey:
    model_version: str
    strategy: str
    through_round: int
    input_fingerprint: str


@dataclass(frozen=True, kw_only=True)
class BacktestSummaryInput:
    model_version: str
    strategy: str
    through_round: int
    input_fingerprint: str
    generated_at: datetime
    observation_count: int
    mae: float
    bias: float
    interval_coverage: float
    target_rounds: tuple[int, ...]
    latest_bias_direction: str

    @property
    def key(self) -> BacktestSummaryKey:
        return BacktestSummaryKey(
            model_version=self.model_version,
            strategy=self.strategy,
            through_round=self.through_round,
            input_fingerprint=self.input_fingerprint,
        )


class BacktestSummaryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def find(self, key: BacktestSummaryKey) -> BacktestSummaryRecord | None:
        return self._session.scalar(select(BacktestSummaryRecord).where(*_conditions(key)))

    def upsert(self, value: BacktestSummaryInput) -> BacktestSummaryRecord:
        statement = insert(BacktestSummaryRecord).values(**_values(value))
        statement = statement.on_conflict_do_update(
            index_elements=["model_version", "strategy", "through_round", "input_fingerprint"],
            set_=_updates(value),
        )
        try:
            self._session.execute(statement)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        stored = self.find(value.key)
        if stored is None:
            raise RuntimeError("backtest summary upsert did not persist")
        return stored

    def find_latest(self, model_version: str, strategy: str) -> BacktestSummaryRecord | None:
        return self._session.scalar(
            select(BacktestSummaryRecord)
            .where(
                BacktestSummaryRecord.model_version == model_version,
                BacktestSummaryRecord.strategy == strategy,
            )
            .order_by(desc(BacktestSummaryRecord.generated_at))
        )


def _conditions(value: BacktestSummaryKey) -> tuple:
    return (
        BacktestSummaryRecord.model_version == value.model_version,
        BacktestSummaryRecord.strategy == value.strategy,
        BacktestSummaryRecord.through_round == value.through_round,
        BacktestSummaryRecord.input_fingerprint == value.input_fingerprint,
    )


def _values(value: BacktestSummaryInput) -> dict[str, object]:
    return {
        "model_version": value.model_version,
        "strategy": value.strategy,
        "through_round": value.through_round,
        "input_fingerprint": value.input_fingerprint,
        "generated_at": value.generated_at,
        "observation_count": value.observation_count,
        "mae": Decimal(str(value.mae)),
        "bias": Decimal(str(value.bias)),
        "interval_coverage": Decimal(str(value.interval_coverage)),
        "target_rounds": json.dumps(value.target_rounds),
        "latest_bias_direction": value.latest_bias_direction,
    }


def _updates(value: BacktestSummaryInput) -> dict[str, object]:
    values = _values(value)
    return {name: stored for name, stored in values.items() if name not in _key_names()}


def _key_names() -> set[str]:
    return {"model_version", "strategy", "through_round", "input_fingerprint"}

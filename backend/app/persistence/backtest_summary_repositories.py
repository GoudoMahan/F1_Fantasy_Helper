import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestMiss, BacktestRoundDetail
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
    round_details: tuple[BacktestRoundDetail, ...]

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
        "round_details_json": _round_details_json(value.round_details),
    }


def _updates(value: BacktestSummaryInput) -> dict[str, object]:
    values = _values(value)
    return {name: stored for name, stored in values.items() if name not in _key_names()}


def _key_names() -> set[str]:
    return {"model_version", "strategy", "through_round", "input_fingerprint"}


def round_details_from_json(value: str) -> tuple[BacktestRoundDetail, ...]:
    return tuple(_round_detail(item) for item in json.loads(value))


def _round_details_json(round_details: tuple[BacktestRoundDetail, ...]) -> str:
    return json.dumps([_round_detail_dict(item) for item in round_details])


def _round_detail_dict(value: BacktestRoundDetail) -> dict[str, object]:
    return {
        "target_round": value.target_round,
        "observation_count": value.observation_count,
        "mae": value.mae,
        "bias": value.bias,
        "interval_coverage": value.interval_coverage,
        "price_direction_accuracy": value.price_direction_accuracy,
        "top_misses": [_miss_dict(item) for item in value.top_misses],
    }


def _miss_dict(value: BacktestMiss) -> dict[str, object]:
    return {
        "asset_id": value.asset_id,
        "asset_name": value.asset_name,
        "kind": value.kind.value,
        "expected": value.expected,
        "actual": value.actual,
        "error": value.error,
        "absolute_error": value.absolute_error,
        "p10": value.p10,
        "p90": value.p90,
        "within_interval": value.within_interval,
        "predicted_price_direction": value.predicted_price_direction,
        "actual_price_direction": value.actual_price_direction,
    }


def _round_detail(value: dict[str, object]) -> BacktestRoundDetail:
    return BacktestRoundDetail(
        target_round=int(value["target_round"]),
        observation_count=int(value["observation_count"]),
        mae=float(value["mae"]),
        bias=float(value["bias"]),
        interval_coverage=float(value["interval_coverage"]),
        price_direction_accuracy=(
            float(value["price_direction_accuracy"])
            if value["price_direction_accuracy"] is not None
            else None
        ),
        top_misses=tuple(_miss(item) for item in value["top_misses"]),
    )


def _miss(value: dict[str, object]) -> BacktestMiss:
    return BacktestMiss(
        asset_id=int(value["asset_id"]),
        asset_name=str(value["asset_name"]),
        kind=AssetKind(str(value["kind"])),
        expected=float(value["expected"]),
        actual=int(value["actual"]),
        error=float(value["error"]),
        absolute_error=float(value["absolute_error"]),
        p10=float(value["p10"]),
        p90=float(value["p90"]),
        within_interval=bool(value["within_interval"]),
        predicted_price_direction=str(value["predicted_price_direction"]),
        actual_price_direction=(
            str(value["actual_price_direction"])
            if value["actual_price_direction"] is not None
            else None
        ),
    )

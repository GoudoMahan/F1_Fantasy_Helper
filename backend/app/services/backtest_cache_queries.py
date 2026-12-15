import json
from dataclasses import dataclass

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.persistence.backtest_models import BacktestSummaryRecord
from app.persistence.backtest_summary_repositories import (
    BacktestSummaryKey,
    BacktestSummaryRepository,
    round_details_from_json,
)
from app.services.backtest_input_signatures import (
    BacktestInputSignature,
    BacktestInputSignatureQuery,
)
from app.services.forecasting import MODEL_VERSION


@dataclass(frozen=True, kw_only=True)
class BacktestCacheSelection:
    record: BacktestSummaryRecord | None
    stale: bool


class BacktestCacheQuery:
    def __init__(self, session: Session, model_version: str = MODEL_VERSION) -> None:
        self._model_version = model_version
        self._session = session
        self._summaries = BacktestSummaryRepository(session)

    def select(self, strategy: ForecastStrategy) -> BacktestCacheSelection:
        signature = BacktestInputSignatureQuery(self._session).get()
        return self.select_for_signature(strategy, signature)

    def select_for_signature(
        self,
        strategy: ForecastStrategy,
        signature: BacktestInputSignature | None,
    ) -> BacktestCacheSelection:
        exact = self._exact(strategy, signature)
        if exact is not None and _has_round_details(exact):
            return BacktestCacheSelection(
                record=exact,
                stale=False,
            )
        fallback = self._latest_complete(strategy)
        return BacktestCacheSelection(record=fallback, stale=fallback is not None)

    def _exact(
        self,
        strategy: ForecastStrategy,
        signature: BacktestInputSignature | None,
    ) -> BacktestSummaryRecord | None:
        if signature is None:
            return None
        return self._summaries.find(
            BacktestSummaryKey(
                model_version=self._model_version,
                strategy=strategy.value,
                through_round=signature.through_round,
                input_fingerprint=signature.fingerprint,
            )
        )

    def _latest_complete(self, strategy: ForecastStrategy) -> BacktestSummaryRecord | None:
        records = self._session.scalars(
            select(BacktestSummaryRecord)
            .where(
                BacktestSummaryRecord.model_version == self._model_version,
                BacktestSummaryRecord.strategy == strategy.value,
            )
            .order_by(desc(BacktestSummaryRecord.generated_at), desc(BacktestSummaryRecord.id))
        )
        return next((record for record in records if _has_round_details(record)), None)


def _has_round_details(value: BacktestSummaryRecord) -> bool:
    try:
        return bool(round_details_from_json(value.round_details_json))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return False

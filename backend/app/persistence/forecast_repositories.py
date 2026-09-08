from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.persistence.forecast_models import (
    ForecastExplanationRecord,
    ForecastInputSnapshotRecord,
    ForecastPredictionRecord,
    ForecastRunRecord,
)
from app.persistence.models import Event, Season
from app.services.forecasting import ForecastCollection, ForecastView


@dataclass(frozen=True, kw_only=True)
class ForecastSaveSummary:
    run_id: int
    prediction_count: int
    reused: bool


class ForecastRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, forecast: ForecastCollection) -> ForecastSaveSummary:
        fingerprint = _fingerprint(forecast.input_snapshot_ids)
        for attempt in range(2):
            try:
                event = self._event(forecast)
                existing = self._existing(event.id, forecast, fingerprint)
                if existing is not None:
                    return _summary(existing.id, forecast, reused=True)
                run = self._store(event.id, forecast, fingerprint)
                self._session.commit()
                return _summary(run.id, forecast, reused=False)
            except IntegrityError as error:
                self._session.rollback()
                event = self._find_event(forecast)
                existing = self._existing(event.id, forecast, fingerprint) if event else None
                if existing is not None and _is_forecast_unique_conflict(error):
                    return _summary(existing.id, forecast, reused=True)
                if attempt == 0 and event is not None and _is_event_unique_conflict(error):
                    continue
                raise
            except Exception:
                self._session.rollback()
                raise
        raise RuntimeError("forecast save retry exhausted")

    def _event(self, forecast: ForecastCollection) -> Event:
        event = self._find_event(forecast)
        if event is not None:
            return event
        season = self._session.scalar(select(Season).where(Season.year == 2026))
        if season is None:
            raise ValueError("forecast target season must exist")
        event = Event(
            season_id=season.id,
            round_number=forecast.target_round,
            name=forecast.event_name,
        )
        self._session.add(event)
        self._session.flush()
        return event

    def _find_event(self, forecast: ForecastCollection) -> Event | None:
        return self._session.scalar(
            select(Event).join(Season).where(
                Season.year == 2026,
                Event.round_number == forecast.target_round,
            )
        )

    def _existing(
        self,
        event_id: int,
        forecast: ForecastCollection,
        fingerprint: str,
    ) -> ForecastRunRecord | None:
        return self._session.scalar(
            select(ForecastRunRecord).where(
                ForecastRunRecord.event_id == event_id,
                ForecastRunRecord.strategy == forecast.strategy,
                ForecastRunRecord.model_version == forecast.model_version,
                ForecastRunRecord.seed == forecast.seed,
                ForecastRunRecord.input_fingerprint == fingerprint,
            )
        )

    def _store(
        self,
        event_id: int,
        forecast: ForecastCollection,
        fingerprint: str,
    ) -> ForecastRunRecord:
        run = ForecastRunRecord(
            event_id=event_id,
            generated_at=forecast.generated_at,
            strategy=forecast.strategy.value,
            model_version=forecast.model_version,
            seed=forecast.seed,
            input_fingerprint=fingerprint,
        )
        self._session.add(run)
        self._session.flush()
        self._store_inputs(run.id, forecast.input_snapshot_ids)
        for view in (*forecast.drivers, *forecast.constructors):
            self._store_prediction(run.id, view)
        self._session.flush()
        return run

    def _store_inputs(self, run_id: int, source_ids: tuple[int, ...]) -> None:
        self._session.add_all(
            ForecastInputSnapshotRecord(run_id=run_id, source_snapshot_id=source_id)
            for source_id in source_ids
        )

    def _store_prediction(self, run_id: int, view: ForecastView) -> None:
        prediction = _prediction(run_id, view)
        self._session.add(prediction)
        self._session.flush()
        self._session.add_all(
            ForecastExplanationRecord(
                prediction_id=prediction.id,
                rank=rank,
                code=factor.code,
                label=factor.label,
                impact=_decimal(factor.impact),
            )
            for rank, factor in enumerate(view.forecast.explanations, start=1)
        )


def _prediction(run_id: int, view: ForecastView) -> ForecastPredictionRecord:
    forecast = view.forecast
    price = view.price_direction
    return ForecastPredictionRecord(
        run_id=run_id,
        asset_id=forecast.asset_id,
        expected=_decimal(forecast.expected),
        median=_decimal(forecast.median),
        p10=_decimal(forecast.p10),
        p90=_decimal(forecast.p90),
        volatility=_decimal(forecast.volatility),
        negative_probability=_decimal(forecast.negative_probability),
        upside_probability=_decimal(forecast.upside_probability),
        confidence=forecast.confidence,
        price_up_probability=_decimal(price.up_probability),
        price_stay_probability=_decimal(price.stay_probability),
        price_down_probability=_decimal(price.down_probability),
        price_confidence=price.confidence,
    )


def _fingerprint(source_ids: tuple[int, ...]) -> str:
    value = ",".join(str(source_id) for source_id in sorted(source_ids))
    return sha256(value.encode()).hexdigest()


def _is_forecast_unique_conflict(error: IntegrityError) -> bool:
    return "UNIQUE constraint failed: forecast_runs." in str(error.orig)


def _is_event_unique_conflict(error: IntegrityError) -> bool:
    return "UNIQUE constraint failed: events.season_id, events.round_number" in str(error.orig)


def _decimal(value: float) -> Decimal:
    return Decimal(str(value))


def _summary(
    run_id: int,
    forecast: ForecastCollection,
    reused: bool,
) -> ForecastSaveSummary:
    return ForecastSaveSummary(
        run_id=run_id,
        prediction_count=len(forecast.drivers) + len(forecast.constructors),
        reused=reused,
    )

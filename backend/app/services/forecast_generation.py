from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.persistence.forecast_repositories import ForecastRepository
from app.services.forecasting import ForecastCollection, ForecastQueryService


@dataclass(frozen=True, kw_only=True)
class ForecastGenerationResult:
    run_id: int
    reused: bool
    forecast: ForecastCollection


class ForecastGenerationService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._query = ForecastQueryService(session, clock)
        self._repository = ForecastRepository(session)

    def generate(
        self,
        strategy: ForecastStrategy,
    ) -> ForecastGenerationResult | None:
        forecast = self._query.next_forecast(strategy)
        if forecast is None:
            return None
        summary = self._repository.save(forecast)
        return ForecastGenerationResult(
            run_id=summary.run_id,
            reused=summary.reused,
            forecast=forecast,
        )

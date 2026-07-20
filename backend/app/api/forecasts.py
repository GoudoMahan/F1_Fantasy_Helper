from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, sessionmaker

from app.api.forecast_schemas import ForecastCollectionSchema, forecast_collection_schema
from app.forecasting.models import ForecastStrategy
from app.services.forecasting import ForecastQueryService


def build_forecasts_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/forecasts", tags=["forecasts"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.get(
        "/next",
        response_model=ForecastCollectionSchema,
        status_code=status.HTTP_200_OK,
    )
    def next_forecast(
        session: Annotated[Session, Depends(get_session)],
        strategy: Annotated[ForecastStrategy, Query()] = ForecastStrategy.BALANCED,
    ) -> ForecastCollectionSchema:
        forecast = ForecastQueryService(session, clock).next_forecast(strategy)
        if forecast is None:
            raise HTTPException(status_code=404, detail="Forecast data unavailable")
        return forecast_collection_schema(forecast)

    return router

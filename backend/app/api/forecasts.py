import logging
from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, sessionmaker

from app.api.forecast_review_schemas import (
    ForecastReviewCollectionSchema,
    forecast_review_collection_schema,
)
from app.api.forecast_schemas import (
    BacktestSchema,
    ForecastCollectionSchema,
    ForecastGenerationSchema,
    backtest_schema,
    forecast_collection_schema,
    forecast_generation_schema,
)
from app.forecasting.backtest import BacktestMode
from app.forecasting.models import ForecastStrategy
from app.services.backtesting import BacktestQueryService
from app.services.forecast_generation import ForecastGenerationService
from app.services.forecast_review_queries import ForecastReviewQueryService
from app.services.forecasting import ForecastQueryService

SessionDependency = Callable[[], Iterator[Session]]
LOGGER = logging.getLogger(__name__)


def build_forecasts_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/forecasts", tags=["forecasts"])
    dependency = _session_dependency(session_factory)
    _add_reviews_route(router, dependency, clock)
    _add_next_route(router, dependency, clock)
    _add_generate_route(router, dependency, clock)
    _add_backtest_route(router, dependency, clock)
    return router


def _session_dependency(factory: sessionmaker[Session]) -> SessionDependency:
    def get_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    return get_session


def _add_reviews_route(
    router: APIRouter,
    dependency: SessionDependency,
    clock: Callable[[], datetime],
) -> None:
    @router.get(
        "/reviews",
        response_model=ForecastReviewCollectionSchema,
        status_code=status.HTTP_200_OK,
    )
    def reviews(
        session: Annotated[Session, Depends(dependency)],
        strategy: Annotated[ForecastStrategy, Query()] = ForecastStrategy.BALANCED,
        limit: Annotated[int, Query(ge=1, le=20)] = 5,
    ) -> ForecastReviewCollectionSchema:
        try:
            result = ForecastReviewQueryService(session, clock).get(strategy, limit)
        except Exception:
            LOGGER.exception("Forecast review query failed")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Forecast reviews unavailable",
            ) from None
        return forecast_review_collection_schema(result)


def _add_next_route(
    router: APIRouter,
    dependency: SessionDependency,
    clock: Callable[[], datetime],
) -> None:
    @router.get(
        "/next",
        response_model=ForecastCollectionSchema,
        status_code=status.HTTP_200_OK,
    )
    def next_forecast(
        session: Annotated[Session, Depends(dependency)],
        strategy: Annotated[ForecastStrategy, Query()] = ForecastStrategy.BALANCED,
    ) -> ForecastCollectionSchema:
        forecast = ForecastQueryService(session, clock).next_forecast(strategy)
        if forecast is None:
            raise HTTPException(status_code=404, detail="Forecast data unavailable")
        return forecast_collection_schema(forecast)


def _add_generate_route(
    router: APIRouter,
    dependency: SessionDependency,
    clock: Callable[[], datetime],
) -> None:
    @router.post(
        "/next/generate",
        response_model=ForecastGenerationSchema,
        status_code=status.HTTP_201_CREATED,
    )
    def generate_forecast(
        session: Annotated[Session, Depends(dependency)],
        strategy: Annotated[ForecastStrategy, Query()] = ForecastStrategy.BALANCED,
    ) -> ForecastGenerationSchema:
        result = ForecastGenerationService(session, clock).generate(strategy)
        if result is None:
            raise HTTPException(status_code=404, detail="Forecast data unavailable")
        return forecast_generation_schema(result)


def _add_backtest_route(
    router: APIRouter,
    dependency: SessionDependency,
    clock: Callable[[], datetime],
) -> None:
    @router.get(
        "/backtest",
        response_model=BacktestSchema,
        status_code=status.HTTP_200_OK,
    )
    def backtest(
        session: Annotated[Session, Depends(dependency)],
        strategy: Annotated[ForecastStrategy, Query()] = ForecastStrategy.BALANCED,
        mode: Annotated[BacktestMode, Query()] = BacktestMode.STRICT,
    ) -> BacktestSchema:
        result = BacktestQueryService(session, clock, mode).run(strategy)
        if result is None:
            raise HTTPException(status_code=404, detail="Backtest data unavailable")
        return backtest_schema(result, mode)

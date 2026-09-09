from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, sessionmaker

from app.api.recommendation_schemas import (
    OptimizeRequest,
    RecommendationSetSchema,
    recommendation_set_schema,
)
from app.optimization.models import LineupConstraints
from app.services.recommendations import (
    RecommendationInfeasibleError,
    RecommendationLockedError,
    RecommendationService,
)


def build_recommendations_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.post(
        "/optimize",
        response_model=RecommendationSetSchema,
        status_code=status.HTTP_200_OK,
    )
    def optimize(
        request: OptimizeRequest,
        session: Annotated[Session, Depends(get_session)],
    ) -> RecommendationSetSchema:
        constraints = LineupConstraints(
            budget_tenths=request.budgetTenths,
            locked_ids=frozenset(request.lockedIds),
            excluded_ids=frozenset(request.excludedIds),
        )
        try:
            result = RecommendationService(session, clock).optimize(request.strategy, constraints)
        except RecommendationLockedError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Recommendation updates are locked",
            ) from None
        except RecommendationInfeasibleError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No feasible lineup satisfies the constraints",
            ) from None
        if result is None:
            raise HTTPException(status_code=404, detail="Recommendation data unavailable")
        return recommendation_set_schema(result)

    return router

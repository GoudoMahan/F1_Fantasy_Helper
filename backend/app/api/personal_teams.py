from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import ApiModel
from app.domain.personal_teams import CreatePersonalTeam
from app.forecasting.models import ForecastStrategy
from app.services.personal_advice import PersonalAdviceService
from app.services.personal_teams import PersonalTeamService, PersonalTeamValidationError


class CreateTeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    assetIds: tuple[int, ...]
    budgetTenths: int = Field(default=1000, ge=1, le=2000)
    activeChip: str | None = Field(default=None, max_length=40)


class PersonalTeamSchema(ApiModel):
    id: int
    name: str
    asset_ids: tuple[int, ...]
    budget_tenths: int
    total_cost_tenths: int
    active_chip: str | None


class PersonalTeamCollectionSchema(ApiModel):
    items: tuple[PersonalTeamSchema, ...]


class TransferAssetSchema(ApiModel):
    asset_id: int
    name: str


class PersonalAdviceSchema(ApiModel):
    team_id: int
    target_round: int
    event_name: str
    generated_at: datetime
    strategy: ForecastStrategy
    action: str
    outgoing: tuple[TransferAssetSchema, ...]
    incoming: tuple[TransferAssetSchema, ...]
    transfer_count: int
    transfer_penalty: int
    raw_point_gain: float
    uncertainty_buffer: float
    conservative_net_gain: float
    current_expected: float
    recommended_expected: float


def build_personal_teams_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    router = APIRouter(prefix="/api/personal-teams", tags=["personal-teams"])

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    @router.get("", response_model=PersonalTeamCollectionSchema)
    def list_teams(
        session: Annotated[Session, Depends(get_session)],
    ) -> PersonalTeamCollectionSchema:
        teams = PersonalTeamService(session).list_all()
        return PersonalTeamCollectionSchema(
            items=tuple(PersonalTeamSchema.model_validate(team) for team in teams)
        )

    @router.post("", response_model=PersonalTeamSchema, status_code=status.HTTP_201_CREATED)
    def create_team(
        request: CreateTeamRequest,
        session: Annotated[Session, Depends(get_session)],
    ) -> PersonalTeamSchema:
        command = CreatePersonalTeam(
            name=request.name,
            asset_ids=request.assetIds,
            budget_tenths=request.budgetTenths,
            active_chip=request.activeChip,
        )
        try:
            team = PersonalTeamService(session).create(command)
        except PersonalTeamValidationError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        return PersonalTeamSchema.model_validate(team)

    @router.get("/{team_id}/advice", response_model=PersonalAdviceSchema)
    def team_advice(
        team_id: int,
        session: Annotated[Session, Depends(get_session)],
        strategy: ForecastStrategy = ForecastStrategy.BALANCED,
    ) -> PersonalAdviceSchema:
        advice = PersonalAdviceService(session, clock).get_advice(team_id, strategy)
        if advice is None:
            raise HTTPException(status_code=404, detail="Personal team advice unavailable")
        return PersonalAdviceSchema.model_validate(advice)

    @router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_team(
        team_id: int,
        session: Annotated[Session, Depends(get_session)],
    ) -> Response:
        if not PersonalTeamService(session).delete(team_id):
            raise HTTPException(status_code=404, detail="Personal team not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router

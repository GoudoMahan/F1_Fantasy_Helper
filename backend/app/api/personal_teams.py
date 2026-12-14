from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import ApiModel
from app.domain.personal_teams import CreatePersonalTeam
from app.forecasting.models import ForecastStrategy
from app.services.budget_projections import budget_projections
from app.services.chip_replay import replay
from app.services.personal_advice import PersonalAdviceService
from app.services.personal_teams import PersonalTeamService, PersonalTeamValidationError

SessionDependency = Callable[[], Iterator[Session]]


class ChipRoundSchema(ApiModel):
    round_number: int
    event_name: str
    base: int
    wildcard: int
    limitless: int
    x3_boost: int


class ChipOptionSchema(ApiModel):
    chip: str
    budgets: tuple[int, ...]
    now_gain: float
    later_gain: float
    later_round: int | None


class ChipOutlookSchema(ApiModel):
    historical: bool
    through_round: int
    rounds: tuple[int, ...]
    options: tuple[ChipOptionSchema, ...]


class ChipReplaySchema(ApiModel):
    season: int
    rounds: tuple[ChipRoundSchema, ...]
    outlook: ChipOutlookSchema | None


class ProjectionSchema(ApiModel):
    asset_id: int
    price_tenths: int
    changes_tenths: tuple[float, ...]
    samples: tuple[int, ...]


class BudgetProjectionSchema(ApiModel):
    season: int
    through_round: int
    season_ended: bool
    items: tuple[ProjectionSchema, ...]


class CreateTeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    assetIds: tuple[int, ...]
    budgetTenths: int = Field(default=1000, ge=1, le=2000)
    freeTransfers: int = Field(default=2, ge=0, le=3)
    boostedDriverId: int | None = Field(default=None, gt=0)
    activeChip: str | None = Field(default=None, max_length=40)
    usedChips: tuple[str, ...] = ()


class PersonalTeamSchema(ApiModel):
    id: int
    name: str
    asset_ids: tuple[int, ...]
    budget_tenths: int
    total_cost_tenths: int
    free_transfers: int
    boosted_driver_id: int | None
    active_chip: str | None
    used_chips: tuple[str, ...]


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
    boost_driver: TransferAssetSchema
    chip_recommendation: str | None
    chip_reason: str


def build_personal_teams_router(
    session_factory: sessionmaker[Session],
    clock: Callable[[], datetime],
) -> APIRouter:
    root = APIRouter()
    router = APIRouter(prefix="/api/personal-teams", tags=["personal-teams"])
    dependency = _session_dependency(session_factory)
    _add_list_route(router, dependency)
    _add_create_route(router, dependency)
    _add_update_route(router, dependency)
    _add_advice_route(router, dependency, clock)
    _add_delete_route(router, dependency)

    @router.get("/{team_id}/chip-replay")
    def chip_replay(
        team_id: int, session: Annotated[Session, Depends(dependency)],
    ) -> ChipReplaySchema:
        teams = PersonalTeamService(session).list_all()
        team = next((value for value in teams if value.id == team_id), None)
        if team is None:
            raise HTTPException(status_code=404, detail="Personal team not found")
        return ChipReplaySchema.model_validate(replay(session, team, clock()))

    root.include_router(router)

    @root.get("/api/budget-projections", tags=["personal-teams"])
    def projections(session: Annotated[Session, Depends(dependency)]) -> BudgetProjectionSchema:
        report = budget_projections(session, clock())
        if report is None:
            raise HTTPException(status_code=404, detail="暂无已完赛的价格数据")
        return BudgetProjectionSchema.model_validate(report)

    return root


def _session_dependency(factory: sessionmaker[Session]) -> SessionDependency:
    def get_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    return get_session


def _add_list_route(router: APIRouter, dependency: SessionDependency) -> None:
    @router.get("", response_model=PersonalTeamCollectionSchema)
    def list_teams(
        session: Annotated[Session, Depends(dependency)],
    ) -> PersonalTeamCollectionSchema:
        teams = PersonalTeamService(session).list_all()
        return PersonalTeamCollectionSchema(
            items=tuple(PersonalTeamSchema.model_validate(team) for team in teams)
        )


def _add_create_route(router: APIRouter, dependency: SessionDependency) -> None:
    @router.post("", response_model=PersonalTeamSchema, status_code=status.HTTP_201_CREATED)
    def create_team(
        request: CreateTeamRequest,
        session: Annotated[Session, Depends(dependency)],
    ) -> PersonalTeamSchema:
        try:
            team = PersonalTeamService(session).create(_team_command(request))
        except PersonalTeamValidationError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        return PersonalTeamSchema.model_validate(team)


def _add_update_route(router: APIRouter, dependency: SessionDependency) -> None:
    @router.put("/{team_id}", response_model=PersonalTeamSchema)
    def update_team(
        team_id: int,
        request: CreateTeamRequest,
        session: Annotated[Session, Depends(dependency)],
    ) -> PersonalTeamSchema:
        command = _team_command(request)
        try:
            team = PersonalTeamService(session).update(team_id, command)
        except PersonalTeamValidationError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        if team is None:
            raise HTTPException(status_code=404, detail="Personal team not found")
        return PersonalTeamSchema.model_validate(team)


def _add_advice_route(
    router: APIRouter,
    dependency: SessionDependency,
    clock: Callable[[], datetime],
) -> None:
    @router.get("/{team_id}/advice", response_model=PersonalAdviceSchema)
    def team_advice(
        team_id: int,
        session: Annotated[Session, Depends(dependency)],
        strategy: ForecastStrategy = ForecastStrategy.BALANCED,
    ) -> PersonalAdviceSchema:
        advice = PersonalAdviceService(session, clock).get_advice(team_id, strategy)
        if advice is None:
            raise HTTPException(status_code=404, detail="Personal team advice unavailable")
        return PersonalAdviceSchema.model_validate(advice)


def _add_delete_route(router: APIRouter, dependency: SessionDependency) -> None:
    @router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_team(
        team_id: int,
        session: Annotated[Session, Depends(dependency)],
    ) -> Response:
        if not PersonalTeamService(session).delete(team_id):
            raise HTTPException(status_code=404, detail="Personal team not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)


def _team_command(request: CreateTeamRequest) -> CreatePersonalTeam:
    return CreatePersonalTeam(
        name=request.name,
        asset_ids=request.assetIds,
        budget_tenths=request.budgetTenths,
        free_transfers=request.freeTransfers,
        boosted_driver_id=request.boostedDriverId,
        active_chip=request.activeChip,
        used_chips=request.usedChips,
    )

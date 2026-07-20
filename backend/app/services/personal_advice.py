from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.optimization.models import CandidateAsset, LineupConstraints
from app.optimization.search import optimize_lineups
from app.services.forecasting import ForecastCollection, ForecastQueryService, ForecastView
from app.services.personal_teams import PersonalTeamService
from app.services.transfer_advice import TransferAdvice, TransferScenario, evaluate_transfer


@dataclass(frozen=True, kw_only=True)
class TransferAsset:
    asset_id: int
    name: str


@dataclass(frozen=True, kw_only=True)
class PersonalAdvice:
    team_id: int
    target_round: int
    event_name: str
    generated_at: datetime
    strategy: ForecastStrategy
    action: str
    outgoing: tuple[TransferAsset, ...]
    incoming: tuple[TransferAsset, ...]
    transfer_count: int
    transfer_penalty: int
    raw_point_gain: float
    uncertainty_buffer: float
    conservative_net_gain: float
    current_expected: float
    recommended_expected: float


@dataclass(frozen=True, kw_only=True)
class AdviceBuildContext:
    team_id: int
    forecast: ForecastCollection
    transfer: TransferAdvice
    lookup: dict[int, CandidateAsset]
    current_expected: float
    recommended_expected: float


class PersonalAdviceService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._teams = PersonalTeamService(session)
        self._forecasts = ForecastQueryService(session, clock)

    def get_advice(
        self,
        team_id: int,
        strategy: ForecastStrategy,
    ) -> PersonalAdvice | None:
        team = next((item for item in self._teams.list_all() if item.id == team_id), None)
        forecast = self._forecasts.next_forecast(strategy)
        if team is None or forecast is None:
            return None
        views = (*forecast.drivers, *forecast.constructors)
        candidates = tuple(_candidate(view) for view in views)
        constraints = LineupConstraints(budget_tenths=team.budget_tenths)
        optimized = optimize_lineups(candidates, constraints, strategy)
        if not optimized:
            return None
        best = optimized[0]
        current_ids = frozenset(team.asset_ids)
        recommended_ids = best.lineup.all_ids
        lookup = {asset.asset_id: asset for asset in candidates}
        current_expected = sum(lookup[item].expected for item in current_ids)
        buffer = round(max(2.0, (best.p90 - best.p10) * 0.02), 2)
        transfer = evaluate_transfer(
            TransferScenario(
                current_ids=current_ids,
                recommended_ids=recommended_ids,
                current_expected=current_expected,
                recommended_expected=best.expected,
                uncertainty_buffer=buffer,
            )
        )
        return _personal_advice(
            AdviceBuildContext(
                team_id=team_id,
                forecast=forecast,
                transfer=transfer,
                lookup=lookup,
                current_expected=current_expected,
                recommended_expected=best.expected,
            )
        )


def _candidate(view: ForecastView) -> CandidateAsset:
    item = view.forecast
    return CandidateAsset(
        asset_id=item.asset_id,
        name=item.name,
        kind=item.kind,
        price_tenths=item.price_tenths,
        expected=item.expected,
        p10=item.p10,
        p90=item.p90,
        volatility=item.volatility,
        negative_probability=item.negative_probability,
    )


def _personal_advice(context: AdviceBuildContext) -> PersonalAdvice:
    forecast = context.forecast
    transfer = context.transfer
    return PersonalAdvice(
        team_id=context.team_id,
        target_round=forecast.target_round,
        event_name=forecast.event_name,
        generated_at=forecast.generated_at,
        strategy=forecast.strategy,
        action=transfer.action,
        outgoing=tuple(_transfer_asset(item, context.lookup) for item in transfer.outgoing_ids),
        incoming=tuple(_transfer_asset(item, context.lookup) for item in transfer.incoming_ids),
        transfer_count=transfer.transfer_count,
        transfer_penalty=transfer.transfer_penalty,
        raw_point_gain=transfer.raw_point_gain,
        uncertainty_buffer=transfer.uncertainty_buffer,
        conservative_net_gain=transfer.conservative_net_gain,
        current_expected=round(context.current_expected, 2),
        recommended_expected=context.recommended_expected,
    )


def _transfer_asset(asset_id: int, lookup: dict[int, CandidateAsset]) -> TransferAsset:
    return TransferAsset(asset_id=asset_id, name=lookup[asset_id].name)

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy.orm import Session

from app.domain.personal_teams import PersonalTeam
from app.forecasting.models import ForecastStrategy
from app.optimization.models import CandidateAsset, LineupConstraints, OptimizedLineup
from app.optimization.search import optimize_lineups
from app.services.forecasting import ForecastCollection, ForecastQueryService, ForecastView
from app.services.personal_strategy_advice import (
    StrategyAdvice,
    StrategyAdviceInput,
    recommend_strategy,
)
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
    boost_driver: TransferAsset
    chip_recommendation: str | None
    chip_reason: str


@dataclass(frozen=True, kw_only=True)
class AdviceBuildContext:
    team_id: int
    forecast: ForecastCollection
    transfer: TransferAdvice
    lookup: dict[int, CandidateAsset]
    current_expected: float
    recommended_expected: float
    strategy_advice: StrategyAdvice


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
        context = _advice_context(team, forecast, strategy)
        return _personal_advice(context) if context else None


def _advice_context(
    team: PersonalTeam,
    forecast: ForecastCollection,
    strategy: ForecastStrategy,
) -> AdviceBuildContext | None:
    views = (*forecast.drivers, *forecast.constructors)
    candidates = tuple(_candidate(view) for view in views)
    current_ids = frozenset(team.asset_ids)
    lookup = {asset.asset_id: asset for asset in candidates}
    if not current_ids.issubset(lookup):
        return None
    if forecast.target_round == 1:
        if team.active_chip in {"wildcard", "limitless"}:
            team = replace(team, active_chip=None)
        team = replace(team, free_transfers=len(team.asset_ids))
    limitless = team.active_chip == "limitless"
    constraints = LineupConstraints(
        budget_tenths=sum(a.price_tenths for a in candidates) if limitless else team.budget_tenths,
        current_ids=current_ids,
        free_transfers=_free_transfers(team),
    )
    optimized = optimize_lineups(candidates, constraints, strategy, best_only=True)
    if not optimized:
        return None
    best = optimized[0]
    current_expected = sum(lookup[item].expected for item in current_ids)
    transfer = _transfer_advice(team, current_expected, best)
    return AdviceBuildContext(
        team_id=team.id,
        forecast=forecast,
        transfer=transfer,
        lookup=lookup,
        current_expected=current_expected,
        recommended_expected=best.expected,
        strategy_advice=_strategy_advice(team, candidates, transfer),
    )


def _free_transfers(team: PersonalTeam) -> int:
    if team.active_chip in {"wildcard", "limitless"}:
        return len(team.asset_ids)
    return team.free_transfers


def _transfer_advice(
    team: PersonalTeam,
    current_expected: float,
    best: OptimizedLineup,
) -> TransferAdvice:
    buffer = round(max(2.0, (best.p90 - best.p10) * 0.02), 2)
    return evaluate_transfer(
        TransferScenario(
            current_ids=frozenset(team.asset_ids),
            recommended_ids=best.lineup.all_ids,
            current_expected=current_expected,
            recommended_expected=best.expected,
            uncertainty_buffer=buffer,
            free_transfers=_free_transfers(team),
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
        boost_driver=_transfer_asset(
            context.strategy_advice.boost_driver_id,
            context.lookup,
        ),
        chip_recommendation=context.strategy_advice.chip_recommendation,
        chip_reason=context.strategy_advice.chip_reason,
    )


def _transfer_asset(asset_id: int, lookup: dict[int, CandidateAsset]) -> TransferAsset:
    return TransferAsset(asset_id=asset_id, name=lookup[asset_id].name)


def _strategy_advice(
    team: PersonalTeam,
    candidates: tuple[CandidateAsset, ...],
    transfer: TransferAdvice,
) -> StrategyAdvice:
    selected = set(team.asset_ids)
    if transfer.action == "transfer":
        selected.difference_update(transfer.outgoing_ids)
        selected.update(transfer.incoming_ids)
    driver_ids = frozenset(
        item.asset_id
        for item in candidates
        if item.asset_id in selected and item.kind.value == "driver"
    )
    return recommend_strategy(
        StrategyAdviceInput(
            selected_driver_ids=driver_ids,
            active_chip=team.active_chip,
            used_chips=frozenset(team.used_chips),
            candidates=candidates,
            transfer_penalty=transfer.transfer_penalty if transfer.action == "transfer" else 0,
        )
    )

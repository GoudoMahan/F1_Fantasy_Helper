from itertools import combinations

from app.domain.assets import AssetKind
from app.forecasting.joint_simulation import simulate_lineup_distribution
from app.forecasting.models import ForecastStrategy
from app.optimization.models import (
    CandidateAsset,
    LineupConstraints,
    OptimizedLineup,
    ProposedLineup,
)
from app.optimization.validator import validate_lineup


def optimize_lineups(
    assets: tuple[CandidateAsset, ...],
    constraints: LineupConstraints,
    strategy: ForecastStrategy,
    *,
    best_only: bool = False,
) -> tuple[OptimizedLineup, ...]:
    drivers = tuple(asset for asset in assets if asset.kind is AssetKind.DRIVER)
    constructors = tuple(asset for asset in assets if asset.kind is AssetKind.CONSTRUCTOR)
    if (
        best_only
        and constraints.current_ids
        and constraints.free_transfers >= len(constraints.current_ids)
        and constraints.budget_tenths >= sum(asset.price_tenths for asset in assets)
        and not constraints.locked_ids and not constraints.excluded_ids
        and len(constraints.current_ids) == constraints.driver_count + constraints.constructor_count
    ):
        # Limitless: additive objective, no binding budget or transfer costs.
        def rank(asset: CandidateAsset) -> float:
            return -_objective((asset,), strategy, constraints)

        selected = (
            *sorted(drivers, key=rank)[:constraints.driver_count],
            *sorted(constructors, key=rank)[:constraints.constructor_count],
        )
        result = _build_result(selected, assets, constraints, strategy)
        return (result,) if result else ()
    top: list[tuple[tuple[float, tuple[int, ...]], tuple[CandidateAsset, ...]]] = []
    for constructor_group in combinations(constructors, constraints.constructor_count):
        constructor_cost = sum(asset.price_tenths for asset in constructor_group)
        if constructor_cost > constraints.budget_tenths:
            continue
        for driver_group in combinations(drivers, constraints.driver_count):
            selected = (*driver_group, *constructor_group)
            if not _passes_fast_constraints(selected, constraints):
                continue
            _consider(top, selected, strategy, constraints)
    results = tuple(
        result
        for _, selected in (top[:1] if best_only else top)
        if (result := _build_result(selected, assets, constraints, strategy)) is not None
    )
    return results


def _consider(
    top: list[tuple[tuple[float, tuple[int, ...]], tuple[CandidateAsset, ...]]],
    selected: tuple[CandidateAsset, ...],
    strategy: ForecastStrategy,
    constraints: LineupConstraints,
) -> None:
    ids = tuple(asset.asset_id for asset in selected)
    key = (-_objective(selected, strategy, constraints), ids)
    if len(top) == 3 and key >= top[-1][0]:
        return
    top.append((key, selected))
    top.sort(key=lambda item: item[0])
    del top[3:]


def _passes_fast_constraints(
    selected: tuple[CandidateAsset, ...],
    constraints: LineupConstraints,
) -> bool:
    selected_ids = {asset.asset_id for asset in selected}
    if not constraints.locked_ids.issubset(selected_ids):
        return False
    if constraints.excluded_ids.intersection(selected_ids):
        return False
    return sum(asset.price_tenths for asset in selected) <= constraints.budget_tenths


def _build_result(
    selected: tuple[CandidateAsset, ...],
    assets: tuple[CandidateAsset, ...],
    constraints: LineupConstraints,
    strategy: ForecastStrategy,
) -> OptimizedLineup | None:
    lineup = ProposedLineup(
        driver_ids=tuple(asset.asset_id for asset in selected if asset.kind is AssetKind.DRIVER),
        constructor_ids=tuple(
            asset.asset_id for asset in selected if asset.kind is AssetKind.CONSTRUCTOR
        ),
    )
    legality = validate_lineup(lineup, assets, constraints)
    if not legality.is_legal:
        return None
    distribution = simulate_lineup_distribution(selected, _lineup_seed(selected))
    objective = _objective(selected, strategy, constraints)
    return OptimizedLineup(
        lineup=lineup,
        total_cost_tenths=legality.total_cost_tenths,
        expected=round(distribution.expected, 2),
        p10=round(distribution.p10, 2),
        median=round(distribution.median, 2),
        p90=round(distribution.p90, 2),
        objective=round(objective, 4),
        explanations=(
            f"{strategy.value} 策略得分最高",
            "区间来自含共同比赛冲击的联合模拟",
            "已通过预算与阵容合法性复核",
        ),
    )


def _objective(
    selected: tuple[CandidateAsset, ...],
    strategy: ForecastStrategy,
    constraints: LineupConstraints,
) -> float:
    expected = sum(asset.expected for asset in selected)
    if constraints.current_ids:
        changes = sum(asset.asset_id not in constraints.current_ids for asset in selected)
        expected -= transfer_cost(changes, constraints.free_transfers)
    volatility = sum(asset.volatility for asset in selected)
    negative_risk = sum(asset.negative_probability for asset in selected)
    upside = sum(asset.p90 - asset.expected for asset in selected)
    if strategy is ForecastStrategy.STABLE:
        return expected - 0.35 * volatility - 10 * negative_risk
    if strategy is ForecastStrategy.AGGRESSIVE:
        return expected + 0.20 * upside - 2 * negative_risk
    return expected - 0.15 * volatility - 5 * negative_risk


def transfer_cost(changes: int, free_transfers: int) -> int:
    return max(0, changes - free_transfers) * 10


def _lineup_seed(selected: tuple[CandidateAsset, ...]) -> int:
    return 2026 + sum((index + 1) * asset.asset_id for index, asset in enumerate(selected))

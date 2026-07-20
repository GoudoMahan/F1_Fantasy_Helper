from app.domain.assets import AssetKind
from app.optimization.models import (
    CandidateAsset,
    LegalityReport,
    LineupConstraints,
    ProposedLineup,
)


def validate_lineup(
    lineup: ProposedLineup,
    assets: tuple[CandidateAsset, ...],
    constraints: LineupConstraints,
) -> LegalityReport:
    lookup = {asset.asset_id: asset for asset in assets}
    all_list = (*lineup.driver_ids, *lineup.constructor_ids)
    errors: list[str] = []
    if len(lineup.driver_ids) != constraints.driver_count:
        errors.append(f"lineup must contain {constraints.driver_count} drivers")
    if len(lineup.constructor_ids) != constraints.constructor_count:
        errors.append(f"lineup must contain {constraints.constructor_count} constructors")
    if len(all_list) != len(set(all_list)):
        errors.append("asset IDs must be unique")
    if any(asset_id not in lookup for asset_id in all_list):
        errors.append("lineup contains unavailable assets")
    errors.extend(_kind_errors(lineup, lookup))
    if not constraints.locked_ids.issubset(set(all_list)):
        errors.append("lineup is missing locked assets")
    if constraints.excluded_ids.intersection(all_list):
        errors.append("lineup contains excluded assets")
    total_cost = sum(lookup[item].price_tenths for item in all_list if item in lookup)
    if total_cost > constraints.budget_tenths:
        errors.append("lineup exceeds budget")
    return LegalityReport(is_legal=not errors, total_cost_tenths=total_cost, errors=tuple(errors))


def _kind_errors(
    lineup: ProposedLineup,
    lookup: dict[int, CandidateAsset],
) -> list[str]:
    errors: list[str] = []
    invalid_driver = any(
        lookup[item].kind is not AssetKind.DRIVER
        for item in lineup.driver_ids
        if item in lookup
    )
    if invalid_driver:
        errors.append("driver slots contain a non-driver asset")
    if any(
        lookup[item].kind is not AssetKind.CONSTRUCTOR
        for item in lineup.constructor_ids
        if item in lookup
    ):
        errors.append("constructor slots contain a non-constructor asset")
    return errors

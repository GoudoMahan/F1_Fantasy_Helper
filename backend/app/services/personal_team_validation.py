from app.domain.personal_teams import FANTASY_CHIPS, CreatePersonalTeam
from app.optimization.models import CandidateAsset, LineupConstraints, ProposedLineup
from app.optimization.validator import validate_lineup
from app.persistence.asset_queries import AssetValueRow


def validate_personal_team_request(
    request: CreatePersonalTeam,
    rows: tuple[AssetValueRow, ...],
) -> tuple[str, ...]:
    if not request.name.strip():
        return ("team name is required",)
    candidates = tuple(_candidate(row) for row in rows)
    lookup = {asset.asset_id: asset for asset in candidates}
    selected = [lookup[item] for item in request.asset_ids if item in lookup]
    lineup = ProposedLineup(
        driver_ids=tuple(item.asset_id for item in selected if item.kind == "driver"),
        constructor_ids=tuple(item.asset_id for item in selected if item.kind == "constructor"),
    )
    report = validate_lineup(
        lineup,
        candidates,
        LineupConstraints(budget_tenths=request.budget_tenths),
    )
    return (*report.errors, *_strategy_errors(request, rows))


def _strategy_errors(
    request: CreatePersonalTeam,
    rows: tuple[AssetValueRow, ...],
) -> tuple[str, ...]:
    errors: list[str] = []
    if not 0 <= request.free_transfers <= 3:
        errors.append("free transfers must be between zero and three")
    if len(request.used_chips) != len(set(request.used_chips)):
        errors.append("used Chips must be unique")
    if set(request.used_chips) - set(FANTASY_CHIPS):
        errors.append("unknown Chip")
    if request.active_chip and request.active_chip not in FANTASY_CHIPS:
        errors.append("unknown Chip")
    if request.active_chip in request.used_chips:
        errors.append("active Chip has already been used")
    if not _valid_boost(request, rows):
        errors.append("boosted driver must be selected in the team")
    return tuple(errors)


def _valid_boost(
    request: CreatePersonalTeam,
    rows: tuple[AssetValueRow, ...],
) -> bool:
    if request.boosted_driver_id is None:
        return True
    drivers = {row.asset_id for row in rows if row.kind == "driver"}
    return request.boosted_driver_id in set(request.asset_ids).intersection(drivers)


def _candidate(row: AssetValueRow) -> CandidateAsset:
    return CandidateAsset(
        asset_id=row.asset_id,
        name=row.name,
        kind=row.kind,
        price_tenths=row.price_tenths,
        expected=0,
        p10=0,
        p90=0,
        volatility=0,
        negative_probability=0,
    )

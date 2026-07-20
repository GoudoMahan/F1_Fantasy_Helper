from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.personal_teams import CreatePersonalTeam, PersonalTeam
from app.optimization.models import CandidateAsset, LineupConstraints, ProposedLineup
from app.optimization.validator import validate_lineup
from app.persistence.asset_queries import AssetQueryRepository, AssetValueRow
from app.persistence.personal_team_models import PersonalTeamAssetRecord, PersonalTeamRecord


class PersonalTeamValidationError(ValueError):
    """Raised when a local personal team violates game constraints."""


class PersonalTeamService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._assets = AssetQueryRepository(session)

    def create(self, request: CreatePersonalTeam) -> PersonalTeam:
        count = self._session.scalar(select(func.count(PersonalTeamRecord.id))) or 0
        if count >= 3:
            raise PersonalTeamValidationError("at most three personal teams are allowed")
        current = self._current_assets()
        report = _validate_request(request, current)
        if not report.is_legal:
            raise PersonalTeamValidationError("; ".join(report.errors))
        try:
            record = _team_record(request)
            self._session.add(record)
            self._session.flush()
            lookup = {asset.asset_id: asset for asset in current}
            self._session.add_all(
                PersonalTeamAssetRecord(
                    personal_team_id=record.id,
                    asset_id=asset_id,
                    slot_kind=lookup[asset_id].kind.value,
                )
                for asset_id in request.asset_ids
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return _to_team(record, request.asset_ids, current)

    def list_all(self) -> tuple[PersonalTeam, ...]:
        current = self._current_assets()
        records = self._session.scalars(select(PersonalTeamRecord).order_by(PersonalTeamRecord.id))
        return tuple(self._load_team(record, current) for record in records)

    def delete(self, team_id: int) -> bool:
        record = self._session.get(PersonalTeamRecord, team_id)
        if record is None:
            return False
        self._session.query(PersonalTeamAssetRecord).filter_by(personal_team_id=team_id).delete()
        self._session.delete(record)
        self._session.commit()
        return True

    def _load_team(
        self,
        record: PersonalTeamRecord,
        current: tuple[AssetValueRow, ...],
    ) -> PersonalTeam:
        statement = (
            select(PersonalTeamAssetRecord.asset_id)
            .where(PersonalTeamAssetRecord.personal_team_id == record.id)
            .order_by(PersonalTeamAssetRecord.id)
        )
        asset_ids = tuple(self._session.scalars(statement))
        return _to_team(record, asset_ids, current)

    def _current_assets(self) -> tuple[AssetValueRow, ...]:
        source = self._assets.latest_source(2026)
        if source is None:
            raise PersonalTeamValidationError("current asset snapshot is unavailable")
        return tuple(self._assets.list_latest(source.id, None))


def _validate_request(request: CreatePersonalTeam, rows: tuple[AssetValueRow, ...]):
    candidates = tuple(_candidate(row) for row in rows)
    lookup = {asset.asset_id: asset for asset in candidates}
    selected = [lookup[item] for item in request.asset_ids if item in lookup]
    lineup = ProposedLineup(
        driver_ids=tuple(asset.asset_id for asset in selected if asset.kind == "driver"),
        constructor_ids=tuple(asset.asset_id for asset in selected if asset.kind == "constructor"),
    )
    constraints = LineupConstraints(budget_tenths=request.budget_tenths)
    return validate_lineup(lineup, candidates, constraints)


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


def _team_record(request: CreatePersonalTeam) -> PersonalTeamRecord:
    if not request.name.strip():
        raise PersonalTeamValidationError("team name is required")
    return PersonalTeamRecord(
        name=request.name.strip(),
        budget_tenths=request.budget_tenths,
        active_chip=request.active_chip,
        created_at=datetime.now(UTC),
    )


def _to_team(
    record: PersonalTeamRecord,
    asset_ids: tuple[int, ...],
    current: tuple[AssetValueRow, ...],
) -> PersonalTeam:
    prices = {asset.asset_id: asset.price_tenths for asset in current}
    return PersonalTeam(
        id=record.id,
        name=record.name,
        asset_ids=asset_ids,
        budget_tenths=record.budget_tenths,
        total_cost_tenths=sum(prices.get(asset_id, 0) for asset_id in asset_ids),
        active_chip=record.active_chip,
    )

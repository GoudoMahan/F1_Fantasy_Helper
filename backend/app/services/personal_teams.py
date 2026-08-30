from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.domain.personal_teams import CreatePersonalTeam, PersonalTeam
from app.persistence.asset_queries import AssetQueryRepository, AssetValueRow
from app.persistence.personal_team_models import (
    PersonalTeamAssetRecord,
    PersonalTeamChipRecord,
    PersonalTeamRecord,
)
from app.services.personal_team_mapping import TeamState, apply_request, team_record, to_team
from app.services.personal_team_validation import validate_personal_team_request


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
        errors = validate_personal_team_request(request, current)
        if errors:
            raise PersonalTeamValidationError("; ".join(errors))
        record = self._insert(request, current)
        state = TeamState(
            record=record,
            asset_ids=request.asset_ids,
            used_chips=tuple(sorted(request.used_chips)),
        )
        return to_team(state, current)

    def _insert(
        self,
        request: CreatePersonalTeam,
        current: tuple[AssetValueRow, ...],
    ) -> PersonalTeamRecord:
        try:
            record = team_record(request)
            self._session.add(record)
            self._session.flush()
            self._add_membership(record.id, request, current)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return record

    def list_all(self) -> tuple[PersonalTeam, ...]:
        current = self._current_assets()
        records = self._session.scalars(select(PersonalTeamRecord).order_by(PersonalTeamRecord.id))
        return tuple(self._load_team(record, current) for record in records)

    def update(self, team_id: int, request: CreatePersonalTeam) -> PersonalTeam | None:
        record = self._session.get(PersonalTeamRecord, team_id)
        if record is None:
            return None
        current = self._current_assets()
        errors = validate_personal_team_request(request, current)
        if errors:
            raise PersonalTeamValidationError("; ".join(errors))
        try:
            apply_request(record, request)
            self._replace_membership(record.id, request, current)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        state = TeamState(
            record=record,
            asset_ids=request.asset_ids,
            used_chips=tuple(sorted(request.used_chips)),
        )
        return to_team(state, current)

    def delete(self, team_id: int) -> bool:
        record = self._session.get(PersonalTeamRecord, team_id)
        if record is None:
            return False
        self._session.query(PersonalTeamAssetRecord).filter_by(personal_team_id=team_id).delete()
        self._session.query(PersonalTeamChipRecord).filter_by(personal_team_id=team_id).delete()
        self._session.delete(record)
        self._session.commit()
        return True

    def _replace_membership(
        self,
        team_id: int,
        request: CreatePersonalTeam,
        current: tuple[AssetValueRow, ...],
    ) -> None:
        self._session.execute(
            delete(PersonalTeamAssetRecord).where(
                PersonalTeamAssetRecord.personal_team_id == team_id
            )
        )
        self._session.execute(
            delete(PersonalTeamChipRecord).where(
                PersonalTeamChipRecord.personal_team_id == team_id
            )
        )
        self._add_membership(team_id, request, current)

    def _add_membership(
        self,
        team_id: int,
        request: CreatePersonalTeam,
        current: tuple[AssetValueRow, ...],
    ) -> None:
        lookup = {asset.asset_id: asset for asset in current}
        self._session.add_all(
            PersonalTeamAssetRecord(
                personal_team_id=team_id,
                asset_id=asset_id,
                slot_kind=lookup[asset_id].kind.value,
            )
            for asset_id in request.asset_ids
        )
        self._session.add_all(
            PersonalTeamChipRecord(personal_team_id=team_id, chip_name=chip)
            for chip in request.used_chips
        )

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
        chips = tuple(
            self._session.scalars(
                select(PersonalTeamChipRecord.chip_name)
                .where(PersonalTeamChipRecord.personal_team_id == record.id)
                .order_by(PersonalTeamChipRecord.chip_name)
            )
        )
        return to_team(TeamState(record=record, asset_ids=asset_ids, used_chips=chips), current)

    def _current_assets(self) -> tuple[AssetValueRow, ...]:
        source = self._assets.latest_source(2026)
        if source is None:
            raise PersonalTeamValidationError("current asset snapshot is unavailable")
        return tuple(self._assets.list_latest(source.id, None))

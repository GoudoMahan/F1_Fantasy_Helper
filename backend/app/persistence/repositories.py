from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import Asset, AssetKind
from app.persistence.models import AssetRecord, Season


class AssetRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_assets(self, season: int, kind: AssetKind | None = None) -> list[Asset]:
        statement = select(AssetRecord, Season.year).join(Season).where(Season.year == season)
        if kind is not None:
            statement = statement.where(AssetRecord.kind == kind)
        statement = statement.order_by(AssetRecord.name)
        rows = self._session.execute(statement).all()
        return [
            Asset(
                id=record.id,
                season=year,
                name=record.name,
                kind=AssetKind(record.kind),
                team_name=record.team_name,
            )
            for record, year in rows
        ]


from app.persistence.snapshot_repositories import (  # noqa: E402, F401
    IncompleteBatchError,
    SnapshotRepository,
)

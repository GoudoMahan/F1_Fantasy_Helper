from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.optimization.models import CandidateAsset, LineupConstraints, ProposedLineup
from app.optimization.validator import validate_lineup
from app.persistence.forecast_models import (
    ForecastInputSnapshotRecord,
    ForecastPredictionRecord,
)
from app.persistence.models import AssetRecord, AssetSnapshot, SourceSnapshot

if TYPE_CHECKING:
    from app.services.recommendations import LineupRecommendation, RecommendationSet


class RecommendationLineupValidator:
    def __init__(self, session: Session) -> None:
        self._session = session

    def is_legal(
        self,
        forecast_run_id: int,
        constraints: LineupConstraints,
        recommendation: RecommendationSet,
    ) -> bool:
        candidates = self._candidates(forecast_run_id)
        return bool(recommendation.lineups) and all(
            _lineup_is_legal(lineup, candidates, constraints) for lineup in recommendation.lineups
        )

    def _candidates(self, forecast_run_id: int) -> dict[int, CandidateAsset]:
        rows = self._session.execute(_candidate_statement(forecast_run_id)).all()
        candidates: dict[int, CandidateAsset] = {}
        for prediction, asset, snapshot in rows:
            candidates.setdefault(prediction.asset_id, _candidate(prediction, asset, snapshot))
        return candidates


def _candidate_statement(forecast_run_id: int):
    return (
        select(ForecastPredictionRecord, AssetRecord, AssetSnapshot)
        .join(AssetRecord, AssetRecord.id == ForecastPredictionRecord.asset_id)
        .join(
            ForecastInputSnapshotRecord,
            ForecastInputSnapshotRecord.run_id == ForecastPredictionRecord.run_id,
        )
        .join(
            AssetSnapshot,
            (AssetSnapshot.asset_id == ForecastPredictionRecord.asset_id)
            & (AssetSnapshot.source_snapshot_id == ForecastInputSnapshotRecord.source_snapshot_id),
        )
        .join(SourceSnapshot, SourceSnapshot.id == AssetSnapshot.source_snapshot_id)
        .where(ForecastPredictionRecord.run_id == forecast_run_id)
        .order_by(
            ForecastPredictionRecord.asset_id,
            SourceSnapshot.fetched_at.desc(),
            SourceSnapshot.id.desc(),
        )
    )


def _candidate(
    prediction: ForecastPredictionRecord,
    asset: AssetRecord,
    snapshot: AssetSnapshot,
) -> CandidateAsset:
    return CandidateAsset(
        asset_id=asset.id,
        name=asset.name,
        kind=AssetKind(asset.kind),
        price_tenths=snapshot.price_tenths,
        expected=float(prediction.expected),
        p10=float(prediction.p10),
        p90=float(prediction.p90),
        volatility=float(prediction.volatility),
        negative_probability=float(prediction.negative_probability),
    )


def _lineup_is_legal(
    lineup: LineupRecommendation,
    candidates: dict[int, CandidateAsset],
    constraints: LineupConstraints,
) -> bool:
    if not lineup.legality_verified or not _assets_match(lineup, candidates):
        return False
    proposed = ProposedLineup(
        driver_ids=tuple(asset.asset_id for asset in lineup.drivers),
        constructor_ids=tuple(asset.asset_id for asset in lineup.constructors),
    )
    report = validate_lineup(proposed, tuple(candidates.values()), constraints)
    return report.is_legal and report.total_cost_tenths == lineup.total_cost_tenths


def _assets_match(lineup: LineupRecommendation, candidates: dict[int, CandidateAsset]) -> bool:
    return all(
        _asset_matches(asset, candidates) for asset in (*lineup.drivers, *lineup.constructors)
    )


def _asset_matches(asset: CandidateAsset, candidates: dict[int, CandidateAsset]) -> bool:
    authoritative = candidates.get(asset.asset_id)
    return (
        authoritative is not None
        and authoritative.name == asset.name
        and authoritative.kind == asset.kind
        and authoritative.price_tenths == asset.price_tenths
    )

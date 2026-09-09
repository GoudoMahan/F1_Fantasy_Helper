from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.optimization.models import CandidateAsset, LineupConstraints
from app.persistence.recommendation_models import (
    RecommendationLineupAssetRecord,
    RecommendationLineupRecord,
    RecommendationRunRecord,
)
from app.persistence.recommendation_validation import RecommendationLineupValidator

if TYPE_CHECKING:
    from app.services.recommendations import LineupRecommendation, RecommendationSet


@dataclass(frozen=True, kw_only=True)
class RecommendationSaveSummary:
    run_id: int
    reused: bool


class RecommendationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(
        self,
        forecast_run_id: int,
        constraints: LineupConstraints,
        recommendation: RecommendationSet,
    ) -> RecommendationSaveSummary:
        _require_legal_lineups(
            self._session,
            forecast_run_id,
            recommendation,
            constraints,
        )
        fingerprint = _constraints_fingerprint(constraints)
        existing = self._existing(forecast_run_id, constraints.budget_tenths, fingerprint)
        if existing is not None:
            return RecommendationSaveSummary(run_id=existing.id, reused=True)
        try:
            run = self._store(forecast_run_id, constraints, recommendation, fingerprint)
            self._session.commit()
            return RecommendationSaveSummary(run_id=run.id, reused=False)
        except IntegrityError as error:
            self._session.rollback()
            existing = self._existing(forecast_run_id, constraints.budget_tenths, fingerprint)
            if existing is not None and "UNIQUE constraint failed: recommendation_runs." in str(
                error.orig
            ):
                return RecommendationSaveSummary(run_id=existing.id, reused=True)
            raise
        except Exception:
            self._session.rollback()
            raise

    def generated_at(self, run_id: int) -> datetime:
        value = self._session.get(RecommendationRunRecord, run_id)
        if value is None:
            raise ValueError("recommendation run must exist")
        if value.generated_at.tzinfo is None:
            return value.generated_at.replace(tzinfo=UTC)
        return value.generated_at.astimezone(UTC)

    def _existing(
        self, forecast_run_id: int, budget_tenths: int, fingerprint: str
    ) -> RecommendationRunRecord | None:
        return self._session.scalar(
            select(RecommendationRunRecord).where(
                RecommendationRunRecord.forecast_run_id == forecast_run_id,
                RecommendationRunRecord.budget_tenths == budget_tenths,
                RecommendationRunRecord.constraints_fingerprint == fingerprint,
            )
        )

    def _store(
        self,
        forecast_run_id: int,
        constraints: LineupConstraints,
        recommendation: RecommendationSet,
        fingerprint: str,
    ) -> RecommendationRunRecord:
        run = _run_record(forecast_run_id, constraints, recommendation, fingerprint)
        self._session.add(run)
        self._session.flush()
        for rank, lineup in enumerate(recommendation.lineups, start=1):
            self._store_lineup(run.id, rank, lineup)
        self._session.flush()
        return run

    def _store_lineup(self, run_id: int, rank: int, lineup: LineupRecommendation) -> None:
        record = _lineup_record(run_id, rank, lineup)
        self._session.add(record)
        self._session.flush()
        self._session.add_all(_asset_records(record.id, lineup))


def _require_legal_lineups(
    session: Session,
    forecast_run_id: int,
    recommendation: RecommendationSet,
    constraints: LineupConstraints,
) -> None:
    if not RecommendationLineupValidator(session).is_legal(
        forecast_run_id,
        constraints,
        recommendation,
    ):
        raise ValueError("recommendation lineup must be legal")


def _constraints_fingerprint(constraints: LineupConstraints) -> str:
    value = _constraint_json(constraints)
    return sha256(value.encode("utf-8")).hexdigest()


def _constraint_json(constraints: LineupConstraints) -> str:
    return json.dumps(
        {
            "excluded_ids": sorted(constraints.excluded_ids),
            "locked_ids": sorted(constraints.locked_ids),
        },
        separators=(",", ":"),
        sort_keys=True,
    )


def _run_record(
    forecast_run_id: int,
    constraints: LineupConstraints,
    recommendation: RecommendationSet,
    fingerprint: str,
) -> RecommendationRunRecord:
    return RecommendationRunRecord(
        forecast_run_id=forecast_run_id,
        generated_at=recommendation.generated_at,
        strategy=recommendation.strategy.value,
        budget_tenths=constraints.budget_tenths,
        locked_asset_ids_json=json.dumps(sorted(constraints.locked_ids)),
        excluded_asset_ids_json=json.dumps(sorted(constraints.excluded_ids)),
        constraints_fingerprint=fingerprint,
    )


def _lineup_record(
    run_id: int, rank: int, lineup: LineupRecommendation
) -> RecommendationLineupRecord:
    return RecommendationLineupRecord(
        recommendation_run_id=run_id,
        rank=rank,
        total_cost_tenths=lineup.total_cost_tenths,
        expected=_decimal(lineup.expected),
        p10=_decimal(lineup.p10),
        median=_decimal(lineup.median),
        p90=_decimal(lineup.p90),
        objective=_decimal(lineup.objective),
        legality_verified=lineup.legality_verified,
        explanations_json=json.dumps(lineup.explanations),
    )


def _asset_records(
    lineup_id: int, lineup: LineupRecommendation
) -> tuple[RecommendationLineupAssetRecord, ...]:
    drivers = _asset_records_for_kind(lineup_id, lineup.drivers)
    constructors = _asset_records_for_kind(lineup_id, lineup.constructors)
    return (*drivers, *constructors)


def _asset_records_for_kind(
    lineup_id: int, assets: tuple[CandidateAsset, ...]
) -> tuple[RecommendationLineupAssetRecord, ...]:
    return tuple(
        RecommendationLineupAssetRecord(
            lineup_id=lineup_id,
            asset_id=asset.asset_id,
            asset_kind=asset.kind.value,
            slot_index=index,
            price_tenths=asset.price_tenths,
            expected=_decimal(asset.expected),
            p10=_decimal(asset.p10),
            p90=_decimal(asset.p90),
        )
        for index, asset in enumerate(assets)
    )


def _decimal(value: float) -> Decimal:
    return Decimal(str(value))

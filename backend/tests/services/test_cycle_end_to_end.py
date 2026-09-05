import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select

from app.persistence.forecast_models import ForecastReviewRecord, ForecastRunRecord
from app.persistence.models import AssetSnapshot, ScoreBreakdownRecord, SourceSnapshot
from app.persistence.repositories import SnapshotRepository
from app.persistence.result_models import ResultSourceSnapshot
from app.seed.load_seed import parse_seed
from app.services.season_cycle import SeasonCycleService
from app.services.season_cycle_operations import production_operations
from app.sources.base import RawSnapshot, RawSnapshotMetadata
from app.sources.fantasy_public import FantasyPublicAdapter
from app.sources.official_results import OfficialResultsAdapter, ResultRawSnapshot, ResultSession

SEED = Path(__file__).parents[2] / "app/seed/2026_round_11.json"
NOW = datetime(2026, 9, 7, tzinfo=UTC)


class PublishedFantasy(FantasyPublicAdapter):
    def fetch(self, context):
        values = [
            dict(
                Skill=1 if a.kind == "driver" else 2,
                Value=a.price_tenths / 10,
                OldPlayerValue=a.price_tenths / 10,
                FUllName=a.name,
                TeamName=a.team_name,
                OverallPpints=str(a.season_points + 20),
                GamedayPoints="20",
                RacePoints="20",
                SelectedPercentage="1",
                IsActive="1",
            )
            for a in parse_seed(SEED).assets
        ]
        return RawSnapshot.from_text(
            json.dumps({"Data": {"Value": values}}),
            RawSnapshotMetadata(source_url="fixture://final", fetched_at=NOW, context=context),
        )


class PublishedResults(OfficialResultsAdapter):
    def fetch(self, context):
        drivers = [a for a in parse_seed(SEED).assets if a.kind == "driver"]
        links = "".join(
            f'<a href="/{s.value}">Result</a>'
            for s in (ResultSession.QUALIFYING, ResultSession.STARTING_GRID, ResultSession.RACE)
        )
        rows = "".join(
            f"<tr><td>{i}</td><td>{i}</td><td>{a.name}</td>"
            f"<td>{a.team_name}</td><td>Finished</td></tr>"
            for i, a in enumerate(drivers, 1)
        )
        html = links + "<table><tr><th>Pos.</th><th>No.</th><th>Driver</th>"
        html += "<th>Team</th><th>Time / Retired</th></tr>" + rows + "</table>"
        return ResultRawSnapshot.from_text(html, context, NOW)


def test_complete_publication_cycle_is_idempotent_across_service_instances(session):
    seed = parse_seed(SEED)
    for number in (11, 12, 13):
        SnapshotRepository(session).save_validated(
            replace(seed, round_number=number, raw_content=f"before-{number}")
        )
    production_operations(session, lambda: datetime(2026, 9, 5, tzinfo=UTC)).next_forecasts(13)
    models = (
        SourceSnapshot,
        AssetSnapshot,
        ScoreBreakdownRecord,
        ForecastRunRecord,
        ForecastReviewRecord,
        ResultSourceSnapshot,
    )

    def run():
        operations = production_operations(
            session, lambda: NOW, PublishedFantasy(), PublishedResults()
        )
        return SeasonCycleService(
            session=session,
            clock=lambda: NOW,
            planner=lambda: (13,),
            operations=operations,
            sleeper=lambda _: None,
            notifier=lambda _: None,
        ).start(2026, "manual")

    first = run()
    counts = tuple(session.scalar(select(func.count(model.id))) for model in models)
    second = run()
    repeated = tuple(session.scalar(select(func.count(model.id))) for model in models)

    assert first.status == second.status == "succeeded"
    assert all(step.status == "succeeded" for step in second.steps)
    assert counts == repeated
    assert counts[2] > 0 and counts[3] == 6 and counts[4] == 99 and counts[5] == 3

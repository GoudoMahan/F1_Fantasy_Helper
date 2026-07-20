import argparse
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy.orm import Session

from app.db import SessionFactory
from app.domain.assets import DataConfidence
from app.services.ingestion import IngestionResult, IngestionService
from app.sources.base import SourceContext
from app.sources.fantasy_public import FantasyPublicAdapter

DEFAULT_MANIFEST = Path(__file__).with_name("2026_backfill_manifest.json")


class BackfillEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    round_number: int = Field(ge=1, le=30)
    event_name: str = Field(min_length=1, max_length=120)
    race_date: str
    status: Literal["completed", "upcoming"]
    source_url: HttpUrl
    confidence: DataConfidence


class BackfillManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    season: int
    calendar_source: HttpUrl
    results_source: HttpUrl
    events: tuple[BackfillEvent, ...]


def load_manifest(path: Path = DEFAULT_MANIFEST) -> BackfillManifest:
    manifest = BackfillManifest.model_validate_json(path.read_text(encoding="utf-8"), strict=True)
    rounds = [event.round_number for event in manifest.events]
    if len(rounds) != len(set(rounds)):
        raise ValueError("backfill manifest contains duplicate rounds")
    return manifest


def build_contexts(
    manifest: BackfillManifest,
    through_round: int,
) -> tuple[SourceContext, ...]:
    return tuple(
        SourceContext(
            season=manifest.season,
            round_number=event.round_number,
            event_name=event.event_name,
        )
        for event in manifest.events
        if event.round_number <= through_round
    )


def import_history(
    session: Session,
    manifest: BackfillManifest,
    through_round: int,
) -> tuple[IngestionResult, ...]:
    service = IngestionService(session)
    adapter = FantasyPublicAdapter()
    results = tuple(
        service.refresh(adapter, context)
        for context in build_contexts(manifest, through_round)
    )
    failed = [result for result in results if result.errors]
    if failed:
        raise RuntimeError(f"{len(failed)} official snapshots failed validation")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Import official 2026 F1 Fantasy history")
    parser.add_argument("--through-round", type=int, default=11)
    parser.add_argument("--validate", action="store_true")
    arguments = parser.parse_args()
    manifest = load_manifest()
    if arguments.validate:
        print(f"validated {len(manifest.events)} event sources")
        return
    with SessionFactory() as session:
        results = import_history(session, manifest, arguments.through_round)
    imported = sum(result.status == "imported" for result in results)
    reused = sum(result.status == "reused" for result in results)
    print(f"official history ready: imported={imported}, reused={reused}")


if __name__ == "__main__":
    main()

from datetime import UTC, datetime
from pathlib import Path

from app.domain.assets import DataConfidence, NormalizedBatch
from app.seed.load_seed import parse_seed_text
from app.sources.base import (
    RawSnapshot,
    RawSnapshotMetadata,
    SourceContext,
    ValidationReport,
    validate_asset_batch,
)


class ManualJsonAdapter:
    confidence = DataConfidence.MANUAL

    def __init__(self, *, import_root: Path, filename: str) -> None:
        self._import_root = import_root
        self._filename = filename

    def fetch(self, context: SourceContext) -> RawSnapshot:
        path = _resolve_import_path(self._import_root, self._filename)
        metadata = RawSnapshotMetadata(
            source_url=f"manual://{Path(self._filename).as_posix()}",
            fetched_at=datetime.fromtimestamp(path.stat().st_mtime, tz=UTC),
            context=context,
        )
        return RawSnapshot.from_text(path.read_text(encoding="utf-8"), metadata)

    def parse(self, raw: RawSnapshot) -> NormalizedBatch:
        batch = parse_seed_text(raw.text)
        context = raw.metadata.context
        if (batch.season, batch.round_number) != (context.season, context.round_number):
            raise ValueError("manual file does not match requested season and round")
        return batch

    def validate(self, batch: NormalizedBatch) -> ValidationReport:
        return validate_asset_batch(batch)


def _resolve_import_path(import_root: Path, filename: str) -> Path:
    root = import_root.resolve()
    candidate = (root / filename).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError("manual file must be inside the import directory")
    if candidate.suffix.casefold() != ".json":
        raise ValueError("manual import must be a JSON file")
    return candidate

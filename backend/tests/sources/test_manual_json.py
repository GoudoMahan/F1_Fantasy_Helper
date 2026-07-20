import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.sources.base import SourceContext
from app.sources.manual_json import ManualJsonAdapter

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_reads_validated_json_only_from_import_directory(tmp_path: Path) -> None:
    # Arrange
    import_root = tmp_path / "imports"
    import_root.mkdir()
    shutil.copyfile(SEED_PATH, import_root / "round_11.json")
    context = SourceContext(season=2026, round_number=11, event_name="Hungarian Grand Prix")
    adapter = ManualJsonAdapter(import_root=import_root, filename="round_11.json")

    # Act
    raw = adapter.fetch(context)
    batch = adapter.parse(raw)
    report = adapter.validate(batch)

    # Assert
    assert report.is_complete
    assert len(batch.assets) == 33
    assert raw.metadata.source_url == "manual://round_11.json"
    assert raw.metadata.fetched_at <= datetime.now(UTC)


def test_rejects_path_outside_import_directory(tmp_path: Path) -> None:
    # Arrange
    import_root = tmp_path / "imports"
    import_root.mkdir()
    adapter = ManualJsonAdapter(import_root=import_root, filename="../secret.json")
    context = SourceContext(season=2026, round_number=11, event_name="Hungary")

    # Act and Assert
    with pytest.raises(ValueError, match="inside the import directory"):
        adapter.fetch(context)


def test_rejects_manual_file_for_different_round(tmp_path: Path) -> None:
    # Arrange
    import_root = tmp_path / "imports"
    import_root.mkdir()
    shutil.copyfile(SEED_PATH, import_root / "round_11.json")
    adapter = ManualJsonAdapter(import_root=import_root, filename="round_11.json")
    context = SourceContext(season=2026, round_number=12, event_name="British Grand Prix")

    # Act
    raw = adapter.fetch(context)

    # Assert
    with pytest.raises(ValueError, match="does not match requested season and round"):
        adapter.parse(raw)

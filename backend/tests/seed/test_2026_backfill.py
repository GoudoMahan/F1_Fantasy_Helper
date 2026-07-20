from pathlib import Path

from app.seed.import_2026 import build_contexts, load_manifest

MANIFEST_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_backfill_manifest.json"


def test_manifest_covers_every_available_official_fantasy_round() -> None:
    # Arrange and Act
    manifest = load_manifest(MANIFEST_PATH)

    # Assert
    assert [event.round_number for event in manifest.events] == list(range(1, 12))
    assert all(event.source_url.host == "fantasy.formula1.com" for event in manifest.events)
    assert all(event.confidence == "verified_public" for event in manifest.events)
    assert [event.status for event in manifest.events[:10]] == ["completed"] * 10
    assert manifest.events[-1].status == "upcoming"


def test_contexts_keep_official_event_names_and_round_numbers() -> None:
    # Arrange
    manifest = load_manifest(MANIFEST_PATH)

    # Act
    contexts = build_contexts(manifest, through_round=11)

    # Assert
    assert len(contexts) == 11
    assert contexts[0].event_name == "Australian Grand Prix"
    assert contexts[9].event_name == "Belgian Grand Prix"
    assert contexts[10].event_name == "Hungarian Grand Prix"

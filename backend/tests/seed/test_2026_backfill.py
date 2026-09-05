from datetime import UTC, datetime
from pathlib import Path

from app.seed.import_2026 import (
    build_contexts,
    load_event_calendar,
    load_manifest,
    select_next_event,
)

MANIFEST_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_backfill_manifest.json"
EVENTS_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_events.json"


def test_manifest_covers_every_available_official_fantasy_round() -> None:
    # Arrange and Act
    manifest = load_manifest(MANIFEST_PATH)

    # Assert
    assert [event.round_number for event in manifest.events] == list(range(1, 14))
    assert all(event.source_url.host == "fantasy.formula1.com" for event in manifest.events)
    assert all(event.confidence == "verified_public" for event in manifest.events)
    assert manifest.events[-1].event_name == "Italian Grand Prix"
    assert manifest.events[-1].snapshot_phase == "pre_event"


def test_next_event_is_derived_from_race_date_instead_of_stored_status() -> None:
    # Arrange
    calendar = load_event_calendar(EVENTS_PATH)

    # Act
    event = select_next_event(
        calendar.events,
        datetime(2026, 8, 30, 12, tzinfo=UTC),
    )

    # Assert
    assert event is not None
    assert event.round_number == 13
    assert event.event_name == "Italian Grand Prix"


def test_event_calendar_covers_official_2026_races() -> None:
    # Arrange and Act
    calendar = load_event_calendar(EVENTS_PATH)

    # Assert
    assert [event.round_number for event in calendar.events] == list(range(1, 24))
    assert calendar.events[11].event_name == "Dutch Grand Prix"
    assert calendar.events[15].event_name == "Bahrain Grand Prix"
    assert calendar.events[-1].event_name == "Abu Dhabi Grand Prix"


def test_event_calendar_records_official_fantasy_lock_deadlines() -> None:
    # Arrange and Act
    calendar = load_event_calendar(EVENTS_PATH)

    # Assert: Sprint weekends lock at Sprint start; standard weekends lock at Qualifying start.
    china = calendar.events[1]
    italy = calendar.events[12]
    assert china.lock_session == "sprint"
    assert china.lock_at == datetime(2026, 3, 14, 3, tzinfo=UTC)
    assert italy.lock_session == "qualifying"
    assert italy.lock_at == datetime(2026, 9, 5, 14, tzinfo=UTC)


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

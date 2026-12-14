import json
from datetime import UTC, datetime

from app.domain.assets import AssetKind, SnapshotPhase
from app.sources.base import RawSnapshot, RawSnapshotMetadata, SourceContext
from app.sources.fantasy_public import FantasyPublicAdapter


def _player(
    name: str,
    skill: int,
    overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    player: dict[str, object] = {
        "Skill": skill,
        "Value": 5.0,
        "OldPlayerValue": 5.0,
        "FUllName": name,
        "TeamName": "Test Team",
        "OverallPpints": "0.00",
        "GamedayPoints": "0.00",
        "SelectedPercentage": "1",
        "IsActive": "1",
    }
    player.update(overrides or {})
    return player


def _complete_feed() -> str:
    drivers = [
        _player(
            "Kimi Antonelli",
            1,
            {
                "Value": 25.6,
                "OldPlayerValue": 25.3,
                "OverallPpints": "401.00",
                "GamedayPoints": "28.00",
                "SelectedPercentage": "37",
                "TeamName": "Mercedes",
            },
        )
    ]
    drivers.extend(_player(f"Driver {index:02}", 1) for index in range(2, 23))
    constructors = [
        _player(
            f"Constructor {index:02}",
            2,
            {"Value": 10.0, "OldPlayerValue": 9.4, "TeamName": ""},
        )
        for index in range(1, 12)
    ]
    return json.dumps({"Data": {"Value": [*drivers, *constructors]}})


def test_parses_complete_official_asset_feed() -> None:
    # Arrange
    context = SourceContext(
        season=2026,
        round_number=11,
        event_name="Hungarian Grand Prix",
        snapshot_phase=SnapshotPhase.FINAL,
    )
    raw = RawSnapshot.from_text(
        _complete_feed(),
        RawSnapshotMetadata(
            source_url="https://fantasy.formula1.com/feeds/drivers/11_en.json",
            fetched_at=datetime(2026, 7, 20, tzinfo=UTC),
            context=context,
        ),
    )
    adapter = FantasyPublicAdapter()

    # Act
    batch = adapter.parse(raw)
    report = adapter.validate(batch)

    # Assert
    kimi = next(asset for asset in batch.assets if asset.name == "Kimi Antonelli")
    assert report.is_complete
    assert report.driver_count == 22
    assert report.constructor_count == 11
    assert kimi.kind is AssetKind.DRIVER
    assert kimi.price_tenths == 256
    assert kimi.round_change_tenths == 3
    assert kimi.season_points == 401
    assert kimi.round_points == 28
    assert kimi.selection_percent == 37
    assert batch.snapshot_phase is SnapshotPhase.FINAL


def test_blank_selection_is_unknown_while_zero_is_preserved() -> None:
    payload = json.loads(_complete_feed())
    payload["Data"]["Value"][1].update(FUllName="Ryo Hirakawa", SelectedPercentage="")
    payload["Data"]["Value"][2]["SelectedPercentage"] = "0"
    raw = RawSnapshot.from_text(
        json.dumps(payload),
        RawSnapshotMetadata(
            source_url="fixture://substitute",
            fetched_at=datetime(2026, 11, 2, tzinfo=UTC),
            context=SourceContext(season=2026, round_number=19, event_name="Mexico"),
        ),
    )
    adapter = FantasyPublicAdapter()

    batch = adapter.parse(raw)

    assert adapter.validate(batch).is_complete
    assert batch.assets[1].selection_percent is None
    assert batch.assets[2].selection_percent == 0


def test_duplicate_asset_name_fails_validation() -> None:
    # Arrange
    payload = json.loads(_complete_feed())
    payload["Data"]["Value"][1]["FUllName"] = "Kimi Antonelli"
    raw = RawSnapshot.from_text(
        json.dumps(payload),
        RawSnapshotMetadata(
            source_url="fixture://duplicate",
            fetched_at=datetime(2026, 7, 20, tzinfo=UTC),
            context=SourceContext(season=2026, round_number=11, event_name="Hungary"),
        ),
    )

    # Act
    report = FantasyPublicAdapter().validate(FantasyPublicAdapter().parse(raw))

    # Assert
    assert not report.is_complete
    assert "duplicate asset names" in report.errors


def test_inactive_historical_assets_are_excluded_from_current_snapshot() -> None:
    # Arrange
    payload = json.loads(_complete_feed())
    inactive = _player("Kimi Antonelli", 1, {"IsActive": "0"})
    payload["Data"]["Value"].append(inactive)
    raw = RawSnapshot.from_text(
        json.dumps(payload),
        RawSnapshotMetadata(
            source_url="fixture://inactive",
            fetched_at=datetime(2026, 8, 30, tzinfo=UTC),
            context=SourceContext(season=2026, round_number=13, event_name="Italy"),
        ),
    )

    # Act
    batch = FantasyPublicAdapter().parse(raw)
    report = FantasyPublicAdapter().validate(batch)

    # Assert
    assert report.is_complete
    assert len(batch.assets) == 33

from app.services.budget_projections import Point, project


def test_uses_only_contiguous_windows_and_cumulative_changes():
    history = [Point(n, 1, "driver", price, 25, change)
               for n, (price, change) in enumerate(
                   [(100, 0), (101, 1), (103, 2), (107, 4), (106, -1)], 1)]
    # Other kind, a gap, and a repricing must not add samples to the driver's group.
    history.extend(Point(n, 2, "constructor", 100 + n, 25, 1) for n in range(1, 6))
    history.extend(Point(n, 3, "driver", 100, 25, 0) for n in (1, 2, 4))
    history.append(Point(5, 3, "driver", 140, 0, 1))
    items = {item.asset_id: item for item in project(history, 5)}
    assert items[1].samples == (3, 2, 1)
    assert items[1].changes_tenths == (2, 4.5, 5)
    assert items[2].changes_tenths == (1, 2, 3)
    assert 3 not in items


def test_replay_ignores_outcomes_after_cutoff_and_limits_floor():
    rows = [Point(n, 1, "driver", 60 - n * 6, 0, -6) for n in range(1, 6)]
    item = project(rows, 4)[0]
    assert item.samples == (2, 1, 0)
    assert item.changes_tenths[:2] == (-6, -6)
    assert project(rows, 5)[0].changes_tenths == (0, 0, 0)

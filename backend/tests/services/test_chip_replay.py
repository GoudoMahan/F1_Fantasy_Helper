from app.services.budget_projections import Point
from app.services.chip_replay import best_scores


def test_independent_chip_ceilings_use_opening_prices_and_distinct_boosts():
    drivers = [Point(2, i, "driver", 103, pts, 3)
               for i, pts in enumerate([1, 2, 3, 4, 5, 10])]
    teams = [Point(2, i, "constructor", price, pts, 0)
             for i, price, pts in [(6, 100, 7), (7, 100, 8), (8, 150, 20)]]
    held = {0, 1, 2, 3, 4, 6, 7}
    scores = best_scores(drivers + teams, held, 700, 0)
    # Normal: 24 + 15 + 10 - 10 = 39. Wildcard saves 10.
    # Limitless: 24 + 28 + 10 = 62. 3x adds 10 + 5 over normal.
    assert scores == (39, 10, 23, 15)
    assert best_scores(drivers + teams, held, 699, 0) is None
    assert best_scores(drivers[1:] + teams, held, 700, 0) is None
    assert best_scores(drivers + teams, held, 700, 1) == (49, 0, 13, 15)

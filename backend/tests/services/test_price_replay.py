from app.jobs.price_replay import Result, evaluate, signals
from app.jobs.price_validation import estimate, replay


def test_price_signals_use_previous_results_at_exact_threshold():
    history = [Result(9, 102, 0), Result(11, 100, -2)]
    guesses = signals(history)
    assert guesses["points_per_m"] == 1
    assert guesses["persist"] == -1


def test_replay_excludes_listing_repricing_and_return_after_gap(tmp_path):
    path = tmp_path / "rounds.csv"
    path.write_text(
        "round,asset_id,kind,points,price_M,feed_delta_M\n"
        "1,1,driver,12,10,10\n"
        "2,1,driver,12,10.2,0.2\n"
        "3,1,driver,-20,10.4,0.2\n"
        "4,1,driver,12,13,0.2\n"
        "5,1,driver,12,13.2,0.2\n"
        "7,1,driver,12,13.4,0.2\n",
        encoding="utf-8",
    )
    metrics = evaluate(path, first_round=1)
    assert metrics["driver", "points_per_m"] == (1, 1, 0.1)
    assert metrics["driver", "persist"] == (1, 1, 0.1)


def test_probabilities_respect_observed_bounds_and_smoothing():
    lower = estimate([-6, -2, 6], 30)
    upper = estimate([-6, 2, 6], 340)
    assert lower.probabilities == (0, 0.6, 0.4)
    assert upper.probabilities == (0.4, 0.6, 0)
    assert lower.expected_m == 0.2
    assert upper.expected_m == -0.2
    assert lower.median_m == upper.median_m == 0.0


def test_price_training_waits_for_entire_round():
    rows = [
        {"round": str(number), "asset_id": asset, "kind": "driver",
         "price_M": str(10 + number), "feed_delta_M": "1", "points": "20"}
        for number in range(1, 5) for asset in ("1", "2")
    ]
    results = list(replay(rows, first_round=3))
    assert [item[1].samples for item in results] == [0, 0, 2, 2]

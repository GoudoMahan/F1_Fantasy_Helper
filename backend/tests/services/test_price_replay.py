from app.jobs.price_replay import Result, evaluate, signals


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

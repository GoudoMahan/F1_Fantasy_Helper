import pytest

from app.jobs import score_validation as job


def test_swapped_ids_and_unicode_variants_do_not_swap_race_status():
    rows = [(1, 36, "Rafael Câmara", "classified"), (1, 35, "Hirakawa", "not_classified")]
    statuses = job.match_results({35: " Rafael Câmara ", 36: "Hirakawa"}, rows)
    assert statuses == {(1, 35): "classified", (1, 36): "not_classified"}


def test_ambiguous_or_unknown_names_never_fall_back_to_local_id():
    with pytest.raises(ValueError, match="ambiguous"):
        job.match_results({1: "A"}, [(1, 1, "A", "classified"), (2, 2, "a", "classified")])
    with pytest.raises(ValueError, match="unmatched"):
        job.match_results({1: "A"}, [(1, 1, "B", "classified")])


def test_future_score_is_not_used_and_missing_result_is_not_a_retirement():
    history = {1: 10, 2: 10, 3: -20, 4: 100}
    statuses = {(1, 1): "classified", (2, 1): "classified", (3, 1): "not_classified"}
    formats = dict.fromkeys(history, "qualifying")
    predictions = job.predict(1, "driver", history, statuses, formats, 4)
    assert predictions["finish"].expected == 0
    assert predictions["all"].expected == -3.25
    del statuses[3, 1]
    with pytest.raises(ValueError, match="missing"):
        job.predict(1, "driver", history, statuses, formats, 4)

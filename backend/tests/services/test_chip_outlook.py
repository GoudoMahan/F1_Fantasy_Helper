from app.services import chip_outlook


def test_limitless_reverts_and_wildcard_keeps_appreciating_asset():
    # Driver 8 costs 10 more than 1. A permanent swap makes a further 5 in value.
    prices = {i: 50 for i in range(1, 9)}
    prices[8] = 60
    scores = {i: 10 for i in prices}
    scores[8] = 15
    paths = chip_outlook.compare_paths(
        frozenset(range(1, 8)), 360, 0, {6, 7},
        [prices, {**prices, 8: 65}], [scores, scores], (),
    )
    by_chip = {path["chip"]: path for path in paths}
    assert by_chip["limitless"]["budgets"] == [360, 360]
    assert by_chip["wildcard"]["budgets"] == [360, 365]
    # 80 per round without a chip. Driver 8 lifts that to 90, but at 65
    # cannot be bought in round two with just 10 cash and a 50 sale.
    assert by_chip["limitless"]["now_gain"] == 10
    assert by_chip["wildcard"]["now_gain"] == 20
    assert by_chip["wildcard"]["later_gain"] == 0

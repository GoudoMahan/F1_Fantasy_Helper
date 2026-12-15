from dataclasses import replace

import pytest

from app.jobs import season_comparison as sc


def test_opening_uses_only_the_preseason_market_and_honors_ties():
    board = sc.opening()
    assert len(board) == 33
    assert board["Max Verstappen"].expected == pytest.approx(34.23)
    assert board["Mercedes"].expected == pytest.approx(82.08)
    assert board["Arvid Lindblad"].expected == board["Franco Colapinto"].expected
    assert board["Valtteri Bottas"].expected < 0
    assert all(x.direction is None for x in board.values())


def test_later_scores_and_prices_do_not_change_prior_calls_or_selections():
    data = sc.load_rounds()
    before = sc.calls(data, 3)
    assert "Liam Lawson" in before["base"]
    assert before["base"]["Kimi Antonelli"].price == 235
    after = dict(data)
    after[3] = {"Kimi Antonelli": replace(data[3]["Kimi Antonelli"], points=900, price=10)}
    assert sc.calls(after, 3) == before
    assert sc.calls({1: data[1], 2: data[2]}, 3) == before
    assert sc.calls(data, 12)["base"].keys() == data[11].keys()
    assert "Isack Hadjar" in sc.calls(data, 12)["candidate"]
    assert "Yuki Tsunoda" not in sc.calls(data, 12)["candidate"]


def test_joint_search_includes_boost_and_counts_transfer_fees():
    board = sc.opening()
    prices = {name: replace(x, price=100, expected=0, risk=0) for name, x in board.items()}
    prices["Mercedes"] = replace(prices["Mercedes"], price=110, expected=15)
    prices["Max Verstappen"] = replace(prices["Max Verstappen"], price=110, expected=10)
    separate = sc.choose(prices, 710, joint=False)
    joint = sc.choose(prices, 710, joint=True)
    assert "Mercedes" in separate.names
    assert "Mercedes" not in joint.names
    assert joint.boost == "Max Verstappen"
    assert len(set(joint.names)) == 7 and joint.cost == 710
    assert sc.choose(prices, 710, joint=True, held=separate.names, free=0).names == separate.names
    with pytest.raises(ValueError):
        sc.choose(prices, 699, joint=True)


def test_missing_or_repriced_seat_prevents_settlement():
    board = sc.opening()
    actual = sc.load_rounds()[1]
    pick = sc.choose(board, 1000, joint=True)
    expected = sum(actual[k].points for k in pick.names) + actual[pick.boost].points
    assert sc.settle(pick, actual, board) == expected
    assert sc.settle(replace(pick, fee=10), actual, board) == expected - 10
    altered = dict(actual)
    altered.pop(pick.boost)
    assert sc.settle(pick, altered, board) is None
    altered[pick.boost] = replace(actual[pick.boost], price=10)
    assert sc.settle(pick, altered, board) is None


def test_replay_keeps_cold_start_separate_and_excludes_price_breaks():
    rows, decisions = sc.replay(sc.load_rounds())
    assert sum(r.number == 1 for r in rows) == 33
    assert sum(r.number > 1 for r in rows) == 722
    assert [d.number for d in decisions] == list(range(1, 24))
    assert all(r.direction is None for r in rows if r.number == 1)
    assert all(r.direction is None for r in rows
               if r.name == "Liam Lawson" and r.number in (12, 15))
    assert all(d.hold is not None or d.delta is None for d in decisions)

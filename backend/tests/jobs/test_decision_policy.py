from dataclasses import replace

import pytest

from app.domain.assets import AssetKind
from app.forecasting.opening_2026 import Call
from app.jobs.season_comparison import Actual, load_rounds
from app.optimization.replay_selection import Pick


@pytest.fixture
def policy():
    from app.jobs import decision_policy
    return decision_policy


def market():
    return {
        name: Call(AssetKind.DRIVER if name < "T" else AssetKind.CONSTRUCTOR,
                   100, score, 0, 0, 0, 0)
        for name, score in zip("ABCDEFTU", (20, 19, 18, 17, 1, 14, 60, 50), strict=True)
    }


OLD = Pick(tuple("ABCDETU"), "D", 670, 0)


def test_hurdle_compares_after_fee_and_allows_free_boost_change(policy):
    board = market()
    wallet = policy.Wallet(OLD, 0, 0)
    choices = policy.decide(board, board, wallet, {})
    assert choices["base"].fee == 10
    assert choices["hold"] == replace(OLD, cost=700)
    assert choices["reboost"] == replace(OLD, cost=700, boost="A")
    assert choices["hurdle"] == choices["reboost"]  # 13 less 10 is below 5
    free = policy.decide(board, board, replace(wallet, free=2), {})
    assert free["hurdle"] == free["base"]
    assert "F" in free["base"].names


def test_smoothing_changes_only_driver_boost(policy):
    board = market()
    other = {**board, "B": replace(board["B"], expected=21)}
    picks = policy.decide(board, other, policy.Wallet(OLD, 0, 2), {})
    assert picks["smooth"] == replace(picks["base"], boost="B")


def test_future_value_is_not_spendable_and_cannot_sacrifice_over_five(policy):
    board = market()
    wallet = policy.Wallet(OLD, 0, 2)
    picks = policy.decide(board, board, wallet, {"E": 100})
    assert picks["growth"] == picks["base"]
    board["F"] = replace(board["F"], expected=2)
    assert "E" in policy.decide(board, board, wallet, {"E": 6})["growth"].names
    board["E"] = replace(board["E"], price=99)
    assert "F" not in policy.decide(board, board, wallet, {"F": 100})["growth"].names


def test_rollover_marks_to_market_keeps_cash_and_never_rebills_transfers(policy):
    board = market()
    wallet = policy.Wallet(OLD, 25, 0)
    pick = policy.decide(board, board, wallet, {})["base"]
    assert pick.fee == 10
    after = wallet.advance(pick, board)
    assert after.held == replace(pick, fee=0)
    assert after.cash == 25 and after.free == 2
    board["F"] = replace(board["F"], price=108)
    assert after.budget(board) == 733
    assert after.advance(replace(pick, cost=708, fee=0), board).free == 3
    assert policy.Wallet().advance(pick, board).free == 2


def test_growth_uses_only_earlier_rounds_and_never_rewards_finale(policy):
    data = load_rounds()
    history = {n: data[n] for n in range(1, 9)}
    assert policy.growth_forecast(history, 9) == policy.growth_forecast(data, 9)
    assert any(policy.growth_forecast(history, 9).values())
    for n in (1, 2, 3, 23):
        assert policy.growth_forecast(data, n) == {}


def test_followup_requires_continuous_holdings_and_scores_the_next_pick(policy):
    board = market()
    wallet = policy.Wallet(OLD, 0, 2)
    actual = {k: Actual(i, v.kind, 1, v.price, 0) for i, (k, v) in enumerate(board.items())}
    actual["F"] = replace(actual["F"], points=5)
    assert policy.followup(wallet, board, actual) == 12
    del actual["E"]  # Even if sold, inherited price cannot be verified.
    assert policy.followup(wallet, board, actual) is None


def test_ledger_starts_fresh_after_a_gap_and_pairs_only_continuous_scores(policy, monkeypatch):
    board = market()
    monkeypatch.setattr(policy, "calls", lambda *_: {"base": board, "candidate": board})
    actual = {k: Actual(i, v.kind, 1, v.price, 0) for i, (k, v) in enumerate(board.items())}
    broken = {**actual, "F": replace(actual["F"], price=111)}
    ledger = list(policy.ledger({1: actual, 2: actual, 3: broken, 4: actual}))
    rows = {(r["round"], r["policy"]): r for r in ledger}
    assert len(rows) == 14
    assert rows[1, "base"]["two_round_net"] == 16
    assert rows[2, "hold"]["next_budget_m"] == 100
    assert rows[2, "hold"]["two_round_net"] is None
    assert rows[3, "base"]["net"] is None
    assert rows[4, "base"]["two_round_net"] is None
    assert (4, "hold") not in rows
    smaller = list(policy.ledger({1: actual, 2: broken, 3: actual}, initial_m=95))
    for row in (smaller[0], smaller[-1]):
        assert row["initial_m"] == 95 and row["cash_m"] == 25
        assert row["transfers"] is None

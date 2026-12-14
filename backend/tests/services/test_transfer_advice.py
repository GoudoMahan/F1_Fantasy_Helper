from app.services.transfer_advice import TransferScenario, evaluate_transfer


def test_unchanged_team_does_not_pay_uncertainty_buffer() -> None:
    ids = frozenset(range(7))
    advice = evaluate_transfer(TransferScenario(
        current_ids=ids, recommended_ids=ids, current_expected=110,
        recommended_expected=110, uncertainty_buffer=3,
    ))
    assert advice.action == "keep"
    assert advice.conservative_net_gain == advice.uncertainty_buffer == 0


def test_extra_transfer_requires_gain_above_penalty_and_uncertainty_buffer() -> None:
    # Arrange and Act
    advice = evaluate_transfer(
        TransferScenario(
            current_ids=frozenset({1, 2, 3, 4, 5, 6, 7}),
            recommended_ids=frozenset({1, 2, 3, 4, 8, 9, 10}),
            current_expected=100,
            recommended_expected=113,
            uncertainty_buffer=4,
        )
    )

    # Assert
    assert advice.transfer_count == 3
    assert advice.transfer_penalty == 10
    assert advice.conservative_net_gain == -1
    assert advice.action == "keep"


def test_two_free_transfers_can_be_recommended_without_penalty() -> None:
    # Arrange and Act
    advice = evaluate_transfer(
        TransferScenario(
            current_ids=frozenset({1, 2, 3, 4, 5, 6, 7}),
            recommended_ids=frozenset({1, 2, 3, 4, 5, 8, 9}),
            current_expected=100,
            recommended_expected=108,
            uncertainty_buffer=2,
        )
    )

    # Assert
    assert advice.transfer_count == 2
    assert advice.transfer_penalty == 0
    assert advice.conservative_net_gain == 6
    assert advice.action == "transfer"

from dataclasses import dataclass
from typing import Literal

from app.optimization.search import transfer_cost


@dataclass(frozen=True, kw_only=True)
class TransferScenario:
    current_ids: frozenset[int]
    recommended_ids: frozenset[int]
    current_expected: float
    recommended_expected: float
    uncertainty_buffer: float
    free_transfers: int = 2


@dataclass(frozen=True, kw_only=True)
class TransferAdvice:
    action: Literal["keep", "transfer"]
    outgoing_ids: tuple[int, ...]
    incoming_ids: tuple[int, ...]
    transfer_count: int
    transfer_penalty: int
    raw_point_gain: float
    uncertainty_buffer: float
    conservative_net_gain: float


def evaluate_transfer(scenario: TransferScenario) -> TransferAdvice:
    outgoing = tuple(sorted(scenario.current_ids - scenario.recommended_ids))
    incoming = tuple(sorted(scenario.recommended_ids - scenario.current_ids))
    transfer_count = len(outgoing)
    penalty = transfer_cost(transfer_count, scenario.free_transfers)
    raw_gain = scenario.recommended_expected - scenario.current_expected
    buffer = scenario.uncertainty_buffer if transfer_count else 0.0
    conservative = round(raw_gain - penalty - buffer, 2)
    return TransferAdvice(
        action="transfer" if conservative > 0 else "keep",
        outgoing_ids=outgoing,
        incoming_ids=incoming,
        transfer_count=transfer_count,
        transfer_penalty=penalty,
        raw_point_gain=round(raw_gain, 2),
        uncertainty_buffer=buffer,
        conservative_net_gain=round(conservative, 2),
    )

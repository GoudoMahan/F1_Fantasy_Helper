from dataclasses import dataclass

from app.optimization.models import CandidateAsset


@dataclass(frozen=True, kw_only=True)
class StrategyAdviceInput:
    selected_driver_ids: frozenset[int]
    active_chip: str | None
    used_chips: frozenset[str]
    candidates: tuple[CandidateAsset, ...]
    transfer_penalty: int


@dataclass(frozen=True, kw_only=True)
class StrategyAdvice:
    boost_driver_id: int
    chip_recommendation: str | None
    chip_reason: str


def recommend_strategy(context: StrategyAdviceInput) -> StrategyAdvice:
    drivers = tuple(
        item for item in context.candidates if item.asset_id in context.selected_driver_ids
    )
    ranked = sorted(drivers, key=lambda item: -item.expected)
    boost = ranked[0]
    chip, reason = _chip_recommendation(context)
    if chip == "x3_boost":
        boost = ranked[1]
        reason = f"三倍给 {ranked[0].name}，普通双倍给 {boost.name}。{reason}"
    return StrategyAdvice(
        boost_driver_id=boost.asset_id,
        chip_recommendation=chip,
        chip_reason=reason,
    )


def _chip_recommendation(context: StrategyAdviceInput) -> tuple[str | None, str]:
    if context.active_chip == "limitless":
        return "limitless", (
            "按当前策略不限预算、免转会扣分，下轮恢复原阵容。"
            "提交前仍需在 F1 Fantasy 官方页面确认"
        )
    if context.active_chip:
        return context.active_chip, "按当前策略启用；提交前仍需在 F1 Fantasy 官方页面确认"
    if context.transfer_penalty > 0 and "wildcard" not in context.used_chips:
        return "wildcard", "可避免本轮额外转会扣分；建议结合后续赛历再决定"
    return None, "本轮没有足够证据使用 Chip，建议保留"

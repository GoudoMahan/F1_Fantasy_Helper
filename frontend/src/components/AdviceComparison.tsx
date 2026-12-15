import type { PersonalAdvice, PersonalTeam } from "../api/intelligenceTypes";
import type { AssetItem } from "../api/types";
import { projectedChange, useBudgetProjections } from "./budgetProjection";
import "./decision.css";

interface Props {
  team: PersonalTeam;
  advice: PersonalAdvice;
  assets: AssetItem[];
}

function reason(advice: PersonalAdvice) {
  if (!advice.transferCount) return "本轮没有更合适的替换组合，保留原阵容。";
  const delta = advice.rawPointGain.toFixed(1);
  return advice.action === "transfer"
    ? `候选阵容预计提高 ${delta} 分，扣除转会费和不确定性缓冲后仍有收益。`
    : `候选阵容预计分差 ${delta} 分，扣分后不足以覆盖不确定性缓冲，建议不换人。`;
}

function money(tenths: number) {
  return (tenths / 10).toFixed(1) + "M";
}

function boostNote({ team, assets, advice }: Props) {
  if (team.activeChip === "autopilot") return "已启用 Autopilot，双倍车手仅供参考。";
  const current = assets.find(x => x.id === team.boostedDriverId);
  if (!current) return `建议双倍：${advice.boostDriver.name}。`;
  return current.id === advice.boostDriver.assetId
    ? `已设双倍：${current.name}，与建议一致。`
    : `已设双倍：${current.name}，建议改为 ${advice.boostDriver.name}。`;
}

export function AdviceComparison({ team, advice, assets }: Props) {
  const limitless = team.activeChip === "limitless" && advice.targetRound !== 1;
  const held = assets.filter(asset => team.assetIds.includes(asset.id));
  const adjusted = [...team.assetIds.filter(id => !advice.outgoing.some(x => x.assetId === id)),
    ...advice.incoming.map(x => x.assetId)];
  const proposed = assets.filter(asset => adjusted.includes(asset.id));
  const cash = (items: AssetItem[]) => items.length !== 7 ? "—"
    : money(team.budgetTenths - items.reduce((sum, x) => sum + x.priceTenths, 0));
  return <div className="decision">
    <p><strong>{team.name}</strong> · {reason(advice)}</p>
    <p>{boostNote({ team, assets, advice })}</p>
    <table className="decision-table" aria-label="转会方案对照">
      <thead><tr><th scope="col">本轮方案</th><th scope="col">不换人</th><th scope="col">候选阵容</th></tr></thead>
      <tbody>
        <tr><th scope="row">转会次数</th><td>0</td><td>{advice.transferCount}</td></tr>
        <tr><th scope="row">转会扣分</th><td>0</td><td>{advice.transferPenalty}</td></tr>
        <tr><th scope="row">预计净分</th><td>{advice.currentExpected.toFixed(1)}</td>
          <td>{(advice.recommendedExpected - advice.transferPenalty).toFixed(1)}</td></tr>
        <tr><th scope="row">剩余现金</th><td>{cash(held)}</td><td>{limitless ? "不限预算" : cash(proposed)}</td></tr>
        {advice.targetRound < 23 && <BudgetRow held={held} proposed={limitless ? held : proposed}
          budget={team.budgetTenths} round={advice.targetRound} />}
      </tbody>
    </table>
    <small>预计净分不含倍率，已扣转会费。保守净收益另减不确定性缓冲。
      {limitless && "Limitless 只在本轮生效，下站恢复原阵容。"}
      {advice.targetRound < 23 ? "下站预算按持仓历史涨跌中位数估计，每项至少需 5 个样本。" : "赛季收官，暂无下站预算。"}
    </small>
  </div>;
}

function BudgetRow({ held, proposed, budget, round }: {
  held: AssetItem[]; proposed: AssetItem[]; budget: number; round: number;
}) {
  const query = useBudgetProjections();
  const estimate = (assets: AssetItem[]) => {
    if (query.isPending) return "估算中…";
    if (query.isError) return "暂不可用";
    if (query.data.seasonEnded) return "赛季已结束";
    if (query.data.season !== 2026 || query.data.throughRound !== round - 1) return "轮次不匹配";
    const change = projectedChange(query.data, assets, 0);
    return typeof change === "number" ? money(budget + change) : change;
  };
  return <tr aria-live="polite"><th scope="row">预计下站预算</th>
    <td>{estimate(held)}</td><td>{estimate(proposed)}</td></tr>;
}

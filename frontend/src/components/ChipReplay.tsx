import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { request } from "../api/client";
import type { PersonalTeam } from "../api/intelligenceTypes";

interface Round {
  roundNumber: number;
  eventName: string;
  base: number;
  wildcard: number;
  limitless: number;
  x3Boost: number;
}

const chips = [
  { key: "wildcard", id: "wildcard", label: "Wildcard" },
  { key: "limitless", id: "limitless", label: "Limitless" },
  { key: "x3Boost", id: "x3_boost", label: "3x Boost" },
] as const;

function signed(value: number) {
  return value > 0 ? `+${value}` : String(value);
}

function bestSchedule(rounds: Round[], used: string[]) {
  type Plan = { gain: number; entries: string[] };
  const plans = new Map<number, Plan>([[0, { gain: 0, entries: [] }]]);
  for (const round of rounds) {
    // Only extend states from the preceding round: no two chips can share this race.
    for (const [mask, plan] of [...plans]) {
      chips.forEach(({ key, id, label }, index) => {
        const bit = 1 << index;
        if ((mask & bit) || used.includes(id) || round[key] <= 0) return;
        const gain = plan.gain + round[key];
        if (gain <= (plans.get(mask | bit)?.gain ?? 0)) return;
        plans.set(mask | bit, {
          gain, entries: [...plan.entries, `R${round.roundNumber} ${label} (+${round[key]})`],
        });
      });
    }
  }
  return [...plans.values()].reduce((best, plan) => plan.gain > best.gain ? plan : best);
}

export function ChipReplay({ team }: { team: PersonalTeam }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="budget-plan" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Chip 逐站复盘</summary>
      {open && <ReplayContent team={team} />}
    </details>
  );
}

interface Outlook {
  throughRound: number;
  historical: boolean;
  rounds: number[];
  options: { chip: string; nowGain: number; laterGain: number; laterRound: number | null; budgets: number[] }[];
}

function ChipWindow({ outlook }: { outlook?: Outlook | null }) {
  if (!outlook) return <p>暂无法推演。请检查赛前锁定时间、历史数据和截点预算。</p>;
  const { historical, rounds, options, throughRound } = outlook;
  return <>
    <h4>{historical ? "历史推演（非实时推荐）" : "赛前推演"} · 使用截至 R{throughRound} 的成绩</h4>
    <p>{rounds.map(n => `R${n}`).join(" → ")} · 每张卡单独模拟，比较整个窗口比不用卡多得的净分。沿用保存的预算、阵容和免费次数，排除已用卡，忽略预选卡。</p>
    {options.length ? <table aria-label="跨轮 Chip 收益推演">
      <thead><tr><th>Chip</th><th>首站用</th><th>保留</th><th>首站用 − 保留</th><th>首站用后的各站赛前预算</th></tr></thead>
      <tbody>{options.map(item => <tr key={item.chip}>
        <th>{chips.find(c => c.id === item.chip)?.label}</th>
        <td>{signed(item.nowGain)}</td>
        <td>{item.laterRound ? `R${item.laterRound} · ${signed(item.laterGain)}` : "不用 · 0"}</td>
        <td>{signed(Number((item.nowGain - item.laterGain).toFixed(2)))}</td>
        <td>{item.budgets.map(b => (b / 10).toFixed(1) + "M").join(" → ")}</td>
      </tr>)}</tbody>
    </table> : <p>三张模拟卡均已使用。</p>}
    <p>正差值倾向首站使用，负值倾向保留。按均衡模型估分，同赛制不足三站则用全部历史。逐次试换，非全局最优。持仓随估价更新，样本不足时价格不变。免转会卡后按两次免费转会估算。</p>
  </>;
}

function ReplayContent({ team }: { team: PersonalTeam }) {
  const [selected, setSelected] = useState<number>();
  const query = useQuery({
    queryKey: ["personal-teams", team.id, "chip-replay", team.budgetTenths, team.assetIds, team.freeTransfers, team.usedChips],
    queryFn: ({ signal }) => request<{ season: number; rounds: Round[]; outlook?: Outlook | null }>(
      `/api/personal-teams/${team.id}/chip-replay`, { signal },
    ),
  });
  if (query.isPending) return <p role="status">正在计算逐站收益…</p>;
  if (query.isError) return <p role="alert">Chip 复盘加载失败，请稍后重试。</p>;
  const rounds = [...query.data.rounds].sort((a, b) => a.roundNumber - b.roundNumber);
  const current = rounds.find((round) => round.roundNumber === selected) ?? rounds[0];
  const windowPanel = <ChipWindow outlook={query.data.outlook} />;
  if (!current) return <>{windowPanel}<p>暂无可比轮次。可能缺少赛果、当时阵容超预算或有资产未参赛。</p></>;
  const later = rounds.filter((round) => round.roundNumber > current.roundNumber);
  const plan = bestSchedule([current, ...later], team.usedChips);
  return (
    <>
      {windowPanel}
      <h4>赛后复盘</h4>
      <p>固定当前阵容、预算和免费转会次数，按赛后成绩逐站独立试算理论上限。跳过数据不足、超预算或有资产未参赛的轮次。</p>
      <div className="review-round-selector">
        <label>复盘轮次 <select aria-label="复盘轮次" value={current.roundNumber}
          onChange={(event) => setSelected(Number(event.target.value))}>
          {rounds.map((round) => (
            <option key={round.roundNumber} value={round.roundNumber}>R{round.roundNumber} · {round.eventName}</option>
          ))}
        </select></label>
        <span>{query.data.season} · 不用 Chip 的最优净分 {current.base} PTS</span>
      </div>
      <table aria-label="Chip 相对无卡阵容的增益（PTS）">
        <thead><tr><th>Chip</th><th>本轮增益</th><th>后续最佳</th><th>本轮 − 后续</th></tr></thead>
        <tbody>{chips.map(({ key, id, label }) => {
          const best = later.reduce<Round | undefined>((top, round) =>
            !top || round[key] > top[key] ? round : top, undefined);
          return (
            <tr key={id}>
              <th scope="row">{label}{team.usedChips.includes(id) && "（已用）"}</th>
              <td>{signed(current[key])}</td>
              <td>{best ? `${signed(best[key])} · R${best.roundNumber}` : "无后续可比"}</td>
              <td>{best ? signed(current[key] - best[key]) : "—"}</td>
            </tr>
          );
        })}</tbody>
      </table>
      <p>表中每张卡单独比较，负差值表示留到后续某站可多得分。旧价为零的资产不参与试算。</p>
      <h4>从 R{current.roundNumber} 起的联合排期 · {signed(plan.gain)} PTS</h4>
      <p>{plan.entries.join(" → ") || "没有可用且能增加得分的 Chip。"}</p>
      <p>排除已用卡，每站最多一张，每张最多一次。按固定阵容独立计算各站，不模拟跨站持仓变化。结果不代表实际战绩或赛前预测。</p>
    </>
  );
}

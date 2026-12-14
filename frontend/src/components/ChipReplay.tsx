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

export function ChipReplay({ team }: { team: PersonalTeam }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="budget-plan" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Chip 逐站复盘</summary>
      {open && <ReplayContent team={team} />}
    </details>
  );
}

function ReplayContent({ team }: { team: PersonalTeam }) {
  const [selected, setSelected] = useState<number>();
  const query = useQuery({
    queryKey: ["personal-teams", team.id, "chip-replay", team.budgetTenths, team.assetIds, team.freeTransfers],
    queryFn: ({ signal }) => request<{ season: number; rounds: Round[] }>(
      `/api/personal-teams/${team.id}/chip-replay`, { signal },
    ),
  });
  if (query.isPending) return <p role="status">正在计算逐站收益…</p>;
  if (query.isError) return <p role="alert">Chip 复盘加载失败，请稍后重试。</p>;
  const rounds = [...query.data.rounds].sort((a, b) => a.roundNumber - b.roundNumber);
  const current = rounds.find((round) => round.roundNumber === selected) ?? rounds[0];
  if (!current) return <p>暂无可比轮次。可能缺少赛果、当时阵容超预算或有资产未参赛。</p>;
  const later = rounds.filter((round) => round.roundNumber > current.roundNumber);
  return (
    <>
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
      <p>负差值表示留到后续某站可多得分。每张卡单独比较，未规划多张卡的使用顺序。结果不代表实际战绩或赛前预测。</p>
    </>
  );
}

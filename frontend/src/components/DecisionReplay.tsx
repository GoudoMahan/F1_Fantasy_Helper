import { useState } from "react";

import source from "../../../docs/research/2026/decision_policy.csv?raw";
import "./decision.css";

// The checked-in ledger has plain fields and pipe-delimited rosters, not free text.
const [header, ...lines] = source.trim().split(/\r?\n/);
const fields = header.split(",");
const ledger = lines.map(line => {
  const values = line.split(",");
  return Object.fromEntries(fields.map((key, index) => [key, values[index]]));
});
type Row = typeof ledger[number];
const rounds = [...new Set(ledger.map(row => row.round))].reverse();
const venues = ["澳大利亚", "中国", "日本", "迈阿密", "加拿大", "摩纳哥", "巴塞罗那", "奥地利",
  "英国", "比利时", "匈牙利", "荷兰", "意大利", "西班牙", "阿塞拜疆", "巴林", "新加坡",
  "美国", "墨西哥城", "圣保罗", "拉斯维加斯", "卡塔尔", "阿布扎比"];

export function exampleScores(round: number) {
  const rows = ledger.filter(row => row.initial_m === "100" && row.round === String(round));
  const hold = rows.find(row => row.policy === "hold");
  const base = rows.find(row => row.policy === "base");
  const prior = hold?.assets.split("|") ?? [];
  const next = base?.assets.split("|") ?? [];
  return {
    hold: hold?.net, base: base?.net,
    outgoing: prior.filter(name => !next.includes(name)),
    incoming: next.filter(name => !prior.includes(name)),
  };
}

export function DecisionReplay({ roundNumber, onSelect, guided = false }: {
  roundNumber?: number; onSelect: (round: number) => void; guided?: boolean;
}) {
  const [budget, setBudget] = useState("100");
  const round = rounds.includes(String(roundNumber)) ? String(roundNumber) : rounds[0];
  const rows = ledger.filter(row => row.initial_m === budget && row.round === round);
  const base = rows.find(row => row.policy === "base");
  const hold = rows.find(row => row.policy === "hold");
  const boost = rows.find(row => row.policy === "reboost");
  return <section className="forecast-review panel" aria-label="换人决策复盘">
    <header className="forecast-review__heading">
      <div><span>2026 · 均衡基准</span><h2>换人决策复盘</h2></div>
      {guided ? <strong>起始预算 100M</strong> : <div className="review-tabs" role="group" aria-label="起始预算">
        {["95", "100", "105"].map(m => <button key={m} type="button" aria-pressed={budget === m}
          className={budget === m ? "active" : ""} onClick={() => setBudget(m)}>{m}M</button>)}
      </div>}
    </header>
    <div className="review-content decision">
      <div className="review-round-selector">
        <label htmlFor="decision-round">决策轮次</label>
        <select id="decision-round" value={round} onChange={e => onSelect(Number(e.target.value))}>
          {rounds.map(n => <option key={n} value={n}>R{n} · {venues[Number(n) - 1]}站</option>)}
        </select>
        {base && <span>当站预算 {base.available_m}M{hold && ` · 免费转会 ${base.free} 次`}</span>}
      </div>
      {base ? <Comparison base={base} hold={hold} boost={boost} guided={guided} /> : <p>该站暂无选阵记录。</p>}
      <small>固定均衡策略的历史模拟。赛前估值已扣除风险，实际净分按赛后结果结算。两者都含普通双倍，已扣转会费，不使用增强卡。</small>
    </div>
  </section>;
}

function Comparison({ base, hold, boost, guided }: { base: Row; hold?: Row; boost?: Row; guided: boolean }) {
  const showBoost = boost && hold && boost.boost !== hold.boost;
  const choices = [...(hold ? [hold] : []), ...(showBoost ? [boost] : []), base];
  const metric = (label: string, key: string, unit = "") => <tr>
    <th scope="row">{label}</th>
    {choices.map(row => <td key={row.policy}>{row[key] ? row[key] + unit : "—"}</td>)}
  </tr>;
  return <>
    <Outcome base={base} hold={hold} />
    <div className="decision-scroll" tabIndex={0}>
      <table className="decision-table" aria-label="同一持仓方案对照">
        <thead><tr><th scope="col">方案</th>{hold && <th scope="col">完全不动</th>}
          {showBoost && <th scope="col">只改双倍</th>}<th scope="col">系统选阵</th></tr></thead>
        <tbody>
          {metric("实际净分", "net")}
          {metric("双倍车手", "boost")}
          {metric("转会扣分", "fee")}
          {metric("赛前估值", "expected_net_risk_adjusted")}
          {metric("剩余现金", "cash_m", "M")}
          {base.round !== "23" && metric("下站总预算", "next_budget_m", "M")}
          {base.round !== "23" && metric("两站净分", "two_round_net")}
        </tbody>
      </table>
    </div>
    <Changes key={base.round} base={base} hold={hold} guided={guided} />
    {base.round !== "23" && <small>下站预算为赛后持仓市值加现金。下站都按基准重新选阵，两站净分不可跨行累加。— 表示无法核算。</small>}
  </>;
}

function Outcome({ base, hold }: { base: Row; hold?: Row }) {
  if (!hold) return <p>{base.round === "1" ? "首站按开价建队" : "上一站无法连续结算，按起始预算重新建队"}，没有旧阵对照。{!base.net && "本轮也无法结算。"}</p>;
  if (!base.net || !hold.net) return <p>名单缺席或价格断档，无法结算完整对照。</p>;
  const difference = Number(base.net) - Number(hold.net);
  const expected = Number(base.expected_net_risk_adjusted) - Number(hold.expected_net_risk_adjusted);
  return <p aria-live="polite">系统选阵与原阵相比，赛前估值差 {expected > 0 ? "+" : ""}{expected.toFixed(2)} 分，
    <strong className={difference > 0 ? "positive" : difference < 0 ? "negative" : ""}>
      {difference === 0 ? "实际持平" : `实际${difference > 0 ? "多" : "少"}得 ${Math.abs(difference)} 分`}
    </strong>。
  </p>;
}

function Changes({ base, hold, guided }: { base: Row; hold?: Row; guided: boolean }) {
  const names = base.assets.split("|");
  const prior = hold?.assets.split("|") ?? [];
  return <details open={guided}>
    <summary>{!hold ? "查看首发阵容" : base.transfers === "0" ? "保留原阵 · 查看名单" : `查看 ${base.transfers} 笔转会及阵容`}</summary>
    {hold && base.transfers !== "0" && <>
      <p>转出：{prior.filter(name => !names.includes(name)).join("、")}</p>
      <p>转入：{names.filter(name => !prior.includes(name)).join("、")}</p>
    </>}
    <p>系统阵容：{names.join("、")}</p>
  </details>;
}

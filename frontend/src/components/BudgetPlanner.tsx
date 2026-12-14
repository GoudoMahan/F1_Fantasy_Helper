import { useState } from "react";

import type { PersonalTeam } from "../api/intelligenceTypes";
import { useAssets } from "../api/queries";

function tenths(value: string) {
  return /^-?\d+(\.\d)?$/.test(value) ? Math.round(Number(value) * 10) : NaN;
}

function gap(amount: number) {
  return amount < 0 ? `还差 ${(-amount / 10).toFixed(1)}M` : `结余 ${(amount / 10).toFixed(1)}M`;
}

export function BudgetPlanner({ team }: { team: PersonalTeam }) {
  const drivers = useAssets("driver");
  const constructors = useAssets("constructor");
  const assets = [...(drivers.data?.items ?? []), ...(constructors.data?.items ?? [])];
  const held = assets.filter((item) => team.assetIds.includes(item.id));
  const [outId, setOutId] = useState(team.assetIds[0]);
  const [inId, setInId] = useState(0);
  const [target, setTarget] = useState((team.budgetTenths / 10).toFixed(1));
  const [keep, setKeep] = useState("0");
  const [swap, setSwap] = useState("0");
  const out = held.find((item) => item.id === outId);
  const options = assets.filter((item) => item.kind === out?.kind && !team.assetIds.includes(item.id));
  const incoming = options.find((item) => item.id === inId);
  const spare = team.budgetTenths - team.totalCostTenths;
  const balance = spare + (out?.priceTenths ?? 0) - (incoming?.priceTenths ?? 0);
  const valid = tenths(target) > 0 && tenths(target) <= 2000 &&
    [keep, swap].every((value) => Math.abs(tenths(value)) <= 42);
  const available = Boolean(incoming && balance >= 0);
  if (held.length !== 7 || spare < 0) {
    return <p>请先核对缺席资产和当前总预算，再模拟换人。</p>;
  }
  return (
    <details className="budget-plan">
      <summary>未来三轮预算模拟</summary>
      <p>按当前价格试换一项。每轮变动指整套持仓的净涨跌，连续三轮使用同一假设。仅作情景比较，不会保存或提交转会。</p>
      <div className="strategy-grid">
        <label>模拟转出<select value={outId} onChange={(e) => { setOutId(Number(e.target.value)); setInId(0); }}>
          {held.map((item) => <option key={item.id} value={item.id}>{item.name} · {(item.priceTenths / 10).toFixed(1)}M</option>)}
        </select></label>
        <label>模拟转入<select value={inId} onChange={(e) => setInId(Number(e.target.value))}>
          <option value={0}>选择同类资产</option>
          {options.map((item) => <option key={item.id} value={item.id}>{item.name} · {(item.priceTenths / 10).toFixed(1)}M</option>)}
        </select></label>
        <label>目标总预算（M）<input type="number" step="0.1" value={target} onChange={(e) => setTarget(e.target.value)} /></label>
        <label>保留后每轮变动（M）<input type="number" step="0.1" value={keep} onChange={(e) => setKeep(e.target.value)} /></label>
        <label>调整后每轮变动（M）<input type="number" step="0.1" value={swap} onChange={(e) => setSwap(e.target.value)} /></label>
      </div>
      <p>当前现金 {(spare / 10).toFixed(1)}M{incoming && ` · 转会后现金${gap(balance)}`}</p>
      {!valid ? <p role="alert">目标须在 0.1–200M，每轮变动在 ±4.2M 以内，最多一位小数。</p> :
        <table>
          <thead><tr><th>距目标</th><th>保持阵容</th><th>调整阵容</th></tr></thead>
          <tbody>{[1, 2, 3].map((n) => (
            <tr key={n}>
              <th>{n} 轮后</th>
              <td>{gap(team.budgetTenths + n * tenths(keep) - tenths(target))}</td>
              <td>{available ? gap(team.budgetTenths + n * tenths(swap) - tenths(target)) : incoming ? "超预算" : "待选择"}</td>
            </tr>
          ))}</tbody>
        </table>}
    </details>
  );
}

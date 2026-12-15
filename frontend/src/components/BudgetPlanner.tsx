import { useState } from "react";

import { projectedChange, useBudgetProjections } from "./budgetProjection";
import type { PersonalTeam } from "../api/intelligenceTypes";
import { useAssets } from "../api/queries";
import type { AssetItem } from "../api/types";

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
  const [historical, setHistorical] = useState(false);
  const out = held.find((item) => item.id === outId);
  const options = assets.filter((item) => item.kind === out?.kind && !team.assetIds.includes(item.id));
  const incoming = options.find((item) => item.id === inId);
  const spare = team.budgetTenths - team.totalCostTenths;
  const balance = spare + (out?.priceTenths ?? 0) - (incoming?.priceTenths ?? 0);
  const valid = tenths(target) > 0 && tenths(target) <= 2000 &&
    (historical || [keep, swap].every((value) => Math.abs(tenths(value)) <= 42));
  const adjusted = incoming && balance >= 0
    ? held.map((asset) => asset.id === outId ? incoming : asset) : null;
  const unavailable = incoming ? "超预算" : "待选择";
  const difference = team.budgetTenths - tenths(target);
  if (held.length !== 7 || spare < 0) {
    return <p>请先核对缺席资产和当前总预算，再模拟换人。</p>;
  }
  return (
    <details className="budget-plan">
      <summary>未来三轮预算模拟</summary>
      <p>按当前价格试换一项。仅作情景比较，不会保存或提交转会。</p>
      <div className="segmented" role="group" aria-label="预算估算方式">
        <button type="button" className={!historical ? "active" : ""} aria-pressed={!historical} onClick={() => setHistorical(false)}>手动假设</button>
        <button type="button" className={historical ? "active" : ""} aria-pressed={historical} onClick={() => setHistorical(true)}>历史估算</button>
      </div>
      {!historical && <p>每轮变动指整套持仓的净涨跌，连续三轮使用同一假设。</p>}
      <div className="strategy-grid">
        <label>模拟转出<select value={outId} onChange={(e) => { setOutId(Number(e.target.value)); setInId(0); }}>
          {held.map((item) => <option key={item.id} value={item.id}>{item.name} · {(item.priceTenths / 10).toFixed(1)}M</option>)}
        </select></label>
        <label>模拟转入<select value={inId} onChange={(e) => setInId(Number(e.target.value))}>
          <option value={0}>选择同类资产</option>
          {options.map((item) => <option key={item.id} value={item.id}>{item.name} · {(item.priceTenths / 10).toFixed(1)}M</option>)}
        </select></label>
        <label>目标总预算（M）<input type="number" step="0.1" value={target} onChange={(e) => setTarget(e.target.value)} /></label>
        {!historical && <>
          <label>保留后每轮变动（M）<input type="number" step="0.1" value={keep} onChange={(e) => setKeep(e.target.value)} /></label>
          <label>调整后每轮变动（M）<input type="number" step="0.1" value={swap} onChange={(e) => setSwap(e.target.value)} /></label>
        </>}
      </div>
      <p>当前现金 {(spare / 10).toFixed(1)}M{incoming && ` · 转会后现金${gap(balance)}`}</p>
      {!valid ? <p role="alert">目标须在 0.1–200M，手动变动在 ±4.2M 以内，最多一位小数。</p> :
        historical ? <HistoricalBudget held={held} adjusted={adjusted} unavailable={unavailable} difference={difference} /> :
          <BudgetTable rows={[1, 2, 3].map((n) => [
            gap(difference + n * tenths(keep)),
            adjusted ? gap(difference + n * tenths(swap)) : unavailable,
          ])} />}
    </details>
  );
}

function BudgetTable({ rows }: { rows: [string, string][] }) {
  return (
    <table>
      <thead><tr><th>距目标</th><th>保持阵容</th><th>调整阵容</th></tr></thead>
      <tbody>{rows.map(([keep, swap], index) => (
        <tr key={index}><th>{index + 1} 轮后</th><td>{keep}</td><td>{swap}</td></tr>
      ))}</tbody>
    </table>
  );
}

interface HistoricalProps {
  held: AssetItem[];
  adjusted: AssetItem[] | null;
  unavailable: string;
  difference: number;
}

function HistoricalBudget({ held, adjusted, unavailable, difference }: HistoricalProps) {
  const query = useBudgetProjections();
  if (query.isPending) return <p role="status">正在读取历史样本…</p>;
  if (query.isError) return <p role="alert">历史估算暂不可用，可切回手动假设。</p>;
  const data = query.data;
  const { season, throughRound, seasonEnded } = data;
  function estimate(assets: AssetItem[], index: number) {
    const change = projectedChange(data, assets, index);
    return typeof change === "number" ? gap(difference + change) : change;
  }
  return <>
    <p>{season} 赛季 · 截至 R{throughRound}{seasonEnded && " · 赛季已结束，仅供历史推演，不代表下一赛季预测。"}</p>
    <p>按同类、同信号资产的历史累计涨跌中位数估算。各期限每项资产至少需要 5 个样本。</p>
    <BudgetTable rows={[0, 1, 2].map((index) => [
      estimate(held, index),
      adjusted ? estimate(adjusted, index) : unavailable,
    ])} />
  </>;
}

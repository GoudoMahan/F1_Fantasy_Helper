import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request } from "../api/client";

interface Decision {
  budget_M: string; round: string; previous_method_boost: string; optimized_boost: string;
  previous_method_net: string; optimized_net: string; delta: string;
}

export function DemoBoost() {
  const [budget, setBudget] = useState("100");
  const data = useQuery({ queryKey: ["boost-comparison"], queryFn: () => request<Decision[]>("boostComparison") });
  if (data.isPending) return <p role="status">读取选阵对照…</p>;
  if (data.isError) return <p role="alert">选阵对照加载失败。</p>;
  const rows = data.data.filter(row => row.budget_M === budget);
  const delta = rows.reduce((s,r) => s + Number(r.delta), 0);
  return <section className="panel budget-plan" aria-label="双倍选阵对照">
    <div className="panel__heading"><div><span>BOOST · 2026</span><h2>双倍选阵对照</h2></div>
      <div className="segmented">{["95","100","105"].map(b => <button key={b} type="button"
        className={b === budget ? "active" : ""} aria-pressed={b === budget} onClick={() => setBudget(b)}>{b}M</button>)}</div>
    </div>
    <p>独立历史模拟 · 固定均衡基准，不随上方策略切换。每站从相同持仓出发，比较先选阵再指定双倍，与选阵时计入双倍。已扣转会费，排除无法结算的轮次。</p>
    {rows.length ? <BoostRows rows={rows} delta={delta} /> : <p>暂无可比轮次。</p>}
  </section>;
}

function BoostRows({ rows, delta }: { rows: Decision[]; delta: number }) {
  return <>
    <h4>{rows.length} 站合计 · 联合选阵 {delta > 0 ? "+" : ""}{delta} PTS</h4>
    <div className="coverage-table-wrap"><table>
      <thead><tr><th>分站</th><th>先选阵 · 净分</th><th>联合选阵 · 净分</th><th>分差</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.round}>
        <th>R{row.round}</th><td>{row.previous_method_boost} · {row.previous_method_net}</td>
        <td>{row.optimized_boost} · {row.optimized_net}</td>
        <td>{Number(row.delta) > 0 ? "+" : ""}{row.delta}</td>
      </tr>)}</tbody>
    </table></div>
  </>;
}

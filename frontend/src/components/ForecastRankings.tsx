import { useState } from "react";

import type { ForecastItem } from "../api/intelligenceTypes";

interface ForecastRankingsProps {
  drivers: ForecastItem[];
  constructors: ForecastItem[];
}

export function ForecastRankings({ drivers, constructors }: ForecastRankingsProps) {
  const [kind, setKind] = useState<"driver" | "constructor">("driver");
  const assets = [...(kind === "driver" ? drivers : constructors)]
    .sort((left, right) => right.expected - left.expected);

  return (
    <section className="forecast-rankings panel" aria-label="资产预测排行">
      <header className="panel__heading">
        <div><span>ASSET FORECASTS</span><h2>资产预测排行</h2></div>
        <div className="segmented" role="group" aria-label="资产类别">
          <button type="button" className={kind === "driver" ? "active" : ""} aria-pressed={kind === "driver"} onClick={() => setKind("driver")}>车手</button>
          <button type="button" className={kind === "constructor" ? "active" : ""} aria-pressed={kind === "constructor"} onClick={() => setKind("constructor")}>车队</button>
        </div>
      </header>
      <div className="forecast-rankings__scroll" role="region" aria-label="预测排行横向滚动区域" tabIndex={0}>
        <table>
          <thead><tr><th scope="col">排名</th><th scope="col">名称</th><th scope="col">预计积分</th><th scope="col">P10–P90</th><th scope="col">风险</th><th scope="col">价格方向</th></tr></thead>
          <tbody>{assets.map((asset, index) => (
            <tr key={asset.assetId}>
              <td>{index + 1}</td><th scope="row">{asset.name}</th>
              <td>{asset.expected.toFixed(1)}</td>
              <td>{asset.p10.toFixed(1)}–{asset.p90.toFixed(1)}</td>
              <td>{asset.negativeProbability >= 0.25 ? "高风险" : asset.negativeProbability >= 0.1 ? "中风险" : "低风险"}</td>
              <td>上涨 {(asset.priceDirection.upProbability * 100).toFixed(0)}% · 持平 {(asset.priceDirection.stayProbability * 100).toFixed(0)}% · 下跌 {(asset.priceDirection.downProbability * 100).toFixed(0)}%</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </section>
  );
}

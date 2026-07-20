import type { LineupRecommendation } from "../api/intelligenceTypes";

import { ForecastInterval } from "./ForecastInterval";

export function LineupCard({ lineup, rank }: { lineup: LineupRecommendation; rank: number }) {
  return (
    <article className="lineup-card panel">
      <header>
        <div><span className="kicker">OPTION {String(rank).padStart(2, "0")}</span><h2>推荐阵容</h2></div>
        <span className={lineup.legalityVerified ? "legality legality--ok" : "legality"}>
          {lineup.legalityVerified ? "合法性已复核" : "等待合法性复核"}
        </span>
      </header>
      <div className="lineup-card__summary">
        <ForecastInterval expected={lineup.expected} p10={lineup.p10} p90={lineup.p90} />
        <div><span>总成本</span><strong>{(lineup.totalCostTenths / 10).toFixed(1)}M</strong></div>
      </div>
      <div className="lineup-assets">
        <div><h3>车手 · 5</h3>{lineup.drivers.map((asset) => <AssetPill key={asset.assetId} name={asset.name} price={asset.priceTenths} />)}</div>
        <div><h3>车队 · 2</h3>{lineup.constructors.map((asset) => <AssetPill key={asset.assetId} name={asset.name} price={asset.priceTenths} />)}</div>
      </div>
      <ul className="lineup-reasons">{lineup.explanations.map((reason) => <li key={reason}>{reason}</li>)}</ul>
    </article>
  );
}

function AssetPill({ name, price }: { name: string; price: number }) {
  return <span className="asset-pill"><strong>{name}</strong><small>{(price / 10).toFixed(1)}M</small></span>;
}

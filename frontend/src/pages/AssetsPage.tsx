import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { formatSelection } from "../api/formatSelection";
import { useAssets } from "../api/queries";
import type { AssetKind } from "../api/types";
import { DataFreshness } from "../components/DataFreshness";
import { TeamStripe } from "../components/TeamStripe";
import { LoadState } from "../components/LoadState";

export function AssetsPage() {
  const [kind, setKind] = useState<AssetKind>("driver");
  const [query, setQuery] = useState("");
  const assets = useAssets(kind);
  const filtered = useMemo(
    () => assets.data?.items.filter((item) => item.name.toLowerCase().includes(query.toLowerCase())) ?? [],
    [assets.data, query],
  );
  return (
    <div className="page assets-page">
      <header className="page-header page-header--split">
        <div><h1>车手与车队</h1><p>点击名称查看逐站积分和价格变化。PTS/M 表示每花 1M 预算获得的积分。</p></div>
        <DataFreshness source={assets.data?.source ?? null} />
      </header>
      <section className="asset-toolbar">
        <div className="segmented">
          <button className={kind === "driver" ? "active" : ""} onClick={() => setKind("driver")}>车手</button>
          <button className={kind === "constructor" ? "active" : ""} onClick={() => setKind("constructor")}>车队</button>
        </div>
        <label className="search-field"><span className="sr-only">搜索资产</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索名称…" /></label>
      </section>
      <LoadState loading={assets.isLoading} error={assets.error as Error | null} empty={!assets.isLoading && filtered.length === 0} />
      {filtered.length > 0 ? (
        <div className="asset-table-wrap">
          <table className="asset-table">
            <thead><tr><th>排名</th><th>名称</th><th>价格</th><th>积分</th><th>涨跌</th><th>选择率</th><th>PTS/M</th></tr></thead>
            <tbody>
              {filtered.map((asset, index) => (
                <tr key={asset.id}>
                  <td>{String(index + 1).padStart(2, "0")}</td>
                  <td><Link className="driver-identity" to={`/assets/${asset.id}`}><TeamStripe team={asset.teamName} /><strong>{asset.name}</strong>{asset.kind === "driver" && <small>{asset.teamName}</small>}</Link></td>
                  <td>{(asset.priceTenths / 10).toFixed(1)}M</td>
                  <td><strong>{asset.seasonPoints}</strong></td>
                  <td className={asset.roundChangeTenths >= 0 ? "positive" : "negative"}>{formatChange(asset.roundChangeTenths)}</td>
                  <td>{formatSelection(asset.selectionPercent)}</td>
                  <td>{asset.metrics.pointsPerMillion?.toFixed(2) ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}

function formatChange(value: number) {
  const amount = (value / 10).toFixed(1);
  return `${value > 0 ? "+" : ""}${amount}M`;
}

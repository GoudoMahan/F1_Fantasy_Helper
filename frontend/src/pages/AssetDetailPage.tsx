import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { formatSelection } from "../api/formatSelection";
import { useAssetDetail } from "../api/queries";
import { DataFreshness } from "../components/DataFreshness";
import { LoadState } from "../components/LoadState";
import { MetricCard } from "../components/MetricCard";
import { TrendChart } from "../components/TrendChart";

export function AssetDetailPage() {
  const assetId = Number(useParams().assetId);
  const asset = useAssetDetail(assetId);
  const [mode, setMode] = useState<"points" | "price">("points");
  if (asset.isLoading || asset.error) {
    return <LoadState loading={asset.isLoading} error={asset.error as Error | null} />;
  }
  if (!asset.data) return <LoadState loading={false} error={null} empty />;
  const data = asset.data;
  return (
    <div className="page detail-page">
      <Link className="back-link" to="/assets">← 返回资产列表</Link>
      <header className="detail-hero">
        <div><p className="kicker">{data.kind.toUpperCase()} · {data.teamName}</p><h1>{data.name}</h1><p>Round {data.metrics.latestRound ?? "—"} 当前快照</p></div>
        <div className="detail-price"><span>当前价格</span><strong>{(data.priceTenths / 10).toFixed(1)}M</strong><small className={data.roundChangeTenths >= 0 ? "positive" : "negative"}>{formatChange(data.roundChangeTenths)}</small></div>
      </header>
      <section className="metric-grid">
        <MetricCard label="赛季积分" value={`${data.seasonPoints}`} detail="PTS" />
        <MetricCard label="选择率" value={formatSelection(data.selectionPercent)} detail="Fantasy 阵容占比" accent="amber" />
        <MetricCard label="积分/价格" value={data.metrics.pointsPerMillion?.toFixed(2) ?? "—"} detail="PTS PER MILLION" accent="green" />
      </section>
      <section className="panel trend-panel">
        <div className="panel__heading">
          <div><span>ROUND HISTORY</span><h2>资产趋势</h2></div>
          <div className="segmented"><button className={mode === "points" ? "active" : ""} onClick={() => setMode("points")}>积分</button><button className={mode === "price" ? "active" : ""} onClick={() => setMode("price")}>价格</button></div>
        </div>
        {data.history.length < 2 ? <div className="history-notice">目前只有一个完整快照；补充更多分站后将显示趋势线与波动指标。</div> : <TrendChart history={data.history} mode={mode} />}
      </section>
      <DataFreshness source={data.source} />
    </div>
  );
}

function formatChange(value: number) {
  return `${value > 0 ? "+" : ""}${(value / 10).toFixed(1)}M 本轮`;
}

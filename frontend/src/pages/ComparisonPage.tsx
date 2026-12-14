import { useMemo, useState } from "react";

import { formatSelection } from "../api/formatSelection";
import { useAssets } from "../api/queries";
import type { AssetItem } from "../api/types";
import { LoadState } from "../components/LoadState";

type MetricMode = "points" | "price";

export function ComparisonPage() {
  const assets = useAssets("driver");
  const [firstId, setFirstId] = useState("");
  const [secondId, setSecondId] = useState("");
  const [mode, setMode] = useState<MetricMode>("points");
  const selected = useMemo(
    () => assets.data?.items.filter((item) => [firstId, secondId].includes(String(item.id))) ?? [],
    [assets.data, firstId, secondId],
  );
  if (assets.isLoading || assets.error) {
    return <LoadState loading={assets.isLoading} error={assets.error as Error | null} />;
  }
  return (
    <div className="page compare-page">
      <header className="page-header">
        <p className="kicker">HEAD TO HEAD</p>
        <h1>资产对比</h1>
        <p>把积分产出与预算成本放在同一尺度上比较。</p>
      </header>
      <section className="comparison-controls panel">
        <AssetSelect label="第一位车手" value={firstId} assets={assets.data?.items ?? []} onChange={setFirstId} />
        <span className="versus">VS</span>
        <AssetSelect label="第二位车手" value={secondId} assets={assets.data?.items ?? []} onChange={setSecondId} />
        <div className="segmented" aria-label="对比指标">
          <button className={mode === "points" ? "active" : ""} onClick={() => setMode("points")}>积分</button>
          <button className={mode === "price" ? "active" : ""} onClick={() => setMode("price")}>价格</button>
        </div>
      </section>
      <section className="comparison-stage">
        {selected.length === 0 ? <p className="comparison-empty">选择两位车手开始对比</p> : null}
        {selected.map((asset, index) => (
          <article className={`comparison-card comparison-card--${index + 1}`} key={asset.id}>
            <span>{asset.teamName}</span>
            <h2>{asset.name}</h2>
            <strong>{mode === "price" ? `${(asset.priceTenths / 10).toFixed(1)}M` : `${asset.seasonPoints} PTS`}</strong>
            <dl>
              <div><dt>选择率</dt><dd>{formatSelection(asset.selectionPercent)}</dd></div>
              <div><dt>本轮价格</dt><dd>{signed(asset.roundChangeTenths / 10)}M</dd></div>
              <div><dt>积分/价格</dt><dd>{asset.metrics.pointsPerMillion?.toFixed(2) ?? "—"}</dd></div>
            </dl>
          </article>
        ))}
      </section>
    </div>
  );
}

interface AssetSelectProps {
  label: string;
  value: string;
  assets: AssetItem[];
  onChange: (value: string) => void;
}

function AssetSelect({ label, value, assets, onChange }: AssetSelectProps) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">请选择</option>
        {assets.map((asset) => <option key={asset.id} value={asset.id}>{asset.name}</option>)}
      </select>
    </label>
  );
}

function signed(value: number) {
  return value > 0 ? `+${value.toFixed(1)}` : value.toFixed(1);
}

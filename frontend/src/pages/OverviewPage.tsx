import { Link } from "react-router-dom";
import { isDemo } from "../demo";

import { useAssets, useSeasonStatus } from "../api/queries";
import { DataFreshness } from "../components/DataFreshness";
import { LoadState } from "../components/LoadState";
import { MetricCard } from "../components/MetricCard";

export function OverviewPage() {
  const status = useSeasonStatus();
  const drivers = useAssets("driver");
  const loading = status.isLoading || drivers.isLoading;
  const error = (status.error ?? drivers.error) as Error | null;
  if (loading || error) return <LoadState loading={loading} error={error} />;
  if (!status.data || !drivers.data) return <LoadState loading={false} error={null} empty />;
  const leader = drivers.data.items[0];
  const valuePick = [...drivers.data.items].sort(
    (left, right) => (right.metrics.pointsPerMillion ?? -999) - (left.metrics.pointsPerMillion ?? -999),
  )[0];
  return (
    <div className="page overview-page">
      <header className="page-header page-header--split">
        <div>
          <p className="kicker">2026 · SEASON CONTROL</p>
          <h1>F1 Fantasy Helper</h1>
          <p>{isDemo ? "2026 全季 · 23 站已完赛。查看逐站积分和价格，或在「我的阵容」模拟预算与 Chip。" : "用可追溯的数据观察积分、价格与阵容取舍。"}</p>
        </div>
        <DataFreshness source={status.data.source} />
      </header>

      <section className="round-banner">
        <div>
          <span className="round-banner__number">Round {status.data.latestRound ?? "—"}</span>
          <h2>{status.data.eventName ?? "等待首站数据"}</h2>
          <p>当前完整快照 · {status.data.driverCount} 位车手 · {status.data.constructorCount} 支车队</p>
        </div>
        <Link className="action-link" to="/assets">查看全场数据 →</Link>
      </section>

      <section className="metric-grid" aria-label="赛季关键指标">
        <MetricCard label="积分领跑" value={leader?.name ?? "—"} detail={leader ? `${leader.seasonPoints} PTS` : undefined} />
        <MetricCard label="单位价格积分" value={valuePick?.name ?? "—"} detail={formatRatio(valuePick?.metrics.pointsPerMillion)} accent="green" />
        <MetricCard label="数据完整度" value={`${status.data.driverCount + status.data.constructorCount}/33`} detail="当前资产记录" accent="amber" />
      </section>

      <section className="panel">
        <div className="panel__heading">
          <div><span>{isDemo ? "FINAL CLASSIFICATION" : "LIVE CLASSIFICATION"}</span><h2>车手积分榜</h2></div>
          <Link to="/compare">进入对比工具</Link>
        </div>
        <div className="leaderboard">
          {drivers.data.items.slice(0, 6).map((driver, index) => (
            <Link to={`/assets/${driver.id}`} key={driver.id} className="leaderboard__row">
              <span className="leaderboard__rank">{String(index + 1).padStart(2, "0")}</span>
              <span><strong>{driver.name}</strong><small>{driver.teamName}</small></span>
              <span className="leaderboard__price">{(driver.priceTenths / 10).toFixed(1)}M</span>
              <strong>{driver.seasonPoints} PTS</strong>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}

function formatRatio(value: number | null | undefined) {
  return value === null || value === undefined ? "历史不足" : `${value.toFixed(2)} PTS/M`;
}

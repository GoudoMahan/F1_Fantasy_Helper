import { Link } from "react-router-dom";
import { isDemo } from "../demo";

import { useAssets, useSeasonStatus } from "../api/queries";
import { DataFreshness } from "../components/DataFreshness";
import { LoadState } from "../components/LoadState";
import { TeamStripe } from "../components/TeamStripe";
import { exampleScores } from "../components/DecisionReplay";

export function OverviewPage() {
  const status = useSeasonStatus();
  const drivers = useAssets("driver");
  const loading = status.isLoading || drivers.isLoading;
  const error = (status.error ?? drivers.error) as Error | null;
  if (loading || error) return <LoadState loading={loading} error={error} />;
  if (!status.data || !drivers.data) return <LoadState loading={false} error={null} empty />;
  const valuePick = [...drivers.data.items].sort(
    (left, right) => (right.metrics.pointsPerMillion ?? -999) - (left.metrics.pointsPerMillion ?? -999),
  )[0];
  return (
    <div className="page overview-page">
      <header className="page-header page-header--split">
        <div>
          <h1>赛季总览</h1>
          <p>{isDemo ? "23 站已完赛。试组阵容不会提交到官方游戏。" : "先看一次换人复盘，再用自己的预算试组阵容。"}</p>
        </div>
        <DataFreshness source={status.data.source} />
      </header>

      <MonacoReplay />
      <section className="round-banner">
        <div>
          <span className="round-banner__number">Round {status.data.latestRound ?? "—"}</span>
          <h2>{status.data.eventName ?? "等待首站数据"}</h2>
          <p>{status.data.driverCount} 位车手 · {status.data.constructorCount} 支车队</p>
        </div>
        <Link className="action-link" to="/assets">全部车手与车队</Link>
      </section>

      <section className="panel">
        <div className="panel__heading">
          <h2>车手积分榜</h2>
          <Link to="/compare">对比车手</Link>
        </div>
        <div className="leaderboard">
          {drivers.data.items.slice(0, 6).map((driver, index) => (
            <Link to={`/assets/${driver.id}`} key={driver.id} className="leaderboard__row">
              <span className="leaderboard__rank">{String(index + 1).padStart(2, "0")}</span>
              <span className="driver-identity"><TeamStripe team={driver.teamName} /><strong>{driver.name}</strong><small>{driver.teamName}</small></span>
              <span className="leaderboard__price">{(driver.priceTenths / 10).toFixed(1)}M</span>
              <strong>{driver.seasonPoints} PTS</strong>
            </Link>
          ))}
        </div>
        {valuePick && <p className="best-value">单位价格积分最高：{valuePick.name} · {formatRatio(valuePick.metrics.pointsPerMillion)}</p>}
      </section>
    </div>
  );
}

function MonacoReplay() {
  const { hold, base, outgoing, incoming } = exampleScores(6);
  const loss = Number(hold) - Number(base);
  if (!hold || !base) return <Link className="start-link" to="/my-teams">试组我的阵容</Link>;
  return (
    <section className="monaco" aria-label="快速开始">
      <div>
        <span className="race-label">第 6 站　摩纳哥大奖赛 · 历史模拟</span>
        <h2>免费换了两人，<br />为什么{loss > 0 ? "少拿" : "多拿"} {Math.abs(loss)} 分？</h2>
        <p>两次转会都免费，双倍车手也没变。看看换人前后，谁拿到了更多积分。</p>
      </div>
      <div className="scoreboard" role="group" aria-label="摩纳哥站历史模拟净分">
        <Score label="保留原阵" points={hold} change="换出" names={outgoing} />
        <Score label="换两人后" points={base} change="换入" names={incoming} />
      </div>
      <div className="race-actions">
        <Link className="start-link" to="/guide">看摩纳哥站换人复盘</Link>
        <Link to="/my-teams">试组我的阵容</Link>
      </div>
    </section>
  );
}

function Score({ label, points, change, names }: { label: string; points: string; change: string; names: string[] }) {
  return <div>
    <span>{label}</span>
    <strong>{points}<small> 分</small></strong>
    <span>{change}</span>
    {names.map(name => <div key={name}>{name}</div>)}
  </div>;
}

function formatRatio(value: number | null | undefined) {
  return value === null || value === undefined ? "历史不足" : `${value.toFixed(2)} PTS/M`;
}

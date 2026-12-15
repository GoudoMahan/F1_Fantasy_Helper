import { Link } from "react-router-dom";
import { isDemo } from "../demo";

import { useAssets, useSeasonStatus } from "../api/queries";
import { DataFreshness } from "../components/DataFreshness";
import { LoadState } from "../components/LoadState";
import { MetricCard } from "../components/MetricCard";
import { exampleScores } from "../components/DecisionReplay";

export function OverviewPage() {
  const status = useSeasonStatus();
  const drivers = useAssets("driver");
  const loading = status.isLoading || drivers.isLoading;
  const error = (status.error ?? drivers.error) as Error | null;
  if (loading || error) return <LoadState loading={loading} error={error} />;
  if (!status.data || !drivers.data) return <LoadState loading={false} error={null} empty />;
  const leader = drivers.data.items[0];
  const scores = exampleScores(6);
  const valuePick = [...drivers.data.items].sort(
    (left, right) => (right.metrics.pointsPerMillion ?? -999) - (left.metrics.pointsPerMillion ?? -999),
  )[0];
  return (
    <div className="page overview-page">
      <header className="page-header page-header--split">
        <div>
          <p className="kicker">{isDemo ? "2026 赛季 · 历史演示" : "2026 赛季 · 本地版"}</p>
          <h1>F1 Fantasy Helper</h1>
          <p>{isDemo ? "23 站已完赛。这里可以复盘换人、试组阵容，不会提交到官方游戏。" : "先看一次换人复盘，再用自己的预算试组阵容。"}</p>
        </div>
        <DataFreshness source={status.data.source} />
      </header>

      <section className="start-grid" aria-label="快速开始">
        <div className="start-example">
          <span className="kicker">新手第一站 · 2026 摩纳哥站</span>
          <h2>两次免费转会，换了就赚吗？</h2>
          <p>同一套阵容，试算换人和不换人两种结果。无需登录，也不用先组队。</p>
          <div className="score-strip" aria-label="摩纳哥站历史模拟净分">
            <span>保留原阵</span><meter min="0" max="250" value={Number(scores.hold)} /><strong>{scores.hold} 分</strong>
            <span>换两人</span><meter min="0" max="250" value={Number(scores.base)} /><strong>{scores.base} 分</strong>
          </div>
          <Link className="start-link" to="/guide">看摩纳哥站换人复盘 <span aria-hidden="true">→</span></Link>
        </div>
        <nav aria-label="按目标选择">
          <StartLink to="/my-teams" title="试组我的阵容" hint="先填示例，再换成自己喜欢的车手" />
          <StartLink to="/forecast" title={isDemo ? "复盘其他分站" : "看预测与复盘"} hint={isDemo ? "选分站和预算，看换人后多得几分" : "查看下一站预测或历史模拟"} />
          <StartLink to="/assets" title="查积分和价格" hint="点车手或车队名称，查看逐站变化" />
          <StartLink to="/rules" title="了解游戏规则" hint="预算、转会扣分和增强卡怎么用" />
        </nav>
      </section>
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

function StartLink({ to, title, hint }: { to: string; title: string; hint: string }) {
  return <Link to={to}><strong>{title}</strong><small>{hint}</small><span aria-hidden="true">→</span></Link>;
}

function formatRatio(value: number | null | undefined) {
  return value === null || value === undefined ? "历史不足" : `${value.toFixed(2)} PTS/M`;
}

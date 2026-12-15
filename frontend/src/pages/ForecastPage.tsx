import { useState } from "react";
import { Link } from "react-router-dom";
import { isDemo } from "../demo";
import { DemoBoost } from "../components/DemoBoost";

import { ApiError } from "../api/client";
import type { BacktestMode, ForecastItem, ForecastStrategy, RecommendationSet } from "../api/intelligenceTypes";
import { formatUtc } from "../api/formatUtc";
import { useForecast, useOptimizeLineup } from "../api/queries";
import { BacktestSection } from "../components/BacktestSection";
import { DataFreshness } from "../components/DataFreshness";
import { ExplanationList } from "../components/ExplanationList";
import { ForecastInterval } from "../components/ForecastInterval";
import { ForecastRankings } from "../components/ForecastRankings";
import { LineupCard } from "../components/LineupCard";
import { LoadState } from "../components/LoadState";

const strategies: Array<[ForecastStrategy, string]> = [
  ["stable", "稳健"], ["balanced", "均衡"], ["aggressive", "激进"],
];

type RecommendationState =
  | { status: "pending" }
  | { status: "success"; data: RecommendationSet }
  | { status: "error"; error: Error };

export function ForecastPage() {
  const [mode, setMode] = useState<BacktestMode>(isDemo ? "reconstructed" : "strict");
  const [strategy, setStrategy] = useState<ForecastStrategy>("balanced");
  const [lockedIds, setLockedIds] = useState<number[]>([]);
  const [excludedIds, setExcludedIds] = useState<number[]>([]);
  const [recommendations, setRecommendations] = useState<Partial<Record<ForecastStrategy, RecommendationState>>>({});
  const forecast = useForecast(strategy);
  const optimize = useOptimizeLineup();
  if (forecast.error instanceof ApiError && forecast.error.status === 404) {
    return (
      <div className="page forecast-page">
        <header className="page-header">
          <h1>历史预测复盘</h1>
          <p>{isDemo ? "2026 赛季已结束。想知道换人值不值？选「全年模拟」，再选分站和起始预算，比较实际净分。" : "暂无下一站预测。选择「全年模拟」查看换人得失。"}</p>
          <Link className="guide-link" to="/guide">第一次使用？跟着三个例子看懂净分</Link>
        </header>
        <ForecastToolbar strategy={strategy} onStrategy={setStrategy} />
        <BacktestSection strategy={strategy} mode={mode} setMode={setMode} historical />
        {isDemo && <DemoBoost />}
      </div>
    );
  }
  if (forecast.isLoading || forecast.error) {
    return <LoadState loading={forecast.isLoading} error={forecast.error as Error | null} />;
  }
  if (!forecast.data) return <LoadState loading={false} error={null} empty />;
  if (forecast.isPlaceholderData || forecast.data.strategy !== strategy) {
    return <div className="load-state" role="status" aria-live="polite">正在读取当前策略预测…</div>;
  }
  const constraints = { lockedIds, excludedIds, setLockedIds, setExcludedIds };
  const generate = async () => {
    const requestedStrategy = strategy;
    setRecommendations((previous) => ({ ...previous, [requestedStrategy]: { status: "pending" } }));
    try {
      const data = await optimize.mutateAsync({ strategy: requestedStrategy, budgetTenths: 1000, lockedIds, excludedIds });
      setRecommendations((previous) => ({ ...previous, [requestedStrategy]: { status: "success", data } }));
    } catch (error) {
      setRecommendations((previous) => ({ ...previous, [requestedStrategy]: { status: "error", error: error instanceof Error ? error : new Error("推荐生成失败") } }));
    }
  };
  const currentRecommendation = recommendations[strategy];
  const isGenerating = currentRecommendation?.status === "pending";
  return (
    <div className="page forecast-page">
      <ForecastHeader forecast={forecast.data} />
      <ForecastToolbar strategy={strategy} onStrategy={setStrategy} />
      <ForecastRankings drivers={forecast.data.drivers} constructors={forecast.data.constructors} />
      <section className="forecast-recommendations panel" aria-label="推荐阵容">
        <div className="panel__heading"><div><span>LINEUP OPTIMIZER</span><h2>推荐阵容</h2></div></div>
        {!currentRecommendation ? <p className="forecast-recommendations__state" role="status">尚未生成当前策略的推荐阵容。点击后才会保存本次推荐。</p> : null}
        {isGenerating ? <p className="forecast-recommendations__state" role="status">正在搜索推荐阵容…</p> : null}
        {currentRecommendation?.status === "error" ? <div className="forecast-recommendations__state" role="alert">{currentRecommendation.error.message}</div> : null}
        <button className="primary-button" onClick={generate} disabled={isGenerating || forecast.data.isLocked}>{forecast.data.isLocked ? "阵容已锁定" : isGenerating ? "正在搜索…" : "生成推荐阵容"}</button>
        {currentRecommendation?.status === "success" ? currentRecommendation.data.lineups.map((lineup, index) => <LineupCard key={`${lineup.objective}-${index}`} lineup={lineup} rank={index + 1} />) : null}
      </section>
      <BacktestSection strategy={strategy} mode={mode} setMode={setMode} />
      <ConstraintPanel assets={[...forecast.data.drivers, ...forecast.data.constructors]} state={constraints} />
      <section className="forecast-grid" aria-label="重点资产预测">
        {forecast.data.drivers.slice(0, 4).map((asset) => <ForecastAssetCard key={asset.assetId} asset={asset} />)}
      </section>
      <footer className="model-note">模型 {forecast.data.modelVersion} · 固定随机种子 {forecast.data.seed} · 价格方向为概率估计，官方价格公式未公开。</footer>
    </div>
  );
}

type ForecastData = NonNullable<ReturnType<typeof useForecast>["data"]>;

function ForecastHeader({ forecast }: { forecast: ForecastData }) {
  const lockStatus = forecast.isLocked
    ? "阵容已锁定 · 预测仅供复盘"
    : `阵容锁定 ${formatUtc(forecast.lockAt)} · ${lockLabel(forecast.lockSession)}前可调整`;
  return (
    <header className="page-header page-header--split">
      <div><p className="kicker">NEXT RACE · ROUND {forecast.targetRound}</p><h1>下一站预测</h1><p><span>{forecast.eventName}</span> · 可解释基准模型</p><p>{lockStatus}</p></div>
      <DataFreshness source={forecast.source} />
    </header>
  );
}

interface ToolbarProps {
  strategy: ForecastStrategy;
  onStrategy: (value: ForecastStrategy) => void;
}

function ForecastToolbar({ strategy, onStrategy }: ToolbarProps) {
  return (
    <section className="forecast-toolbar panel">
      <div><span>积分预测策略</span><div className="segmented">{strategies.map(([value, label]) => <button key={value} aria-pressed={strategy === value} className={strategy === value ? "active" : ""} onClick={() => onStrategy(value)}>{label}</button>)}</div></div>
      <p className="review-note">策略影响积分预测和误差统计。换人复盘固定使用均衡策略。</p>
    </section>
  );
}

interface ConstraintState {
  lockedIds: number[];
  excludedIds: number[];
  setLockedIds: (ids: number[]) => void;
  setExcludedIds: (ids: number[]) => void;
}

function ConstraintPanel({ assets, state }: { assets: ForecastItem[]; state: ConstraintState }) {
  const select = (id: number, kind: "lock" | "exclude") => {
    state.setLockedIds(kind === "lock" ? toggle(state.lockedIds, id) : remove(state.lockedIds, id));
    state.setExcludedIds(kind === "exclude" ? toggle(state.excludedIds, id) : remove(state.excludedIds, id));
  };
  return (
    <section className="panel forecast-locks">
      <div className="panel__heading"><div><span>CONSTRAINTS</span><h2>锁定与排除</h2></div><small>锁定 {state.lockedIds.length} · 排除 {state.excludedIds.length}</small></div>
      <div className="constraint-list">{assets.map((asset) => <ConstraintRow key={asset.assetId} asset={asset} locked={state.lockedIds.includes(asset.assetId)} excluded={state.excludedIds.includes(asset.assetId)} onLock={() => select(asset.assetId, "lock")} onExclude={() => select(asset.assetId, "exclude")} />)}</div>
    </section>
  );
}

interface ConstraintRowProps {
  asset: ForecastItem;
  locked: boolean;
  excluded: boolean;
  onLock: () => void;
  onExclude: () => void;
}

function ConstraintRow({ asset, locked, excluded, onLock, onExclude }: ConstraintRowProps) {
  return (
    <div className="constraint-row">
      <span><strong>{asset.name}</strong><small>{asset.kind === "driver" ? "车手" : "车队"} · {(asset.priceTenths / 10).toFixed(1)}M</small></span>
      <button className={locked ? "selected" : ""} onClick={onLock}>锁定</button>
      <button className={excluded ? "selected selected--danger" : ""} onClick={onExclude}>排除</button>
    </div>
  );
}

function ForecastAssetCard({ asset }: { asset: ForecastItem }) {
  const direction = asset.priceDirection;
  return (
    <article className="forecast-card">
      <header><span>{asset.name}</span><small className={`confidence confidence--${asset.confidence}`}>{riskLabel(asset)}</small></header>
      <ForecastInterval expected={asset.expected} p10={asset.p10} p90={asset.p90} />
      <div className="price-direction">上涨 {(direction.upProbability * 100).toFixed(0)}%<span>持平 {(direction.stayProbability * 100).toFixed(0)}% · 下跌 {(direction.downProbability * 100).toFixed(0)}%</span></div>
      <ExplanationList factors={asset.explanations} />
    </article>
  );
}

function riskLabel(asset: ForecastItem) {
  if (asset.negativeProbability >= 0.25) return "高风险";
  if (asset.negativeProbability >= 0.1) return "中风险";
  return "低风险";
}

function toggle(values: number[], id: number) {
  return values.includes(id) ? values.filter((value) => value !== id) : [...values, id];
}

function remove(values: number[], id: number) {
  return values.filter((value) => value !== id);
}

function lockLabel(session: "qualifying" | "sprint"): string {
  return session === "sprint" ? "Sprint" : "排位赛";
}

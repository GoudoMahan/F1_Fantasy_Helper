import type { ForecastStrategy } from "../api/intelligenceTypes";
import { useGenerateForecast } from "../api/queries";
import type { useBacktest } from "../api/queries";

interface BacktestPanelProps {
  strategy: ForecastStrategy;
  backtest: ReturnType<typeof useBacktest>;
}

export function BacktestPanel({ strategy, backtest }: BacktestPanelProps) {
  const generation = useGenerateForecast();
  if (backtest.isPending) {
    return <section className="backtest-panel panel" aria-busy="true">正在计算无泄漏回测…</section>;
  }
  if (backtest.error || !backtest.data) {
    return <section className="backtest-panel panel" role="alert">暂无可用的锁定前历史快照</section>;
  }
  return (
    <section className="backtest-panel panel" aria-label="模型回测">
      <BacktestHeading report={backtest.data} />
      <BacktestMetrics report={backtest.data} />
      <button className="archive-button" disabled={generation.isPending} onClick={() => generation.mutate(strategy)}>{generation.isPending ? "保存中…" : "保存当前预测版本"}</button>
      <GenerationStatus generation={generation} />
    </section>
  );
}

type Report = NonNullable<ReturnType<typeof useBacktest>["data"]>;
type Generation = ReturnType<typeof useGenerateForecast>;

function BacktestHeading({ report }: { report: Report }) {
  return <div><span>ROLLING BACKTEST</span><strong>{report.observationCount} 个历史观测</strong><small>Round {report.targetRounds.join("–")} · 仅使用锁定前快照</small></div>;
}

function BacktestMetrics({ report }: { report: Report }) {
  return (
    <dl>
      <div><dt>平均绝对误差</dt><dd>MAE {report.mae.toFixed(2)}</dd></div>
      <div><dt>80% 区间</dt><dd>区间覆盖 {(report.intervalCoverage * 100).toFixed(0)}%</dd></div>
      <div><dt>最近偏差</dt><dd>{biasLabel(report.latestBiasDirection)}</dd></div>
    </dl>
  );
}

function GenerationStatus({ generation }: { generation: Generation }) {
  if (generation.error) return <p className="negative" role="alert">{generation.error.message}</p>;
  if (!generation.data) return null;
  return <p role="status">预测版本 #{generation.data.runId} {generation.data.reused ? "已存在" : "已保存"}</p>;
}

function biasLabel(direction: "over" | "under" | "neutral"): string {
  if (direction === "over") return "近期偏高";
  if (direction === "under") return "近期偏低";
  return "近期中性";
}

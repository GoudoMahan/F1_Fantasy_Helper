import { ApiError } from "../api/client";
import type { ForecastStrategy } from "../api/intelligenceTypes";
import { useGenerateForecast } from "../api/queries";
import type { useBacktest } from "../api/queries";

interface BacktestPanelProps {
  historical?: boolean;
  strategy: ForecastStrategy;
  backtest: ReturnType<typeof useBacktest>;
}

export function BacktestPanel({ strategy, backtest, historical }: BacktestPanelProps) {
  const generation = useGenerateForecast();
  if (backtest.isPending) {
    return <section className="backtest-panel panel" aria-busy="true">正在计算逐站结果…</section>;
  }
  if (backtest.error || !backtest.data) {
    const empty = backtest.error instanceof ApiError && backtest.error.status === 404;
    return <section className="backtest-panel panel" role="alert">
      {empty ? "此模式暂无可用的历史样本" : "回测加载失败，请稍后重试"}
    </section>;
  }
  return (
    <section className="backtest-panel panel" aria-label="模型回测">
      <BacktestHeading report={backtest.data} />
      <BacktestMetrics report={backtest.data} />
      {!historical && <button className="archive-button" disabled={generation.isPending} onClick={() => generation.mutate(strategy)}>{generation.isPending ? "保存中…" : "保存当前预测版本"}</button>}
      <GenerationStatus generation={generation} />
    </section>
  );
}

type Report = NonNullable<ReturnType<typeof useBacktest>["data"]>;
type Generation = ReturnType<typeof useGenerateForecast>;

function BacktestHeading({ report }: { report: Report }) {
  const numbers = report.targetRounds;
  const consecutive = numbers.every((n, i) => n === numbers[0] + i);
  const rounds = consecutive && numbers.length > 3
    ? `${numbers[0]}–${numbers[numbers.length - 1]}` : numbers.join("、");
  return (
    <div>
      <span>ROLLING BACKTEST</span>
      <strong>{report.observationCount} 个历史观测</strong>
      <small>Round {rounds} · 共 {numbers.length} 站</small>
      {report.stale && <small role="status">更新失败，显示上次缓存的回测结果</small>}
    </div>
  );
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

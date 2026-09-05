import type { SeasonRun, SeasonRunStatus, SeasonRunStep } from "../api/types";
import { formatUtc } from "../api/formatUtc";
import { useRetrySeasonRun, useSeasonRuns, useStartSeasonRun } from "../api/seasonRunQueries";

const statusLabels: Record<SeasonRunStatus, string> = {
  running: "运行中",
  waiting: "等待重试",
  retrying: "重试中",
  succeeded: "已完成",
  failed: "失败",
  skipped: "已跳过",
};

const stepLabels: Record<string, string> = {
  fantasy_snapshot: "Fantasy 快照",
  official_results: "官方结果同步",
  score_breakdown: "评分拆解",
  forecast_review: "预测复盘",
  backtest_cache: "回测缓存",
  next_forecasts: "下一站预测",
};

export function SeasonRunPanel() {
  const start = useStartSeasonRun();
  const retry = useRetrySeasonRun();
  const runs = useSeasonRuns({ pollWhilePending: start.isPending || retry.isPending });
  return (
    <section className="season-runs panel" aria-label="赛季运行历史" aria-live="polite">
      <header className="season-runs__header">
        <div><span>SEASON CYCLE</span><h2>完整数据闭环</h2></div>
        <button className="primary-button" disabled={start.isPending || retry.isPending} onClick={() => start.mutate()}>
          {start.isPending ? "正在启动…" : "运行完整闭环"}
        </button>
      </header>
      <RunFeedback startError={start.error} retryError={retry.error} />
      <RunList runs={runs.data?.items} loading={runs.isPending} error={runs.error} retry={retry} />
    </section>
  );
}

interface RunListProps {
  runs: SeasonRun[] | undefined;
  loading: boolean;
  error: Error | null;
  retry: ReturnType<typeof useRetrySeasonRun>;
}

function RunList({ runs, loading, error, retry }: RunListProps) {
  if (loading) return <p role="status" aria-busy="true">正在读取最近运行记录…</p>;
  if (error) return <p role="alert">{error.message}</p>;
  if (!runs || runs.length === 0) return <p role="status">暂无最近运行记录</p>;
  return <div className="season-runs__list">{runs.map((run) => <RunCard key={run.id} run={run} retry={retry} />)}</div>;
}

function RunCard({ run, retry }: { run: SeasonRun; retry: ReturnType<typeof useRetrySeasonRun> }) {
  const pending = retry.isPending && retry.variables === run.id;
  return (
    <article className="season-run">
      <header className="season-run__header">
        <div><strong>运行 #{run.id}</strong><small>{run.roundNumber ? `Round ${run.roundNumber}` : "全赛季"} · {triggerLabel(run.trigger)}</small></div>
        <span className={`run-status run-status--${run.status}`}>{statusLabels[run.status]}</span>
      </header>
      <RunTiming run={run} />
      {run.error ? <p className="run-error" role="alert">{safeError(run.error)}</p> : null}
      <StepTable steps={run.steps} />
      {canRetry(run.status) ? <button className="refresh-button" disabled={retry.isPending} onClick={() => retry.mutate(run.id)}>{pending ? "重试中…" : `重试运行 #${run.id}`}</button> : null}
    </article>
  );
}

function RunTiming({ run }: { run: SeasonRun }) {
  return <p className="run-timing">开始 {formatTime(run.startedAt)} · {run.finishedAt ? `完成 ${formatTime(run.finishedAt)}` : "尚未完成"} · 已重试 {run.retryCount} 次{run.nextRetryAt ? ` · 下次 ${formatTime(run.nextRetryAt)}` : ""}</p>;
}

function StepTable({ steps }: { steps: SeasonRunStep[] }) {
  if (steps.length === 0) return <p className="run-steps-empty">暂无已记录步骤</p>;
  return (
    <div className="run-steps-wrap"><table className="run-steps"><thead><tr><th>轮次</th><th>步骤</th><th>状态</th><th>重试</th><th>时间</th><th>错误</th></tr></thead>
      <tbody>{steps.map((step) => <StepRow key={`${step.roundNumber}-${step.stepName}`} step={step} />)}</tbody>
    </table></div>
  );
}

function StepRow({ step }: { step: SeasonRunStep }) {
  const error = step.error ? `${step.errorKind ?? "internal"}：${safeError(step.error)}` : "—";
  return <tr><td>Round {step.roundNumber}</td><td>{stepLabels[step.stepName] ?? step.stepName}</td><td><span className={`run-status run-status--${step.status}`}>{statusLabels[step.status]}</span></td><td>{step.retryCount}{step.nextRetryAt ? ` · 下次 ${formatTime(step.nextRetryAt)}` : ""}</td><td>{formatTime(step.startedAt)}{step.finishedAt ? ` → ${formatTime(step.finishedAt)}` : ""}</td><td>{error}</td></tr>;
}

function RunFeedback({ startError, retryError }: { startError: Error | null; retryError: Error | null }) {
  const error = startError ?? retryError;
  return error ? <p className="refresh-notice refresh-notice--error" role="alert">{error.message}</p> : null;
}

function canRetry(status: SeasonRunStatus) { return status === "failed" || status === "waiting"; }
function triggerLabel(trigger: SeasonRun["trigger"]) { return trigger === "retry" ? "重试触发" : trigger === "scheduled" ? "计划触发" : "手动触发"; }
function safeError(error: string) { return error.replace(/\s+/g, " ").trim().slice(0, 180); }
function formatTime(value: string) { return formatUtc(value); }

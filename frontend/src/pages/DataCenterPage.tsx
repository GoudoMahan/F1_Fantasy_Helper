import type { EventCoverage, SnapshotPhase } from "../api/types";
import { formatUtc } from "../api/formatUtc";
import { useDataStatus, useRefreshOfficialRound } from "../api/queries";
import { LoadState } from "../components/LoadState";
import { SeasonRunPanel } from "../components/SeasonRunPanel";

const phaseLabels: Record<SnapshotPhase, string> = {
  unknown: "未知",
  pre_event: "赛前",
  provisional: "临时",
  final: "已完成",
};

export function DataCenterPage() {
  const status = useDataStatus();
  const refresh = useRefreshOfficialRound();
  if (status.isPending || status.error) {
    return <LoadState loading={status.isPending} error={status.error} />;
  }
  if (!status.data || status.data.events.length === 0) {
    return <LoadState loading={false} error={null} empty />;
  }
  const completed = status.data.events.filter((event) => event.hasScoreBreakdown).length;
  return (
    <div className="page data-center-page">
      <DataCenterHeader season={status.data.season} nextEvent={status.data.nextEvent} checkedAt={status.data.checkedAt} />
      <CoverageRail events={status.data.events} />
      <CoverageSummary completed={completed} total={status.data.events.length} />
      <RefreshNotice refresh={refresh} />
      <CoverageTable events={status.data.events} refresh={refresh} />
      <SeasonRunPanel />
    </div>
  );
}

type RefreshMutation = ReturnType<typeof useRefreshOfficialRound>;
type NextEvent = NonNullable<ReturnType<typeof useDataStatus>["data"]>["nextEvent"];

function DataCenterHeader({ season, nextEvent, checkedAt }: { season: number; nextEvent: NextEvent; checkedAt: string }) {
  return (
    <header className="page-header data-center-header">
      <div>
        <p className="kicker">{season} · RACE CONTROL</p>
        <h1>数据中心</h1>
      </div>
      <div className="next-event">
        <span>下一站</span>
        <strong>{nextEvent?.eventName ?? "赛季已结束"}</strong>
        {nextEvent ? <small>Round {nextEvent.roundNumber} · {nextEvent.raceDate}</small> : null}
        {nextEvent ? <small>阵容锁定 {formatTime(nextEvent.lockAt)} · {lockLabel(nextEvent.lockSession)}</small> : null}
        <small>检查时间 {formatTime(checkedAt)}</small>
      </div>
    </header>
  );
}

function CoverageRail({ events }: { events: EventCoverage[] }) {
  return (
    <ol className="coverage-rail" aria-label="赛季数据覆盖进度">
      {events.map((event) => (
        <li key={event.roundNumber} className={coverageClass(event)} title={event.eventName}>
          <span>{event.roundNumber}</span>
        </li>
      ))}
    </ol>
  );
}

function CoverageSummary({ completed, total }: { completed: number; total: number }) {
  return (
    <section className="coverage-summary" aria-label="数据覆盖摘要">
      <span><strong>{completed}</strong> 已完成评分拆解</span>
      <span><strong>{total}</strong> 全赛季比赛</span>
      <span><strong>{total - completed}</strong> 待赛或待补全</span>
    </section>
  );
}

function RefreshNotice({ refresh }: { refresh: RefreshMutation }) {
  if (refresh.isError) return <p className="refresh-notice refresh-notice--error" role="alert">{refresh.error.message}</p>;
  if (!refresh.data) return null;
  const detail = refresh.data.errors.length > 0 ? ` · ${refresh.data.errors.join("；")}` : "";
  return <p className="refresh-notice" role="status">Round {refresh.data.roundNumber} 已更新{detail}</p>;
}

function CoverageTable({ events, refresh }: { events: EventCoverage[]; refresh: RefreshMutation }) {
  return (
    <div className="coverage-table-wrap">
      <table className="coverage-table">
        <thead><tr><th>轮次</th><th>比赛</th><th>Fantasy</th><th>最近刷新</th><th>比赛结果</th><th>评分拆解</th><th>操作</th></tr></thead>
        <tbody>{events.map((event) => <CoverageRow key={event.roundNumber} event={event} refresh={refresh} />)}</tbody>
      </table>
    </div>
  );
}

function CoverageRow({ event, refresh }: { event: EventCoverage; refresh: RefreshMutation }) {
  const pending = refresh.isPending && refresh.variables === event.roundNumber;
  return (
    <tr>
      <td><strong>Round {event.roundNumber}</strong><small>{event.raceDate}</small></td>
      <td>{event.eventName}</td>
      <td><StatusTag value={event.fantasyPhase ? phaseLabels[event.fantasyPhase] : "未获取"} ready={event.fantasyPhase !== null} /></td>
      <td><AttemptStatus event={event} /></td>
      <td><StatusTag value={event.hasRaceResult ? "已获取" : "未获取"} ready={event.hasRaceResult} /></td>
      <td><StatusTag value={event.hasScoreBreakdown ? "已完成" : "未完成"} ready={event.hasScoreBreakdown} /></td>
      <td>{event.canRefresh ? <button className="refresh-button" disabled={refresh.isPending} onClick={() => refresh.mutate(event.roundNumber)}>{pending ? "更新中…" : `更新 Round ${event.roundNumber}`}</button> : <span className="not-ready">等待官方数据</span>}</td>
    </tr>
  );
}

function AttemptStatus({ event }: { event: EventCoverage }) {
  if (event.latestAttemptStatus === "rejected") {
    const label = event.fantasyPhase ? "被拒绝，旧数据保留" : "被拒绝";
    return <StatusTag value={label} ready={false} />;
  }
  return <StatusTag value={event.latestAttemptStatus === "complete" ? "成功" : "未运行"} ready={event.latestAttemptStatus === "complete"} />;
}

function StatusTag({ value, ready }: { value: string; ready: boolean }) {
  return <span className={ready ? "coverage-tag coverage-tag--ready" : "coverage-tag"}>{value}</span>;
}

function coverageClass(event: EventCoverage): string {
  if (event.hasScoreBreakdown) return "coverage-rail__round coverage-rail__round--complete";
  if (event.fantasyPhase) return "coverage-rail__round coverage-rail__round--partial";
  return "coverage-rail__round";
}

function formatTime(value: string): string {
  return formatUtc(value);
}

function lockLabel(session: "qualifying" | "sprint"): string {
  return session === "sprint" ? "Sprint" : "排位赛";
}

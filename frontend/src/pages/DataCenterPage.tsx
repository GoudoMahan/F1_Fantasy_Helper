import type { EventCoverage, SnapshotPhase } from "../api/types";
import { formatUtc } from "../api/formatUtc";
import { useDataStatus } from "../api/queries";
import { LoadState } from "../components/LoadState";
import { SeasonRunPanel } from "../components/SeasonRunPanel";
import { isDemo } from "../demo";

const phaseLabels: Record<SnapshotPhase, string> = {
  unknown: "未知",
  pre_event: "赛前",
  provisional: "临时",
  final: "已完成",
};

export function DataCenterPage() {
  const status = useDataStatus();
  if (status.isPending || status.error) {
    return <LoadState loading={status.isPending} error={status.error} />;
  }
  if (!status.data || status.data.events.length === 0) {
    return <LoadState loading={false} error={null} empty />;
  }
  const events = status.data.events;
  const completed = events.filter((event) => event.lifecycle === "completed" && event.hasScoreBreakdown).length;
  const refreshableIncomplete = events.filter((event) =>
    event.lifecycle === "completed" && event.canRefresh && !hasFinalData(event)
  ).length;
  const upcoming = events.filter((event) => event.lifecycle === "upcoming").length;
  return (
    <div className="page data-center-page">
      <DataCenterHeader season={status.data.season} nextEvent={status.data.nextEvent} checkedAt={status.data.checkedAt} />
      <CoverageRail events={events} />
      <CoverageSummary completed={completed} refreshableIncomplete={refreshableIncomplete} upcoming={upcoming} />
      <CoverageTable events={events} />
      {!isDemo && <SeasonRunPanel />}
    </div>
  );
}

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

function CoverageSummary({ completed, refreshableIncomplete, upcoming }: { completed: number; refreshableIncomplete: number; upcoming: number }) {
  return (
    <section className="coverage-summary" aria-label="数据覆盖摘要">
      <span><strong>{completed}</strong> 已完成评分拆解</span>
      <span><strong>{refreshableIncomplete}</strong> 待补全且可刷新</span>
      <span><strong>{upcoming}</strong> 尚未开赛</span>
    </section>
  );
}

function CoverageTable({ events }: { events: EventCoverage[] }) {
  return (
    <div className="coverage-table-wrap">
      <table className="coverage-table">
        <thead><tr><th>轮次</th><th>比赛</th><th>Fantasy</th><th>最近刷新</th><th>比赛结果</th><th>评分拆解</th><th>数据状态</th></tr></thead>
        <tbody>{events.map((event) => <CoverageRow key={event.roundNumber} event={event} />)}</tbody>
      </table>
    </div>
  );
}

function CoverageRow({ event }: { event: EventCoverage }) {
  const upcoming = event.lifecycle === "upcoming";
  const current = event.lifecycle === "current";
  return (
    <tr>
      <td><strong>Round {event.roundNumber}</strong><small>{event.raceDate}</small></td>
      <td>{event.eventName}</td>
      <td><StatusTag value={event.fantasyPhase ? phaseLabels[event.fantasyPhase] : upcoming && !event.canRefresh ? "尚未到刷新窗口" : "未获取"} ready={event.fantasyPhase !== null} /></td>
      <td><AttemptStatus event={event} /></td>
      <td><StatusTag value={event.hasRaceResult ? "已获取" : upcoming ? "尚未开赛" : current ? "尚未产生" : "待补全"} ready={event.hasRaceResult} /></td>
      <td><StatusTag value={event.hasScoreBreakdown ? "已完成" : upcoming ? "尚未开赛" : current ? "尚未产生" : "待补全"} ready={event.hasScoreBreakdown} /></td>
      <td><CoverageState event={event} /></td>
    </tr>
  );
}

function hasFinalData(event: EventCoverage) {
  return event.fantasyPhase === "final" && event.hasRaceResult && event.hasScoreBreakdown;
}

function CoverageState({ event }: { event: EventCoverage }) {
  if (event.lifecycle === "completed") {
    const ready = hasFinalData(event);
    return <StatusTag value={ready ? "历史数据完整" : "待补全"} ready={ready} />;
  }
  if (!event.canRefresh) return <span className="not-ready">尚未到刷新窗口</span>;
  if (event.lifecycle === "current") {
    if (event.hasRaceResult && event.hasScoreBreakdown) return <StatusTag value="比赛周数据已就绪" ready />;
    if (event.hasRaceResult) return <StatusTag value="比赛结果已获取，评分尚未产生" ready={false} />;
    return <StatusTag value={event.fantasyPhase ? "比赛周进行中，Fantasy 快照已获取" : "比赛周进行中，数据可刷新"} ready={event.fantasyPhase !== null} />;
  }
  return <StatusTag value={event.fantasyPhase ? "赛前数据已就绪" : "可获取赛前数据"} ready={event.fantasyPhase !== null} />;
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
  if (hasFinalData(event)) return "coverage-rail__round coverage-rail__round--complete";
  if (event.fantasyPhase) return "coverage-rail__round coverage-rail__round--partial";
  return "coverage-rail__round";
}

function formatTime(value: string): string {
  return formatUtc(value);
}

function lockLabel(session: "qualifying" | "sprint"): string {
  return session === "sprint" ? "Sprint" : "排位赛";
}

export type AssetKind = "driver" | "constructor";
export type MetricStatus = "available" | "insufficient_history" | "no_data";
export type EventLifecycle = "completed" | "current" | "upcoming";
export type SnapshotPhase = "unknown" | "pre_event" | "provisional" | "final";
export type FantasyLockSession = "qualifying" | "sprint";

export interface SourceStatus {
  url: string;
  fetchedAt: string;
  confidence: "verified_public" | "manual" | "estimated";
  parserVersion: string;
  isStale: boolean;
}

export interface AssetMetrics {
  status: MetricStatus;
  latestRound: number | null;
  latestPriceTenths: number | null;
  latestSeasonPoints: number | null;
  roundPointsDelta: number | null;
  roundPriceDeltaTenths: number | null;
  rollingThreePointsMean: number | null;
  rollingThreePointsStddev: number | null;
  pointsPerMillion: number | null;
}

export interface AssetItem {
  id: number;
  name: string;
  kind: AssetKind;
  teamName: string;
  priceTenths: number;
  seasonPoints: number;
  selectionPercent: number | null;
  roundChangeTenths: number;
  metrics: AssetMetrics;
}

export interface AssetHistoryPoint {
  roundNumber: number;
  eventName: string;
  priceTenths: number;
  seasonPoints: number;
  selectionPercent: number | null;
  roundChangeTenths: number;
}

export interface AssetCollection {
  items: AssetItem[];
  source: SourceStatus | null;
}

export interface AssetDetail extends AssetItem {
  history: AssetHistoryPoint[];
  source: SourceStatus;
}

export interface SeasonStatus {
  season: number;
  latestRound: number | null;
  eventName: string | null;
  driverCount: number;
  constructorCount: number;
  source: SourceStatus | null;
}

export interface RuleSet {
  season: number;
  version: string;
  source: { url: string; retrievedOn: string };
  team: { driverCount: number; constructorCount: number; budgetTenths: number };
  transfers: {
    freePerRound: number;
    maximumCarryover: number;
    extraTransferPenalty: number;
  };
  pricing: { minimumTenths: number; maximumTenths: number; rollingRounds: number };
  qualifying: { resultPoints: Record<string, number>; unclassifiedPoints: number };
  sprint: Record<string, unknown>;
  race: Record<string, unknown>;
  constructor: Record<string, unknown>;
  chips: string[];
}

export interface NextEventStatus {
  roundNumber: number;
  eventName: string;
  raceDate: string;
  lockSession: FantasyLockSession;
  lockAt: string;
}

export interface EventCoverage {
  roundNumber: number;
  eventName: string;
  startDate: string;
  raceDate: string;
  lockSession: FantasyLockSession;
  lockAt: string;
  lifecycle: EventLifecycle;
  canRefresh: boolean;
  fantasyPhase: SnapshotPhase | null;
  fantasyFetchedAt: string | null;
  latestAttemptStatus: "complete" | "rejected" | null;
  latestAttemptAt: string | null;
  hasRaceResult: boolean;
  hasScoreBreakdown: boolean;
}

export interface DataCoverageStatus {
  season: number;
  checkedAt: string;
  nextEvent: NextEventStatus | null;
  events: EventCoverage[];
}

export interface OfficialRoundRefreshResult {
  roundNumber: number;
  eventName: string;
  fantasyStatus: "imported" | "reused" | "rejected" | "fetch_failed";
  fantasySnapshotId: number | null;
  resultSessionCount: number;
  scoreRowCount: number;
  errors: string[];
}

export type SeasonRunStatus = "running" | "waiting" | "retrying" | "succeeded" | "failed" | "skipped";
export type SeasonRunErrorKind = "network" | "incomplete" | "validation" | "configuration" | "internal";

export interface SeasonRunStep {
  roundNumber: number;
  stepName: string;
  status: SeasonRunStatus;
  startedAt: string;
  finishedAt: string | null;
  error: string | null;
  errorKind: SeasonRunErrorKind | null;
  retryCount: number;
  nextRetryAt: string | null;
}

export interface SeasonRun {
  id: number;
  season: number;
  roundNumber: number | null;
  status: SeasonRunStatus;
  trigger: "scheduled" | "manual" | "retry";
  startedAt: string;
  finishedAt: string | null;
  error: string | null;
  retryCount: number;
  nextRetryAt: string | null;
  steps: SeasonRunStep[];
}

export interface SeasonRunPage {
  items: SeasonRun[];
  total: number;
}

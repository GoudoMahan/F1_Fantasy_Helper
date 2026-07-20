export type AssetKind = "driver" | "constructor";
export type MetricStatus = "available" | "insufficient_history" | "no_data";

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
  selectionPercent: number;
  roundChangeTenths: number;
  metrics: AssetMetrics;
}

export interface AssetHistoryPoint {
  roundNumber: number;
  eventName: string;
  priceTenths: number;
  seasonPoints: number;
  selectionPercent: number;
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

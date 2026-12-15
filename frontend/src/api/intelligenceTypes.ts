import type { BacktestRoundDetail } from "./forecastReviewTypes";
import type { AssetKind, FantasyLockSession, SourceStatus } from "./types";

export type ForecastStrategy = "stable" | "balanced" | "aggressive";

export interface ExplanationFactor {
  code: string;
  label: string;
  impact: number;
}

export interface PriceDirection {
  upProbability: number;
  stayProbability: number;
  downProbability: number;
  confidence: "low" | "medium" | "high";
}

export interface ForecastItem {
  assetId: number;
  name: string;
  kind: AssetKind;
  priceTenths: number;
  expected: number;
  median: number;
  p10: number;
  p90: number;
  volatility: number;
  negativeProbability: number;
  upsideProbability: number;
  confidence: "low" | "medium" | "high";
  explanations: ExplanationFactor[];
  priceDirection: PriceDirection;
}

export interface ForecastCollection {
  targetRound: number;
  eventName: string;
  lockSession: FantasyLockSession;
  lockAt: string;
  isLocked: boolean;
  generatedAt: string;
  modelVersion: string;
  seed: number;
  strategy: ForecastStrategy;
  inputSnapshotIds: number[];
  drivers: ForecastItem[];
  constructors: ForecastItem[];
  source: SourceStatus;
}

export type BacktestMode = "strict" | "reconstructed" | "archive";

export interface BacktestReport {
  mode: BacktestMode;
  roundDetails: BacktestRoundDetail[];
  observationCount: number;
  mae: number;
  bias: number;
  intervalCoverage: number;
  targetRounds: number[];
  latestBiasDirection: "over" | "under" | "neutral";
  generatedAt: string;
  throughRound: number;
  stale: boolean;
  inputFingerprint: string;
}

export interface ForecastGeneration {
  runId: number;
  reused: boolean;
  forecast: ForecastCollection;
}

export interface RecommendedAsset {
  assetId: number;
  name: string;
  kind: AssetKind;
  priceTenths: number;
  expected: number;
  p10: number;
  p90: number;
}

export interface LineupRecommendation {
  drivers: RecommendedAsset[];
  constructors: RecommendedAsset[];
  totalCostTenths: number;
  expected: number;
  p10: number;
  median: number;
  p90: number;
  objective: number;
  explanations: string[];
  legalityVerified: boolean;
}

export interface RecommendationSet {
  recommendationRunId: number;
  reused: boolean;
  targetRound: number;
  eventName: string;
  generatedAt: string;
  modelVersion: string;
  strategy: ForecastStrategy;
  lineups: LineupRecommendation[];
  source: SourceStatus;
}

export interface OptimizeRequest {
  strategy: ForecastStrategy;
  budgetTenths: number;
  lockedIds: number[];
  excludedIds: number[];
}

export interface PersonalTeam {
  id: number;
  name: string;
  assetIds: number[];
  budgetTenths: number;
  totalCostTenths: number;
  freeTransfers: number;
  boostedDriverId: number | null;
  activeChip: string | null;
  usedChips: string[];
}

export interface PersonalTeamCollection {
  items: PersonalTeam[];
}

export interface CreatePersonalTeam {
  name: string;
  assetIds: number[];
  budgetTenths: number;
  freeTransfers?: number;
  boostedDriverId?: number | null;
  activeChip?: string | null;
  usedChips?: string[];
}

export interface TransferAsset {
  assetId: number;
  name: string;
}

export interface PersonalAdvice {
  teamId: number;
  targetRound: number;
  eventName: string;
  generatedAt: string;
  strategy: ForecastStrategy;
  action: "keep" | "transfer";
  outgoing: TransferAsset[];
  incoming: TransferAsset[];
  transferCount: number;
  transferPenalty: number;
  rawPointGain: number;
  uncertaintyBuffer: number;
  conservativeNetGain: number;
  currentExpected: number;
  recommendedExpected: number;
  boostDriver: TransferAsset;
  chipRecommendation: string | null;
  chipReason: string;
}

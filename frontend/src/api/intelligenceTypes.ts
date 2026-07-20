import type { AssetKind, SourceStatus } from "./types";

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
  generatedAt: string;
  modelVersion: string;
  seed: number;
  strategy: ForecastStrategy;
  drivers: ForecastItem[];
  constructors: ForecastItem[];
  source: SourceStatus;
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
  p90: number;
  objective: number;
  explanations: string[];
  legalityVerified: boolean;
}

export interface RecommendationSet {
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
  activeChip: string | null;
}

export interface PersonalTeamCollection {
  items: PersonalTeam[];
}

export interface CreatePersonalTeam {
  name: string;
  assetIds: number[];
  budgetTenths: number;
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
}

import type { AssetKind, SourceStatus } from "./types";
import type { ForecastStrategy } from "./intelligenceTypes";

export type PriceDirectionLabel = "stay" | "up" | "down";
export type SavedRecommendationStatus = "waiting_for_results" | "completed";

export interface BacktestMiss {
  assetId: number;
  assetName: string;
  kind: AssetKind;
  expected: number;
  actual: number;
  error: number;
  absoluteError: number;
  p10: number;
  p90: number;
  withinInterval: boolean;
  predictedPriceDirection: PriceDirectionLabel | null;
  actualPriceDirection: PriceDirectionLabel | null;
}

export interface BacktestRoundDetail {
  targetRound: number;
  observationCount: number;
  mae: number;
  bias: number;
  intervalCoverage: number;
  priceDirectionAccuracy: number | null;
  topMisses: BacktestMiss[];
}

export interface RecommendationAssetContribution {
  assetId: number;
  name: string;
  kind: AssetKind;
  slotIndex: number;
  priceTenths: number;
  expected: number;
  p10: number;
  p90: number;
  actualPoints: number | null;
}

export interface RecommendationLineupReview {
  rank: number;
  totalCostTenths: number;
  expected: number;
  p10: number;
  median: number | null;
  p90: number;
  objective: number;
  legalityVerified: boolean;
  explanations: string[];
  actualPoints: number | null;
  error: number | null;
  scoreBasis: string;
  assets: RecommendationAssetContribution[];
}

export interface SavedRecommendationReview {
  runId: number;
  targetRound: number;
  eventName: string;
  generatedAt: string;
  strategy: ForecastStrategy;
  modelVersion: string;
  budgetTenths: number;
  lockedAssetIds: number[];
  excludedAssetIds: number[];
  constraintsFingerprint: string;
  status: SavedRecommendationStatus;
  lineups: RecommendationLineupReview[];
}

export interface ForecastReviewCollection {
  backtestRounds: BacktestRoundDetail[];
  backtestStale: boolean;
  backtestGeneratedAt: string | null;
  backtestThroughRound: number | null;
  backtestInputFingerprint: string | null;
  savedRecommendations: SavedRecommendationReview[];
  source: SourceStatus | null;
}

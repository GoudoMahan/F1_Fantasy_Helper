import { freshSource } from "./fixtures";

const forecastAsset = (assetId: number, name: string, kind: "driver" | "constructor") => ({
  assetId,
  name,
  kind,
  priceTenths: kind === "driver" ? 100 : 150,
  expected: 20 - assetId / 10,
  median: 19,
  p10: 8,
  p90: 32,
  volatility: 8,
  negativeProbability: 0.05,
  upsideProbability: 0.2,
  confidence: "high",
  explanations: [
    { code: "recent_form", label: "近三站状态", impact: 12 },
    { code: "season_baseline", label: "赛季基准", impact: 7 },
  ],
  priceDirection: {
    upProbability: 0.6,
    stayProbability: 0.25,
    downProbability: 0.15,
    confidence: "high",
  },
});

export const forecastFixture = {
  targetRound: 11,
  eventName: "Hungarian Grand Prix",
  lockSession: "qualifying",
  lockAt: "2026-07-25T14:00:00Z",
  isLocked: false,
  generatedAt: "2026-07-20T12:00:00Z",
  modelVersion: "baseline-2026.1",
  seed: 2026,
  strategy: "balanced",
  drivers: Array.from({ length: 6 }, (_, index) =>
    forecastAsset(index + 1, `Driver ${index + 1}`, "driver"),
  ),
  constructors: Array.from({ length: 3 }, (_, index) =>
    forecastAsset(index + 7, `Constructor ${index + 1}`, "constructor"),
  ),
  source: freshSource,
};

const recommended = (asset: ReturnType<typeof forecastAsset>) => ({
  assetId: asset.assetId,
  name: asset.name,
  kind: asset.kind,
  priceTenths: asset.priceTenths,
  expected: asset.expected,
  p10: asset.p10,
  p90: asset.p90,
});

export const recommendationFixture = {
  recommendationRunId: 41,
  reused: false,
  targetRound: 11,
  eventName: "Hungarian Grand Prix",
  generatedAt: "2026-07-20T12:00:00Z",
  modelVersion: "baseline-2026.1",
  strategy: "balanced",
  source: freshSource,
  lineups: [
    {
      drivers: forecastFixture.drivers.slice(0, 5).map(recommended),
      constructors: forecastFixture.constructors.slice(0, 2).map(recommended),
      totalCostTenths: 800,
      expected: 132.5,
      median: 131.75,
      p10: 56,
      p90: 210,
      objective: 125,
      explanations: ["balanced 策略得分最高", "已通过预算与阵容合法性复核"],
      legalityVerified: true,
    },
  ],
};

export const backtestFixture = {
  observationCount: 66,
  mae: 8.4,
  bias: -1.2,
  intervalCoverage: 0.78,
  targetRounds: [11, 12],
  latestBiasDirection: "under",
};

export const forecastReviewsFixture = {
  backtestRounds: [
    {
      targetRound: 12,
      observationCount: 30,
      mae: 7.25,
      bias: -0.8,
      intervalCoverage: 0.8,
      priceDirectionAccuracy: 0.67,
      topMisses: [
        {
          assetId: 1,
          assetName: "Driver 1",
          kind: "driver",
          expected: 24.5,
          actual: 10,
          error: 14.5,
          absoluteError: 14.5,
          p10: 12,
          p90: 35,
          withinInterval: false,
          predictedPriceDirection: "up",
          actualPriceDirection: "stay",
        },
      ],
    },
    {
      targetRound: 11,
      observationCount: 18,
      mae: 2.1,
      bias: 3.4,
      intervalCoverage: 0.55,
      priceDirectionAccuracy: null,
      topMisses: [
        {
          assetId: 8,
          assetName: "Constructor Alpha",
          kind: "constructor",
          expected: 5,
          actual: 20,
          error: -15,
          absoluteError: 15,
          p10: 2,
          p90: 14,
          withinInterval: false,
          predictedPriceDirection: "down",
          actualPriceDirection: "up",
        },
      ],
    },
  ],
  savedRecommendations: [
    {
      runId: 52,
      targetRound: 13,
      eventName: "Italian Grand Prix",
      generatedAt: "2026-09-01T12:00:00Z",
      strategy: "balanced",
      modelVersion: "baseline-2026.1",
      budgetTenths: 1000,
      lockedAssetIds: [1],
      excludedAssetIds: [9],
      constraintsFingerprint: "fixture-fingerprint",
      status: "waiting_for_results",
      lineups: [
        {
          rank: 1,
          totalCostTenths: 930,
          expected: 132.5,
          median: 130.25,
          p10: 56,
          p90: 210,
          objective: 125,
          legalityVerified: true,
          explanations: ["均衡策略得分最高"],
          actualPoints: null,
          error: null,
          scoreBasis: "raw_asset_points",
          assets: [
            {
              assetId: 1,
              name: "Driver 1",
              kind: "driver",
              slotIndex: 0,
              priceTenths: 100,
              expected: 19.9,
              p10: 8,
              p90: 32,
              actualPoints: null,
            },
          ],
        },
      ],
    },
  ],
  source: freshSource,
};

export const freshSource = {
  url: "https://fantasy.formula1.com/feeds/drivers/11_en.json",
  fetchedAt: "2026-07-20T00:00:00Z",
  confidence: "verified_public",
  parserVersion: "fantasy-json-v1",
  isStale: false,
};

export const drivers = {
  source: freshSource,
  items: [
    {
      id: 1,
      name: "Kimi Antonelli",
      kind: "driver",
      teamName: "Mercedes",
      priceTenths: 256,
      seasonPoints: 401,
      selectionPercent: 37,
      roundChangeTenths: 3,
      metrics: {
        status: "insufficient_history",
        latestRound: 11,
        latestPriceTenths: 256,
        latestSeasonPoints: 401,
        roundPointsDelta: null,
        roundPriceDeltaTenths: null,
        rollingThreePointsMean: null,
        rollingThreePointsStddev: null,
        pointsPerMillion: 15.6641,
      },
    },
    {
      id: 2,
      name: "Lewis Hamilton",
      kind: "driver",
      teamName: "Ferrari",
      priceTenths: 249,
      seasonPoints: 319,
      selectionPercent: 19,
      roundChangeTenths: 1,
      metrics: {
        status: "insufficient_history",
        latestRound: 11,
        latestPriceTenths: 249,
        latestSeasonPoints: 319,
        roundPointsDelta: null,
        roundPriceDeltaTenths: null,
        rollingThreePointsMean: null,
        rollingThreePointsStddev: null,
        pointsPerMillion: 12.8112,
      },
    },
  ],
};

export const constructors = { source: freshSource, items: [] };

export const seasonStatus = {
  season: 2026,
  latestRound: 11,
  eventName: "Hungarian Grand Prix",
  driverCount: 22,
  constructorCount: 11,
  source: freshSource,
};

import { expect, type Page, type APIRequestContext, test } from "@playwright/test";

const DRIVERS = [
  "Sergio Perez", "Alexander Albon", "Nico Hulkenberg", "Valtteri Bottas", "Lance Stroll",
];
const CONSTRUCTORS = ["Aston Martin", "Cadillac"];

test("保存策略并查看下一站建议", async ({ page, request }) => {
  let teamId: number | null = null;
  try {
    teamId = await createTeam(page);
    await editStrategy(page);
    await assertAdvice(page);
  } finally {
    await removeTeam(request, teamId);
  }
});

test("查看并保存可追溯预测版本", async ({ page }) => {
  const forecastLoaded = waitForApi(page, "/api/forecasts/next", "GET");
  const backtestLoaded = waitForApi(page, "/api/forecasts/backtest", "GET");
  const reviewsLoaded = waitForApi(page, "/api/forecasts/reviews", "GET");
  await page.goto("/forecast");
  await expect(page.getByRole("heading", { name: "下一站预测" })).toBeVisible();
  const [forecastResponse] = await Promise.all([forecastLoaded, backtestLoaded, reviewsLoaded]);
  const forecastBody: unknown = await forecastResponse.json();
  assertForecastClockEvidence(forecastBody);
  await expect(page.getByLabel("模型回测")).toContainText(/\d+ 个历史观测/);
  await page.getByRole("button", { name: "保存当前预测版本" }).click();
  await expect(page.getByRole("status")).toContainText("预测版本 #");
  const recommendationSaved = waitForApi(page, "/api/recommendations/optimize", "POST");
  const savedReviewsLoaded = waitForApi(page, "/api/forecasts/reviews", "GET");
  await page.getByRole("button", { name: "生成推荐阵容" }).click();
  const [recommendationResponse, reviewsResponse] = await Promise.all([
    recommendationSaved,
    savedReviewsLoaded,
  ]);
  const recommendationBody: unknown = await recommendationResponse.json();
  const reviewsBody: unknown = await reviewsResponse.json();
  const recommendationRunId = positiveNumberField(recommendationBody, "recommendationRunId");
  const saved = savedRecommendation(reviewsBody, recommendationRunId);
  expect(saved.strategy).toBe("balanced");
  expect(saved.status).toBe("waiting_for_results");
  expect(saved.lineupAssetCounts.length).toBeGreaterThan(0);
  expect(saved.lineupAssetCounts.every((count) => count === 7)).toBe(true);
  await expect(page.getByText("合法性已复核").first()).toBeVisible();
  await page.getByRole("button", { name: "真实推荐" }).click();
  const savedCard = page.locator("article.saved-review-card").filter({
    hasText: `Round ${saved.targetRound}`,
  });
  await expect(savedCard.getByText("等待赛果")).toBeVisible();
  await expect(page.getByText("未计 Boost、Chip 和转会罚分")).toBeVisible();
});

async function createTeam(page: Page): Promise<number> {
  await page.goto("/my-teams");
  await page.getByLabel("阵容名称").fill("E2E 验收阵容");
  for (const name of [...DRIVERS, ...CONSTRUCTORS]) {
    await page.getByRole("checkbox", { name }).check();
  }
  const created = page.waitForResponse(
    (response) => response.url().endsWith("/api/personal-teams") && response.status() === 201,
  );
  await page.getByRole("button", { name: "保存阵容" }).click();
  const body: unknown = await (await created).json();
  return positiveNumberField(body, "id");
}

async function editStrategy(page: Page): Promise<void> {
  await expect(page.getByRole("heading", { name: "E2E 验收阵容" })).toBeVisible();
  await page.getByRole("button", { name: "编辑策略" }).click();
  await page.getByLabel("免费转会").selectOption("3");
  await page.getByLabel("Boost 车手").selectOption({ label: "Alexander Albon" });
  await page.getByLabel("当前 Chip").selectOption({ label: "Limitless" });
  await page.getByRole("checkbox", { name: "Wildcard 已使用" }).check();
  await page.getByRole("button", { name: "保存策略" }).click();
  await expect(page.getByText(/3 次免费转会/)).toBeVisible();
  await expect(page.getByText("当前 Chip · Limitless")).toBeVisible();
}

async function assertAdvice(page: Page): Promise<void> {
  const adviceLoaded = waitForApi(page, "/advice", "GET");
  await page.getByRole("button", { name: "查看转会建议" }).click();
  await adviceLoaded;
  await expect(page.getByText(/Grand Prix$/)).toBeVisible();
  await expect(page.getByRole("heading", { name: /Boost ·/ })).toBeVisible();
  await expect(page.getByText("Chip · Limitless", { exact: true })).toBeVisible();
  await expect(page.getByText(/提交前仍需在 F1 Fantasy 官方页面确认/)).toBeVisible();
}

function waitForApi(page: Page, pathname: string, method: "GET" | "POST") {
  return page.waitForResponse((response) => (
    response.url().includes(pathname)
    && response.request().method() === method
    && response.ok()
  ));
}

function assertForecastClockEvidence(value: unknown): void {
  const body = objectValue(value, "forecast response");
  expect(body.targetRound).toBe(14);
  expect(body.eventName).toBe("Spanish Grand Prix");
  expect(body.isLocked).toBe(false);
}

interface SavedRecommendationEvidence {
  strategy: unknown;
  status: unknown;
  targetRound: number;
  lineupAssetCounts: number[];
}

function savedRecommendation(value: unknown, runId: number): SavedRecommendationEvidence {
  const body = objectValue(value, "reviews response");
  const recommendations = arrayValue(body.savedRecommendations, "savedRecommendations");
  const saved = recommendations
    .map((item) => objectValue(item, "saved recommendation"))
    .find((item) => item.runId === runId);
  if (!saved) throw new Error(`reviews response omitted recommendation run ${runId}`);
  const lineups = arrayValue(saved.lineups, "lineups");
  return {
    strategy: saved.strategy,
    status: saved.status,
    targetRound: positiveNumberField(saved, "targetRound"),
    lineupAssetCounts: lineups.map((lineup) => {
      const record = objectValue(lineup, "lineup");
      return arrayValue(record.assets, "assets").length;
    }),
  };
}

function positiveNumberField(value: unknown, field: string): number {
  const item = objectValue(value, "API response")[field];
  if (typeof item !== "number" || !Number.isInteger(item) || item <= 0) {
    throw new Error(`${field} must be a positive integer`);
  }
  return item;
}

function objectValue(value: unknown, label: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error(`${label} must be an object`);
  }
  return value;
}

function arrayValue(value: unknown, label: string): unknown[] {
  if (!Array.isArray(value)) throw new Error(`${label} must be an array`);
  return value;
}

async function removeTeam(request: APIRequestContext, teamId: number | null): Promise<void> {
  if (teamId !== null) await request.delete(`http://127.0.0.1:8000/api/personal-teams/${teamId}`);
}

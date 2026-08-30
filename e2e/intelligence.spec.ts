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
  await page.goto("/forecast");
  await expect(page.getByRole("heading", { name: "下一站预测" })).toBeVisible();
  await expect(page.getByLabel("模型回测")).toContainText(/\d+ 个历史观测/);
  await page.getByRole("button", { name: "保存当前预测版本" }).click();
  await expect(page.getByRole("status")).toContainText("预测版本 #");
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
  return (await (await created).json()).id as number;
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
  await page.getByRole("button", { name: "查看转会建议" }).click();
  await expect(page.getByText("Italian Grand Prix")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Boost ·/ })).toBeVisible();
  await expect(page.getByText("Chip · Limitless", { exact: true })).toBeVisible();
  await expect(page.getByText(/提交前仍需在 F1 Fantasy 官方页面确认/)).toBeVisible();
}

async function removeTeam(request: APIRequestContext, teamId: number | null): Promise<void> {
  if (teamId !== null) await request.delete(`http://127.0.0.1:8000/api/personal-teams/${teamId}`);
}

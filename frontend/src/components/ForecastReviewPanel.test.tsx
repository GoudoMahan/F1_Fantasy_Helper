import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { forecastReviewsFixture } from "../test/intelligenceFixtures";
import { renderWithProviders } from "../test/render";
import { ForecastReviewPanel } from "./ForecastReviewPanel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function stubReviews(response: object): void {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(response)));
}

it("labels per-round model evidence as a lock-time backtest", async () => {
  // Arrange
  stubReviews(forecastReviewsFixture);

  // Act
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);

  // Assert
  expect(await screen.findByText("锁定前数据回测")).toBeVisible();
  expect(screen.getByRole("button", { name: "模型回测" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("combobox", { name: "回测轮次" })).toHaveValue("12");
  expect(screen.getByText("Round 12")).toBeVisible();
  expect(screen.getByText("MAE 7.25")).toBeVisible();
  expect(screen.getByText("价格方向准确率 67%")).toBeVisible();
  expect(screen.getByText("Driver 1")).toBeVisible();
  expect(screen.getByText(/预测 24\.5 · 实际 10\.0 · 误差 \+14\.5/)).toBeVisible();
  expect(screen.getByText("回测证据：当前缓存")).toBeVisible();
});

it("warns when per-round metrics come from an older backtest cache", async () => {
  // Arrange
  stubReviews({ ...forecastReviewsFixture, backtestStale: true });

  // Act
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);

  // Assert
  expect(await screen.findByText("回测缓存已过期 · 正在展示旧证据")).toBeVisible();
});

it("updates metrics and misses when a different backtest round is selected", async () => {
  // Arrange
  stubReviews(forecastReviewsFixture);
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);
  const selector = await screen.findByRole("combobox", { name: "回测轮次" });

  // Act
  fireEvent.change(selector, { target: { value: "11" } });

  // Assert
  expect(selector).toHaveValue("11");
  expect(screen.getByText("MAE 2.10")).toBeVisible();
  expect(screen.getByText("价格方向无数据")).toBeVisible();
  expect(screen.getByText("Constructor Alpha")).toBeVisible();
  expect(screen.queryByText("Driver 1")).not.toBeInTheDocument();
});

it("shows a saved recommendation waiting for official results", async () => {
  // Arrange
  stubReviews(forecastReviewsFixture);
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);
  const savedButton = await screen.findByRole("button", { name: "真实推荐" });

  // Act
  fireEvent.click(savedButton);

  // Assert
  expect(savedButton).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText("Italian Grand Prix · Round 13")).toBeVisible();
  expect(screen.getByText(/均衡策略/)).toBeVisible();
  expect(screen.getByText("等待赛果")).toBeVisible();
  expect(screen.getByText("未计 Boost、Chip 和转会罚分")).toBeVisible();
  expect(screen.getByText("预测 P10/P50/P90：56.0 / 130.3 / 210.0")).toBeVisible();
  expect(screen.queryByText(/56\.0 \/ 132\.5 \/ 210\.0/)).not.toBeInTheDocument();
});

it("marks P50 unavailable for a legacy saved recommendation", async () => {
  // Arrange
  const saved = forecastReviewsFixture.savedRecommendations[0];
  const lineup = saved.lineups[0];
  stubReviews({
    ...forecastReviewsFixture,
    savedRecommendations: [{ ...saved, lineups: [{ ...lineup, median: null }] }],
  });
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);

  // Act
  fireEvent.click(await screen.findByRole("button", { name: "真实推荐" }));

  // Assert
  expect(screen.getByText("预测 P10/P50/P90：56.0 / 暂无 / 210.0")).toBeVisible();
  expect(screen.queryByText(/56\.0 \/ 132\.5 \/ 210\.0/)).not.toBeInTheDocument();
});

it("does not invent saved recommendations for historical rounds", async () => {
  // Arrange
  stubReviews({ ...forecastReviewsFixture, savedRecommendations: [] });
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);

  // Act
  fireEvent.click(await screen.findByRole("button", { name: "真实推荐" }));

  // Assert
  expect(
    screen.getByText("这里只保存未来由你主动生成的推荐，不会回填或伪造历史阵容。"),
  ).toBeVisible();
});

it("shows the raw lineup result after official results are complete", async () => {
  // Arrange
  const saved = forecastReviewsFixture.savedRecommendations[0];
  const lineup = saved.lineups[0];
  stubReviews({
    ...forecastReviewsFixture,
    savedRecommendations: [{
      ...saved,
      status: "completed",
      lineups: [{
        ...lineup,
        actualPoints: 118,
        error: 14.5,
        assets: lineup.assets.map((asset) => ({ ...asset, actualPoints: 18 })),
      }],
    }],
  });
  renderWithProviders(<ForecastReviewPanel strategy="balanced" />);

  // Act
  fireEvent.click(await screen.findByRole("button", { name: "真实推荐" }));

  // Assert
  expect(screen.getByText("已完成")).toBeVisible();
  expect(screen.getByText("普通实际总分 118.0 · 误差 +14.5")).toBeVisible();
  expect(screen.getByText(/Driver 1 18/)).toBeVisible();
});

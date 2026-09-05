import { fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import {
  backtestFixture,
  forecastFixture,
  recommendationFixture,
} from "../test/intelligenceFixtures";
import { renderWithProviders } from "../test/render";
import { ForecastPage } from "./ForecastPage";

afterEach(() => vi.unstubAllGlobals());

it("switches strategy and renders a legal explainable lineup", async () => {
  // Arrange
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = typeof input === "string" ? input : input.toString();
      if (init?.method === "POST") return Response.json(recommendationFixture);
      if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
      if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
      return new Response("not found", { status: 404 });
    }),
  );

  // Act
  renderWithProviders(<ForecastPage />);
  expect(await screen.findByText("Hungarian Grand Prix")).toBeVisible();
  expect(screen.getByText("阵容锁定 2026-07-25 14:00 UTC · 排位赛前可调整")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "稳健" }));
  fireEvent.click(screen.getByRole("button", { name: "生成推荐阵容" }));

  // Assert
  expect(await screen.findByText("合法性已复核")).toBeVisible();
  expect(screen.getByText("132.5 PTS")).toBeVisible();
  expect(screen.getByText("56.0 — 210.0 PTS")).toBeVisible();
  expect(screen.getAllByText("近三站状态")[0]).toBeVisible();
  expect(screen.getAllByText("上涨 60%")[0]).toBeVisible();
  expect(screen.getByText("66 个历史观测")).toBeVisible();
  expect(screen.getByText("MAE 8.40")).toBeVisible();
  expect(screen.getByText("区间覆盖 78%")).toBeVisible();
});

it("disables lineup generation after the official lock deadline", async () => {
  // Arrange
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) {
      return Response.json({ ...forecastFixture, isLocked: true });
    }
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<ForecastPage />);

  // Assert
  expect(await screen.findByText("阵容已锁定 · 预测仅供复盘")).toBeVisible();
  expect(screen.getByRole("button", { name: "阵容已锁定" })).toBeDisabled();
});

import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { useForecastReviews } from "../api/queries";
import {
  backtestFixture,
  forecastFixture,
  forecastReviewsFixture,
  recommendationFixture,
} from "../test/intelligenceFixtures";
import { renderWithProviders } from "../test/render";
import { ForecastPage } from "./ForecastPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("switches strategy and renders a legal explainable lineup", async () => {
  // Arrange
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = typeof input === "string" ? input : input.toString();
      if (init?.method === "POST") return Response.json(recommendationFixture);
      if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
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
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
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

it("keeps the forecast page visible when the review query fails", async () => {
  // Arrange
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path.startsWith("/api/forecasts/reviews")) {
      return Response.json({ detail: "Forecast reviews unavailable" }, { status: 500 });
    }
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<ForecastPage />);

  // Assert
  expect(await screen.findByRole("alert", { name: "逐站复盘加载失败" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "下一站预测" })).toBeVisible();
  expect(within(screen.getByRole("region", { name: "重点资产预测" })).getByText("Driver 1")).toBeVisible();
});

it("waits for the backtest request to settle before loading reviews", async () => {
  // Arrange
  const requests: string[] = [];
  let settleBacktest: ((response: Response) => void) | undefined;
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    requests.push(path);
    if (path.startsWith("/api/forecasts/backtest")) {
      return new Promise<Response>((resolve) => { settleBacktest = resolve; });
    }
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<ForecastPage />);
  expect(await screen.findByText("Hungarian Grand Prix")).toBeVisible();

  // Assert
  expect(requests.some((path) => path.startsWith("/api/forecasts/backtest"))).toBe(true);
  expect(requests.some((path) => path.startsWith("/api/forecasts/reviews"))).toBe(false);
  await act(async () => { settleBacktest?.(Response.json(backtestFixture)); });
  await waitFor(() => {
    expect(requests.some((path) => path.startsWith("/api/forecasts/reviews"))).toBe(true);
  });
});

it("loads saved reviews after a failed backtest request settles", async () => {
  // Arrange
  const requests: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    requests.push(path);
    if (path.startsWith("/api/forecasts/backtest")) {
      return Response.json({ detail: "Backtest data unavailable" }, { status: 404 });
    }
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<ForecastPage />);
  fireEvent.click(await screen.findByRole("button", { name: "真实推荐" }));

  // Assert
  expect(requests.findIndex((path) => path.startsWith("/api/forecasts/backtest")))
    .toBeLessThan(requests.findIndex((path) => path.startsWith("/api/forecasts/reviews")));
  expect(screen.getByText("等待赛果")).toBeVisible();
});

it("refreshes saved reviews after a lineup is generated", async () => {
  // Arrange
  const reviewRequests: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (init?.method === "POST") return Response.json(recommendationFixture);
    if (path.startsWith("/api/forecasts/reviews")) {
      reviewRequests.push(path);
      return Response.json(forecastReviewsFixture);
    }
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));
  renderWithProviders(<><ForecastPage /><ReviewQueryObservers /></>);
  await waitFor(() => {
    expect(requestCount(reviewRequests, "/api/forecasts/reviews?strategy=balanced&limit=5")).toBe(1);
    expect(requestCount(reviewRequests, "/api/forecasts/reviews?strategy=stable&limit=1")).toBe(1);
    expect(requestCount(reviewRequests, "/api/forecasts/reviews?strategy=aggressive&limit=20")).toBe(1);
  });

  // Act
  fireEvent.click(screen.getByRole("button", { name: "生成推荐阵容" }));

  // Assert
  expect(await screen.findByText("合法性已复核")).toBeVisible();
  await waitFor(() => {
    expect(requestCount(reviewRequests, "/api/forecasts/reviews?strategy=balanced&limit=5")).toBe(2);
    expect(requestCount(reviewRequests, "/api/forecasts/reviews?strategy=stable&limit=1")).toBe(2);
    expect(requestCount(reviewRequests, "/api/forecasts/reviews?strategy=aggressive&limit=20")).toBe(2);
  });
});

function ReviewQueryObservers() {
  useForecastReviews("stable", 1);
  useForecastReviews("aggressive", 20);
  return null;
}

function requestCount(requests: string[], expected: string): number {
  return requests.filter((request) => request === expected).length;
}

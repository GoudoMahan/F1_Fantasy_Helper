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

it("separates reconstructed and archived rounds from strict reviews", async () => {
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path.includes("/backtest")) {
      const mode = new URL(path, "http://localhost").searchParams.get("mode") ?? "strict";
      const targetRound = mode === "archive" ? (path.includes("stable") ? 16 : 14) : 2;
      const detail = { ...forecastReviewsFixture.backtestRounds[0], targetRound };
      const roundDetails = mode === "reconstructed" ? [detail, { ...detail, targetRound: 6 }] : [detail];
      return Response.json({ ...backtestFixture, mode, roundDetails, targetRounds: roundDetails.map(r => r.targetRound) });
    }
    if (path.includes("/reviews")) return Response.json(forecastReviewsFixture);
    return new Response(null, { status: 404 });
  });
  renderWithProviders(<ForecastPage />);
  fireEvent.click(await screen.findByRole("button", { name: "全年模拟" }));
  expect(await screen.findByRole("option", { name: "Round 2" })).toBeVisible();
  const panel = within(screen.getByRole("region", { name: "换人决策复盘" }));
  const round = panel.getByLabelText("决策轮次");
  expect(within(round).getAllByRole("option")).toHaveLength(23);
  fireEvent.change(round, { target: { value: "3" } });
  expect(panel.getByText("实际净分").closest("tr")).toHaveTextContent("135248");
  expect(panel.getByText("赛前估值").closest("tr")).toHaveTextContent("236.81335.46");
  expect(panel.getByText("转会扣分").closest("tr")).toHaveTextContent("020");
  expect(panel.getByText(/实际多得 113 分/)).toBeVisible();
  fireEvent.change(round, { target: { value: "14" } });
  expect(panel.getByText("实际净分").closest("tr")).toHaveTextContent("136148190");
  expect(panel.getByText("只改双倍")).toBeVisible();
  fireEvent.change(round, { target: { value: "12" } });
  expect(panel.getByText(/无法结算/)).toBeVisible();
  expect(panel.getByText("实际净分").closest("tr")).toHaveTextContent("——");
  fireEvent.change(round, { target: { value: "13" } });
  expect(panel.getByText(/重新建队/)).toBeVisible();
  fireEvent.change(round, { target: { value: "6" } });
  expect(panel.getByText(/实际少得 43 分/)).toBeVisible();
  expect(screen.getByLabelText("回测轮次")).toHaveValue("6");
  expect(panel.getByText("下站总预算").closest("tr")).toHaveTextContent("114.4M115.2M");
  fireEvent.click(panel.getByRole("button", { name: "95M" }));
  expect(panel.getByText("实际净分").closest("tr")).toHaveTextContent("122125196");
  fireEvent.change(round, { target: { value: "23" } });
  expect(panel.queryByText("下站总预算")).toBeNull();
  fireEvent.change(round, { target: { value: "1" } });
  expect(panel.getByText(/首站按开价建队/)).toBeVisible();
  fireEvent.change(screen.getByLabelText("回测轮次"), { target: { value: "2" } });
  expect(screen.getByLabelText("决策轮次")).toHaveValue("2");
  expect(screen.getByRole("button", { name: "95M" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.queryByText("锁定前数据回测")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "公开存档" }));
  expect(screen.queryByRole("region", { name: "换人决策复盘" })).toBeNull();
  expect(await screen.findByRole("option", { name: "Round 14" })).toBeVisible();
  expect(screen.queryByText("价格方向准确率 67%")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "稳健" }));
  expect(await screen.findByRole("option", { name: "Round 16" })).toBeVisible();
  expect(screen.getByRole("button", { name: "公开存档" })).toHaveAttribute("aria-pressed", "true");
});

it("keeps nonconsecutive historical rounds accessible without a next event", async () => {
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = input.toString();
    if (path.startsWith("/api/forecasts/backtest")) {
      return Response.json({ ...backtestFixture, targetRounds: [13, 15] });
    }
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    return Response.json({ detail: "Forecast data unavailable" }, { status: 404 });
  }));

  renderWithProviders(<ForecastPage />);

  expect(await screen.findByText(/Round 13、15/)).toBeVisible();
  expect(await screen.findByRole("button", { name: "真实推荐" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "保存当前预测版本" })).toBeNull();
  expect(screen.queryByRole("button", { name: "生成推荐阵容" })).toBeNull();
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
      if (path.startsWith("/api/forecasts/next")) {
        return Response.json({ ...forecastFixture, strategy: path.includes("strategy=stable") ? "stable" : "balanced" });
      }
      return new Response("not found", { status: 404 });
    }),
  );

  // Act
  renderWithProviders(<ForecastPage />);
  expect(await screen.findByText("Hungarian Grand Prix")).toBeVisible();
  expect(screen.getByText("阵容锁定 2026-07-25 14:00 UTC · 排位赛前可调整")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "稳健" }));
  fireEvent.click(await screen.findByRole("button", { name: "生成推荐阵容" }));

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
  expect(await screen.findByText("等待赛果")).toBeVisible();
  expect(requests.findIndex((path) => path.startsWith("/api/forecasts/backtest")))
    .toBeLessThan(requests.findIndex((path) => path.startsWith("/api/forecasts/reviews")));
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

it("shows every returned driver and constructor in switchable rankings", async () => {
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));

  renderWithProviders(<ForecastPage />);
  const rankings = await screen.findByRole("region", { name: "资产预测排行" });
  expect(within(rankings).getAllByRole("row")).toHaveLength(forecastFixture.drivers.length + 1);
  expect(within(rankings).getByRole("row", { name: /Driver 6/ })).toBeVisible();
  expect(within(rankings).getByRole("row", { name: /Driver 6/ })).toHaveTextContent("8.0–32.0");
  expect(within(rankings).getByRole("row", { name: /Driver 6/ })).toHaveTextContent("低风险");
  expect(within(rankings).getByRole("row", { name: /Driver 6/ })).toHaveTextContent("上涨 60%");
  expect(within(rankings).getByRole("columnheader", { name: "P10–P90" })).toBeVisible();
  expect(within(rankings).getByRole("columnheader", { name: "风险" })).toBeVisible();
  expect(within(rankings).getByRole("columnheader", { name: "价格方向" })).toBeVisible();
  expect(within(rankings).getByRole("region", { name: "预测排行横向滚动区域" })).toHaveAttribute("tabindex", "0");

  fireEvent.click(within(rankings).getByRole("button", { name: "车队" }));
  expect(within(rankings).getAllByRole("row")).toHaveLength(forecastFixture.constructors.length + 1);
  expect(within(rankings).getByRole("row", { name: /Constructor 3/ })).toBeVisible();
  expect(within(rankings).queryByRole("row", { name: /Driver 6/ })).not.toBeInTheDocument();
});

it("keeps recommendations ungenerated until the user clicks", async () => {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (init?.method === "POST") return Response.json(recommendationFixture);
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);

  renderWithProviders(<ForecastPage />);
  const recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  expect(within(recommendations).getByText(/尚未生成/)).toBeVisible();
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
  fireEvent.click(within(recommendations).getByRole("button", { name: "生成推荐阵容" }));
  expect(await within(recommendations).findByText("合法性已复核")).toBeVisible();
});

it("does not show a previous strategy's recommendation after switching", async () => {
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (init?.method === "POST") return Response.json(recommendationFixture);
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) {
      return Response.json({ ...forecastFixture, strategy: path.includes("strategy=stable") ? "stable" : "balanced" });
    }
    return new Response("not found", { status: 404 });
  }));

  renderWithProviders(<ForecastPage />);
  let recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  fireEvent.click(within(recommendations).getByRole("button", { name: "生成推荐阵容" }));
  expect(await within(recommendations).findByText("合法性已复核")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "稳健" }));
  recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  expect(within(recommendations).getByText(/尚未生成/)).toBeVisible();
  expect(within(recommendations).queryByText("合法性已复核")).not.toBeInTheDocument();
});

it("shows generation errors inside the recommendation region", async () => {
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (init?.method === "POST") return Response.json({ detail: "推荐暂不可用" }, { status: 500 });
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));

  renderWithProviders(<ForecastPage />);
  const recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  fireEvent.click(within(recommendations).getByRole("button", { name: "生成推荐阵容" }));
  expect(await within(recommendations).findByRole("alert")).toBeVisible();
});

it("hides previous strategy forecast data while the next forecast is pending", async () => {
  let resolveStable: ((response: Response) => void) | undefined;
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path === "/api/forecasts/next?strategy=stable") {
      return new Promise<Response>((resolve) => { resolveStable = resolve; });
    }
    if (path.startsWith("/api/forecasts/next")) return Response.json(forecastFixture);
    return new Response("not found", { status: 404 });
  }));

  renderWithProviders(<ForecastPage />);
  expect(await screen.findByRole("region", { name: "资产预测排行" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "稳健" }));
  expect(await screen.findByText(/正在读取当前策略预测/)).toBeVisible();
  expect(screen.queryByRole("region", { name: "资产预测排行" })).not.toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "重点资产预测" })).not.toBeInTheDocument();
  expect(screen.queryByText("Driver 1")).not.toBeInTheDocument();

  await act(async () => {
    resolveStable?.(Response.json({
      ...forecastFixture,
      strategy: "stable",
      drivers: forecastFixture.drivers.map((driver) => ({ ...driver, name: `Stable ${driver.name}` })),
    }));
  });
  expect(await screen.findByRole("row", { name: /Stable Driver 1/ })).toBeVisible();
});

it("allows a new strategy request while an old request is pending and retains both results", async () => {
  const resolvePosts: Record<string, (response: Response) => void> = {};
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (init?.method === "POST") {
      const requestedStrategy = String(init.body).includes('"stable"') ? "stable" : "balanced";
      return new Promise<Response>((resolve) => { resolvePosts[requestedStrategy] = resolve; });
    }
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/next")) {
      return Response.json({ ...forecastFixture, strategy: path.includes("strategy=stable") ? "stable" : "balanced" });
    }
    return new Response("not found", { status: 404 });
  }));

  renderWithProviders(<ForecastPage />);
  let recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  fireEvent.click(within(recommendations).getByRole("button", { name: "生成推荐阵容" }));
  expect(within(recommendations).getByText(/正在搜索推荐阵容/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "稳健" }));
  recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  expect(within(recommendations).getByText(/尚未生成/)).toBeVisible();
  expect(within(recommendations).getByRole("button", { name: "生成推荐阵容" })).toBeEnabled();
  fireEvent.click(within(recommendations).getByRole("button", { name: "生成推荐阵容" }));
  await waitFor(() => { expect(resolvePosts.stable).toBeTypeOf("function"); });

  await act(async () => {
    resolvePosts.stable?.(Response.json({
      ...recommendationFixture,
      strategy: "stable",
      lineups: [{ ...recommendationFixture.lineups[0], expected: 141 }],
    }));
  });
  expect(await within(recommendations).findByText("141.0 PTS")).toBeVisible();
  await act(async () => { resolvePosts.balanced?.(Response.json(recommendationFixture)); });
  expect(within(recommendations).getByText("141.0 PTS")).toBeVisible();
  expect(within(recommendations).queryByText("132.5 PTS")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "均衡" }));
  recommendations = await screen.findByRole("region", { name: "推荐阵容" });
  expect(within(recommendations).getByText("132.5 PTS")).toBeVisible();
});

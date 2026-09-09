import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { backtestFixture, forecastReviewsFixture } from "../test/intelligenceFixtures";
import { renderWithProviders } from "../test/render";
import { useBacktest, useForecastReviews } from "./queries";
import { useRetrySeasonRun, useStartSeasonRun } from "./seasonRunQueries";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it.each([
  { action: "start" as const, button: "启动闭环", mutationPath: "/api/season-runs" },
  { action: "retry" as const, button: "重试闭环", mutationPath: "/api/season-runs/7/retry" },
])("invalidates every backtest and review variant after $action settles", async ({
  action,
  button,
  mutationPath,
}) => {
  // Arrange
  const requests: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    requests.push(path);
    if (path === mutationPath && init?.method === "POST") return Response.json(seasonRunFixture);
    if (path.startsWith("/api/forecasts/backtest")) return Response.json(backtestFixture);
    if (path.startsWith("/api/forecasts/reviews")) return Response.json(forecastReviewsFixture);
    if (path === "/api/season-runs") return Response.json({ items: [], total: 0 });
    if (path === "/api/ingestion/status") return Response.json({});
    if (path.startsWith("/api/forecasts/next")) return Response.json({});
    return new Response("not found", { status: 404 });
  }));
  renderWithProviders(<SeasonCycleInvalidationHarness action={action} button={button} />);
  await waitFor(() => expect(reviewRequestCount(requests)).toEqual([1, 1, 1]));

  // Act
  fireEvent.click(screen.getByRole("button", { name: button }));

  // Assert
  await waitFor(() => expect(reviewRequestCount(requests)).toEqual([2, 2, 2]));
  expect(requests.filter((path) => path.startsWith("/api/forecasts/backtest"))).toHaveLength(2);
});

interface HarnessProps {
  action: "start" | "retry";
  button: string;
}

function SeasonCycleInvalidationHarness({ action, button }: HarnessProps) {
  const start = useStartSeasonRun();
  const retry = useRetrySeasonRun();
  useBacktest("balanced");
  useForecastReviews("stable", 1);
  useForecastReviews("balanced", 5);
  useForecastReviews("aggressive", 20);
  const run = () => action === "start" ? start.mutate() : retry.mutate(7);
  return <button type="button" onClick={run}>{button}</button>;
}

function reviewRequestCount(requests: string[]): number[] {
  return [
    "/api/forecasts/reviews?strategy=stable&limit=1",
    "/api/forecasts/reviews?strategy=balanced&limit=5",
    "/api/forecasts/reviews?strategy=aggressive&limit=20",
  ].map((path) => requests.filter((request) => request === path).length);
}

const seasonRunFixture = {
  id: 7,
  season: 2026,
  roundNumber: 13,
  status: "succeeded",
  trigger: "manual",
  startedAt: "2026-09-08T12:00:00Z",
  finishedAt: "2026-09-08T12:01:00Z",
  error: null,
  retryCount: 0,
  nextRetryAt: null,
  steps: [],
};

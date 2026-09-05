import { act, cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../test/render";
import { DataCenterPage } from "./DataCenterPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("shows coverage and refreshes a verified round", async () => {
  // Arrange
  let statusRequests = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") {
      statusRequests += 1;
      return Response.json(statusFixture);
    }
    if (path === "/api/season-runs") return Response.json({ items: [], total: 0 });
    if (path === "/api/ingestion/official/13" && init?.method === "POST") {
      return Response.json(refreshFixture);
    }
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  renderWithProviders(<DataCenterPage />);
  expect((await screen.findAllByText("Italian Grand Prix"))[0]).toBeVisible();
  expect(screen.getByText("阵容锁定 2026-09-05 14:00 UTC · 排位赛")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "更新 Round 13" }));

  // Assert
  expect(screen.getByText("Round 12").closest("tr")).toHaveTextContent("已完成");
  expect(screen.getByText("Round 13").closest("tr")).toHaveTextContent("赛前");
  expect(screen.getByText("Round 13").closest("tr")).toHaveTextContent("被拒绝，旧数据保留");
  expect(await screen.findByText("Round 13 已更新")).toBeVisible();
  expect(statusRequests).toBeGreaterThan(1);
});

it("shows an empty recent-runs state and the data freshness timestamp", async () => {
  // Arrange
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(statusFixture);
    if (path === "/api/season-runs") return Response.json({ items: [], total: 0 });
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<DataCenterPage />);

  // Assert
  expect(await screen.findByText("暂无最近运行记录")).toBeVisible();
  expect(screen.getByRole("button", { name: "运行完整闭环" })).toBeEnabled();
  expect(screen.getByText("检查时间 2026-08-30 12:00 UTC")).toBeVisible();
});

it("starts a full season cycle and refreshes the run list", async () => {
  // Arrange
  let listRequests = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(statusFixture);
    if (path === "/api/season-runs" && init?.method === "POST") {
      expect(init.body).toBe(JSON.stringify({ season: 2026, trigger: "manual" }));
      return Response.json(runningRun);
    }
    if (path === "/api/season-runs") {
      listRequests += 1;
      return Response.json({ items: listRequests === 1 ? [] : [runningRun], total: 1 });
    }
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  renderWithProviders(<DataCenterPage />);
  fireEvent.click(await screen.findByRole("button", { name: "运行完整闭环" }));

  // Assert
  expect(await screen.findByText("运行 #31")).toBeVisible();
  expect(screen.getAllByText("运行中")[0]).toBeVisible();
  expect(listRequests).toBeGreaterThan(1);
});

it("shows run steps and retries a failed run", async () => {
  // Arrange
  let listRequests = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(statusFixture);
    if (path === "/api/season-runs/32/retry" && init?.method === "POST") return Response.json(retryingRun);
    if (path === "/api/season-runs") {
      listRequests += 1;
      return Response.json({ items: listRequests === 1 ? [failedRun] : [retryingRun], total: 1 });
    }
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  renderWithProviders(<DataCenterPage />);

  // Assert
  expect(await screen.findByText("官方结果同步")).toBeVisible();
  expect(screen.getByText("network：上游服务暂不可用")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "重试运行 #32" }));
  expect(await screen.findByText("重试中")).toBeVisible();
  expect(listRequests).toBeGreaterThan(1);
});

it("polls active runs and treats SQLite timestamps without an offset as UTC", async () => {
  // Arrange
  vi.useFakeTimers();
  let listRequests = 0;
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(statusFixture);
    if (path === "/api/season-runs") {
      listRequests += 1;
      return Response.json({ items: [runningRun], total: 1 });
    }
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<DataCenterPage />);
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });

  // Assert
  expect(listRequests).toBeGreaterThan(1);
  expect(screen.getByText("检查时间 2026-08-30 12:00 UTC")).toBeVisible();
});

it("keeps polling the recent-runs list while a full cycle is starting", async () => {
  // Arrange
  vi.useFakeTimers();
  let listRequests = 0;
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(statusFixture);
    if (path === "/api/season-runs" && init?.method === "POST") return new Promise<Response>(() => undefined);
    if (path === "/api/season-runs") {
      listRequests += 1;
      return Response.json({ items: [], total: 0 });
    }
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<DataCenterPage />);
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  fireEvent.click(screen.getByRole("button", { name: "运行完整闭环" }));
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
  const requestsBeforePolling = listRequests;
  await act(async () => { await vi.advanceTimersByTimeAsync(5_000); });

  // Assert
  expect(listRequests).toBeGreaterThan(requestsBeforePolling);
});

const events = Array.from({ length: 23 }, (_, index) => {
  const roundNumber = index + 1;
  return {
    roundNumber,
    eventName: roundNumber === 12 ? "Dutch Grand Prix" : roundNumber === 13 ? "Italian Grand Prix" : `Round ${roundNumber}`,
    startDate: "2026-08-28",
    raceDate: "2026-08-30",
    lockSession: roundNumber === 12 ? "sprint" : "qualifying",
    lockAt: roundNumber === 13 ? "2026-09-05T14:00:00Z" : "2026-08-29T14:00:00Z",
    lifecycle: roundNumber <= 12 ? "completed" : "upcoming",
    canRefresh: roundNumber <= 13,
    fantasyPhase: roundNumber <= 12 ? "final" : roundNumber === 13 ? "pre_event" : null,
    fantasyFetchedAt: roundNumber <= 13 ? "2026-08-30T08:00:00Z" : null,
    latestAttemptStatus: roundNumber === 13 ? "rejected" : roundNumber <= 12 ? "complete" : null,
    latestAttemptAt: roundNumber <= 13 ? "2026-08-30T09:00:00Z" : null,
    hasRaceResult: roundNumber <= 12,
    hasScoreBreakdown: roundNumber <= 12,
  };
});

const statusFixture = {
  season: 2026,
  checkedAt: "2026-08-30T12:00:00",
  nextEvent: {
    roundNumber: 13,
    eventName: "Italian Grand Prix",
    raceDate: "2026-09-06",
    lockSession: "qualifying",
    lockAt: "2026-09-05T14:00:00Z",
  },
  events,
};

const refreshFixture = {
  roundNumber: 13,
  eventName: "Italian Grand Prix",
  fantasyStatus: "reused",
  fantasySnapshotId: 13,
  resultSessionCount: 0,
  scoreRowCount: 0,
  errors: [],
};

const failedRun = {
  id: 32,
  season: 2026,
  roundNumber: 13,
  status: "failed",
  trigger: "manual",
  startedAt: "2026-08-30T12:30:00Z",
  finishedAt: "2026-08-30T12:31:00Z",
  error: "official source unavailable",
  retryCount: 2,
  nextRetryAt: "2026-08-30T12:35:00Z",
  steps: [{
    roundNumber: 13,
    stepName: "official_results",
    status: "failed",
    startedAt: "2026-08-30T12:30:05Z",
    finishedAt: "2026-08-30T12:31:00Z",
    error: "上游服务暂不可用",
    errorKind: "network",
    retryCount: 2,
    nextRetryAt: "2026-08-30T12:35:00Z",
  }],
};

const runningRun = { ...failedRun, id: 31, status: "running", finishedAt: null, retryCount: 0, nextRetryAt: null, steps: [] };
const retryingRun = { ...failedRun, status: "retrying", finishedAt: null, nextRetryAt: null };

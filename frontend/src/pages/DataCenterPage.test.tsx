import { act, cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../test/render";
import { DataCenterPage } from "./DataCenterPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("shows completed history and a single full-cycle action", async () => {
  // Arrange
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(statusFixture);
    if (path === "/api/season-runs") return Response.json({ items: [], total: 0 });
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  renderWithProviders(<DataCenterPage />);
  expect((await screen.findAllByText("Italian Grand Prix"))[0]).toBeVisible();
  expect(screen.getByText("阵容锁定 2026-09-05 14:00 UTC · 排位赛")).toBeVisible();

  // Assert
  expect(screen.getAllByText("Round 14")[0].closest("tr")).toHaveTextContent("历史数据完整");
  expect(screen.getByText("待补全且可刷新").closest("span")).toHaveTextContent("0 待补全且可刷新");
  expect(screen.getByRole("button", { name: "运行完整闭环" })).toBeEnabled();
  expect(screen.queryByRole("button", { name: /更新 Round/ })).not.toBeInTheDocument();
});

it("shows ready pre-race data for the next event", async () => {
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
  expect((await screen.findByText("Round 15")).closest("tr")).toHaveTextContent("赛前数据已就绪");
  expect(screen.getByText("Round 15").closest("tr")).toHaveTextContent("尚未开赛");
});

it("marks distant events as outside the refresh window", async () => {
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
  expect((await screen.findAllByText("Round 16"))[0].closest("tr")).toHaveTextContent("尚未到刷新窗口");
  expect(screen.getAllByText("Round 16")[0].closest("tr")).not.toHaveTextContent("未获取");
});

it.each([
  { description: "no snapshot yet", fantasyPhase: null, hasRaceResult: false, hasScoreBreakdown: false, expected: "比赛周进行中，数据可刷新" },
  { description: "provisional snapshot", fantasyPhase: "provisional", hasRaceResult: false, hasScoreBreakdown: false, expected: "比赛周进行中，Fantasy 快照已获取" },
  { description: "final snapshot and results", fantasyPhase: "final", hasRaceResult: true, hasScoreBreakdown: true, expected: "比赛周数据已就绪" },
])("shows current-round status with $description", async ({ fantasyPhase, hasRaceResult, hasScoreBreakdown, expected }) => {
  // Arrange
  const currentStatus = {
    ...statusFixture,
    events: statusFixture.events.map((event) => event.roundNumber === 15
      ? { ...event, lifecycle: "current", fantasyPhase, hasRaceResult, hasScoreBreakdown }
      : event),
  };
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") return Response.json(currentStatus);
    if (path === "/api/season-runs") return Response.json({ items: [], total: 0 });
    return new Response("not found", { status: 404 });
  }));

  // Act
  renderWithProviders(<DataCenterPage />);

  // Assert
  const row = (await screen.findByText("Round 15")).closest("tr");
  expect(row).toHaveTextContent(expected);
  expect(row).not.toHaveTextContent("赛前数据已就绪");
  expect(row).not.toHaveTextContent("待补全");
  expect(screen.getByText("待补全且可刷新").closest("span")).toHaveTextContent("0 待补全且可刷新");
  if (!hasRaceResult) expect(row).toHaveTextContent("尚未产生");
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
    eventName: roundNumber === 15 ? "Italian Grand Prix" : `Round ${roundNumber}`,
    startDate: "2026-08-28",
    raceDate: "2026-08-30",
    lockSession: roundNumber === 12 ? "sprint" : "qualifying",
    lockAt: roundNumber === 15 ? "2026-09-05T14:00:00Z" : "2026-08-29T14:00:00Z",
    lifecycle: roundNumber <= 14 ? "completed" : "upcoming",
    canRefresh: roundNumber <= 15,
    fantasyPhase: roundNumber <= 14 ? "final" : roundNumber === 15 ? "pre_event" : null,
    fantasyFetchedAt: roundNumber <= 15 ? "2026-08-30T08:00:00Z" : null,
    latestAttemptStatus: roundNumber <= 14 ? "complete" : null,
    latestAttemptAt: roundNumber <= 14 ? "2026-08-30T09:00:00Z" : null,
    hasRaceResult: roundNumber <= 14,
    hasScoreBreakdown: roundNumber <= 14,
  };
});

const statusFixture = {
  season: 2026,
  checkedAt: "2026-08-30T12:00:00",
  nextEvent: {
    roundNumber: 15,
    eventName: "Italian Grand Prix",
    raceDate: "2026-09-06",
    lockSession: "qualifying",
    lockAt: "2026-09-05T14:00:00Z",
  },
  events,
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

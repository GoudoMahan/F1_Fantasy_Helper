import { fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../test/render";
import { DataCenterPage } from "./DataCenterPage";

afterEach(() => vi.unstubAllGlobals());

it("shows coverage and refreshes a verified round", async () => {
  // Arrange
  let statusRequests = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path === "/api/ingestion/status") {
      statusRequests += 1;
      return Response.json(statusFixture);
    }
    if (path === "/api/ingestion/official/13" && init?.method === "POST") {
      return Response.json(refreshFixture);
    }
    return new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  renderWithProviders(<DataCenterPage />);
  expect((await screen.findAllByText("Italian Grand Prix"))[0]).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "更新 Round 13" }));

  // Assert
  expect(screen.getByText("Round 12").closest("tr")).toHaveTextContent("已完成");
  expect(screen.getByText("Round 13").closest("tr")).toHaveTextContent("赛前");
  expect(await screen.findByText("Round 13 已更新")).toBeVisible();
  expect(statusRequests).toBeGreaterThan(1);
});

const events = Array.from({ length: 23 }, (_, index) => {
  const roundNumber = index + 1;
  return {
    roundNumber,
    eventName: roundNumber === 12 ? "Dutch Grand Prix" : roundNumber === 13 ? "Italian Grand Prix" : `Round ${roundNumber}`,
    startDate: "2026-08-28",
    raceDate: "2026-08-30",
    lifecycle: roundNumber <= 12 ? "completed" : "upcoming",
    canRefresh: roundNumber <= 13,
    fantasyPhase: roundNumber <= 12 ? "final" : roundNumber === 13 ? "pre_event" : null,
    fantasyFetchedAt: roundNumber <= 13 ? "2026-08-30T08:00:00Z" : null,
    hasRaceResult: roundNumber <= 12,
    hasScoreBreakdown: roundNumber <= 12,
  };
});

const statusFixture = {
  season: 2026,
  checkedAt: "2026-08-30T12:00:00Z",
  nextEvent: { roundNumber: 13, eventName: "Italian Grand Prix", raceDate: "2026-09-06" },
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

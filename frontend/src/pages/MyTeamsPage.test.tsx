import { fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { forecastFixture } from "../test/intelligenceFixtures";
import { renderWithProviders } from "../test/render";
import { MyTeamsPage } from "./MyTeamsPage";

afterEach(() => vi.unstubAllGlobals());

it("creates a seven-asset team and shows transfer advice", async () => {
  // Arrange
  let teams: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(createHandler(() => teams, (next) => { teams = next; })));
  renderWithProviders(<MyTeamsPage />);
  await screen.findByText("还没有保存的阵容");

  // Act
  fireEvent.change(screen.getByLabelText("阵容名称"), { target: { value: "匈牙利阵容" } });
  for (const name of ["Driver 1", "Driver 2", "Driver 3", "Driver 4", "Driver 5"])
    fireEvent.click(screen.getByLabelText(name));
  for (const name of ["Constructor 1", "Constructor 2"])
    fireEvent.click(screen.getByLabelText(name));
  fireEvent.click(screen.getByRole("button", { name: "保存阵容" }));

  // Assert
  expect(await screen.findByText("匈牙利阵容")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "编辑策略" }));
  fireEvent.change(screen.getByLabelText("免费转会"), { target: { value: "3" } });
  fireEvent.change(screen.getByLabelText("Boost 车手"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("当前 Chip"), { target: { value: "limitless" } });
  fireEvent.click(screen.getByLabelText("Wildcard 已使用"));
  fireEvent.click(screen.getByRole("button", { name: "保存策略" }));
  expect(await screen.findByText(/3 次免费转会/)).toBeVisible();
  expect(screen.getByText("当前 Chip · Limitless")).toBeVisible();
  expect(screen.getByText("已用 · Wildcard")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "查看转会建议" }));
  expect(await screen.findByText("保守净收益 +6.0 PTS")).toBeVisible();
  expect(screen.getByText("转会扣分 0 PTS")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "删除" }));
  expect(await screen.findByText("还没有保存的阵容")).toBeVisible();
  expect(screen.queryByText("保守净收益 +6.0 PTS")).not.toBeInTheDocument();
});

function createHandler(getTeams: () => unknown[], setTeams: (teams: unknown[]) => void) {
  return async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = typeof input === "string" ? input : input.toString();
    if (path.includes("kind=driver")) return Response.json(assetCollection("driver"));
    if (path.includes("kind=constructor")) return Response.json(assetCollection("constructor"));
    if (path.endsWith("/advice")) return Response.json(adviceFixture);
    if (path === "/api/personal-teams" && init?.method === "POST") {
      const body = JSON.parse(String(init.body));
      const team = {
        id: 1, freeTransfers: 2, boostedDriverId: null, activeChip: null,
        usedChips: [], ...body, totalCostTenths: 800,
      };
      setTeams([team]);
      return Response.json(team, { status: 201 });
    }
    if (path === "/api/personal-teams/1" && init?.method === "PUT") {
      const body = JSON.parse(String(init.body));
      const team = { id: 1, ...body, totalCostTenths: 800 };
      setTeams([team]);
      return Response.json(team);
    }
    if (path === "/api/personal-teams/1" && init?.method === "DELETE") {
      setTeams([]);
      return new Response(null, { status: 204 });
    }
    if (path === "/api/personal-teams") return Response.json({ items: getTeams() });
    return new Response("not found", { status: 404 });
  };
}

function assetCollection(kind: "driver" | "constructor") {
  const items = kind === "driver" ? forecastFixture.drivers : forecastFixture.constructors;
  return {
    source: forecastFixture.source,
    items: items.map((item) => ({
      id: item.assetId, name: item.name, kind, teamName: item.name,
      priceTenths: item.priceTenths, seasonPoints: 100, selectionPercent: 10,
      roundChangeTenths: 1, metrics: { pointsPerMillion: 10, status: "available" },
    })),
  };
}

const adviceFixture = {
  teamId: 1, targetRound: 11, eventName: "Hungarian Grand Prix",
  generatedAt: "2026-07-20T12:00:00Z", strategy: "balanced", action: "transfer",
  outgoing: [{ assetId: 5, name: "Driver 5" }], incoming: [{ assetId: 6, name: "Driver 6" }],
  transferCount: 1, transferPenalty: 0, rawPointGain: 8, uncertaintyBuffer: 2,
  conservativeNetGain: 6, currentExpected: 120, recommendedExpected: 128,
  boostDriver: { assetId: 1, name: "Driver 1" }, chipRecommendation: null,
  chipReason: "本轮没有足够证据使用 Chip，建议保留",
};

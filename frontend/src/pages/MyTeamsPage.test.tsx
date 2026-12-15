import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { forecastFixture } from "../test/intelligenceFixtures";
import { renderWithProviders } from "../test/render";
import { MyTeamsPage } from "./MyTeamsPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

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
  const budget = screen.getByLabelText("新建阵容总预算（M）");
  expect(budget).toHaveValue(100);
  for (const value of ["", "79.9", "100.01", "200.1"]) {
    fireEvent.change(budget, { target: { value } });
    expect(screen.getByRole("button", { name: "保存阵容" })).toBeDisabled();
  }
  fireEvent.change(budget, { target: { value: "125.4" } });
  expect(screen.getByText("余额 45.4M")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "保存阵容" }));

  // Assert
  expect(await screen.findByText("匈牙利阵容")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "编辑策略" }));
  const editBudget = screen.getByLabelText("编辑阵容总预算（M）");
  expect(editBudget).toHaveValue(125.4);
  fireEvent.change(editBudget, { target: { value: "79.9" } });
  expect(screen.getByRole("button", { name: "保存策略" })).toBeDisabled();
  fireEvent.change(editBudget, { target: { value: "105.2" } });
  fireEvent.change(screen.getByLabelText("免费转会"), { target: { value: "3" } });
  fireEvent.change(screen.getByLabelText("Boost 车手"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("当前 Chip"), { target: { value: "limitless" } });
  fireEvent.click(screen.getByLabelText("Wildcard 已使用"));
  fireEvent.click(screen.getByRole("button", { name: "保存策略" }));
  expect(await screen.findByText(/3 次免费转会/)).toBeVisible();
  expect(screen.getByText(/预算 105.2M/)).toBeVisible();
  expect(screen.getByText("当前 Chip · Limitless")).toBeVisible();
  expect(screen.getByText("已用 · Wildcard")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "查看转会建议" }));
  expect(await screen.findByText("保守净收益 +6.0 PTS")).toBeVisible();
  expect(screen.getByText("转会扣分 0 PTS")).toBeVisible();
  expect(screen.getByText("当前 120.0 → 候选 128.0 PTS")).toBeVisible();
  expect(screen.getByText("扣分后净收益 +8.0 PTS")).toBeVisible();
  expect(screen.getByText(/下站恢复原阵容/)).toBeVisible();
  expect(screen.getByText("已设双倍：Driver 1，与建议一致。")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "删除" }));
  expect(await screen.findByText("还没有保存的阵容")).toBeVisible();
  expect(screen.queryByText("保守净收益 +6.0 PTS")).not.toBeInTheDocument();
});

it("resets budget when switching teams and handles unavailable advice", async () => {
  const teams = [1020, 1160].map((budgetTenths, id) => ({
    id: id + 1, name: `阵容 ${id + 1}`, assetIds: [1, 2, 3, 4, 5, 7, 8],
    totalCostTenths: 800, budgetTenths, freeTransfers: 2, boostedDriverId: null,
    activeChip: null, usedChips: [],
  }));
  const fallback = createHandler(() => teams, () => {});
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
    if (input.toString().endsWith("/1/advice")) return new Response("", { status: 404 });
    if (input.toString().endsWith("/2/advice")) {
      return Response.json({ ...adviceFixture, teamId: 2, action: "keep", transferPenalty: 10,
        conservativeNetGain: -4 });
    }
    if (input.toString() === "/api/budget-projections") {
      const items = [...forecastFixture.drivers, ...forecastFixture.constructors].map(
        ({ assetId, priceTenths }) => ({
          assetId, priceTenths, changesTenths: [assetId === 6 ? -4 : 1], samples: [5],
        }),
      );
      return Response.json({ season: 2026, throughRound: 10, seasonEnded: false, items });
    }
    return fallback(input);
  }));
  renderWithProviders(<MyTeamsPage />);

  const edit = await screen.findAllByRole("button", { name: "编辑策略" });
  fireEvent.click(edit[0]);
  fireEvent.change(screen.getByLabelText("编辑阵容总预算（M）"), { target: { value: "99" } });
  fireEvent.click(edit[1]);

  expect(screen.getByLabelText("编辑阵容总预算（M）")).toHaveValue(116);
  const advice = screen.getAllByRole("button", { name: "查看转会建议" });
  fireEvent.click(advice[0]);
  expect(await screen.findByText(/暂无转会建议/)).toBeVisible();
  fireEvent.click(advice[1]);
  expect(await screen.findByText("未采用的候选方案")).toBeVisible();
  expect(screen.getByText("扣分后净收益 -2.0 PTS")).toBeVisible();
  expect(screen.getByText("预计净分").closest("tr")).toHaveTextContent("120.0118.0");
  expect(await screen.findByText("116.7M")).toBeVisible();
  expect(screen.getByText("预计下站预算").closest("tr")).toHaveTextContent("116.7M116.2M");
  expect(screen.getByText(/扣分后不足以覆盖不确定性/)).toBeVisible();
});

it("restores the original budget after Limitless and skips projections at the finale", async () => {
  const team = { id: 1, name: "A", assetIds: [1, 2, 3, 4, 5, 7, 8], totalCostTenths: 800,
    budgetTenths: 1000, freeTransfers: 2, boostedDriverId: 5, activeChip: "limitless", usedChips: [] };
  const fallback = createHandler(() => [team], () => {});
  let targetRound = 11;
  vi.stubGlobal("fetch", async (input: RequestInfo | URL) => {
    if (String(input).endsWith("/advice")) return Response.json({ ...adviceFixture, targetRound });
    if (String(input).endsWith("/budget-projections")) return Response.json({
      season: 2026, throughRound: 10, seasonEnded: false,
      items: team.assetIds.map(assetId => ({ assetId, priceTenths: assetId < 7 ? 100 : 150,
        changesTenths: [-0.5], samples: [5] })),
    });
    return fallback(input);
  });
  const first = renderWithProviders(<MyTeamsPage />);
  fireEvent.click(await screen.findByRole("button", { name: "查看转会建议" }));
  expect(await screen.findAllByText("99.6M")).toHaveLength(2);
  expect(screen.getByText("已设双倍：Driver 5，建议改为 Driver 1。")).toBeVisible();
  first.unmount();
  targetRound = 23;
  renderWithProviders(<MyTeamsPage />);
  fireEvent.click(await screen.findByRole("button", { name: "查看转会建议" }));
  expect(await screen.findByText(/赛季收官/)).toBeVisible();
  expect(screen.queryByText("预计下站预算")).toBeNull();
});

it("previews an affordable editable example, explains missing seats and waits for explicit save", async () => {
  let teams: unknown[] = [];
  vi.stubGlobal("fetch", createHandler(() => teams, next => { teams = next; }));
  renderWithProviders(<MyTeamsPage />);
  fireEvent.click(await screen.findByRole("button", { name: "填入示例阵容" }));
  expect(screen.getByRole("button", { name: "保存阵容" })).toBeEnabled();
  expect(screen.getAllByRole("checkbox", { checked: true })).toHaveLength(7);
  expect(screen.getAllByRole("button", { name: /^移除 / })).toHaveLength(7);
  expect(screen.getByText("余额 20.0M")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "车队 2/2" }));
  expect(screen.getByRole("button", { name: "车队 2/2" })).toHaveAttribute("aria-pressed", "true");
  fireEvent.click(screen.getByRole("button", { name: "已选 7" }));
  expect(screen.getByText("还没有保存的阵容")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "移除 Driver 1" }));
  expect(screen.getByRole("button", { name: "已选 6" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText("余额 30.0M")).toBeVisible();
  expect(screen.getByText(/还需选择 1 位车手/)).toBeVisible();
  expect(screen.getByRole("button", { name: "保存阵容" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "填入示例阵容" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "清空选择" }));
  expect(screen.queryAllByRole("checkbox", { checked: true })).toHaveLength(0);
  fireEvent.change(screen.getByLabelText("新建阵容总预算（M）"), { target: { value: "79.9" } });
  expect(screen.queryByRole("button", { name: "填入示例阵容" })).toBeNull();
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

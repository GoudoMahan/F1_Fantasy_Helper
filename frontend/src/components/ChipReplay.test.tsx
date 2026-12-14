import { cleanup, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../test/render";
import { ChipReplay } from "./ChipReplay";

const team = {
  id: 5, name: "A", assetIds: [1, 2, 3, 4, 5, 6, 7], budgetTenths: 1050,
  totalCostTenths: 870, freeTransfers: 2, activeChip: null, usedChips: ["x3_boost"],
  boostedDriverId: null,
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the cost of spending a chip early even without comparable hindsight rounds", async () => {
  const outlook = { historical: true, throughRound: 20, rounds: [21, 22, 23], options: [
    { chip: "limitless", nowGain: 10, laterGain: 22, laterRound: 23, budgets: [1050, 1052, 1054] },
  ] };
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ season: 2026, rounds: [], outlook })));
  renderWithProviders(<ChipReplay team={team} />);
  fireEvent.click(screen.getByText("Chip 逐站复盘"));
  const row = await screen.findByRole("row", { name: /Limitless/ });
  expect(row).toHaveTextContent("R23");
  expect(row).toHaveTextContent("-12");
  expect(row).toHaveTextContent("105.4M");
  expect(screen.getByText(/历史推演/)).toHaveTextContent("R20");
});

it("loads on demand and compares only later eligible rounds for each chip", async () => {
  const rounds = [
    { roundNumber: 7, eventName: "C", base: 192, wildcard: 10, limitless: 45, x3Boost: 30 },
    { roundNumber: 2, eventName: "A", base: 100, wildcard: 70, limitless: 95, x3Boost: 80 },
    { roundNumber: 9, eventName: "D", base: 175, wildcard: 20, limitless: 21, x3Boost: 24 },
    { roundNumber: 4, eventName: "B", base: 120, wildcard: 0, limitless: 55, x3Boost: 30 },
  ];
  const fetcher = vi.fn(async () => Response.json({ season: 2026, rounds }));
  vi.stubGlobal("fetch", fetcher);
  renderWithProviders(<ChipReplay team={team} />);
  expect(fetcher).not.toHaveBeenCalled();

  fireEvent.click(screen.getByText("Chip 逐站复盘"));
  const selector = await screen.findByLabelText("复盘轮次");
  expect(screen.getByText(/联合排期/)).toHaveTextContent("+125 PTS");
  expect(screen.getByText(/R2 Wildcard/)).toHaveTextContent("R2 Wildcard (+70) → R4 Limitless (+55)");
  expect(fetcher).toHaveBeenCalledWith("/api/personal-teams/5/chip-replay", expect.anything());
  fireEvent.change(selector, { target: { value: "4" } });

  expect(screen.getByText(/最优净分/)).toHaveTextContent("120");
  const cells = (name: RegExp) => within(screen.getByRole("row", { name }))
    .getAllByRole("cell").map((cell) => cell.textContent);
  expect(cells(/Wildcard/)).toEqual(["0", "+20 · R9", "-20"]);
  expect(cells(/Limitless/)).toEqual(["+55", "+45 · R7", "+10"]);
  expect(cells(/3x Boost.*已用/)).toEqual(["+30", "+30 · R7", "0"]);
  fireEvent.change(selector, { target: { value: "9" } });
  expect(cells(/Wildcard/)).toEqual(["+20", "无后续可比", "—"]);
  expect(screen.getByText(/联合排期/)).toHaveTextContent("+21 PTS");
});

it("explains why no rounds are eligible", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ season: 2026, rounds: [] })));
  renderWithProviders(<ChipReplay team={team} />);
  fireEvent.click(screen.getByText("Chip 逐站复盘"));
  expect(await screen.findByText(/暂无可比轮次/)).toHaveTextContent("预算");
  expect(screen.queryByRole("table")).toBeNull();
});

it("keeps failed requests distinct from empty history", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 500 })));
  renderWithProviders(<ChipReplay team={team} />);
  fireEvent.click(screen.getByText("Chip 逐站复盘"));
  expect(await screen.findByRole("alert")).toHaveTextContent("复盘加载失败");
});

import { cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../test/render";
import { BudgetPlanner } from "./BudgetPlanner";

vi.mock("../api/queries", () => ({
  useAssets: (kind: string) => ({
    data: { items: [1, 2, 3, 4, 5, 6, 7, 8, 9].filter((id) =>
      (kind === "constructor") === (id === 6 || id === 7)
    ).map((id) => ({ id, name: String(id), kind, priceTenths: id === 8 ? 160 : id === 9 ? 80 : 100 })) },
  }),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function openPlanner() {
  renderWithProviders(<BudgetPlanner team={{
    id: 1, name: "A", assetIds: [1, 2, 3, 4, 5, 6, 7], budgetTenths: 750,
    totalCostTenths: 700, freeTransfers: 2, activeChip: null, usedChips: [], boostedDriverId: null,
  }} />);
  fireEvent.click(screen.getByText("未来三轮预算模拟"));
}

it("separates cash from total budget and blocks unaffordable swaps", () => {
  openPlanner();
  const incoming = screen.getByLabelText("模拟转入");
  fireEvent.change(incoming, { target: { value: "8" } });
  expect(screen.getAllByText("超预算")).toHaveLength(3);
  fireEvent.change(incoming, { target: { value: "9" } });
  fireEvent.change(screen.getByLabelText("目标总预算（M）"), { target: { value: "76.5" } });
  fireEvent.change(screen.getByLabelText("调整后每轮变动（M）"), { target: { value: "0.5" } });
  expect(screen.getByText(/转会后现金结余 7.0M/)).toBeVisible();
  expect(screen.getByText("3 轮后").closest("tr")).toHaveTextContent("还差 1.5M结余 0.0M");
  fireEvent.change(screen.getByLabelText("模拟转出"), { target: { value: "6" } });
  expect(incoming).toHaveValue("0");
});

it("requests projections on demand and sums cumulative changes before rounding", async () => {
  const items = [1, 2, 3, 4, 5, 6, 7, 9].map((assetId) => ({
    assetId, priceTenths: assetId === 9 ? 80 : 100,
    changesTenths: [assetId === 9 ? -5 : 0.5, 1, 2],
    samples: [5, assetId === 1 ? 4 : 5, 6],
  }));
  const fetchMock = vi.fn(async () => Response.json({ season: 2026, throughRound: 23, seasonEnded: true, items }));
  vi.stubGlobal("fetch", fetchMock);
  openPlanner();
  expect(fetchMock).not.toHaveBeenCalled();

  fireEvent.change(screen.getByLabelText("模拟转入"), { target: { value: "9" } });
  fireEvent.click(screen.getByRole("button", { name: "历史估算" }));

  expect(screen.getByRole("status")).toHaveTextContent("正在读取历史样本");
  expect(screen.queryByRole("table")).toBeNull();
  expect(await screen.findByText(/2026.*R23/)).toHaveTextContent("不代表下一赛季");
  expect(fetchMock).toHaveBeenCalledWith("/api/budget-projections", expect.anything());
  expect(screen.getByText("1 轮后").closest("tr")).toHaveTextContent("结余 0.4M还差 0.2M");
  expect(screen.getByText("2 轮后").closest("tr")).toHaveTextContent("样本不足结余 0.7M");
  expect(screen.getByText("3 轮后").closest("tr")).toHaveTextContent("结余 1.4M结余 1.4M");
  fireEvent.change(screen.getByLabelText("模拟转入"), { target: { value: "8" } });
  expect(screen.getAllByText("超预算")).toHaveLength(3);
});

it("refuses stale prices and missing projections instead of counting them as zero", async () => {
  const items = [1, 2, 3, 4, 5, 6, 7].map((assetId) => ({
    assetId, priceTenths: assetId === 1 ? 99 : 100, changesTenths: [1, 2, 3], samples: [8, 8, 8],
  }));
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ season: 2026, throughRound: 15, seasonEnded: false, items })));
  openPlanner();
  fireEvent.change(screen.getByLabelText("模拟转入"), { target: { value: "9" } });
  fireEvent.click(screen.getByRole("button", { name: "历史估算" }));
  expect(await screen.findAllByText("价格已过期")).toHaveLength(3);
  expect(screen.getAllByText("样本不足")).toHaveLength(3);
});

it("preserves manual assumptions after a projection request fails", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 503 })));
  openPlanner();
  fireEvent.change(screen.getByLabelText("保留后每轮变动（M）"), { target: { value: "0.3" } });
  fireEvent.click(screen.getByRole("button", { name: "历史估算" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("历史估算暂不可用");
  fireEvent.click(screen.getByRole("button", { name: "手动假设" }));
  expect(screen.getByText("3 轮后").closest("tr")).toHaveTextContent("结余 0.9M");
});

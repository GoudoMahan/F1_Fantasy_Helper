import { fireEvent, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { renderWithProviders } from "../test/render";
import { BudgetPlanner } from "./BudgetPlanner";

vi.mock("../api/queries", () => ({
  useAssets: (kind: string) => ({
    data: { items: [1, 2, 3, 4, 5, 6, 7, 8, 9].filter((id) =>
      (kind === "constructor") === (id === 6 || id === 7)
    ).map((id) => ({ id, name: String(id), kind, priceTenths: id === 8 ? 160 : id === 9 ? 80 : 100 })) },
  }),
}));

it("separates cash from total budget and blocks unaffordable swaps", () => {
  renderWithProviders(<BudgetPlanner team={{
    id: 1, name: "A", assetIds: [1, 2, 3, 4, 5, 6, 7], budgetTenths: 750,
    totalCostTenths: 700, freeTransfers: 2, activeChip: null, usedChips: [], boostedDriverId: null,
  }} />);
  fireEvent.click(screen.getByText("未来三轮预算模拟"));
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

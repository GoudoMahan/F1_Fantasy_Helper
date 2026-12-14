import { fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { drivers } from "../test/fixtures";
import { renderWithProviders } from "../test/render";
import { ComparisonPage } from "./ComparisonPage";

afterEach(() => vi.unstubAllGlobals());

it("compares two assets and toggles the displayed metric", async () => {
  // Arrange
  const items = drivers.items.map((item, index) => ({
    ...item,
    selectionPercent: index === 0 ? null : 0,
  }));
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ ...drivers, items })));
  renderWithProviders(<ComparisonPage />);
  const first = await screen.findByLabelText("第一位车手");
  const second = screen.getByLabelText("第二位车手");

  // Act
  fireEvent.change(first, { target: { value: "1" } });
  fireEvent.change(second, { target: { value: "2" } });
  fireEvent.click(screen.getByRole("button", { name: "价格" }));

  // Assert
  expect(screen.getByRole("heading", { name: "Kimi Antonelli" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "Lewis Hamilton" })).toBeVisible();
  expect(screen.getByText("25.6M")).toBeVisible();
  expect(screen.getByText("24.9M")).toBeVisible();
  expect(screen.getByText("未知")).toBeVisible();
  expect(screen.getByText("0%")).toBeVisible();
});

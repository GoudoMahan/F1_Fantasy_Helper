import { screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { mockFoundationApi } from "../test/mockApi";
import { renderWithProviders } from "../test/render";
import { OverviewPage } from "./OverviewPage";

afterEach(() => vi.unstubAllGlobals());

it("shows the latest round and stale data prominently", async () => {
  // Arrange
  mockFoundationApi(true);

  // Act
  renderWithProviders(<OverviewPage />);

  // Assert
  expect(await screen.findByText("Round 11")).toBeVisible();
  expect(screen.getByText("Hungarian Grand Prix")).toBeVisible();
  expect(screen.getByText("数据已过期")).toBeVisible();
  expect(screen.getAllByText("Kimi Antonelli")[0]).toBeVisible();
});

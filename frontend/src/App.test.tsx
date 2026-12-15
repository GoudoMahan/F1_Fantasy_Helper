import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "./App";
import { mockFoundationApi } from "./test/mockApi";

afterEach(() => vi.unstubAllGlobals());

it("keeps the brand in the home link and identifies the current page separately", async () => {
  // Arrange
  mockFoundationApi();

  // Act
  render(<App />);

  // Assert
  expect(screen.getByRole("link", { name: "F1 Fantasy Helper 首页" })).toHaveAttribute("href", "/");
  expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent("赛季总览");
});

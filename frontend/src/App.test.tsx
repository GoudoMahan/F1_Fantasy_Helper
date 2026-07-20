import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "./App";
import { mockFoundationApi } from "./test/mockApi";

afterEach(() => vi.unstubAllGlobals());

it("shows the application title", async () => {
  // Arrange
  mockFoundationApi();

  // Act
  render(<App />);

  // Assert
  expect(await screen.findByRole("heading", { name: "F1 Fantasy Helper" })).toBeInTheDocument();
});

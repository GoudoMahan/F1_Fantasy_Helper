import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { App } from "./App";

it("shows the application title", () => {
  // Arrange and Act
  render(<App />);

  // Assert
  expect(screen.getByRole("heading", { name: "F1 Fantasy Helper" })).toBeInTheDocument();
});

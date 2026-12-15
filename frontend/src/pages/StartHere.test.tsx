import { cleanup, render, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "../App";
import { mockFoundationApi } from "../test/mockApi";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, "", "/");
});

it("opens the Monaco example from home and explains the score without configuring a team", async () => {
  mockFoundationApi();
  render(<App />);
  fireEvent.click(await screen.findByRole("link", { name: /看摩纳哥站换人复盘/ }));
  const panel = within(await screen.findByRole("region", { name: "换人决策复盘" }));
  expect(screen.getByRole("main")).toHaveFocus();
  expect(panel.getByLabelText("决策轮次")).toHaveValue("6");
  expect(panel.getByText(/实际少得 43 分/)).toBeVisible();
  expect(panel.getByText(/转入：/)).toHaveTextContent("Carlos Sainz");
  fireEvent.click(screen.getByRole("button", { name: /日本站/ }));
  expect(panel.getByLabelText("决策轮次")).toHaveValue("3");
  expect(panel.getByText(/实际多得 113 分/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: /西班牙站/ }));
  expect(panel.getByText("只改双倍")).toBeVisible();
  expect(screen.getByRole("link", { name: /试组自己的阵容/ })).toHaveAttribute("href", "/my-teams");
});

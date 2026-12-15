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
  expect(await screen.findByRole("heading", { name: /少拿 43 分/ })).toBeVisible();
  const scores = within(screen.getByRole("group", { name: "摩纳哥站历史模拟净分" }));
  expect(scores.getByText("242")).toBeVisible();
  expect(scores.getByText("199")).toBeVisible();
  expect(scores.getByText("Esteban Ocon")).toBeVisible();
  expect(scores.getByText("Valtteri Bottas")).toBeVisible();
  expect(screen.getByRole("link", { name: "试组我的阵容" })).toHaveAttribute("href", "/my-teams");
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

it("closes extra navigation on Escape and after opening a page", async () => {
  mockFoundationApi();
  render(<App />);
  const more = screen.getByRole("button", { name: "更多" });
  const links = document.getElementById("extra-links")!;
  fireEvent.click(more);
  expect(more).toHaveAttribute("aria-expanded", "true");
  expect(within(links).getAllByRole("link")).toHaveLength(4);
  fireEvent.keyDown(more, { key: "Escape" });
  expect(more).toHaveFocus();
  expect(links).not.toBeVisible();
  fireEvent.click(more);
  fireEvent.click(within(links).getByRole("link", { name: "新手入门" }));
  expect(await screen.findByRole("heading", { name: "换人到底值不值？" })).toBeVisible();
  expect(screen.getByRole("button", { name: "更多" })).toHaveAttribute("aria-expanded", "false");
});

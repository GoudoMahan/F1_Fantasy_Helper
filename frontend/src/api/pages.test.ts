import { afterEach, expect, it, vi } from "vitest";
import { request } from "./client";

afterEach(() => {
  localStorage.clear();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("keeps demo teams off the network and calculates actual Chip gains from public rounds", async () => {
  vi.stubEnv("MODE", "demo");
  const items = Array.from({ length: 8 }, (_, i) => ({
    id: i + 1, priceTenths: 100, kind: i < 6 ? "driver" : "constructor",
  }));
  const get = vi.fn(async () => Response.json({
    "/api/assets?season=2026&kind=driver": { items: items.slice(0, 6) },
    "/api/assets?season=2026&kind=constructor": { items: items.slice(6) },
    rounds: [{ roundNumber: 2, eventName: "A", entries: items.map(a =>
      [a.id, a.kind, a.id === 6 ? 200 : 100, a.id === 6 ? 30 : 10]) }],
  }));
  vi.stubGlobal("fetch", get);
  const path = "/api/personal-teams";
  const body = JSON.stringify({ name: "私人阵容", assetIds: [1,2,3,4,5,7,8], budgetTenths: 700 });
  const team = await request<{id: number}>(path, { method: "POST", body });
  expect(await request(path)).toMatchObject({ items: [{ totalCostTenths: 700 }] });
  expect(await request(path + "/" + team.id + "/chip-replay")).toMatchObject({
    rounds: [{base: 80, wildcard: 0, limitless: 40, x3Boost: 20}],
  });
  await request(path + "/" + team.id, { method: "DELETE" });
  expect(await request(path)).toEqual({ items: [] });
  await expect(request("/api/ingestion/refresh", { method: "POST" })).rejects.toMatchObject({ status: 405 });
  expect(get).toHaveBeenCalledTimes(1);
  expect(get.mock.calls[0]).toEqual(["/snapshot.json?v=20261215-replay"]);
});

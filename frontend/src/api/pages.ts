import { ApiError } from "./client";
import type { AssetCollection } from "./types";
import type { CreatePersonalTeam, PersonalTeam } from "./intelligenceTypes";
import { replay, type Weekend, type Projection } from "./pagesReplay";

type Snapshot = Record<string, unknown> & { rounds: Weekend[]; window?: Projection[] };
let pending: Promise<Snapshot> | undefined;
const key = "F1_Fantasy_Helper:2026:teams";

async function load() {
  const response = await fetch(import.meta.env.BASE_URL + "snapshot.json?v=20261215-replay");
  if (!response.ok) throw new ApiError("无法读取演示快照", response.status);
  return await response.json() as Snapshot;
}

export async function demoRequest(path: string, init?: RequestInit) {
  const data = await (pending ??= load().catch(error => {
    pending = undefined;
    throw error;
  }));
  const method = init?.method ?? "GET";
  if (method === "GET" && Object.hasOwn(data, path)) return data[path];
  const route = /^\/api\/personal-teams(?:\/(\d+)(\/chip-replay)?)?$/.exec(path);
  if (!route) throw new ApiError("公开演示暂无此功能", method === "GET" ? 404 : 405);
  const teams: PersonalTeam[] = JSON.parse(localStorage.getItem(key) ?? "[]");
  const id = Number(route[1]);
  const team = teams.find(t => t.id === id);
  if (!route[1] && method === "GET") return { items: teams };
  if (route[1] && !team) throw new ApiError("阵容不存在", 404);
  if (route[2] && method === "GET" && team) return replay(team, data.rounds, data.window);
  if (team && method === "DELETE") {
    localStorage.setItem(key, JSON.stringify(teams.filter(t => t !== team)));
    return;
  }
  if (method !== (team ? "PUT" : "POST")) throw new ApiError("不支持此操作", 405);
  if (!team && teams.length >= 3) throw new ApiError("最多保存三套阵容", 422);
  const input: CreatePersonalTeam = JSON.parse(String(init?.body));
  const pool = ["driver", "constructor"].flatMap(kind =>
    (data["/api/assets?season=2026&kind=" + kind] as AssetCollection).items);
  const selected = pool.filter(a => input.assetIds.includes(a.id));
  const totalCostTenths = selected.reduce((s, a) => s + a.priceTenths, 0);
  if (selected.length !== 7 || selected.filter(a => a.kind === "driver").length !== 5 ||
      totalCostTenths > input.budgetTenths || !input.name.trim()) {
    throw new ApiError("请检查阵容和预算", 422);
  }
  const next: PersonalTeam = {
    freeTransfers: 2, boostedDriverId: null, activeChip: null, usedChips: [],
    ...input, id: team?.id ?? Math.max(0, ...teams.map(t => t.id)) + 1, totalCostTenths,
  };
  localStorage.setItem(key, JSON.stringify(team ? teams.map(t => t === team ? next : t) : [...teams, next]));
  return next;
}

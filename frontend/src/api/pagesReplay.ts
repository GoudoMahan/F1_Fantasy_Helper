import type { PersonalTeam } from "./intelligenceTypes";

type Entry = [number, string, number, number]; // ID, kind, opening price, points
export type Weekend = { roundNumber: number; eventName: string; entries: Entry[] };
export type Projection = { id: number; kind: string; prices: number[]; expected: number };

export function replay(team: PersonalTeam, history: Weekend[], window?: Projection[]) {
  const rounds = history.filter(r => r.roundNumber > 1).flatMap(r => scoreRound(team, r));
  return { season: 2026, rounds, outlook: window && simulate(team, window) };
}

function scoreRound(team: PersonalTeam, round: Weekend) {
  const held = new Set(team.assetIds);
  const active = round.entries.filter(a => a[2] > 0);
  const current = active.filter(a => held.has(a[0]));
  if (current.length !== 7 || current.reduce((s, a) => s + a[2], 0) > team.budgetTenths) return [];
  const drivers = active.filter(a => a[1] === "driver").sort((a,b) => b[3] - a[3]);
  const teams = active.filter(a => a[1] === "constructor");
  const pairs = teams.flatMap((a,i) => teams.slice(i + 1).map(b => ({
    cost: a[2] + b[2], points: a[3] + b[3],
    swaps: Number(!held.has(a[0])) + Number(!held.has(b[0])),
  })));
  const unlimited = drivers.slice(0,5).reduce((s,a) => s + a[3], drivers[0][3])
    + Math.max(...pairs.map(p => p.points));
  let base = -Infinity, wild = -Infinity, triple = -Infinity;
  const cache = new Map<number, [number, number]>();
  function search(start: number, depth: number, cash: number, swaps: number, pts: number, bonus: number) {
    if (depth < 5) {
      for (let i = start; i <= drivers.length - (5 - depth); i++) {
        const [id,,price,score] = drivers[i];
        if (price <= cash) search(i+1, depth+1, cash-price, swaps + Number(!held.has(id)),
          pts + score * (depth ? 1 : 2), bonus + (depth < 2 ? score : 0));
      }
      return;
    }
    const key = cash * 6 + swaps;
    let best = cache.get(key);
    if (!best) {
      best = [-Infinity, -Infinity];
      for (const p of pairs) if (p.cost <= cash) {
        best[0] = Math.max(best[0], p.points);
        best[1] = Math.max(best[1], p.points - 10 * Math.max(0, swaps + p.swaps - team.freeTransfers));
      }
      cache.set(key, best);
    }
    base = Math.max(base, pts + best[1]);
    wild = Math.max(wild, pts + best[0]);
    triple = Math.max(triple, pts + best[1] + bonus);
  }
  search(0, 0, team.budgetTenths, 0, 0, 0);
  return [{ roundNumber: round.roundNumber, eventName: round.eventName, base,
    wildcard: wild - base, limitless: unlimited - base, x3Boost: triple - base }];
}

function simulate(team: PersonalTeam, pool: Projection[]) {
  const initial = pool.filter(a => team.assetIds.includes(a.id));
  const cost = (group: Projection[], index: number) => group.reduce((s,a) => s+a.prices[index], 0);
  if (initial.length !== 7 || cost(initial, 0) > team.budgetTenths) return null;
  function path(chip = "", when = -1) {
    let held = initial, cash = team.budgetTenths - cost(initial, 0), free = team.freeTransfers;
    const budgets = [];
    let total = 0;
    for (let i = 0; i < 3; i++) {
      const active = i === when ? chip : "";
      const funds = cash + cost(held, i);
      budgets.push(funds);
      const { chosen, score, nextFree } = choose(pool, held, funds, free, i, active);
      total += score;
      if (active !== "limitless") held = chosen;
      cash = funds - cost(held, i);
      free = nextFree;
    }
    return { total: Math.round(total * 100), budgets };
  }
  const baseline = path().total;
  const options = ["wildcard","limitless","x3_boost"].filter(c => !team.usedChips.includes(c)).map(chip => {
    const now = path(chip, 0);
    const later = [path(chip, 1).total, path(chip, 2).total];
    const best = Math.max(baseline, ...later);
    return { chip, budgets: now.budgets, nowGain: (now.total-baseline)/100,
      laterGain: (best-baseline)/100, laterRound: best > baseline ? 22 + later.indexOf(best) : null };
  });
  return { historical: true, throughRound: 20, rounds: [21,22,23], options };
}

function choose(pool: Projection[], held: Projection[], funds: number, free: number, i: number, chip: string) {
  const waived = chip === "wildcard" || chip === "limitless";
  const changes = (team: Projection[]) => team.filter(a => !held.includes(a)).length;
  function evaluate(team: Projection[]) {
    const drivers = team.filter(a => a.kind === "driver").map(a => a.expected).sort((a,b) => b-a);
    const bonus = drivers[0] + (chip === "x3_boost" ? drivers[0]+drivers[1] : 0);
    const fee = waived ? 0 : 10 * Math.max(0, changes(team) - free);
    return team.reduce((s,a) => s+a.expected, bonus-fee);
  }
  let chosen = held, score = evaluate(held);
  while (true) {
    const before = chosen;
    for (const out of before) for (const add of pool) {
      if (out.kind !== add.kind || before.includes(add)) continue;
      const next = before.map(a => a === out ? add : a);
      if (chip !== "limitless" && next.reduce((s,a) => s+a.prices[i], 0) > funds) continue;
      const value = evaluate(next);
      if (value > score + 1e-8) {
        chosen = next.sort((a,b) => a.id-b.id);
        score = value;
      }
    }
    if (before === chosen) break;
  }
  return { chosen, score, nextFree: waived || changes(chosen) >= free ? 2 : 3 };
}

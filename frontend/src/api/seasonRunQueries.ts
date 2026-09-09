import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient, UseMutationResult, UseQueryResult } from "@tanstack/react-query";

import { request } from "./client";
import type { SeasonRun, SeasonRunPage } from "./types";

const season = 2026;
const seasonRunsKey = ["season-runs", season] as const;

interface SeasonRunsOptions {
  pollWhilePending?: boolean;
}

export function useSeasonRuns({ pollWhilePending = false }: SeasonRunsOptions = {}): UseQueryResult<SeasonRunPage, Error> {
  return useQuery({
    queryKey: seasonRunsKey,
    queryFn: () => request<SeasonRunPage>("/api/season-runs"),
    refetchInterval: (query) => pollWhilePending || hasActiveRun(query.state.data) ? 5_000 : false,
  });
}

export function useStartSeasonRun(): UseMutationResult<SeasonRun, Error, void> {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["season-runs", "start", season],
    mutationFn: () => request<SeasonRun>("/api/season-runs", startRequest()),
    onMutate: () => { void client.refetchQueries({ queryKey: seasonRunsKey, type: "active" }); },
    onSuccess: (run) => cacheRun(client, run),
    onSettled: () => invalidateSeasonCycleQueries(client),
    scope: { id: "season-run" },
  });
}

export function useRetrySeasonRun(): UseMutationResult<SeasonRun, Error, number> {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["season-runs", "retry"],
    mutationFn: (runId) => request<SeasonRun>(`/api/season-runs/${runId}/retry`, { method: "POST" }),
    onSuccess: (run) => cacheRun(client, run),
    onSettled: () => invalidateSeasonCycleQueries(client),
    scope: { id: "season-run" },
  });
}

function hasActiveRun(page: SeasonRunPage | undefined) {
  return page?.items.some((run) => run.status === "running" || run.status === "retrying") ?? false;
}

function startRequest(): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ season, trigger: "manual" }) };
}

function cacheRun(client: QueryClient, run: SeasonRun) {
  client.setQueryData<SeasonRunPage>(seasonRunsKey, (current) => {
    const items = current?.items.filter((item) => item.id !== run.id) ?? [];
    return { items: [run, ...items], total: current?.total ?? 1 };
  });
}

function invalidateSeasonCycleQueries(client: QueryClient) {
  return Promise.all([
    client.invalidateQueries({ queryKey: ["ingestion", "status"] }),
    client.invalidateQueries({ queryKey: seasonRunsKey }),
    client.invalidateQueries({ queryKey: ["forecast", season] }),
    client.invalidateQueries({ queryKey: ["forecast-backtest", season] }),
    client.invalidateQueries({ queryKey: ["forecast-reviews", season] }),
  ]);
}

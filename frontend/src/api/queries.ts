import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import type { UseMutationResult, UseQueryResult } from "@tanstack/react-query";

import { request } from "./client";
import type { ForecastReviewCollection } from "./forecastReviewTypes";
import type {
  BacktestReport,
  CreatePersonalTeam,
  ForecastCollection,
  ForecastGeneration,
  ForecastStrategy,
  OptimizeRequest,
  PersonalAdvice,
  PersonalTeam,
  PersonalTeamCollection,
  RecommendationSet,
} from "./intelligenceTypes";
import type {
  AssetCollection,
  AssetDetail,
  AssetKind,
  DataCoverageStatus,
  OfficialRoundRefreshResult,
  RuleSet,
  SeasonStatus,
} from "./types";

const season = 2026;

export function useSeasonStatus() {
  return useQuery({
    queryKey: ["season-status", season],
    queryFn: () => request<SeasonStatus>(`/api/meta/status?season=${season}`),
  });
}

export function useAssets(kind: AssetKind) {
  return useQuery({
    queryKey: ["assets", season, kind],
    queryFn: () => request<AssetCollection>(`/api/assets?season=${season}&kind=${kind}`),
  });
}

export function useAssetDetail(assetId: number) {
  return useQuery({
    queryKey: ["asset", assetId],
    queryFn: () => request<AssetDetail>(`/api/assets/${assetId}`),
    enabled: Number.isInteger(assetId) && assetId > 0,
  });
}

export function useRules() {
  return useQuery({
    queryKey: ["rules", season],
    queryFn: () => request<RuleSet>(`/api/rules/${season}`),
  });
}

export function useForecast(strategy: ForecastStrategy) {
  return useQuery({
    queryKey: ["forecast", season, strategy],
    queryFn: () =>
      request<ForecastCollection>(`/api/forecasts/next?strategy=${strategy}`),
    placeholderData: keepPreviousData,
  });
}

export function useBacktest(
  strategy: ForecastStrategy,
): UseQueryResult<BacktestReport, Error> {
  return useQuery({
    queryKey: ["forecast-backtest", season, strategy],
    queryFn: () =>
      request<BacktestReport>(`/api/forecasts/backtest?strategy=${strategy}`),
  });
}

export function useForecastReviews(
  strategy: ForecastStrategy,
  limit = 5,
  enabled = true,
): UseQueryResult<ForecastReviewCollection, Error> {
  return useQuery({
    queryKey: ["forecast-reviews", season, strategy, limit],
    queryFn: () =>
      request<ForecastReviewCollection>(
        `/api/forecasts/reviews?strategy=${strategy}&limit=${limit}`,
      ),
    enabled,
  });
}

export function useGenerateForecast(): UseMutationResult<
  ForecastGeneration,
  Error,
  ForecastStrategy
> {
  return useMutation({
    mutationKey: ["forecast-generate", season],
    mutationFn: (strategy: ForecastStrategy) =>
      request<ForecastGeneration>(
        `/api/forecasts/next/generate?strategy=${strategy}`,
        { method: "POST" },
      ),
    scope: { id: "forecast-generation" },
  });
}

export function useOptimizeLineup() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: OptimizeRequest) =>
      request<RecommendationSet>("/api/recommendations/optimize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      }),
    onSuccess: () =>
      client.invalidateQueries({ queryKey: ["forecast-reviews", season] }),
  });
}

export function usePersonalTeams() {
  return useQuery({
    queryKey: ["personal-teams"],
    queryFn: () => request<PersonalTeamCollection>("/api/personal-teams"),
  });
}

export function useCreatePersonalTeam() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: CreatePersonalTeam) =>
      request<PersonalTeam>("/api/personal-teams", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["personal-teams"] }),
  });
}

export function useDeletePersonalTeam() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (teamId: number) =>
      request<void>(`/api/personal-teams/${teamId}`, { method: "DELETE" }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["personal-teams"] }),
  });
}

export function useUpdatePersonalTeam() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ teamId, team }: { teamId: number; team: CreatePersonalTeam }) =>
      request<PersonalTeam>(`/api/personal-teams/${teamId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(team),
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["personal-teams"] }),
  });
}

export function usePersonalAdvice(teamId: number | null) {
  return useQuery({
    queryKey: ["personal-team-advice", teamId],
    queryFn: () => request<PersonalAdvice>(`/api/personal-teams/${teamId}/advice`),
    enabled: teamId !== null,
  });
}

export function useDataStatus(): UseQueryResult<DataCoverageStatus, Error> {
  return useQuery({
    queryKey: ["ingestion", "status"],
    queryFn: () => request<DataCoverageStatus>("/api/ingestion/status"),
  });
}

export function useRefreshOfficialRound(): UseMutationResult<
  OfficialRoundRefreshResult,
  Error,
  number
> {
  const client = useQueryClient();
  return useMutation({
    mutationKey: ["ingestion", "official-refresh"],
    mutationFn: (roundNumber: number) =>
      request<OfficialRoundRefreshResult>(`/api/ingestion/official/${roundNumber}`, {
        method: "POST",
      }),
    onSettled: () => client.invalidateQueries({ queryKey: ["ingestion", "status"] }),
    scope: { id: "official-round-refresh" },
  });
}

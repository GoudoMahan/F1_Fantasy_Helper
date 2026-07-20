import { useQuery } from "@tanstack/react-query";

import { request } from "./client";
import type { AssetCollection, AssetDetail, AssetKind, RuleSet, SeasonStatus } from "./types";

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

import { useQuery } from "@tanstack/react-query";
import { request } from "../api/client";
import type { AssetItem } from "../api/types";

interface Projections {
  season: number;
  throughRound: number;
  seasonEnded: boolean;
  items: { assetId: number; priceTenths: number; changesTenths: number[]; samples: number[] }[];
}

export function useBudgetProjections() {
  return useQuery({
    queryKey: ["assets", "budget-projections"],
    queryFn: ({ signal }) => request<Projections>("/api/budget-projections", { signal }),
  });
}

export function projectedChange(data: Projections, assets: AssetItem[], index: number) {
  if (assets.length !== 7) return "阵容不完整";
  let total = 0;
  for (const asset of assets) {
    const projection = data.items.find(item => item.assetId === asset.id);
    if (!projection) return "样本不足";
    if (projection.priceTenths !== asset.priceTenths) return "价格已过期";
    const change = projection.changesTenths[index];
    if (!(projection.samples[index] >= 5) || !Number.isFinite(change)) return "样本不足";
    total += change;
  }
  return Math.sign(total) * Math.round(Math.abs(total));
}

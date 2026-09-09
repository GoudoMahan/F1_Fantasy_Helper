import type { RecommendationLineupReview, SavedRecommendationReview } from "../api/forecastReviewTypes";
import { formatUtc } from "../api/formatUtc";

export function SavedRecommendationReviewList({ items }: { items: SavedRecommendationReview[] }) {
  if (items.length === 0) {
    return <p className="review-empty">这里只保存未来由你主动生成的推荐，不会回填或伪造历史阵容。</p>;
  }
  return (
    <div className="saved-review-list">
      <p className="review-disclaimer">未计 Boost、Chip 和转会罚分</p>
      {items.map((item) => <SavedRecommendationCard key={item.runId} item={item} />)}
    </div>
  );
}

function SavedRecommendationCard({ item }: { item: SavedRecommendationReview }) {
  return (
    <article className="saved-review-card">
      <header>
        <div><strong>{item.eventName} · Round {item.targetRound}</strong><small>{formatUtc(item.generatedAt)} · {item.modelVersion} · {item.strategy === "stable" ? "稳健策略" : item.strategy === "balanced" ? "均衡策略" : "激进策略"}</small></div>
        <span className={`review-status review-status--${item.status}`}>{item.status === "completed" ? "已完成" : "等待赛果"}</span>
      </header>
      <p>预算 {(item.budgetTenths / 10).toFixed(1)}M · 锁定 {item.lockedAssetIds.length} · 排除 {item.excludedAssetIds.length}</p>
      <div className="saved-lineups">{item.lineups.map((lineup) => <SavedLineup key={lineup.rank} lineup={lineup} />)}</div>
    </article>
  );
}

function SavedLineup({ lineup }: { lineup: RecommendationLineupReview }) {
  const median = lineup.median === null ? "暂无" : lineup.median.toFixed(1);
  const result = lineup.actualPoints === null
    ? "普通实际总分待赛果完成后计算"
    : `普通实际总分 ${lineup.actualPoints.toFixed(1)} · 误差 ${signed(lineup.error)}`;
  return (
    <section className="saved-lineup">
      <strong>阵容 #{lineup.rank}</strong>
      <span>预测 P10/P50/P90：{lineup.p10.toFixed(1)} / {median} / {lineup.p90.toFixed(1)}</span>
      <span>{result}</span>
      <small>{lineup.assets.map((asset) => `${asset.name}${asset.actualPoints === null ? "" : ` ${asset.actualPoints}`}`).join(" · ")}</small>
    </section>
  );
}

function signed(value: number | null): string {
  if (value === null) return "待计算";
  return `${value >= 0 ? "+" : ""}${value.toFixed(1)}`;
}

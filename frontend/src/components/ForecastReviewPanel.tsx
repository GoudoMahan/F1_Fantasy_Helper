import { useState } from "react";
import { isDemo } from "../demo";

import type { ForecastStrategy } from "../api/intelligenceTypes";
import { useForecastReviews } from "../api/queries";
import { ForecastBacktestReview } from "./ForecastBacktestReview";
import { SavedRecommendationReviewList } from "./SavedRecommendationReviewList";

type ReviewTab = "backtest" | "saved";

interface ForecastReviewPanelProps {
  strategy: ForecastStrategy;
  enabled?: boolean;
}

export function ForecastReviewPanel({ strategy, enabled = true }: ForecastReviewPanelProps) {
  const [tab, setTab] = useState<ReviewTab>("backtest");
  const [selectedRound, setSelectedRound] = useState<number | null>(null);
  const reviews = useForecastReviews(strategy, 5, enabled);
  return (
    <section className="forecast-review panel" aria-label="逐站复盘" aria-busy={reviews.isPending}>
      <header className="forecast-review__heading">
        <div><span>DECISION REVIEW</span><h2>逐站复盘</h2></div>
        <div className="review-tabs" role="group" aria-label="复盘类型">
          <TabButton active={tab === "backtest"} onClick={() => setTab("backtest")}>模型回测</TabButton>
          {!isDemo && <TabButton active={tab === "saved"} onClick={() => setTab("saved")}>真实推荐</TabButton>}
        </div>
      </header>
      <ReviewBody tab={tab} reviews={reviews} selectedRound={selectedRound} onSelectRound={setSelectedRound} />
    </section>
  );
}

interface TabButtonProps {
  active: boolean;
  onClick: () => void;
  children: string;
}

function TabButton({ active, onClick, children }: TabButtonProps) {
  return <button type="button" aria-pressed={active} className={active ? "active" : ""} onClick={onClick}>{children}</button>;
}

type ReviewsQuery = ReturnType<typeof useForecastReviews>;

interface ReviewBodyProps {
  tab: ReviewTab;
  reviews: ReviewsQuery;
  selectedRound: number | null;
  onSelectRound: (round: number) => void;
}

function ReviewBody({ tab, reviews, selectedRound, onSelectRound }: ReviewBodyProps) {
  if (reviews.fetchStatus === "idle" && reviews.isPending) {
    return <p className="review-loading" role="status">等待回测缓存同步…</p>;
  }
  if (reviews.isPending) return <p className="review-loading" role="status">正在读取逐站复盘…</p>;
  if (reviews.error || !reviews.data) {
    return <div className="review-alert" role="alert" aria-label="逐站复盘加载失败">逐站复盘暂时不可用，不影响当前预测与阵容生成。</div>;
  }
  const body = tab === "saved"
    ? <SavedRecommendationReviewList items={reviews.data.savedRecommendations} />
    : <ForecastBacktestReview rounds={reviews.data.backtestRounds} selectedRound={selectedRound} onSelectRound={onSelectRound} />;
  return <><BacktestEvidenceStatus reviews={reviews.data} />{body}</>;
}

type ReviewCollection = NonNullable<ReviewsQuery["data"]>;

function BacktestEvidenceStatus({ reviews }: { reviews: ReviewCollection }) {
  if (reviews.backtestGeneratedAt === null) return null;
  const text = reviews.backtestStale
    ? "回测缓存已过期 · 正在展示旧证据"
    : "回测证据：当前缓存";
  return <p className={`review-cache-status${reviews.backtestStale ? " review-cache-status--stale" : ""}`}>{text}</p>;
}

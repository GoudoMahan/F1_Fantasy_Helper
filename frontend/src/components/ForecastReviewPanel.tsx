import { useState } from "react";

import type { ForecastStrategy } from "../api/intelligenceTypes";
import { useForecastReviews } from "../api/queries";
import { ForecastBacktestReview } from "./ForecastBacktestReview";
import { SavedRecommendationReviewList } from "./SavedRecommendationReviewList";

type ReviewTab = "backtest" | "saved";

export function ForecastReviewPanel({ strategy }: { strategy: ForecastStrategy }) {
  const [tab, setTab] = useState<ReviewTab>("backtest");
  const [selectedRound, setSelectedRound] = useState<number | null>(null);
  const reviews = useForecastReviews(strategy);
  return (
    <section className="forecast-review panel" aria-label="逐站复盘" aria-busy={reviews.isPending}>
      <header className="forecast-review__heading">
        <div><span>DECISION REVIEW</span><h2>逐站复盘</h2></div>
        <div className="review-tabs" role="tablist" aria-label="复盘类型">
          <TabButton active={tab === "backtest"} onClick={() => setTab("backtest")}>模型回测</TabButton>
          <TabButton active={tab === "saved"} onClick={() => setTab("saved")}>真实推荐</TabButton>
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
  return <button type="button" role="tab" aria-selected={active} className={active ? "active" : ""} onClick={onClick}>{children}</button>;
}

type ReviewsQuery = ReturnType<typeof useForecastReviews>;

interface ReviewBodyProps {
  tab: ReviewTab;
  reviews: ReviewsQuery;
  selectedRound: number | null;
  onSelectRound: (round: number) => void;
}

function ReviewBody({ tab, reviews, selectedRound, onSelectRound }: ReviewBodyProps) {
  if (reviews.isPending) return <p className="review-loading" role="status">正在读取逐站复盘…</p>;
  if (reviews.error || !reviews.data) {
    return <div className="review-alert" role="alert" aria-label="逐站复盘加载失败">逐站复盘暂时不可用，不影响当前预测与阵容生成。</div>;
  }
  if (tab === "saved") return <SavedRecommendationReviewList items={reviews.data.savedRecommendations} />;
  return <ForecastBacktestReview rounds={reviews.data.backtestRounds} selectedRound={selectedRound} onSelectRound={onSelectRound} />;
}

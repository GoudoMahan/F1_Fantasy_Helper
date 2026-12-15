import type { BacktestMode } from "../api/intelligenceTypes";
import type { BacktestMiss, BacktestRoundDetail } from "../api/forecastReviewTypes";

interface ForecastBacktestReviewProps {
  mode?: BacktestMode;
  rounds: BacktestRoundDetail[];
  selectedRound: number | null;
  onSelectRound: (round: number) => void;
}

export function ForecastBacktestReview({
  mode = "strict",
  rounds,
  selectedRound,
  onSelectRound,
}: ForecastBacktestReviewProps) {
  if (rounds.length === 0) {
    return <p className="review-empty">{mode === "strict" ? "暂无可用的锁定前历史回测。" : "本模式暂无逐站结果。"}</p>;
  }
  const current = rounds.find((round) => round.targetRound === selectedRound) ?? rounds[0];
  if (!current) return null;
  return (
    <div className="review-content">
      <div className="review-round-selector">
        <label htmlFor="backtest-round">回测轮次</label>
        <select id="backtest-round" value={current.targetRound} onChange={(event) => onSelectRound(Number(event.target.value))}>
          {rounds.map((round) => <option key={round.targetRound} value={round.targetRound}>Round {round.targetRound}</option>)}
        </select>
        <strong className="evidence-badge">{mode === "strict" ? "锁定前数据回测" : mode === "archive" ? "公开存档复盘" : "赛后重建"}</strong>
      </div>
      <dl className="review-metrics" aria-label={`Round ${current.targetRound} 回测指标`}>
        <Metric label="样本" value={`${current.observationCount} 个资产`} />
        <Metric label="平均绝对误差" value={`MAE ${current.mae.toFixed(2)}`} />
        <Metric label="平均偏差" value={signed(current.bias)} />
        <Metric label="80% 区间" value={`覆盖 ${(current.intervalCoverage * 100).toFixed(0)}%`} />
        {mode !== "archive" && <Metric label="价格方向" value={priceAccuracy(current.priceDirectionAccuracy)} />}
      </dl>
      {mode === "strict" && <p className="review-note">历史模型使用目标站锁定前数据重算，不代表当时保存过推荐阵容。</p>}
      <div className="review-misses">
        <h3>最大误差资产</h3>
        {current.topMisses.slice(0, 5).map((miss) => <MissRow key={miss.assetId} miss={miss} showPrice={mode !== "archive"} />)}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

function MissRow({ miss, showPrice }: { miss: BacktestMiss; showPrice: boolean }) {
  return (
    <article className="review-miss">
      <strong>{miss.assetName}</strong>
      <span>{miss.kind === "driver" ? "车手" : "车队"} · 预测 {miss.expected.toFixed(1)} · 实际 {miss.actual.toFixed(1)} · 误差 {signed(miss.error)}</span>
      <small>区间 {miss.p10.toFixed(1)}–{miss.p90.toFixed(1)} · {miss.withinInterval ? "落入区间" : "未落入区间"}
        {showPrice && miss.predictedPriceDirection && <> · 价格 {direction(miss.predictedPriceDirection)} → {miss.actualPriceDirection ? direction(miss.actualPriceDirection) : "无数据"}</>}
      </small>
    </article>
  );
}

function signed(value: number): string {
  return `${value >= 0 ? "+" : ""}${value.toFixed(1)}`;
}

function priceAccuracy(value: number | null): string {
  return value === null ? "价格方向无数据" : `价格方向准确率 ${(value * 100).toFixed(0)}%`;
}

function direction(value: "stay" | "up" | "down"): string {
  if (value === "up") return "上涨";
  if (value === "down") return "下跌";
  return "持平";
}

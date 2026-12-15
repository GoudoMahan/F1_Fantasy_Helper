import { useState } from "react";
import type { BacktestMode, ForecastStrategy } from "../api/intelligenceTypes";
import { useBacktest } from "../api/queries";
import { BacktestPanel } from "./BacktestPanel";
import { DecisionReplay } from "./DecisionReplay";
import { ForecastBacktestReview } from "./ForecastBacktestReview";
import { ForecastReviewPanel } from "./ForecastReviewPanel";

const options = [
  ["reconstructed", "全年模拟", "仅用此前各站最终数据，允许赛后补采。R1 无本赛季历史，从 R2 起算；不代表当时的预测。"],
  ["archive", "公开存档", "按锁阵前的公开版本重算积分。缺少完整调价依据，不评估价格方向。"],
  ["strict", "严格回测", "仅计入锁定前本地已有上站最终成绩的样本，不代表当时保存过推荐阵容。"],
] as const;

interface SectionProps {
  strategy: ForecastStrategy;
  historical?: boolean;
  mode: BacktestMode;
  setMode: (mode: BacktestMode) => void;
}

export function BacktestSection({ strategy, historical, mode, setMode }: SectionProps) {
  const backtest = useBacktest(strategy, mode);
  return <>
    <section className="panel forecast-toolbar" aria-label="回测数据来源">
      <div><span>回测口径</span><div className="segmented">
        {options.map(([id, title]) => <button type="button" key={id} aria-pressed={mode === id}
          className={mode === id ? "active" : ""} onClick={() => setMode(id)}>{title}</button>)}
      </div></div>
      <p className="review-note">{options.find(([id]) => id === mode)?.[2]}{" "}
        {mode === "archive" && <a href="https://github.com/mzafram2001/f1-fantasy/commits/main/data/2026/" target="_blank" rel="noreferrer">查看历史版本 ↗</a>}
      </p>
    </section>
    <BacktestPanel strategy={strategy} backtest={backtest} historical={historical} />
    {mode === "strict"
      ? <ForecastReviewPanel strategy={strategy} enabled={backtest.fetchStatus === "idle"} />
      : <ReplayDetails key={mode} mode={mode} report={backtest.data} />}
  </>;
}

type Report = NonNullable<ReturnType<typeof useBacktest>["data"]>;

function ReplayDetails({ mode, report }: { mode: BacktestMode; report?: Report }) {
  const [selected, setSelected] = useState<number | null>(null);
  const [decision, setDecision] = useState<number | null>(null);
  const latest = report?.roundDetails.at(-1)?.targetRound;
  return <>
    {report && <section className="forecast-review panel" aria-label="逐站复盘">
      <header className="forecast-review__heading"><div><span>ROUND REVIEW</span><h2>逐站复盘</h2></div></header>
      <ForecastBacktestReview mode={mode} rounds={[...report.roundDetails].reverse()}
        selectedRound={selected} onSelectRound={n => { setSelected(n); setDecision(n); }} />
    </section>}
    {mode === "reconstructed" && <DecisionReplay roundNumber={decision ?? latest} onSelect={n => {
      setDecision(n);
      if (report?.roundDetails.some(row => row.targetRound === n)) setSelected(n);
    }} />}
  </>;
}

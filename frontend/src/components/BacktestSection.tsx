import { useState } from "react";
import type { BacktestMode, ForecastStrategy } from "../api/intelligenceTypes";
import { useBacktest } from "../api/queries";
import { BacktestPanel } from "./BacktestPanel";
import { DecisionReplay } from "./DecisionReplay";
import { ForecastBacktestReview } from "./ForecastBacktestReview";
import { ForecastReviewPanel } from "./ForecastReviewPanel";

const options = [
  ["reconstructed", "全年模拟", "换人复盘从首站开价建队。积分预测误差从第 2 站起算，只使用此前各站的赛后数据，不代表当时保存的预测。"],
  ["archive", "公开存档", "按锁阵前的公开版本重算积分。缺少完整调价依据，不评估价格方向。"],
  ["strict", "严格回测", "仅计入锁定前本地已有上站最终成绩的样本，不代表当时保存过推荐阵容。"],
] as const;

interface SectionProps {
  strategy: ForecastStrategy;
  historical?: boolean;
  controls?: React.ReactNode;
  mode: BacktestMode;
  setMode: (mode: BacktestMode) => void;
}

export function BacktestSection({ strategy, historical, mode, setMode, controls }: SectionProps) {
  const backtest = useBacktest(strategy, mode);
  return <>
    <section className="panel forecast-toolbar" aria-label="回测数据来源">
      <div><span>选择复盘数据</span><div className="segmented">
        {options.map(([id, title]) => <button type="button" key={id} aria-pressed={mode === id}
          className={mode === id ? "active" : ""} onClick={() => setMode(id)}>{title}</button>)}
      </div></div>
      <p className="review-note">{options.find(([id]) => id === mode)?.[2]}{" "}
        {mode === "archive" && <a href="https://github.com/mzafram2001/f1-fantasy/commits/main/data/2026/" target="_blank" rel="noreferrer">查看历史版本 ↗</a>}
      </p>
    </section>
    {mode === "strict"
      ? <>
        {controls}
        <BacktestPanel strategy={strategy} backtest={backtest} historical={historical} />
        <ForecastReviewPanel strategy={strategy} enabled={backtest.fetchStatus === "idle"} />
      </>
      : <ReplayDetails key={mode} mode={mode} report={backtest.data}>
        {controls}
        <BacktestPanel strategy={strategy} backtest={backtest} historical={historical} />
      </ReplayDetails>}
  </>;
}

type Report = NonNullable<ReturnType<typeof useBacktest>["data"]>;

function ReplayDetails({ mode, report, children }: { mode: BacktestMode; report?: Report; children: React.ReactNode }) {
  const [selected, setSelected] = useState<number | null>(null);
  const [decision, setDecision] = useState<number | null>(null);
  const latest = report?.roundDetails.at(-1)?.targetRound;
  return <>
    {mode === "reconstructed" && <DecisionReplay roundNumber={decision ?? latest} onSelect={n => {
      setDecision(n);
      if (report?.roundDetails.some(row => row.targetRound === n)) setSelected(n);
    }} />}
    {children}
    {report && <section className="forecast-review panel" aria-label="逐站复盘">
      <header className="forecast-review__heading"><div><h2>逐站复盘</h2></div></header>
      <ForecastBacktestReview mode={mode} rounds={[...report.roundDetails].reverse()}
        selectedRound={selected} onSelectRound={n => { setSelected(n); setDecision(n); }} />
    </section>}
  </>;
}

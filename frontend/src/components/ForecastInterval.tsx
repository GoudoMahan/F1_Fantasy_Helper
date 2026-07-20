interface ForecastIntervalProps {
  expected: number;
  p10: number;
  p90: number;
}

export function ForecastInterval({ expected, p10, p90 }: ForecastIntervalProps) {
  return (
    <div className="forecast-interval">
      <strong>{expected.toFixed(1)} PTS</strong>
      <span>{p10.toFixed(1)} — {p90.toFixed(1)} PTS</span>
      <small>80% 模拟区间</small>
    </div>
  );
}

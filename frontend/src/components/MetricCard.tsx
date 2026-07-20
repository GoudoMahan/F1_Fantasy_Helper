interface MetricCardProps {
  label: string;
  value: string;
  detail?: string;
  accent?: "blue" | "amber" | "green";
}

export function MetricCard({ label, value, detail, accent = "blue" }: MetricCardProps) {
  return (
    <article className={`metric-card metric-card--${accent}`}>
      <span className="metric-card__label">{label}</span>
      <strong>{value}</strong>
      {detail ? <small>{detail}</small> : null}
    </article>
  );
}

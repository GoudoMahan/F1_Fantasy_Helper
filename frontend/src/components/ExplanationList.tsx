import type { ExplanationFactor } from "../api/intelligenceTypes";

export function ExplanationList({ factors }: { factors: ExplanationFactor[] }) {
  return (
    <ul className="explanation-list">
      {factors.map((factor) => (
        <li key={factor.code}>
          <span>{factor.label}</span>
          <strong>{factor.impact >= 0 ? "+" : ""}{factor.impact.toFixed(1)}</strong>
        </li>
      ))}
    </ul>
  );
}

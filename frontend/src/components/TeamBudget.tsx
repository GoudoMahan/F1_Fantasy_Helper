import { useState } from "react";

export function useTeamBudget(cost: number, initialTenths = 1000) {
  const [value, setValue] = useState((initialTenths / 10).toFixed(1));
  const tenths = Number(value) * 10;
  const inRange = Number.isInteger(tenths) && tenths >= 1 && tenths <= 2000;
  const valid = inRange && tenths >= cost;
  return { value, setValue, cost, tenths, inRange, valid };
}

export function TeamBudget({ budget, label, showBalance = true }: {
  budget: ReturnType<typeof useTeamBudget>; label: string; showBalance?: boolean;
}) {
  return (
    <label className="field">
      <span>总预算（M）</span>
      <input aria-label={label} aria-invalid={!budget.valid} type="number" min="0.1" max="200" step="0.1"
        value={budget.value} onChange={(event) => budget.setValue(event.target.value)} />
      {showBalance && <BudgetBalance budget={budget} />}
    </label>
  );
}

export function BudgetBalance({ budget }: { budget: ReturnType<typeof useTeamBudget> }) {
  const remaining = (budget.tenths - budget.cost) / 10;
  return <small className={budget.valid ? "" : "negative"}>
    {!budget.inRange ? "请输入 0.1–200.0M，精确到 0.1M"
      : remaining < 0 ? `超支 ${(-remaining).toFixed(1)}M` : `余额 ${remaining.toFixed(1)}M`}
  </small>;
}

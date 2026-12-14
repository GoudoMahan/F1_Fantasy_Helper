import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import type { PersonalTeam } from "../api/intelligenceTypes";
import { useUpdatePersonalTeam } from "../api/queries";
import type { AssetItem } from "../api/types";
import { TeamBudget, useTeamBudget } from "./TeamBudget";

const CHIPS = ["autopilot", "x3_boost", "no_negative", "wildcard", "limitless", "final_fix"];

interface TeamStrategyEditorProps {
  team: PersonalTeam;
  drivers: AssetItem[];
  onClose: () => void;
}

export function TeamStrategyEditor({ team, drivers, onClose }: TeamStrategyEditorProps) {
  const update = useUpdatePersonalTeam();
  const client = useQueryClient();
  const budget = useTeamBudget(team.totalCostTenths, team.budgetTenths);
  const [freeTransfers, setFreeTransfers] = useState(team.freeTransfers);
  const [boostedDriverId, setBoostedDriverId] = useState(team.boostedDriverId);
  const [activeChip, setActiveChip] = useState(team.activeChip);
  const [usedChips, setUsedChips] = useState(team.usedChips);
  const selectedDrivers = drivers.filter((driver) => team.assetIds.includes(driver.id));
  const save = () => update.mutate({
    teamId: team.id,
    team: {
      name: team.name, assetIds: team.assetIds, budgetTenths: budget.tenths,
      freeTransfers, boostedDriverId, activeChip, usedChips,
    },
  }, { onSuccess: () => {
    void client.invalidateQueries({ queryKey: ["personal-team-advice", team.id] });
    onClose();
  } });
  return (
    <section className="strategy-editor panel" aria-label={`${team.name} 策略设置`}>
      <div className="panel__heading"><div><span>RACE STRATEGY</span><h2>编辑 {team.name}</h2></div><button onClick={onClose}>取消</button></div>
      <div className="strategy-grid">
        <TeamBudget budget={budget} label="编辑阵容总预算（M）" />
        <label><span>免费转会</span><select aria-label="免费转会" value={freeTransfers} onChange={(event) => setFreeTransfers(Number(event.target.value))}>{[0, 1, 2, 3].map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
        <label><span>Boost 车手</span><select aria-label="Boost 车手" value={boostedDriverId ?? ""} onChange={(event) => setBoostedDriverId(Number(event.target.value) || null)}><option value="">由系统建议</option>{selectedDrivers.map((driver) => <option key={driver.id} value={driver.id}>{driver.name}</option>)}</select></label>
        <label><span>当前 Chip</span><select aria-label="当前 Chip" value={activeChip ?? ""} onChange={(event) => setActiveChip(event.target.value || null)}><option value="">暂不使用</option>{CHIPS.filter((chip) => !usedChips.includes(chip)).map((chip) => <option key={chip} value={chip}>{formatChip(chip)}</option>)}</select></label>
      </div>
      <fieldset className="chip-list"><legend>已使用 Chip</legend>{CHIPS.map((chip) => <label key={chip}><input type="checkbox" aria-label={`${formatChip(chip)} 已使用`} checked={usedChips.includes(chip)} disabled={activeChip === chip} onChange={() => setUsedChips(toggle(usedChips, chip))} />{formatChip(chip)}</label>)}</fieldset>
      <button className="primary-button" onClick={save} disabled={update.isPending || !budget.valid}>保存策略</button>
      {update.error ? <div className="form-error">{update.error.message}</div> : null}
    </section>
  );
}

export function formatChip(chip: string) {
  return chip.split("_").map((part) => part === "x3" ? "x3" : `${part[0].toUpperCase()}${part.slice(1)}`).join(" ");
}

function toggle(values: string[], chip: string) {
  return values.includes(chip) ? values.filter((value) => value !== chip) : [...values, chip];
}

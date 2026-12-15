import { useState } from "react";
import { isDemo } from "../demo";

import { ApiError } from "../api/client";
import type { PersonalAdvice, PersonalTeam } from "../api/intelligenceTypes";
import type { AssetItem } from "../api/types";
import {
  useAssets, useCreatePersonalTeam, useDeletePersonalTeam,
  usePersonalAdvice, usePersonalTeams,
} from "../api/queries";
import { LoadState } from "../components/LoadState";
import { BudgetPlanner } from "../components/BudgetPlanner";
import { AdviceComparison } from "../components/AdviceComparison";
import { ChipReplay } from "../components/ChipReplay";
import { TeamBudget, useTeamBudget } from "../components/TeamBudget";
import { formatChip, TeamStrategyEditor } from "../components/TeamStrategyEditor";

export function MyTeamsPage() {
  const drivers = useAssets("driver");
  const constructors = useAssets("constructor");
  const teams = usePersonalTeams();
  const deleteTeam = useDeletePersonalTeam();
  const [adviceTeamId, setAdviceTeamId] = useState<number | null>(null);
  const [editTeamId, setEditTeamId] = useState<number | null>(null);
  const advice = usePersonalAdvice(adviceTeamId);
  const loading = drivers.isLoading || constructors.isLoading || teams.isLoading;
  const error = (drivers.error ?? constructors.error ?? teams.error) as Error | null;
  if (loading || error) return <LoadState loading={loading} error={error} />;
  const editingTeam = teams.data?.items.find((team) => team.id === editTeamId);
  const advisedTeam = teams.data?.items.find(team => team.id === adviceTeamId);
  const removeTeam = (id: number) => deleteTeam.mutate(id, {
    onSuccess: () => {
      setAdviceTeamId((current) => current === id ? null : current);
      setEditTeamId((current) => current === id ? null : current);
    },
  });
  return (
    <div className="page teams-page">
      <header className="page-header"><p className="kicker">LOCAL GARAGE</p><h1>我的阵容</h1><p>{isDemo ? "最多保存三套阵容，仅存于当前浏览器。按赛季末价格选人，保存后可模拟预算、复盘 Chip。清除站点数据会删除阵容。" : "最多保存三套本地阵容；不会连接或保存 F1 账号信息。"}</p></header>
      <TeamBuilder drivers={drivers.data?.items ?? []} constructors={constructors.data?.items ?? []} />
      <SavedTeams teams={teams.data?.items ?? []} onAdvice={setAdviceTeamId} onEdit={setEditTeamId} onDelete={removeTeam} />
      {editingTeam ? <TeamStrategyEditor key={editingTeam.id} team={editingTeam} drivers={drivers.data?.items ?? []} onClose={() => setEditTeamId(null)} /> : null}
      {advisedTeam && <AdvicePanel team={advisedTeam} assets={[...(drivers.data?.items ?? []), ...(constructors.data?.items ?? [])]}
        loading={advice.isFetching} error={advice.error} advice={advice.data} />}
    </div>
  );
}

function TeamBuilder({ drivers, constructors }: { drivers: AssetItem[]; constructors: AssetItem[] }) {
  const createTeam = useCreatePersonalTeam();
  const [name, setName] = useState("");
  const [driverIds, setDriverIds] = useState<number[]>([]);
  const [constructorIds, setConstructorIds] = useState<number[]>([]);
  const assets = [...drivers, ...constructors];
  const ids = [...driverIds, ...constructorIds];
  const cost = totalCost(assets, ids);
  const budget = useTeamBudget(cost);
  const valid = name.trim() && driverIds.length === 5 && constructorIds.length === 2 && budget.valid;
  const save = () => createTeam.mutate(
    { name: name.trim(), assetIds: ids, budgetTenths: budget.tenths },
    { onSuccess: () => { setName(""); setDriverIds([]); setConstructorIds([]); budget.setValue("100.0"); } },
  );
  return (
    <section className="team-builder panel">
      <div className="panel__heading"><div><span>TEAM BUILDER</span><h2>新建阵容</h2></div><strong className={budget.valid ? "" : "negative"}>已选 {(cost / 10).toFixed(1)}M</strong></div>
      <div className="team-form">
        <TeamBudget budget={budget} label="新建阵容总预算（M）" />
        <label className="field"><span>阵容名称</span><input aria-label="阵容名称" value={name} onChange={(event) => setName(event.target.value)} placeholder="例如：匈牙利阵容" /></label>
        <AssetPicker title="车手" assets={drivers} selected={driverIds} maximum={5} onChange={setDriverIds} />
        <AssetPicker title="车队" assets={constructors} selected={constructorIds} maximum={2} onChange={setConstructorIds} />
        <button className="primary-button" onClick={save} disabled={createTeam.isPending || !valid}>保存阵容</button>
      </div>
      {createTeam.error ? <div className="form-error">{createTeam.error.message}</div> : null}
    </section>
  );
}

interface AssetPickerProps {
  title: string;
  assets: AssetItem[];
  selected: number[];
  maximum: number;
  onChange: (ids: number[]) => void;
}

function AssetPicker({ title, assets, selected, maximum, onChange }: AssetPickerProps) {
  return (
    <fieldset className="asset-picker">
      <legend>{title} · {selected.length}/{maximum}</legend>
      <div>{assets.map((asset) => <AssetChoice key={asset.id} asset={asset} selected={selected} maximum={maximum} onChange={onChange} />)}</div>
    </fieldset>
  );
}

function AssetChoice({ asset, selected, maximum, onChange }: Omit<AssetPickerProps, "title" | "assets"> & { asset: AssetItem }) {
  const checked = selected.includes(asset.id);
  return (
    <label className={checked ? "selected" : ""}>
      <input aria-label={asset.name} type="checkbox" checked={checked} disabled={!checked && selected.length >= maximum} onChange={() => onChange(toggle(selected, asset.id))} />
      <span>{asset.name}</span><small>{(asset.priceTenths / 10).toFixed(1)}M</small>
    </label>
  );
}

interface SavedTeamsProps {
  teams: PersonalTeam[];
  onAdvice: (id: number) => void;
  onEdit: (id: number) => void;
  onDelete: (id: number) => void;
}

function SavedTeams({ teams, onAdvice, onEdit, onDelete }: SavedTeamsProps) {
  return (
    <section className="saved-teams">
      <div className="section-heading"><div><span className="kicker">SAVED TEAMS</span><h2>已保存阵容</h2></div><small>{teams.length} / 3</small></div>
      {teams.length === 0 ? <div className="load-state">还没有保存的阵容</div> : null}
      {teams.map((team) => <SavedTeam key={team.id} team={team} onAdvice={onAdvice} onEdit={onEdit} onDelete={onDelete} />)}
    </section>
  );
}

function SavedTeam({ team, onAdvice, onEdit, onDelete }: { team: PersonalTeam } & Omit<SavedTeamsProps, "teams">) {
  return (
    <article className="saved-team panel">
      <div><span className="kicker">TEAM {String(team.id).padStart(2, "0")}</span><h3>{team.name}</h3><p>7 个资产 · {(team.totalCostTenths / 10).toFixed(1)}M · 预算 {(team.budgetTenths / 10).toFixed(1)}M · {team.freeTransfers} 次免费转会</p>{team.activeChip ? <p>当前 Chip · {formatChip(team.activeChip)}</p> : null}{team.usedChips.length ? <p>已用 · {team.usedChips.map(formatChip).join("、")}</p> : null}</div>
      <div className="team-actions"><button onClick={() => onEdit(team.id)}>编辑策略</button>{!isDemo && <button onClick={() => onAdvice(team.id)}>查看转会建议</button>}<button className="danger-button" onClick={() => onDelete(team.id)}>删除</button></div>
      <BudgetPlanner key={`${team.id}-${team.budgetTenths}-${team.assetIds.join(",")}`} team={team} />
      <ChipReplay team={team} />
    </article>
  );
}

function AdvicePanel({ loading, error, advice, team, assets }: {
  loading: boolean; error: Error | null; advice?: PersonalAdvice; team: PersonalTeam; assets: AssetItem[];
}) {
  if (error instanceof ApiError && error.status === 404) {
    return <p className="panel" role="status">暂无转会建议。请检查下一站预测是否已开放，以及阵容中的资产是否仍可用。</p>;
  }
  if (loading || error) return <LoadState loading={loading} error={error} />;
  if (!advice) return null;
  return (
    <section className="advice-panel panel">
      <div><span className="kicker">TRANSFER ADVICE · ROUND {advice.targetRound}</span><h2>{advice.action === "transfer" ? "建议调整阵容" : "建议保持阵容"}</h2><p>{advice.eventName}</p></div>
      <div className="advice-metrics"><strong className={advice.conservativeNetGain >= 0 ? "positive" : "negative"}>保守净收益 {signed(advice.conservativeNetGain)} PTS</strong><span>转会扣分 {advice.transferPenalty} PTS</span><span>不确定性缓冲 {advice.uncertaintyBuffer.toFixed(1)} PTS</span></div>
      <p>当前 {advice.currentExpected.toFixed(1)} → 候选 {advice.recommendedExpected.toFixed(1)} PTS</p>
      <p>扣分后净收益 {signed(advice.rawPointGain - advice.transferPenalty)} PTS</p>
      <AdviceComparison team={team} advice={advice} assets={assets} />
      {advice.action === "keep" && advice.transferCount > 0 && <h3>未采用的候选方案</h3>}
      {advice.transferCount > 0 && <div className="transfer-pairs"><AssetNames title="转出" assets={advice.outgoing} /><AssetNames title="转入" assets={advice.incoming} /></div>}
      <div className="strategy-advice"><h3>Boost · {advice.boostDriver.name}</h3><p>Chip · {advice.chipRecommendation ? formatChip(advice.chipRecommendation) : "保留"}</p><small>{advice.chipReason}</small></div>
    </section>
  );
}

function AssetNames({ title, assets }: { title: string; assets: PersonalAdvice["outgoing"] }) {
  return <div><h3>{title}</h3>{assets.map((asset) => <span key={asset.assetId}>{asset.name}</span>)}</div>;
}

function toggle(values: number[], id: number) {
  return values.includes(id) ? values.filter((value) => value !== id) : [...values, id];
}

function totalCost(assets: AssetItem[], ids: number[]) {
  return assets.filter((asset) => ids.includes(asset.id)).reduce((sum, asset) => sum + asset.priceTenths, 0);
}

function signed(value: number) {
  return `${value >= 0 ? "+" : ""}${value.toFixed(1)}`;
}

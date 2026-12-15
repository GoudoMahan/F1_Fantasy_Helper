import { useRef, useState } from "react";
import { useCreatePersonalTeam } from "../api/queries";
import type { AssetItem } from "../api/types";
import { TeamStripe } from "./TeamStripe";
import { BudgetBalance, TeamBudget, useTeamBudget } from "./TeamBudget";

function useDraft(drivers: AssetItem[], constructors: AssetItem[]) {
  const createTeam = useCreatePersonalTeam();
  const [name, setName] = useState("");
  const [driverIds, setDriverIds] = useState<number[]>([]);
  const [constructorIds, setConstructorIds] = useState<number[]>([]);
  const ids = [...driverIds, ...constructorIds];
  const selected = [...drivers, ...constructors].filter(asset => ids.includes(asset.id));
  const budget = useTeamBudget(selected.reduce((sum, asset) => sum + asset.priceTenths, 0));
  const example = ids.length === 0 ? exampleTeam(drivers, constructors, budget.tenths) : null;
  function fillExample() {
    if (!example) return;
    if (!name.trim()) setName("我的练习阵容");
    setDriverIds(example.drivers);
    setConstructorIds(example.constructors);
  }
  function toggleAsset({ kind, id }: AssetItem) {
    if (kind === "driver") setDriverIds(toggle(driverIds, id));
    else setConstructorIds(toggle(constructorIds, id));
  }
  function clear() { setDriverIds([]); setConstructorIds([]); }
  const save = () => createTeam.mutate(
    { name: name.trim(), assetIds: ids, budgetTenths: budget.tenths },
    { onSuccess: () => { setName(""); clear(); budget.setValue("100.0"); } },
  );
  return { name, setName, budget, example, fillExample, clear, toggleAsset, selected, driverIds, constructorIds,
    save, pending: createTeam.isPending, error: createTeam.error };
}

type Draft = ReturnType<typeof useDraft>;
type Tab = "drivers" | "constructors" | "selected";

export function TeamBuilder({ drivers, constructors }: { drivers: AssetItem[]; constructors: AssetItem[] }) {
  const draft = useDraft(drivers, constructors);
  const [tab, setTab] = useState<Tab>("drivers");
  const builder = useRef<HTMLElement>(null);
  function switchTab(next: Tab) {
    if (tab === next) return;
    if (builder.current && builder.current.getBoundingClientRect().top < 0) {
      builder.current.scrollIntoView({ block: "start" });
    }
    setTab(next);
  }
  return (
    <section ref={builder} className="team-builder" aria-label="新建阵容" data-tab={tab}>
      <BuilderHeader draft={draft} />
      <div className="roster-tabs" role="group" aria-label="选择名单">
        <button aria-pressed={tab === "drivers"} onClick={() => switchTab("drivers")}>车手 {draft.driverIds.length}/5</button>
        <button aria-pressed={tab === "constructors"} onClick={() => switchTab("constructors")}>车队 {draft.constructorIds.length}/2</button>
        <button aria-pressed={tab === "selected"} onClick={() => switchTab("selected")}>已选 {draft.selected.length}</button>
      </div>
      <div className="pools">
        <AssetPicker title="车手" assets={drivers} selected={draft.driverIds} maximum={5} onToggle={draft.toggleAsset} />
        <AssetPicker title="车队" assets={constructors} selected={draft.constructorIds} maximum={2} onToggle={draft.toggleAsset} />
      </div>
      <div className="draft-summary">
        <ChosenRoster draft={draft} />
        <SaveDraft draft={draft} />
      </div>
    </section>
  );
}

function BuilderHeader({ draft }: { draft: Draft }) {
  return <div className="team-form">
    <div className="example-fill">
      <h2>新建阵容</h2>
      {draft.example && <button type="button" className="start-link" onClick={draft.fillExample}>填入示例阵容</button>}
      <span>{draft.example ? "可修改，不会自动保存。" :
        draft.selected.length ? "点已选车手或车队可移除。" : "手动选人，或提高预算后再试示例。"}</span>
    </div>
    <label className="field"><span>阵容名称</span><input aria-label="阵容名称" value={draft.name}
      onChange={event => draft.setName(event.target.value)} placeholder="例如：匈牙利阵容" /></label>
    <TeamBudget budget={draft.budget} label="新建阵容总预算（M）" showBalance={false} />
  </div>;
}

function ChosenRoster({ draft }: { draft: Draft }) {
  return <div className="chosen-roster" role="group" aria-label="已选名单">
    <div><h3>已选名单</h3>
      {draft.selected.length > 0 && <button type="button" onClick={draft.clear}>清空选择</button>}
    </div>
    {(["driver", "constructor"] as const).map(kind => {
      const seats = draft.selected.filter(x => x.kind === kind);
      const max = kind === "driver" ? 5 : 2;
      const title = kind === "driver" ? "车手" : "车队";
      return <section key={kind}>
        <h4>{title} {seats.length}/{max}</h4>
        {seats.map(x => <button key={x.id} type="button" aria-label={`移除 ${x.name}`} onClick={() => draft.toggleAsset(x)}>
          <TeamStripe team={x.teamName} />{x.name}<span>{(x.priceTenths / 10).toFixed(1)}M　×</span>
        </button>)}
        {seats.length < max && <p>还需选择 {max - seats.length} {kind === "driver" ? "位车手" : "支车队"}</p>}
      </section>;
    })}
  </div>;
}

function SaveDraft({ draft }: { draft: Draft }) {
  const { budget, driverIds, constructorIds, name, error, pending } = draft;
  const ready = driverIds.length === 5 && constructorIds.length === 2 && budget.valid && name.trim();
  const hint = !budget.valid ? "请核对预算" : driverIds.length < 5 || constructorIds.length < 2
    ? `车手 ${driverIds.length}/5 · 车队 ${constructorIds.length}/2`
    : !name.trim() ? "请填写阵容名称" : "已配齐，保存后可编辑策略";
  return <div className="save-draft">
    <div id="save-hint" aria-live="polite">
      <BudgetBalance budget={budget} />
      <small>{hint}</small>
      {error && <small role="alert" className="negative">{error.message}</small>}
    </div>
    <button type="button" className="primary-button" onClick={draft.save} aria-describedby="save-hint"
      disabled={pending || !ready}>{pending ? "保存中…" : "保存阵容"}</button>
  </div>;
}

function AssetPicker({ title, assets, selected, maximum, onToggle }: {
  title: string; assets: AssetItem[]; selected: number[]; maximum: number; onToggle: (asset: AssetItem) => void;
}) {
  return <fieldset className="asset-picker">
    <legend>{title} · {selected.length}/{maximum}</legend>
    <div>{assets.map(asset => {
      const checked = selected.includes(asset.id);
      return <label key={asset.id} className={checked ? "selected" : ""}>
        <input aria-label={asset.name} type="checkbox" checked={checked}
          disabled={!checked && selected.length >= maximum} onChange={() => onToggle(asset)} />
        <TeamStripe team={asset.teamName} />
        <span>{asset.name}</span><small>{(asset.priceTenths / 10).toFixed(1)}M</small>
      </label>;
    })}</div>
  </fieldset>;
}

function toggle(values: number[], id: number) {
  return values.includes(id) ? values.filter((value) => value !== id) : [...values, id];
}

// Keep all seven seats affordable. This is a practice roster, not a forecast.
function exampleTeam(drivers: AssetItem[], constructors: AssetItem[], budget: number) {
  const cheapest = (items: AssetItem[], count: number) =>
    [...items].sort((a, b) => a.priceTenths - b.priceTenths).slice(0, count);
  const lineup = [...cheapest(drivers, 5), ...cheapest(constructors, 2)];
  let cash = budget - lineup.reduce((total, item) => total + item.priceTenths, 0);
  if (lineup.length !== 7 || !Number.isInteger(cash) || cash < 0 || budget > 2000) return null;
  for (const slot of [0, 5, 1, 6, 2, 3, 4]) {
    const current = lineup[slot];
    const pool = slot < 5 ? drivers : constructors;
    const better = pool.filter(x => !lineup.includes(x) && x.priceTenths <= cash + current.priceTenths)
      .reduce((best, x) => x.seasonPoints > best.seasonPoints ? x : best, current);
    cash += current.priceTenths - better.priceTenths;
    lineup[slot] = better;
  }
  return { drivers: lineup.slice(0, 5).map(x => x.id), constructors: lineup.slice(5).map(x => x.id) };
}

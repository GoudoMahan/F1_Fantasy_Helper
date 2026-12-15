import { useState } from "react";
import { useCreatePersonalTeam } from "../api/queries";
import type { AssetItem } from "../api/types";
import { TeamBudget, useTeamBudget } from "./TeamBudget";

export function TeamBuilder({ drivers, constructors }: { drivers: AssetItem[]; constructors: AssetItem[] }) {
  const createTeam = useCreatePersonalTeam();
  const [name, setName] = useState("");
  const [driverIds, setDriverIds] = useState<number[]>([]);
  const [constructorIds, setConstructorIds] = useState<number[]>([]);
  const assets = [...drivers, ...constructors];
  const ids = [...driverIds, ...constructorIds];
  const cost = totalCost(assets, ids);
  const budget = useTeamBudget(cost);
  const example = ids.length === 0 ? exampleTeam(drivers, constructors, budget.tenths) : null;
  function fillExample() {
    if (!example) return;
    if (!name.trim()) setName("我的练习阵容");
    setDriverIds(example.drivers);
    setConstructorIds(example.constructors);
  }
  const valid = name.trim() && driverIds.length === 5 && constructorIds.length === 2 && budget.valid;
  const save = () => createTeam.mutate(
    { name: name.trim(), assetIds: ids, budgetTenths: budget.tenths },
    { onSuccess: () => { setName(""); setDriverIds([]); setConstructorIds([]); budget.setValue("100.0"); } },
  );
  return (
    <section className="team-builder panel">
      <div className="panel__heading"><div><span>5 位车手 + 2 支车队</span><h2>新建阵容</h2></div><strong className={budget.valid ? "" : "negative"}>已选 {(cost / 10).toFixed(1)}M</strong></div>
      <div className="team-form">
        <div className="example-fill">
          {example && <button type="button" className="start-link" onClick={fillExample}>填入示例阵容</button>}
          <span>{example ? "先试一套预算内的组合，可以修改，不会自动保存。" :
            ids.length ? "点已选名字移除，再选同类替补。" : "请选择车手和车队，或提高预算后再试示例。"}</span>
        </div>
        <TeamBudget budget={budget} label="新建阵容总预算（M）" />
        <label className="field"><span>阵容名称</span><input aria-label="阵容名称" value={name} onChange={(event) => setName(event.target.value)} placeholder="例如：匈牙利阵容" /></label>
        {ids.length > 0 && <div className="chosen-roster" role="group" aria-label="已选名单">
          {assets.filter(x => ids.includes(x.id)).map(x => <button key={x.id} type="button"
            aria-label={`移除 ${x.name}`} onClick={() => x.kind === "driver"
              ? setDriverIds(toggle(driverIds, x.id)) : setConstructorIds(toggle(constructorIds, x.id))}>
            {x.name} <span aria-hidden="true">×</span>
          </button>)}
          <button type="button" onClick={() => { setDriverIds([]); setConstructorIds([]); }}>清空选择</button>
        </div>}
        <AssetPicker title="车手" assets={drivers} selected={driverIds} maximum={5} onChange={setDriverIds} />
        <AssetPicker title="车队" assets={constructors} selected={constructorIds} maximum={2} onChange={setConstructorIds} />
        <p className="team-hint" id="save-hint" aria-live="polite">
          {valid ? "阵容已配齐。保存后，在下方查看预算模拟和增强卡复盘。" :
            [!name.trim() && "请填写阵容名称", driverIds.length < 5 && `还需选择 ${5 - driverIds.length} 位车手`,
              constructorIds.length < 2 && `还需选择 ${2 - constructorIds.length} 支车队`,
              !budget.valid && "请核对预算"].filter(Boolean).join("，")}
        </p>
        <button className="primary-button" onClick={save} aria-describedby="save-hint" disabled={createTeam.isPending || !valid}>保存阵容</button>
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

function toggle(values: number[], id: number) {
  return values.includes(id) ? values.filter((value) => value !== id) : [...values, id];
}

function totalCost(assets: AssetItem[], ids: number[]) {
  return assets.filter((asset) => ids.includes(asset.id)).reduce((sum, asset) => sum + asset.priceTenths, 0);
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

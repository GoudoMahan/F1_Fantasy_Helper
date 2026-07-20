import { useRules } from "../api/queries";
import { LoadState } from "../components/LoadState";

export function RulesPage() {
  const rules = useRules();
  if (rules.isLoading || rules.error) {
    return <LoadState loading={rules.isLoading} error={rules.error as Error | null} />;
  }
  if (!rules.data) return <LoadState loading={false} error={null} empty />;
  const data = rules.data;
  return (
    <div className="page rules-page">
      <header className="page-header"><p className="kicker">RULEBOOK · {data.version}</p><h1>2026 游戏规则</h1><p>规则按赛季与版本保存，计算过程可追溯。</p></header>
      <section className="rules-grid">
        <RuleCard number="01" title="阵容与预算">
          <RuleValue label="车手" value={`${data.team.driverCount} 位`} />
          <RuleValue label="车队" value={`${data.team.constructorCount} 支`} />
          <RuleValue label="预算" value={`${(data.team.budgetTenths / 10).toFixed(1)}M`} />
        </RuleCard>
        <RuleCard number="02" title="转会">
          <RuleValue label="每轮免费" value={`${data.transfers.freePerRound} 次`} />
          <RuleValue label="最多结转" value={`${data.transfers.maximumCarryover} 次`} />
          <RuleValue label="额外转会" value={`${data.transfers.extraTransferPenalty} PTS`} />
        </RuleCard>
        <RuleCard number="03" title="价格机制">
          <RuleValue label="最低价格" value={`${(data.pricing.minimumTenths / 10).toFixed(1)}M`} />
          <RuleValue label="最高价格" value={`${(data.pricing.maximumTenths / 10).toFixed(1)}M`} />
          <RuleValue label="滚动窗口" value={`${data.pricing.rollingRounds} 轮`} />
        </RuleCard>
        <RuleCard number="04" title="排位赛积分">
          {Object.entries(data.qualifying.resultPoints).slice(0, 5).map(([position, points]) => <RuleValue key={position} label={`P${position}`} value={`${points} PTS`} />)}
          <RuleValue label="未分类" value={`${data.qualifying.unclassifiedPoints} PTS`} />
        </RuleCard>
      </section>
      <section className="chips-panel panel"><div><span className="kicker">CHIPS</span><h2>赛季增强卡</h2></div><div className="chip-list">{data.chips.map((chip) => <span key={chip}>{chip.replaceAll("_", " ")}</span>)}</div></section>
      <p className="source-note">规则来源：<a href={data.source.url} target="_blank" rel="noreferrer">F1 Fantasy 官方规则</a> · 获取日期 {data.source.retrievedOn}</p>
    </div>
  );
}

function RuleCard({ number, title, children }: { number: string; title: string; children: React.ReactNode }) {
  return <article className="rule-card"><span>{number}</span><h2>{title}</h2><dl>{children}</dl></article>;
}

function RuleValue({ label, value }: { label: string; value: string }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

import type { SourceStatus } from "../api/types";

interface DataFreshnessProps {
  source: SourceStatus | null;
}

export function DataFreshness({ source }: DataFreshnessProps) {
  if (source === null) {
    return <div className="freshness freshness--empty">暂无来源信息</div>;
  }
  const fetched = new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(source.fetchedAt));
  return (
    <div className={`freshness ${source.isStale ? "freshness--stale" : ""}`}>
      <span className="freshness__signal" aria-hidden="true" />
      <div>
        <strong>{source.isStale ? "数据已过期" : "官方数据已校验"}</strong>
        <span>更新于 {fetched}</span>
      </div>
    </div>
  );
}

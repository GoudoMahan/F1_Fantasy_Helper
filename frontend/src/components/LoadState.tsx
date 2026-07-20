interface LoadStateProps {
  loading: boolean;
  error: Error | null;
  empty?: boolean;
}

export function LoadState({ loading, error, empty = false }: LoadStateProps) {
  if (loading) return <div className="load-state">正在读取本地数据…</div>;
  if (error) return <div className="load-state load-state--error">{error.message}</div>;
  if (empty) return <div className="load-state">暂无可显示的数据</div>;
  return null;
}

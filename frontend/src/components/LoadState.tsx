interface LoadStateProps {
  loading: boolean;
  error: Error | null;
  empty?: boolean;
}

export function LoadState({ loading, error, empty = false }: LoadStateProps) {
  if (loading) return <div className="load-state" role="status" aria-live="polite" aria-busy="true">正在读取本地数据…</div>;
  if (error) return <div className="load-state load-state--error" role="alert">{error.message}</div>;
  if (empty) return <div className="load-state" role="status">暂无可显示的数据</div>;
  return null;
}

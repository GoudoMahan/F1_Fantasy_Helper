export function formatSelection(percent: number | null): string {
  return percent === null ? "未知" : `${percent}%`;
}

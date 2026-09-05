export function formatUtc(value: string): string {
  const normalized = hasTimezone(value) ? value : `${value.replace(" ", "T")}Z`;
  const timestamp = new Date(normalized);
  if (Number.isNaN(timestamp.getTime())) return `${value} UTC`;
  return `${timestamp.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}

function hasTimezone(value: string): boolean {
  return /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value);
}

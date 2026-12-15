const colours: Record<string, string> = {
  Mercedes: "#32d6bf", Ferrari: "#ff414e", McLaren: "#ff8b21",
  "Red Bull Racing": "#5086ff", "Racing Bulls": "#b0c4ff", Alpine: "#f69acb",
  Williams: "#42bdfa", Audi: "#ef663d", Cadillac: "#c0c3be",
  "Haas F1 Team": "#f3f5ff", "Aston Martin": "#1aa18c",
};

export function TeamStripe({ team }: { team: string }) {
  return <i aria-hidden="true" className="team-stripe" style={{ backgroundColor: colours[team] ?? "var(--muted)" }} />;
}

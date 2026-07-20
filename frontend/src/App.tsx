import "./styles.css";

export function App() {
  return (
    <main className="app-shell">
      <div className="sector-rail" aria-hidden="true">
        <span className="sector sector--blue" />
        <span className="sector sector--amber" />
        <span className="sector sector--ice" />
      </div>
      <section className="hero" aria-labelledby="app-title">
        <p className="eyebrow">2026 season · Local analysis</p>
        <h1 id="app-title">F1 Fantasy Helper</h1>
        <p className="hero__summary">把每一站的积分、价格与阵容取舍放进同一条分析线。</p>
      </section>
    </main>
  );
}


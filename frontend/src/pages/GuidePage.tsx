import { useState } from "react";
import { Link } from "react-router-dom";
import { DecisionReplay } from "../components/DecisionReplay";

const lessons = [
  { round: 6, title: "摩纳哥站 · 免费换人", note: "两笔转会都免费，双倍车手也没变。原阵拿到 242 分，换人后只有 199 分。免费只是免扣分，不保证多得分。" },
  { round: 3, title: "日本站 · 付费转会", note: "换了四项，超出两次免费额度，扣了 20 分。系统阵容最后拿到 248 分，比不换人多 113 分。表里的净分已经扣过一次，不要再减。" },
  { round: 14, title: "西班牙站 · 只改双倍", note: "不换人，只把双倍从 Alonso 改给 Lawson，净分从 136 变为 148。再看系统换人后的 190 分，就能分清两种调整的效果。" },
];

export function GuidePage() {
  const [round, setRound] = useState(6);
  const lesson = lessons.find(item => item.round === round);
  return <div className="page guide-page">
    <header className="page-header">
      <p className="kicker">2026 赛季 · 历史模拟</p>
      <h1>换人到底值不值？</h1>
      <p>每站用 5 位车手和 2 支车队得分，选 1 位车手拿双倍。初始预算 100M，M 表示百万。目标是整个赛季的净分更高。</p>
    </header>
    <div className="lesson-switch" role="group" aria-label="换人示例">
      {lessons.map(item => <button key={item.round} type="button" aria-pressed={round === item.round}
        onClick={() => setRound(item.round)}>{item.title}</button>)}
    </div>
    <p className="lesson-note" aria-live="polite"><strong>先看实际净分。</strong>
      {lesson?.note ?? "比较原阵与系统阵容。缺席或价格断档时没有可比结果，可切换到上面的三个示例。"}
    </p>
    <DecisionReplay roundNumber={round} onSelect={setRound} guided />
    <section className="guide-next">
      <h2>轮到你来组队</h2>
      <p>点「填入示例阵容」，取消勾选一个人，再选替补。确认预算后点「保存阵容」，就能模拟预算和复盘增强卡（Chip）。</p>
      <Link className="start-link" to="/my-teams">试组自己的阵容 →</Link>
      <Link to="/rules">查看游戏规则</Link>
    </section>
  </div>;
}

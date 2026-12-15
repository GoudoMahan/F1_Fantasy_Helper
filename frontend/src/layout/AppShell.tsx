import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { isDemo } from "../demo";

const navigation = [
  ["/", "总览", "总览"],
  ["/assets", "车手与车队", "资产"],
  ["/compare", "对比", "对比"],
  ["/data", "数据中心", "数据"],
  ["/forecast", isDemo ? "预测复盘" : "预测", isDemo ? "复盘" : "预测"],
  ["/my-teams", "我的阵容", "阵容"],
  ["/rules", "规则", "规则"],
];

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink className="brand" to="/" aria-label="F1 Fantasy Helper 首页">
          <span className="brand__mark">F1</span>
          <span>
            <strong>Fantasy</strong>
            <small>Helper</small>
          </span>
        </NavLink>
        <nav aria-label="主导航">
          {navigation.map(([path, label, compactLabel], index) => (
            <NavLink key={path} to={path} end={path === "/"}>
              <span className="nav-index">{String(index + 1).padStart(2, "0")}</span>
              <span className="nav-label">{label}</span>
              <span className="nav-label nav-label--compact">{compactLabel}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar__foot">
          <span className="status-dot" /> {isDemo ? "2026 · 全季演示" : "本地运行"}
        </div>
      </aside>
      <main className="workspace">{children}</main>
    </div>
  );
}

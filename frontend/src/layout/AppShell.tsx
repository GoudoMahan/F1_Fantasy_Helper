import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

const navigation = [
  ["/", "总览"],
  ["/assets", "车手与车队"],
  ["/compare", "对比"],
  ["/forecast", "预测"],
  ["/my-teams", "我的阵容"],
  ["/rules", "规则"],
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
          {navigation.map(([path, label], index) => (
            <NavLink key={path} to={path} end={path === "/"}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar__foot">
          <span className="status-dot" /> 本地运行
        </div>
      </aside>
      <main className="workspace">{children}</main>
    </div>
  );
}

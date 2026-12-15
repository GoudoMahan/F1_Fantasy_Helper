import { useEffect, useRef, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { isDemo } from "../demo";

const navigation = [
  ["/", "首页", "首页"],
  ["/guide", "新手入门", "入门"],
  ["/forecast", isDemo ? "预测复盘" : "预测", isDemo ? "复盘" : "预测"],
  ["/my-teams", "我的阵容", "阵容"],
  ["/assets", "车手与车队", "车手"],
  ["/compare", "车手对比", "对比"],
  ["/rules", "游戏规则", "规则"],
  ["/data", "数据中心", "数据"],
];

export function AppShell({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  useEffect(() => {
    main.current?.focus({ preventScroll: true });
    main.current?.scrollIntoView?.({ block: "start" });
  }, [pathname]);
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
            <NavLink key={path} to={path} end={path === "/"} aria-label={label}>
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
      <main ref={main} tabIndex={-1} className="workspace">{children}</main>
    </div>
  );
}

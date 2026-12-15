import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { isDemo } from "../demo";

const navigation = [
  ["/", "首页", "首页"],
  ["/guide", "新手入门", "入门"],
  ["/forecast", isDemo ? "预测复盘" : "预测", isDemo ? "复盘" : "预测"],
  ["/my-teams", "我的阵容", "阵容"],
  ["/assets", "车手与车队", "车手车队"],
  ["/compare", "车手对比", "对比"],
  ["/rules", "游戏规则", "规则"],
  ["/data", "数据中心", "数据"],
];

const mainPaths = new Set(["/", "/forecast", "/my-teams", "/assets"]);
const extraLinks = navigation.filter(([path]) => !mainPaths.has(path));

function MoreMenu({ pathname }: { pathname: string }) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const current = extraLinks.some(([path]) => path === pathname);
  return (
    <div className="nav-more" onBlur={e => {
      if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
    }} onKeyDown={e => {
      if (e.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    }}>
      <button ref={trigger} type="button" aria-expanded={open} aria-controls="extra-links"
        className={current ? "active" : ""} onClick={() => setOpen(!open)}>更多</button>
      <div id="extra-links" hidden={!open}>
        {extraLinks.map(([path, label]) => (
          <NavLink key={path} to={path} onClick={() => setOpen(false)}>{label}</NavLink>
        ))}
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  useEffect(() => {
    main.current?.focus({ preventScroll: true });
    main.current?.scrollIntoView?.({ block: "start" });
  }, [pathname]);
  return (
    <div className="app-shell">
      <header className="masthead">
        <div className="masthead__inner">
          <NavLink className="brand" to="/" aria-label="F1 Fantasy Helper 首页">
            <svg aria-hidden="true" viewBox="0 0 32 28" width="32" height="28">
              <path fill="currentColor" d="M0 24 11 4h8L8 24zm12 0L23 4h8L20 24z" />
            </svg>
            <strong>F1 Fantasy</strong> Helper
          </NavLink>
          <nav aria-label="主导航">
            {navigation.map(([path, label, compactLabel]) => (
              <NavLink key={path} to={path} end={path === "/"} aria-label={label}
                className={mainPaths.has(path) ? undefined : "desktop-only"}>
                <span className="nav-label">{label}</span>
                <span className="nav-label nav-label--compact">{compactLabel}</span>
              </NavLink>
            ))}
            <MoreMenu key={pathname} pathname={pathname} />
          </nav>
          <div className="run-mode">
            <span className="status-dot" /> {isDemo ? "2026 赛季演示" : "本地运行"}
          </div>
        </div>
      </header>
      <main ref={main} tabIndex={-1} className="workspace">{children}</main>
    </div>
  );
}

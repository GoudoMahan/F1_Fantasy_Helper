import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { BrowserRouter, HashRouter, Route, Routes } from "react-router-dom";
import { isDemo } from "./demo";

import { AppShell } from "./layout/AppShell";
import { AssetsPage } from "./pages/AssetsPage";
import { ComparisonPage } from "./pages/ComparisonPage";
import { DataCenterPage } from "./pages/DataCenterPage";
import { ForecastPage } from "./pages/ForecastPage";
import { GuidePage } from "./pages/GuidePage";
import { MyTeamsPage } from "./pages/MyTeamsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RulesPage } from "./pages/RulesPage";
import "./styles.css";

const AssetDetailPage = lazy(() =>
  import("./pages/AssetDetailPage").then((module) => ({ default: module.AssetDetailPage })),
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 30_000, retry: isDemo ? false : 1 },
  },
});

const Router = isDemo ? HashRouter : BrowserRouter;

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Router>
        <AppShell>
          <Suspense fallback={<div className="load-state">正在加载页面…</div>}>
            <Routes>
              <Route path="/" element={<OverviewPage />} />
              <Route path="/guide" element={<GuidePage />} />
              <Route path="/assets" element={<AssetsPage />} />
              <Route path="/assets/:assetId" element={<AssetDetailPage />} />
              <Route path="/compare" element={<ComparisonPage />} />
              <Route path="/data" element={<DataCenterPage />} />
              <Route path="/forecast" element={<ForecastPage />} />
              <Route path="/my-teams" element={<MyTeamsPage />} />
              <Route path="/rules" element={<RulesPage />} />
            </Routes>
          </Suspense>
        </AppShell>
      </Router>
    </QueryClientProvider>
  );
}

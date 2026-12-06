import { MotionConfig } from 'framer-motion';
import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './layouts/AppLayout';
import { LandingPage } from './pages/LandingPage';

const AppOverviewPage = lazy(() =>
  import('./pages/app/AppOverviewPage').then((m) => ({ default: m.AppOverviewPage })),
);
const RepositoriesPage = lazy(() =>
  import('./pages/app/RepositoriesPage').then((m) => ({ default: m.RepositoriesPage })),
);
const CommitIntelligencePage = lazy(() =>
  import('./pages/app/CommitIntelligencePage').then((m) => ({
    default: m.CommitIntelligencePage,
  })),
);
const FileRiskExplorerPage = lazy(() =>
  import('./pages/app/FileRiskExplorerPage').then((m) => ({
    default: m.FileRiskExplorerPage,
  })),
);
const DependencyGraphPage = lazy(() =>
  import('./pages/app/DependencyGraphPage').then((m) => ({
    default: m.DependencyGraphPage,
  })),
);
const ModelInsightsPage = lazy(() =>
  import('./pages/app/ModelInsightsPage').then((m) => ({
    default: m.ModelInsightsPage,
  })),
);
const AnalysisHistoryPage = lazy(() =>
  import('./pages/app/AnalysisHistoryPage').then((m) => ({
    default: m.AnalysisHistoryPage,
  })),
);
const SettingsPage = lazy(() =>
  import('./pages/app/SettingsPage').then((m) => ({ default: m.SettingsPage })),
);

function WorkspaceRouteFallback() {
  return (
    <div className="border border-[#D8D4C8] bg-[#F3F1E8] p-8 font-[var(--font-mono-label)] text-[11.5px] tracking-[0.14em] text-[#77766F] uppercase">
      Loading workspace module...
    </div>
  );
}

export function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />

          <Route path="/app" element={<AppLayout />}>
            <Route
              index
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <AppOverviewPage />
                </Suspense>
              }
            />
            <Route
              path="repositories"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <RepositoriesPage />
                </Suspense>
              }
            />
            <Route
              path="commits"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <CommitIntelligencePage />
                </Suspense>
              }
            />
            <Route
              path="files"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <FileRiskExplorerPage />
                </Suspense>
              }
            />
            <Route
              path="dependencies"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <DependencyGraphPage />
                </Suspense>
              }
            />
            <Route
              path="model-insights"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <ModelInsightsPage />
                </Suspense>
              }
            />
            <Route
              path="history"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <AnalysisHistoryPage />
                </Suspense>
              }
            />
            <Route
              path="settings"
              element={
                <Suspense fallback={<WorkspaceRouteFallback />}>
                  <SettingsPage />
                </Suspense>
              }
            />
            <Route path="*" element={<Navigate to="/app" replace />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </MotionConfig>
  );
}

export default App;

import { MotionConfig } from 'framer-motion';
import { Component, lazy, Suspense, type ErrorInfo, type ReactNode } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ErrorState } from './components/app/ErrorState';
import { LoadingState } from './components/app/LoadingState';
import { AppLayout } from './layouts/AppLayout';
import { AuthProvider } from './contexts/AuthContext';
import { ProtectedRoute } from './components/app/ProtectedRoute';

const LandingPage = lazy(() =>
  import('./pages/LandingPage').then((m) => ({ default: m.LandingPage })),
);
const NotFoundPage = lazy(() =>
  import('./pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage })),
);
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
const LoginPage = lazy(() =>
  import('./pages/LoginPage').then((m) => ({ default: m.LoginPage })),
);

class RouteErrorBoundary extends Component<
  { children: ReactNode },
  { hasError: boolean }
> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // Client-side boundary prevents blank page on unexpected view failure
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="mx-auto max-w-2xl p-6 sm:p-10">
          <ErrorState
            onRetry={() => this.setState({ hasError: false })}
          />
        </div>
      );
    }
    return this.props.children;
  }
}

export function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <AuthProvider>
          <RouteErrorBoundary>
          <Suspense
            fallback={
              <div className="mx-auto max-w-[1200px] p-6 sm:p-10">
                <LoadingState label="Loading CodeChange Intelligence..." />
              </div>
            }
          >
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />

              <Route element={<ProtectedRoute />}>
                <Route path="/app" element={<AppLayout />}>
                  <Route index element={<AppOverviewPage />} />
                  <Route path="repositories" element={<RepositoriesPage />} />
                  <Route path="commits" element={<CommitIntelligencePage />} />
                  <Route path="files" element={<FileRiskExplorerPage />} />
                  <Route path="dependencies" element={<DependencyGraphPage />} />
                  <Route path="model-insights" element={<ModelInsightsPage />} />
                  <Route path="history" element={<AnalysisHistoryPage />} />
                  <Route path="settings" element={<SettingsPage />} />
                  <Route path="*" element={<NotFoundPage />} />
                </Route>
              </Route>

              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </Suspense>
          </RouteErrorBoundary>
        </AuthProvider>
      </BrowserRouter>
    </MotionConfig>
  );
}

export default App;

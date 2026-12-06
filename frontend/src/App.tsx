import { MotionConfig } from 'framer-motion';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './layouts/AppLayout';
import { LandingPage } from './pages/LandingPage';
import { AnalysisHistoryPage } from './pages/app/AnalysisHistoryPage';
import { AppOverviewPage } from './pages/app/AppOverviewPage';
import { CommitIntelligencePage } from './pages/app/CommitIntelligencePage';
import { DependencyGraphPage } from './pages/app/DependencyGraphPage';
import { FileRiskExplorerPage } from './pages/app/FileRiskExplorerPage';
import { ModelInsightsPage } from './pages/app/ModelInsightsPage';
import { RepositoriesPage } from './pages/app/RepositoriesPage';
import { SettingsPage } from './pages/app/SettingsPage';

export function App() {
  return (
    <MotionConfig reducedMotion="user">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />

          <Route path="/app" element={<AppLayout />}>
            <Route index element={<AppOverviewPage />} />
            <Route path="repositories" element={<RepositoriesPage />} />
            <Route path="commits" element={<CommitIntelligencePage />} />
            <Route path="files" element={<FileRiskExplorerPage />} />
            <Route path="dependencies" element={<DependencyGraphPage />} />
            <Route path="model-insights" element={<ModelInsightsPage />} />
            <Route path="history" element={<AnalysisHistoryPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/app" replace />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </MotionConfig>
  );
}

export default App;

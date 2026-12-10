import { AlertCircle, Bell, RefreshCw, RotateCcw, Shield, SlidersHorizontal, User } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { BackendStatusNotice } from '../../components/app/BackendStatusNotice';
import { ConfirmationDialog } from '../../components/app/ConfirmationDialog';
import { FeedbackBanner } from '../../components/app/FeedbackBanner';
import { PageHeader } from '../../components/app/PageHeader';
import { EditorialButton } from '../../components/common/EditorialButton';
import { APP_ROUTE_META } from '../../data/appShellData';
import { useWorkspaceContext } from '../../layouts/workspaceContext';
import { formatApiError } from '../../services/apiClient';
import { fetchHealth, fetchStatus } from '../../services/healthService';
import type { HealthResponse, StatusResponse } from '../../types/api';

interface LocalWorkspacePrefs {
  defaultRange: '7d' | '30d' | '90d';
  highRiskThreshold: number;
  highlightCriticalPaths: boolean;
  digestHighRiskAlerts: boolean;
  digestWeeklySummary: boolean;
}

const DEFAULT_PREFS: LocalWorkspacePrefs = {
  defaultRange: '30d',
  highRiskThreshold: 70,
  highlightCriticalPaths: true,
  digestHighRiskAlerts: true,
  digestWeeklySummary: false,
};

const STORAGE_KEY = 'cc_demo_preferences_v1';

function loadSavedPrefs(): LocalWorkspacePrefs {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_PREFS;
    const parsed = JSON.parse(raw) as Partial<LocalWorkspacePrefs>;
    return { ...DEFAULT_PREFS, ...parsed };
  } catch {
    return DEFAULT_PREFS;
  }
}

export function SettingsPage() {
  const { selectedRepo, setSelectedRepo, backendRepositories } =
    useWorkspaceContext();
  const meta = APP_ROUTE_META['/app/settings'];

  const [prefs, setPrefs] = useState<LocalWorkspacePrefs>(loadSavedPrefs);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [backendStatus, setBackendStatus] = useState<StatusResponse | null>(null);
  const [connLoading, setConnLoading] = useState(true);
  const [connError, setConnError] = useState<unknown>(null);

  const checkBackendConnection = useCallback(async () => {
    setConnLoading(true);
    setConnError(null);
    try {
      const [h, s] = await Promise.all([fetchHealth(), fetchStatus()]);
      setHealth(h);
      setBackendStatus(s);
    } catch (err) {
      setConnError(err);
    } finally {
      setConnLoading(false);
    }
  }, []);

  // Intentional async backend connection check on mount.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    void checkBackendConnection();
  }, [checkBackendConnection]);

  const handleSave = () => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
      setFeedback(
        'Local browser demo preferences saved. No server account or backend database was modified.',
      );
    } catch {
      setFeedback('Preferences updated for the current browser session.');
    }
  };

  const handleConfirmReset = () => {
    setPrefs(DEFAULT_PREFS);
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore storage access issues
    }
    setConfirmResetOpen(false);
    setFeedback('Demo preferences restored to default baseline values.');
  };

  return (
    <div className="space-y-8">
      <PageHeader
        index={meta.sectionIndex}
        label={meta.sectionLabel}
        title={meta.title}
        description={meta.description}
        badge={
          <button
            type="button"
            onClick={() => void checkBackendConnection()}
            disabled={connLoading}
            className="inline-flex cursor-pointer items-center gap-2 border border-[#D8D4C8] bg-[#EAE7DC]/75 px-3 py-1.5 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.14em] text-[#191A17] uppercase hover:border-[#C65E3D]"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-[#C65E3D] ${connLoading ? 'animate-spin' : ''}`} />
            <span>{connLoading ? 'Checking...' : 'Check API'}</span>
          </button>
        }
      />

      <BackendStatusNotice
        connected={!connError && Boolean(health)}
        label={connError ? formatApiError(connError).title : 'FastAPI Backend Connected'}
        detail={
          connError
            ? formatApiError(connError).message
            : `${health?.app_name ?? 'API'} v${health?.version ?? '0.1.0'} · Environment: ${health?.environment ?? 'dev'}`
        }
        rightBadge={health?.model_loaded ? 'Model Ready' : 'Model Offline'}
      />

      <FeedbackBanner message={feedback} onDismiss={() => setFeedback(null)} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Demo Profile + Workspace & Notification Preferences */}
        <div className="space-y-6 lg:col-span-7">
          {/* Demo Profile */}
          <section
            aria-label="Demo user profile"
            className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
          >
            <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
              <div className="flex items-center gap-2">
                <User className="h-4 w-4 text-[#C65E3D]" />
                <h2 className="font-[var(--font-serif)] text-2xl text-[#191A17]">
                  Demo Profile
                </h2>
              </div>
              <span className="border border-[#D8D4C8] bg-[#EAE7DC]/60 px-2 py-0.5 font-[var(--font-mono-label)] text-[9.5px] text-[#77766F] uppercase">
                No Auth Connected
              </span>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center border border-[#31322C] bg-[#1B1C19] font-[var(--font-mono-label)] text-sm font-medium text-[#F3F1E8]">
                EL
              </div>
              <div>
                <p className="text-[15px] font-medium text-[#191A17]">
                  Engineering Lead (Demo Session)
                </p>
                <p className="font-[var(--font-mono-label)] text-[11px] text-[#77766F]">
                  Role: Reviewer · Authentication &amp; GitHub SSO are not connected
                </p>
              </div>
            </div>
          </section>

          {/* Workspace Preferences */}
          <section
            aria-label="Workspace preferences"
            className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
          >
            <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="h-4 w-4 text-[#C65E3D]" />
                <h2 className="font-[var(--font-serif)] text-2xl text-[#191A17]">
                  Workspace Preferences
                </h2>
              </div>
              <span className="font-[var(--font-mono-label)] text-[10px] text-[#72947B] uppercase">
                Interactive (Local)
              </span>
            </div>

            <div className="mt-5 space-y-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="settings-active-repo"
                    className="block font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase"
                  >
                    Active Indexed Repository
                  </label>
                  <select
                    id="settings-active-repo"
                    value={selectedRepo.id}
                    onChange={(e) => {
                      const nextRepo = backendRepositories.find(
                        (r) => r.repository_id === e.target.value,
                      );
                      if (nextRepo) {
                        const parts = nextRepo.full_name.split('/');
                        setSelectedRepo({
                          ...selectedRepo,
                          id: nextRepo.repository_id,
                          owner: parts.length > 1 ? parts[0] : nextRepo.repository_id,
                          name: parts.length > 1 ? parts[1] : nextRepo.full_name,
                          branch: nextRepo.default_branch ?? 'main',
                        });
                      }
                    }}
                    className="mt-1.5 w-full cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/45 px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
                  >
                    {(backendRepositories.length > 0
                      ? backendRepositories.map((repo) => ({
                          id: repo.repository_id,
                          label: repo.full_name,
                        }))
                      : [{ id: selectedRepo.id, label: `${selectedRepo.owner}/${selectedRepo.name}` }]
                    ).map((repo) => (
                      <option key={repo.id} value={repo.id}>
                        {repo.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="settings-default-range"
                    className="block font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase"
                  >
                    Preferred Time Window
                  </label>
                  <select
                    id="settings-default-range"
                    value={prefs.defaultRange}
                    onChange={(e) =>
                      setPrefs((p) => ({
                        ...p,
                        defaultRange: e.target.value as '7d' | '30d' | '90d',
                      }))
                    }
                    className="mt-1.5 w-full cursor-pointer rounded-[2px] border border-[#D8D4C8] bg-[#EAE7DC]/45 px-3 py-2 font-[var(--font-mono-label)] text-[12px] text-[#191A17] focus:border-[#C65E3D] focus:outline-none"
                  >
                    <option value="7d">Last 7 days</option>
                    <option value="30d">Last 30 days</option>
                    <option value="90d">Last 90 days</option>
                  </select>
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="settings-threshold"
                    className="font-[var(--font-mono-label)] text-[10.5px] tracking-[0.12em] text-[#191A17] uppercase"
                  >
                    High-Risk Attention Threshold (Illustrative)
                  </label>
                  <span className="font-[var(--font-mono-label)] text-[12px] font-medium text-[#C65E3D]">
                    {prefs.highRiskThreshold}/100
                  </span>
                </div>
                <input
                  id="settings-threshold"
                  type="range"
                  min={50}
                  max={90}
                  step={5}
                  value={prefs.highRiskThreshold}
                  onChange={(e) =>
                    setPrefs((p) => ({
                      ...p,
                      highRiskThreshold: Number(e.target.value),
                    }))
                  }
                  className="mt-2 w-full accent-[#C65E3D]"
                />
                <div className="mt-1 flex justify-between font-[var(--font-mono-label)] text-[9.5px] text-[#77766F]">
                  <span>50 (Sensitive)</span>
                  <span>70 (Standard)</span>
                  <span>90 (Strict)</span>
                </div>
              </div>

              <label className="flex cursor-pointer items-start gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3.5">
                <input
                  type="checkbox"
                  checked={prefs.highlightCriticalPaths}
                  onChange={(e) =>
                    setPrefs((p) => ({
                      ...p,
                      highlightCriticalPaths: e.target.checked,
                    }))
                  }
                  className="mt-0.5 h-4 w-4 accent-[#C65E3D]"
                />
                <div>
                  <span className="block text-[13.5px] font-medium text-[#191A17]">
                    Highlight critical dependency paths
                  </span>
                  <span className="block text-[12px] text-[#77766F]">
                    Emphasizes high-centrality edges in local demo workspace views.
                  </span>
                </div>
              </label>
            </div>
          </section>

          {/* Notification Preferences */}
          <section
            aria-label="Notification preferences"
            className="border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
          >
            <div className="flex items-center justify-between border-b border-[#D8D4C8] pb-3.5">
              <div className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-[#C65E3D]" />
                <h2 className="font-[var(--font-serif)] text-2xl text-[#191A17]">
                  Notification Preferences
                </h2>
              </div>
              <span className="font-[var(--font-mono-label)] text-[10px] text-[#77766F] uppercase">
                Local Simulation Only
              </span>
            </div>

            <div className="mt-4 space-y-3">
              <label className="flex cursor-pointer items-start gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3.5">
                <input
                  type="checkbox"
                  checked={prefs.digestHighRiskAlerts}
                  onChange={(e) =>
                    setPrefs((p) => ({
                      ...p,
                      digestHighRiskAlerts: e.target.checked,
                    }))
                  }
                  className="mt-0.5 h-4 w-4 accent-[#C65E3D]"
                />
                <div>
                  <span className="block text-[13.5px] font-medium text-[#191A17]">
                    Flag commits exceeding {prefs.highRiskThreshold}/100 in demo feed
                  </span>
                  <span className="block text-[12px] text-[#77766F]">
                    External Slack/email webhooks require future backend integration.
                  </span>
                </div>
              </label>

              <label className="flex cursor-pointer items-start gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/35 p-3.5">
                <input
                  type="checkbox"
                  checked={prefs.digestWeeklySummary}
                  onChange={(e) =>
                    setPrefs((p) => ({
                      ...p,
                      digestWeeklySummary: e.target.checked,
                    }))
                  }
                  className="mt-0.5 h-4 w-4 accent-[#C65E3D]"
                />
                <div>
                  <span className="block text-[13.5px] font-medium text-[#191A17]">
                    Weekly repository churn digest (preview preference)
                  </span>
                  <span className="block text-[12px] text-[#77766F]">
                    Stored locally in browser preferences; no automated emails are sent.
                  </span>
                </div>
              </label>
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#D8D4C8] pt-4">
              <button
                type="button"
                onClick={() => setConfirmResetOpen(true)}
                className="inline-flex cursor-pointer items-center gap-1.5 font-[var(--font-mono-label)] text-[11px] text-[#77766F] uppercase hover:text-[#191A17]"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Reset Defaults</span>
              </button>

              <EditorialButton variant="primary" size="sm" onClick={handleSave}>
                Save Local Preferences
              </EditorialButton>
            </div>
          </section>
        </div>

        {/* Right Column: About Demo & Limitations */}
        <div className="space-y-6 lg:col-span-5">
          <section
            aria-label="About the demo application"
            className="obsidian-grid-bg border border-[#31322C] bg-[#1B1C19] p-6 text-[#F3F1E8]"
          >
            <div className="flex items-center gap-2 border-b border-[#31322C] pb-3.5">
              <Shield className="h-4 w-4 text-[#C65E3D]" />
              <h2 className="font-[var(--font-serif)] text-2xl text-[#F3F1E8]">
                Runtime Readiness &amp; Stack
              </h2>
            </div>

            <p className="mt-4 text-[14px] leading-relaxed text-[#D8D4C8]">
              <strong className="font-medium text-[#F3F1E8]">
                CodeChange Intelligence
              </strong>{' '}
              connects live commit inference, saved evaluation metrics, SHAP
              explanations, and persisted prediction history on the FastAPI
              backend for indexed repositories.
            </p>

            <div className="mt-5 space-y-3 border-t border-[#31322C] pt-4 font-[var(--font-mono-label)] text-[11px]">
              <div className="flex justify-between gap-2">
                <span className="text-[#77766F]">Frontend Stack</span>
                <span className="text-[#F3F1E8]">React 19 · TS · Tailwind v4</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#77766F]">Backend / API</span>
                <span className={health ? 'text-[#8BB696]' : 'text-[#D95749]'}>
                  {health ? `Connected (v${health.version}, ${health.status})` : 'Unavailable'}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#77766F]">Model Artifacts</span>
                <span className={health?.model_loaded ? 'text-[#8BB696]' : 'text-[#D99442]'}>
                  {health?.model_loaded ? 'Loaded (Random Forest)' : 'Unavailable'}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#77766F]">History Storage</span>
                <span className={health?.storage_available ? 'text-[#8BB696]' : 'text-[#D99442]'}>
                  {health ? (health.storage_available ? 'Writable (JSONL)' : 'Unavailable') : '—'}
                </span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#77766F]">Observation Window</span>
                <span className="text-[#F3F1E8]">
                  {backendStatus ? `${backendStatus.observation_window_days} days` : '—'}
                </span>
              </div>
            </div>
          </section>

          <section
            aria-label="Model and data limitations"
            className="border border-[#D8D4C8] bg-[#EAE7DC]/60 p-6"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-[#C65E3D]" />
              <h2 className="font-[var(--font-serif)] text-2xl text-[#191A17]">
                MVP Scope &amp; Remaining Demo Surfaces
              </h2>
            </div>

            <ul className="mt-4 space-y-2.5 text-[13.5px] leading-relaxed text-[#77766F]">
              <li className="flex items-start gap-2">
                <span className="mt-2 h-1 w-1 shrink-0 bg-[#C65E3D]" />
                <span>
                  Defect predictions operate on indexed repositories (currently{' '}
                  <code>fastapi/fastapi</code>) at commit level only; per-file ML
                  probabilities are not generated.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="mt-2 h-1 w-1 shrink-0 bg-[#C65E3D]" />
                <span>
                  <code>Dependency Graph</code> and header signal alerts remain
                  clearly labeled illustrative <strong>DEMO DATA</strong> without a
                  live AST call-graph backend service.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <span className="mt-2 h-1 w-1 shrink-0 bg-[#C65E3D]" />
                <span>
                  Public endpoints have no built-in user authentication; place an
                  API gateway or reverse proxy auth layer in front before internet
                  exposure.
                </span>
              </li>
            </ul>
          </section>
        </div>
      </div>

      <ConfirmationDialog
        open={confirmResetOpen}
        title="Reset local preferences?"
        description="This restores threshold, date-window, and notification demo toggles back to their default prototype values."
        confirmLabel="Reset Defaults"
        onConfirm={handleConfirmReset}
        onCancel={() => setConfirmResetOpen(false)}
      />
    </div>
  );
}

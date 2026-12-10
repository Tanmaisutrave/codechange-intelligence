import { AlertTriangle, FlaskConical, Play } from 'lucide-react';
import { useEffect, useState } from 'react';
import { RISK_TIER_COLORS } from '../../data/dashboardData';
import { formatApiError } from '../../services/apiClient';
import {
  fetchExperimentalModels,
  predictExperimentalCommit,
} from '../../services/predictionService';
import type {
  ExperimentalModelListResponse,
  ExperimentalPredictResponse,
  ExperimentalSchemaId,
} from '../../types/api';
import { EditorialButton } from '../common/EditorialButton';
import { EmptyState } from './EmptyState';
import { ErrorState } from './ErrorState';

interface Props {
  repositoryId: string;
  commitSha: string;
  activeReady: boolean;
}

export function ExperimentalInferencePanel({
  repositoryId,
  commitSha,
  activeReady,
}: Props) {
  const [modelsMeta, setModelsMeta] = useState<ExperimentalModelListResponse | null>(null);
  const [modelsLoading, setModelsLoading] = useState(true);
  const [selectedSchema, setSelectedSchema] = useState<ExperimentalSchemaId>('lang_agnostic_v1');
  const [selectedModelId, setSelectedModelId] = useState<string>('');

  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<unknown>(null);
  const [result, setResult] = useState<ExperimentalPredictResponse | null>(null);

  // Intentional async fetch of experimental model list on mount.
  // eslint-disable-next-line react/set-state-in-effect
  useEffect(() => {
    let active = true;
    // eslint-disable-next-line react/set-state-in-effect
    setModelsLoading(true);
    void fetchExperimentalModels()
      .then((res) => {
        if (!active) return;
        setModelsMeta(res);
        if (res.models.length > 0) {
          const matching =
            res.models.find((m) => m.feature_schema_version === 'lang_agnostic_v1') ??
            res.models[0];
          setSelectedSchema(matching.feature_schema_version as ExperimentalSchemaId);
          setSelectedModelId(matching.model_id);
        }
      })
      .catch(() => {
        if (active) setModelsMeta(null);
      })
      .finally(() => {
        if (active) setModelsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Resets stale prediction result when repository or commit SHA changes.
  useEffect(() => {
    // eslint-disable-next-line react/set-state-in-effect
    setResult(null);
    setRunError(null);
  }, [repositoryId, commitSha]);

  const compatibleModels = (modelsMeta?.models ?? []).filter(
    (m) => m.feature_schema_version === selectedSchema,
  );

  const handleSchemaChange = (nextSchema: ExperimentalSchemaId) => {
    setSelectedSchema(nextSchema);
    const matches = (modelsMeta?.models ?? []).filter(
      (m) => m.feature_schema_version === nextSchema,
    );
    setSelectedModelId(matches[0]?.model_id ?? '');
    setResult(null);
    setRunError(null);
  };

  const handleRunExperimental = async () => {
    if (!selectedModelId || !activeReady) return;
    setRunning(true);
    setRunError(null);
    try {
      const pred = await predictExperimentalCommit({
        repositoryId,
        commitSha: commitSha.trim() || undefined,
        experimentalModelId: selectedModelId,
        featureSchemaVersion: selectedSchema,
      });
      setResult(pred);
    } catch (err) {
      setResult(null);
      setRunError(err);
    } finally {
      setRunning(false);
    }
  };

  const selectedModelMeta = (modelsMeta?.models ?? []).find(
    (m) => m.model_id === selectedModelId,
  );

  return (
    <section
      aria-label="Experimental Multi-Language Inference"
      className="space-y-5 border border-[#D8D4C8] bg-[#F3F1E8] p-5 sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#D8D4C8] pb-4">
        <div>
          <span className="inline-flex items-center gap-2 font-[var(--font-mono-label)] text-[10.5px] tracking-[0.16em] text-[#C65E3D] uppercase">
            <FlaskConical className="h-3.5 w-3.5" />
            <span>Phase 8.13 · Opt-In Multi-Language Inference</span>
          </span>
          <h2 className="mt-1 font-[var(--font-serif)] text-2xl text-[#191A17]">
            Experimental Cross-Language Commit Analysis
          </h2>
          <p className="mt-1 text-[13px] text-[#5C5B55]">
            Explicit opt-in inference using isolated cross-language models across Python,
            JavaScript, TypeScript, Java, and Go. Does not replace or alter the production FastAPI model.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 font-[var(--font-mono-label)] text-[10px] uppercase">
          <span className="border border-[#D99442]/50 bg-[#D99442]/12 px-2.5 py-1 text-[#8A5A1A]">
            Experimental Only · Not Production
          </span>
          <span className="border border-[#72947B]/45 bg-[#72947B]/12 px-2.5 py-1 text-[#4B6B54]">
            Prod Pinned: {modelsMeta?.production_default_model ?? 'random_forest'} @{' '}
            {(modelsMeta?.production_threshold ?? 0.7).toFixed(2)}
          </span>
        </div>
      </div>

      {modelsLoading ? (
        <p className="text-[13px] text-[#77766F]">Loading registered experimental models...</p>
      ) : !modelsMeta || !modelsMeta.available || modelsMeta.models.length === 0 ? (
        <EmptyState
          icon={FlaskConical}
          eyebrow="Phase 8.13 · Registry"
          statusLabel="Unavailable"
          title="No experimental multi-language models registered"
          description={
            modelsMeta?.message ??
            'No Phase 8.13 experimental artifacts are currently available on the backend.'
          }
          plannedCapabilities={[
            'Compatible lang_agnostic_v1 (73 cols) and lang_aware_v1 (93 cols) pipelines',
            'Python, JavaScript, TypeScript, Java, and Go parser-coverage diagnostics',
          ]}
        />
      ) : (
        <div className="space-y-5">
          {/* Selector Controls */}
          <div className="grid grid-cols-1 gap-3 border border-[#D8D4C8] bg-[#EAE7DC]/55 p-4 md:grid-cols-12 md:items-end">
            <div className="md:col-span-3">
              <label
                htmlFor="exp-schema-select"
                className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase"
              >
                Feature Schema Version
              </label>
              <select
                id="exp-schema-select"
                value={selectedSchema}
                onChange={(e) => handleSchemaChange(e.target.value as ExperimentalSchemaId)}
                className="mt-1.5 w-full border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17]"
              >
                {modelsMeta.supported_schemas.map((sch) => (
                  <option key={sch} value={sch}>
                    {sch}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-6">
              <label
                htmlFor="exp-model-select"
                className="block font-[var(--font-mono-label)] text-[10px] tracking-[0.12em] text-[#77766F] uppercase"
              >
                Compatible Experimental Model ({compatibleModels.length})
              </label>
              <select
                id="exp-model-select"
                value={selectedModelId}
                onChange={(e) => {
                  setSelectedModelId(e.target.value);
                  setResult(null);
                }}
                className="mt-1.5 w-full border border-[#D8D4C8] bg-[#F3F1E8] px-3 py-2 font-[var(--font-mono-code)] text-[12px] text-[#191A17]"
              >
                {compatibleModels.map((m) => (
                  <option key={m.model_id} value={m.model_id}>
                    {m.model_id} (thr {m.selected_threshold})
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-3">
              <EditorialButton
                type="button"
                variant="primary"
                disabled={running || !activeReady || !selectedModelId}
                onClick={() => void handleRunExperimental()}
                className="w-full justify-center"
              >
                <Play className="h-3.5 w-3.5" />
                <span>{running ? 'Running Experimental...' : 'Run Experimental Predict'}</span>
              </EditorialButton>
            </div>
          </div>

          {selectedModelMeta && (
            <p className="font-[var(--font-mono-label)] text-[11px] text-[#5C5B55]">
              Trained on: {selectedModelMeta.training_repositories.join(', ')} · Calibration:{' '}
              {selectedModelMeta.calibration_status} · Languages:{' '}
              {selectedModelMeta.supported_languages.join(', ')}
            </p>
          )}

          {runError !== null && (
            <ErrorState
              title={formatApiError(runError).title}
              description={formatApiError(runError).message}
              onRetry={() => void handleRunExperimental()}
            />
          )}

          {result && (
            <div className="space-y-4 border border-[#31322C] bg-[#1B1C19] p-5 text-[#F3F1E8]">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#31322C] pb-4">
                <div>
                  <span className="font-[var(--font-mono-label)] text-[10px] tracking-[0.14em] text-[#D99442] uppercase">
                    Experimental Risk Output · {result.feature_schema_version}
                  </span>
                  <h3 className="mt-1 font-[var(--font-mono-code)] text-[13px] text-[#F3F1E8]">
                    {result.repository_id} @ {result.commit_sha.slice(0, 12)}
                  </h3>
                  <p className="mt-1 text-[12px] text-[#A8A69E]">{result.experimental_warning}</p>
                </div>

                <div className="border border-[#31322C] bg-[#232420] px-4 py-2.5 text-right">
                  <span className="block font-[var(--font-mono-label)] text-[9.5px] text-[#A8A69E] uppercase">
                    Experimental Risk Score
                  </span>
                  <div className="mt-1 flex items-baseline justify-end gap-2">
                    <span
                      className="font-[var(--font-serif)] text-3xl leading-none"
                      style={{ color: RISK_TIER_COLORS[result.risk_category] }}
                    >
                      {(result.predicted_risk_score * 100).toFixed(1)}%
                    </span>
                    <span className="font-[var(--font-mono-label)] text-[10px] uppercase">
                      {result.risk_category} (thr {result.prediction_threshold})
                    </span>
                  </div>
                </div>
              </div>

              <dl className="grid grid-cols-1 gap-3 font-[var(--font-mono-label)] text-[11px] sm:grid-cols-3">
                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <dt className="text-[9.5px] text-[#77766F] uppercase">Language Composition</dt>
                  <dd className="mt-1 text-[#F3F1E8]">
                    Primary: {result.language_composition.primary_language}{' '}
                    {result.language_composition.is_mixed_language ? '(Mixed)' : ''}
                  </dd>
                  <p className="mt-1 font-[var(--font-mono-code)] text-[10.5px] text-[#A8A69E]">
                    {Object.entries(result.language_composition.counts_by_language)
                      .map(([k, v]) => `${k}: ${v}`)
                      .join(', ') || 'None'}
                  </p>
                </div>

                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <dt className="text-[9.5px] text-[#77766F] uppercase">Parser Coverage</dt>
                  <dd className="mt-1 text-[#F3F1E8]">
                    {result.parser_coverage.structural_parsing_enabled
                      ? `${result.parser_coverage.parsed_files_count} parsed · ${result.parser_coverage.parse_error_files_count} errors`
                      : 'Agnostic Schema (No AST)'}
                  </dd>
                  <p className="mt-1 font-[var(--font-mono-code)] text-[10.5px] text-[#A8A69E]">
                    Missing: {result.missing_feature_count} / {result.feature_count_used} · Unknown Lang:{' '}
                    {result.unsupported_language_count}
                  </p>
                </div>

                <div className="border border-[#31322C] bg-[#232420] p-3">
                  <dt className="text-[9.5px] text-[#77766F] uppercase">Calibration &amp; Checksum</dt>
                  <dd className="mt-1 text-[#F3F1E8]">
                    {result.calibration_status} ({result.probability_calibrated ? 'Calibrated' : 'Uncalibrated'})
                  </dd>
                  <p className="mt-1 truncate font-[var(--font-mono-code)] text-[10.5px] text-[#A8A69E]">
                    SHA-256: {result.artifact_checksum_sha256.slice(0, 16)}...
                  </p>
                </div>
              </dl>

              {result.inadequate_feature_coverage && (
                <p
                  role="note"
                  className="flex items-start gap-2 border border-[#D99442]/50 bg-[#D99442]/12 px-3 py-2 text-[12px] text-[#F3F1E8]"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D99442]" />
                  <span>
                    <strong>Inadequate Feature Coverage Flagged:</strong> Structural or historical features were unavailable for this commit.
                  </span>
                </p>
              )}

              <p className="text-[11.5px] text-[#A8A69E]">{result.calibration_note}</p>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

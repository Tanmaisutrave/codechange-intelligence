# PHASE 8.1 — ML Architecture & Dataset Planning

**Project:** CODECHANGE INTELLIGENCE  
**Tagline:** Predict. Explain. Prevent.  
**Brand Phrase:** Smarter Code. Safer Deployments.  
**Status:** Architecture & Planning Only — The React frontend (`frontend/`) currently uses illustrative demo data. No ML model has been trained, no datasets have been downloaded, and no backend API exists yet.

---

## 1. Project Overview

CodeChange Intelligence aims to build a real, explainable machine learning system that predicts software defect risk at the **commit level** before code reaches production.

The eventual production system will:
1. Accept a Git repository or commit.
2. Extract commit-level and changed-file features available at commit time.
3. Predict the calibrated probability of a defect-inducing change.
4. Classify risk into **Low**, **Medium**, **High**, or **Critical** tiers.
5. Identify the files contributing most strongly to the predicted risk.
6. Generate genuine **SHAP** explanations (never fabricated values).
7. Serve verified predictions and historical analyses to the existing React frontend.

---

## 2. Existing Frontend Architecture

The React 19 + TypeScript + Vite + Tailwind CSS v4 application under `frontend/` is complete across Phases 1–7 and remains untouched in Phase 8.1.

| Route | View / Screen | Source Data Contract (`frontend/src/data/`) | Expected Core Types |
| --- | --- | --- | --- |
| `/` | Marketing Landing Page | `landingData.ts`, `marketingData.ts` | Static editorial marketing content & simulated preview |
| `/app` | Analytics Dashboard | `dashboardData.ts` | `RepoDashboardData`, `DashboardMetrics`, `RiskDistributionEntry`, `TimeSeriesPoint`, `HighRiskFileRecord`, `RecentAnalysisRecord` |
| `/app/repositories` | Repository Intelligence | `repositoryData.ts` | `RepositoryRecord`, `RepositoryScanRecord` |
| `/app/commits` | Commit Intelligence | `commitData.ts` | `CommitRecord`, `CommitDiffFile`, `DiffLineItem` |
| `/app/files` | File Risk Explorer | `fileRiskData.ts` | `FileRiskRecord`, `FileRiskFactor` |
| `/app/dependencies` | Dependency Intelligence | `dependencyData.ts` | `DependencyNodeRecord`, `DependencyEdgeRecord` |
| `/app/model-insights` | Model Insights & SHAP | `modelInsightsData.ts` | `ModelOverviewInfo`, `EvaluationMetricCard`, `GlobalFeatureRank`, `LocalShapCase`, `ShapContributionItem` |
| `/app/history` | Analysis History | `analysisHistoryData.ts` | `AnalysisHistoryRecord` |
| `/app/settings` | Workspace Settings | `appShellData.ts` | Local browser preferences & workspace selector |

### Frontend Contract Requirements
- **Risk Score:** Integer `0–100` mapped from calibrated defect probability.
- **Risk Tiers (`RiskTier`):** `'Low' | 'Medium' | 'High' | 'Critical'` (e.g., `0–39` Low, `40–69` Medium, `70–79` High, `80–100` Critical).
- **Deep Links:** Cross-screen queries (`?commit=<hash>`, `?file=<path>`) require stable commit SHAs and repository-relative file paths.
- **SHAP Waterfall Invariant:** `baseScore + sum(contributions[].contribution) ≈ finalScore`.

---

## 3. Proposed System Architecture

```mermaid
flowchart LR
  subgraph Client["Existing React Frontend (frontend/)"]
    UI["/app Dashboard, Repos, Commits, Files, Graph, Model Insights, History"]
  end

  subgraph Backend["Planned FastAPI Backend (backend/app/)"]
    API["FastAPI Routers (/health, /api/*)"]
    Svc["Services (Analysis · Prediction · SHAP · GitHub)"]
    DB[("PostgreSQL / SQLite Metadata")]
  end

  subgraph ML["ML Pipeline (backend/ml/)"]
    Mine["Git & Issue Mining + Provenance"]
    SZZ["Refined SZZ + Label Quality Classifier"]
    Feat["Leak-Free Feature Extraction"]
    Train["Preprocessing + LogReg / RF / XGBoost + Calibration"]
    Eval["Temporal & LORO Evaluation"]
    Art[("Versioned Artifacts (backend/artifacts/)")]
  end

  UI -- "HTTPS JSON" --> API
  API --> Svc
  Svc --> DB
  Svc --> Art
  Mine --> SZZ --> Feat --> Train --> Eval --> Art
```

### Proposed Backend Directory Structure

```text
backend/
  app/
    api/          # FastAPI route handlers (/health, /api/repositories/analyze, /api/commits/predict, etc.)
    core/         # App configuration, settings, logging, security & rate-limit guards
    schemas/      # Pydantic v2 request/response schemas aligned with frontend TS contracts
    services/     # Business logic orchestrating git mining, inference, SHAP, and history
    db/           # SQLAlchemy/SQLModel engine, ORM tables, migrations
    main.py       # FastAPI application entrypoint and artifact lifespan loader

  ml/
    data/
      raw/        # Gitignored raw cloned repos, issue JSON, RoTEB/NASA downloads + manifests
      processed/  # Gitignored cleaned commit tables, SZZ labels, feature matrices
    preprocessing/# Imputers, scalers, categorical encoders, duplicate/tangled filters
    features/     # Commit, historical, AST complexity, dependency, and message extractors
    models/       # Training scripts for Logistic Regression, Random Forest, and XGBoost
    evaluation/   # Time-based & LORO splitters, calibration curves, PR-AUC/ROC-AUC/Brier
    explainability/# SHAP TreeExplainer / LinearExplainer & per-file attribution logic

  artifacts/      # Gitignored (or LFS-tracked) versioned model binaries, calibrators, metadata JSON
  tests/          # Unit tests, temporal leakage tests, SZZ tests, API schema tests
  requirements.txt
  .env.example
```

**Directory Governance:** Large datasets (`backend/ml/data/`), `.env` secrets, local bare Git clones, and binary model weights (`backend/artifacts/*.pkl` / `*.json`) are excluded from Git via `.gitignore`, tracked instead via SHA-256 dataset manifests and versioned model metadata.

---

## 4. Dataset Comparison

File-level static defect datasets **cannot** be treated as commit-level training data because they capture release snapshots without commit SHAs, change deltas, churn history, or commit timestamps.

| Source | Origin & License | Format | Languages | Available Features | Label Definition | Prediction Unit | Data Quality & Limitations | Project Usage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **A. NASA MDP / PROMISE** | [GitHub mirror](https://github.com/ApoorvaKrisna/NASA-promise-dataset-repository) (MIT License mirror; NASA MDP origin) | CSV & ARFF (`KC1`, `JM1`, `CM1`, `KC2`, `PC1`) | C, C++, Java | McCabe complexity (`loc`, `v(g)`, `ev(g)`, `iv(g)`), Halstead metrics (`n`, `v`, `l`, `d`, `i`, `e`, `b`, `t`) | Binary module/function defect presence | **File / Module** (static snapshot) | No Git commit history, churn, or timestamps; known duplicate/inconsistent records across NASA versions; domain mismatch with web services. | Baseline **file/module-level** static-metric experimentation only—never mixed into commit-level training. |
| **B. Defects4J** | [rjust/defects4j](https://github.com/rjust/defects4j) (MIT framework; Apache-2.0 / BSD target projects) | Git revisions + CLI metadata + test suites | Java (17 projects, >800 curated bugs) | Buggy (`<id>b`) & fixed (`<id>f`) source diffs, isolated patches, triggering JUnit tests | Verified **bug-fixing** commit + triggering test | **Bug-fix revision pair** | Positive-only bug benchmark (no balanced clean commit stream); historical Java 8 build constraints; manually minimized patches. | Fixing-commit analysis, Java fault case validation, and sanity-checking diff/AST parsers. |
| **C. RoTEB — Mozilla Bug History** | [Zenodo 11484723](https://zenodo.org/records/11484723) / [Paper PMC11269517](https://pmc.ncbi.nlm.nih.gov/articles/PMC11269517/) (Open-science replication package; Mozilla MPL-2.0 ecosystem) | CSV & JSON (12,472 Mozilla Bugzilla reports + commit links) | C++, JavaScript (Mozilla) | Bug reports, developer discussion text, bug-fixing & bug-introducing commit mappings | Documented / refined SZZ bug-introducing vs. bug-fixing links | **Commit / Bug-link** | Built specifically to evaluate SZZ flaws (tangled commits, ghost commits); reflects Mozilla Bugzilla workflow rather than small GitHub PRs. | Research commit-level bug labels, study SZZ failure modes, and design/benchmark Refined SZZ & discussion-filtering heuristics. |
| **D. GitHub Open-Source Repositories** | Selected permissive OSS repos (`MIT`, `Apache-2.0`, `BSD-2/3-Clause`, `ISC`) | Git DAG + GitHub REST/GraphQL Issues & PRs JSON | Multi-language (TypeScript, Python, Go, Java) | Full commit metadata, changed files, `+`/`-` lines, AST complexity, dependency graphs, issue labels & PR links | `1` / `0` / `Unknown` via Issue-Linked Refined SZZ + 180d horizon | **Commit** (primary) | Requires rate-limit management, SZZ noise filtering, tangled-commit heuristics, and 180-day maturation filtering. | **Primary** dataset for training, temporal validation, and cross-repository evaluation. |

---

## 5. Dataset Selection Strategy

1. **Primary Commit-Level Training Corpus (GitHub OSS Repositories):**
   - Mine permissive-licensed, actively maintained GitHub repositories with disciplined `bug` issue labeling and PR-to-issue linking (`Fixes #...`, `Closes #...`).
   - **Proposed Candidate Repositories to Investigate in Phase 8.2:**
     - **Python:** `tiangolo/fastapi` (MIT), `pallets/flask` (BSD-3-Clause), `encode/httpx` (BSD-3-Clause)
     - **TypeScript / JavaScript:** `trpc/trpc` (MIT), `vitejs/vite` (MIT), `axios/axios` (MIT)
     - **Go:** `gin-gonic/gin` (MIT)
     - **Java:** `google/gson` (Apache-2.0) or `apache/commons-lang` (Apache-2.0)
   - Verify exact SPDX license, commit volume ($\ge 2,000$ commits), history span ($\ge 3$ years), and issue-linked bug-fix density ($\ge 150$ linked fixes) before final inclusion.
2. **SZZ & Label-Noise Benchmark (RoTEB + Defects4J):**
   - Inspect **RoTEB** early in Phase 8.2 to calibrate our Refined SZZ heuristics against documented tangled and ghost commits.
   - Use **Defects4J** selectively to verify bug-fix diff parsing on real Java faults.
3. **File-Level Baseline Sandbox (NASA MDP / PROMISE):**
   - Keep **NASA MDP / PROMISE** isolated to separate file/module static-complexity baseline experiments—never combine module snapshot labels with commit-level labels.

---

## 6. Target-Label Definitions

Primary ML task: **Commit-level defect risk classification** ($y_c \in \{1, 0, \text{Unknown}\}$).

| Label | Meaning | Assignment Criteria | Training & Evaluation Usage |
| --- | --- | --- | --- |
| **`1`** | Confirmed or strongly supported bug-inducing commit | Identified via documented bug-introducing reference or Refined SZZ from an issue-linked bug-fix commit satisfying $t_{\text{inducing}} < t_{\text{issue\_created}} \le t_{\text{fix}}$, passing noise & tangled-commit filters. | Positive training & evaluation class. |
| **`0`** | Commit with sufficient observation and evidence that it was not identified as bug-inducing | Completed **full 180-day observation window** ($t_{\text{snapshot}} - t_c \ge 180\text{ days}$) in a repository with verified issue-tracking discipline, with **zero** linked bug-fix traces. *(Weak/proxy negative—not proof of zero bugs.)* | Negative training & evaluation class. |
| **`Unknown`** | Insufficient evidence / right-censored | Commits within the most recent **180 days** without a confirmed bug link, commits in tangled/bulk-refactor ambiguity, or commits in periods with broken issue tracking. | **Excluded** from supervised training and evaluation metrics. |

### Proposed Label-Quality Classification
Every labeled commit carries metadata `(label, label_confidence, label_provenance)`:
- **High Confidence (`1`):** Single-hunk or tightly scoped bug-fix linked to a `bug`-labeled issue, `git blame` points unambiguously to 1–2 source lines in commit $c$, verified non-tangled.
- **Medium Confidence (`1`):** Multi-hunk bug-fix commit where Refined SZZ identifies commit $c$ among multiple candidate lines; retained for sensitivity analysis and ablation.
- **Proxy Negative (`0`):** No observed bug-fix trace after $\ge 180$ days in an issue-disciplined repository.
- **Uncertain / Excluded (`Unknown`):** Right-censored ($< 180$ days), addition-only ambiguous fixes, or oversized tangled commits. **Handled by excluding from supervised loss and test metrics** rather than forcing noisy binary labels.

*Separation Rule:* File-level risk scores for `/app/files` are kept separate from commit-level targets (computed via file-level historical risk signals or a dedicated future file-level model, never by blindly duplicating commit labels).

---

## 7. Label Quality & SZZ Limitations

Standard SZZ suffers from structural limitations highlighted in empirical software engineering research (including the **RoTEB** Mozilla study):

- **False Positives:**
  - *Tangled Commits:* Developers bundle bug fixes with unrelated refactorings or feature tweaks in a single commit, causing SZZ to blame innocent prior commits or flag mixed commits erroneously.
  - *Adjacent / Formatting Edits:* Whitespace, linting, or variable-renaming commits intercept `git blame`.
  - *Extrinsic Bugs:* Failures caused by dependency upgrades or environment changes rather than faulty source lines.
- **False Negatives:**
  - *Ghost Commits / Addition-Only Fixes:* When a bug fix **only adds** missing checks (e.g., a null guard) without deleting/modifying existing lines, `git blame` finds no deleted line to trace back, leaving the true bug-inducing commit unlabeled.
  - *Silent Fixes:* Commits fixing bugs without referencing an issue ID or `bug` label fail issue-linked discovery, biasing the `0` class if unchecked.
- **Mitigations:**
  1. Never label a commit `0` merely because its commit message lacks `"fix"` or `"bug"`.
  2. Enforce a strict **180-day observation window** before assigning `0`.
  3. Filter whitespace/comment/test/doc-only hunks (`git blame -w -M -C`) and ignore mega-commits exceeding size thresholds (e.g., > 50 files in bulk formatting).
  4. Exclude tangled bug-fix commits above hunk-dispersion thresholds or down-weight low-confidence SZZ links, and manually audit a stratified 100-commit sample to report empirical label precision.
  5. Track full `label_provenance` (`fixing_commit_sha`, `issue_id`, `szz_variant`, `confidence_tier`) for every labeled row.

---

## 8. Feature Engineering

All features for commit $c$ at prediction timestamp $t_c$ are computed **strictly from state available at or before $t_c$**.

| Group | Feature | Extraction Method & Leakage Guard |
| --- | --- | --- |
| **Commit Features** | `files_changed`, `lines_added`, `lines_deleted`, `total_churn` (`la + ld`), `avg_file_churn`, `max_file_churn`, `commit_size` | Parsed directly from commit $c$'s `git diff --numstat` (excluding lockfiles/vendor dirs). |
| | `directories_affected` (`nd`), `files_added`, `files_modified`, `files_deleted`, `files_renamed` | Counted from `git diff --name-status` (with rename detection `-M`) for commit $c$. |
| | `change_entropy` | Normalized Shannon entropy $-\sum_i p_i \log_2 p_i / \log_2 n$ over per-file churn share $p_i$ in commit $c$. |
| **Historical Features** *(strictly $< t_c$)* | `prev_file_modifications` | Total prior commits touching the changed files strictly before $t_c$. |
| | `historical_bug_fix_frequency` | Count of prior **bug-fix** commits on touched files whose fix timestamp $t_{\text{fix}} < t_c$ (never future fixes or future SZZ tags). |
| | `time_since_last_mod_hours` | Minimum / mean elapsed time between $t_c$ and the most recent prior commit per touched file ($< t_c$). |
| | `file_change_frequency_30d`, `historical_code_churn_30d` | Prior commit counts and cumulative `+`/`-` churn over $(t_c - 30\text{d}, t_c)$ strictly $< t_c$. |
| | `prev_contributors_count` | Distinct prior commit authors across touched files strictly $< t_c$. |
| **Code Features** | `cyclomatic_complexity_pre`, `cyclomatic_complexity_post`, `cyclomatic_complexity_delta`, `function_count`, `class_count`, `code_size_loc` | Extracted from parent tree $c_{\text{parent}}$ and commit $c$ snapshots using AST / complexity tooling (`lizard` / `tree-sitter`). |
| | `dependency_in_degree`, `dependency_out_degree`, `dependency_centrality` | Computed from static import graph on commit $c$ tree (and historical co-change edges strictly $< t_c$). |
| **Text Features** | `commit_msg_length`, `bug_term_flags`, `conventional_prefix`, `tfidf_msg_features` | Extracted from commit $c$'s original commit message at $t_c$ (excluding post-merge PR edits or issue closures added later); TF-IDF fitted **only** on training folds. |

---

## 9. Model Training Strategy

We evaluate three complementary model families fairly without assuming XGBoost is automatically best:

1. **Logistic Regression (Baseline):** L2-regularized linear model with median imputation, `StandardScaler`, one-hot encoding for categorical prefixes, and `class_weight="balanced"`.
2. **Random Forest (Ensemble Baseline):** Bagged decision trees (`class_weight="balanced_subsample"`) capturing non-linear thresholds and interactions with minimal scaling sensitivity.
3. **XGBoost (Advanced Model):** Gradient boosted trees (`scale_pos_weight = N_neg / N_pos`, early stopping on validation PR-AUC) supporting native missingness and exact `TreeSHAP`.

### Preprocessing, Imbalance, Calibration & Thresholds
- **Zero-Leakage Pipelines:** All imputers, scalers, encoders, TF-IDF vectorizers, and any feature-selection steps run inside `sklearn.pipeline.Pipeline` fitted **strictly on the training fold**.
- **Class Imbalance:** Compare `class_weight` / `scale_pos_weight` against threshold tuning; avoid applying SMOTE globally before splitting.
- **Hyperparameter Tuning:** Run inner temporal/grouped CV inside the training window only, optimizing **PR-AUC**.
- **Fair Model Comparison:** Compare Logistic Regression, Random Forest, and XGBoost on the exact same temporal and repository-aware test splits using identical feature sets and calibration steps.
- **Probability Calibration:** Fit Platt scaling (sigmoid) or Isotonic regression on a **disjoint chronological calibration slice** (separate from base training and final test) so `riskScore = round(p_calibrated * 100)` reflects real defect odds.
- **Risk Threshold Selection:** Select `Low` / `Medium` / `High` / `Critical` cutoffs using validation Precision–Recall operating points and alert-budget targets (e.g., review capacity top-15%/top-5%), rather than hardcoding `0.50`.

---

## 10. Evaluation Methodology

### Splitting Protocols
1. **Time-Based Split (Within-Project / Pooled):** Order matured commits ($t_c \le t_{\text{snapshot}} - 180\text{d}$) chronologically: **Train** (oldest 70%) → **Validation / Calibration** (next 15%) → **Test** (newest 15%), with an embargo buffer to avoid fix-cluster boundary overlap.
2. **Repository-Aware Validation (Leave-One-Repository-Out / LORO):** Train and calibrate on $K - 1$ repositories and evaluate on the unseen $K$-th repository to measure cross-project generalization.

### Data Hygiene & Leakage Prevention
- **Duplicate Commit Handling:** Deduplicate cherry-picks, mirror commits, and identical patch-IDs (`git patch-id`) before splitting so the same diff never appears in both train and test.
- **Class Imbalance Reporting:** Always report the positive base rate alongside metrics.

### Metrics & Why Accuracy Alone Is Insufficient
Because bug-inducing commits are a minority class (often ~10–25%), a trivial classifier predicting all `0` achieves 75–90% accuracy while catching zero defects. Therefore we evaluate:
- **PR-AUC** (primary metric under class skew) & **ROC-AUC**
- **Precision**, **Recall**, **F1-Score**, and **Confusion Matrix** at calibrated thresholds
- **Brier Score** and **Expected Calibration Error (ECE) / Reliability Curve**
- **Top-$k$ Precision / Recall@k%** (evaluating how well the top-ranked risky commits surface true defects under realistic code-review capacity).

---

## 11. SHAP Design

All explanations served to `/app/model-insights` and `/app/commits` must be computed by a real SHAP explainer matching the winning trained model (never hardcoded or mocked):
- **Explainer Choice:** `shap.TreeExplainer` for XGBoost / Random Forest; `shap.LinearExplainer` for Logistic Regression (model-agnostic fallback only if needed).
- **Global Feature Importance:** Mean $| \text{SHAP} |$ computed across the held-out validation/test set, mapping directly to `GlobalFeatureRank[]`.
- **Local Prediction Explanations:** Base expected value (`baseScore`) plus signed per-feature SHAP contributions (`+` pushes risk up, `-` reduces risk), mapped to `LocalShapCase` (noting log-odds vs. probability space alignment cleanly when displaying calibrated scores).
- **Per-File Risk Attribution:** When a commit modifies multiple files, aggregate file-specific feature contributions (per-file churn, complexity delta, prior bug frequency, dependency degree) to explain which changed files contributed most to the commit's risk.

---

## 12. FastAPI API Design

Proposed endpoints matching Task 8 and mapping cleanly to the existing React frontend:

| Endpoint | Method | Request / Query | Response Payload & Frontend Mapping |
| --- | --- | --- | --- |
| `/health` | `GET` | — | `{ status, model_version, model_loaded, db_connected, timestamp }` |
| `/api/repositories/analyze` | `POST` | `{ repo_url, branch?, max_commits? }` | Triggers/queues repo ingestion & scoring; returns `scan_id`, `RepositoryRecord`, `RepositoryScanRecord` |
| `/api/commits/predict` | `POST` | `{ repo_id, commit_sha }` | Returns `prediction_id`, `model_version`, `commit_sha`, `risk_score`, `risk_tier`, `CommitRecord`-compatible fields, and `explanation_metadata` |
| `/api/model/metrics` | `GET` | — | Returns `ModelOverviewInfo`, `EvaluationMetricCard[]`, confusion matrix, ROC/PR curve points, and `GlobalFeatureRank[]` from real evaluation artifacts |
| `/api/predictions/{prediction_id}/explanation` | `GET` | `prediction_id` path param | Returns `LocalShapCase` (`prediction_id`, `model_version`, `commit_sha`, `baseScore`, `finalScore`, positive/negative `contributions[]`, `explanation_metadata`) |
| `/api/history` | `GET` | `?repo_id=&tier=&status=&limit=` | Returns `AnalysisHistoryRecord[]` persisted in DB (plus companion read routes `/api/repositories`, `/api/files`, `/api/dependencies` in Phase 8.5 for full workspace hydration) |

### Operational Considerations
- **Model Artifact Loading:** Load serialized model, calibration wrapper, and SHAP explainer once during FastAPI `lifespan` startup; fail safely with `503` on prediction routes if artifacts are absent.
- **Input Validation & Error Handling:** Strict Pydantic v2 validation (SHA format, valid HTTPS GitHub URLs, bounded limits) and structured JSON error responses (`400`, `404`, `422`, `429`, `503`).
- **Repository Access:** Shallow/bare local cloning with timeouts, path-traversal prevention, and SSRF URL allowlisting (`github.com` HTTPS only).

---

## 13. Database Strategy

Use **SQLite** for local single-node development and **PostgreSQL** for multi-worker production:
- **Tables:** `repositories`, `analysis_scans`, `commits`, `predictions` (`prediction_id`, `commit_sha`, `model_version`, `raw_prob`, `calibrated_prob`, `risk_score`, `risk_tier`, `created_at`), `shap_explanations`, `file_risk_snapshots`, and `dataset_manifests`.
- **Separation of Concerns:** Store structured metadata, prediction audit logs, and history in SQL; keep raw Git bare clones and large Parquet training datasets on disk outside the database.

---

## 14. GitHub Integration

- **Authentication & Secrets:** Store GitHub PAT / GitHub App private keys in environment variables (`.env` locally, secret manager in deployment); never commit `.env` (commit `.env.example` only).
- **Rate Limits:** Authenticated REST (`5,000 req/hr`) and GraphQL (`5,000 pts/hr`) are used **only** for issue/PR metadata and repository verification; commit diffs, `git blame`, and AST analysis run locally on bare Git clones with zero API calls.
- **Resilience:** ETag conditional requests, cursor checkpointing, and exponential backoff on `X-RateLimit-Remaining` / secondary limits.

---

## 15. Security & Data Leakage Prevention

- **Security:** Reject non-HTTPS or private-network URLs (SSRF guard), execute `git` via argument arrays (`shell=False`), enforce clone size/timeout quotas, and sanitize file paths before filesystem reads.
- **Leakage Prevention:** Enforce strict `< t_c` historical feature windows, 180-day right-censoring cutoff, patch-ID deduplication across splits, fold-scoped `Pipeline` fitting, and automated `test_leakage.py` truncation assertions.

---

## 16. Development Roadmap

- **Phase 8.2 — Dataset Acquisition & Refined SZZ Labeling:** Investigate candidate GitHub repos + RoTEB/Defects4J, verify licenses, mine issue-linked commits, apply Refined SZZ with 180-day cutoff, audit label quality.
- **Phase 8.3 — Feature Engineering Pipeline:** Build leak-free commit, historical, AST complexity, dependency, and text extractors with `test_leakage.py`.
- **Phase 8.4 — Model Training, Calibration & SHAP:** Train Logistic Regression, Random Forest, and XGBoost; evaluate via temporal & LORO protocols; calibrate probabilities; export versioned model + SHAP artifacts.
- **Phase 8.5 — FastAPI Backend & Persistence:** Implement endpoints, SQL persistence, GitHub integration, and schema/integration tests.
- **Phase 8.6 — Frontend Integration:** Connect existing React frontend to FastAPI via typed API client while keeping demo fallback mode when offline.

---

## 17. Technical Risks & Limitations

- **SZZ Label Noise:** Tangled commits and addition-only fixes introduce unavoidable label noise; mitigates via filtering, confidence tiers, and manual audit.
- **Cross-Project Domain Shift:** Models trained on one language/team style may calibrate differently on unseen repositories; tracked via LORO validation.
- **Right-Censoring:** Recent commits cannot be labeled clean until 180 days elapse.
- **Probabilistic Nature:** Even well-calibrated models estimate defect *risk*—never certainty.

---

## 18. References & Source URLs

- **NASA MDP / PROMISE Dataset Mirror:** https://github.com/ApoorvaKrisna/NASA-promise-dataset-repository
- **Defects4J Fault Benchmark:** https://github.com/rjust/defects4j
- **RoTEB Replication Package (Zenodo):** https://zenodo.org/records/11484723
- **RoTEB Research Paper (*On Refining the SZZ Algorithm with Bug Discussion Data*):** https://pmc.ncbi.nlm.nih.gov/articles/PMC11269517/

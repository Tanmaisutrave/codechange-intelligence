# CodeChange Intelligence

**Predict. Explain. Prevent.**  
*Smarter Code. Safer Deployments.*

CodeChange Intelligence is an explainable software defect-risk intelligence platform prototype designed to help software engineers, code reviewers, and technical leads understand which code changes carry elevated regression risk before deployment.

> **Prototype Notice:** This repository currently implements the **complete frontend application** (Phases 1–7) using structured illustrative demo data. No backend service, database, GitHub OAuth integration, or trained ML inference pipeline is connected yet.

---

## 1. Problem Statement

Code review bandwidth is finite, while repositories accumulate thousands of commits across interconnected modules. Treating every pull request or diff with equal scrutiny wastes verification effort on trivial edits while subtle defect-prone changes—driven by high recent churn, branching complexity, and downstream coupling—slip toward production.

## 2. Project Objectives

- Surface commit-level and file-level defect-risk signals in a clear, editorial interface.
- Pair risk estimates with transparent feature attributions (planned TreeSHAP explanations) rather than opaque black-box scores.
- Map dependency blast radius so reviewers understand what downstream modules could be impacted.
- Support focused testing and verification decisions prior to merge.

## 3. Key Features Implemented (Frontend Prototype)

- **Editorial Marketing Website (`/`)**:
  - Asymmetrical Forensic Editorial hero with an interactive dark engineering dashboard preview (`8f4a92c` / `3c19e0b`).
  - Interactive Product Showcase (`#product`), 4-step Workflow (`#how-it-works`), 6-area Capabilities (`#features`), Planned Methodology & 6-stage ML Pipeline (`#methodology`), Risk Intelligence Scale (`#risk-intelligence`), About (`#about`), and Final CTA.
- **Engineering Workspace Shell (`/app`)**:
  - Collapsible dark graphite sidebar (`AppSidebar`) + mobile slide-in drawer.
  - Topbar with route breadcrumbs, repository workspace selector (`payment-service`, `campus-platform`, `authentication-api` persisted in `sessionStorage`), notification popover, and user menu.
- **Analytics Dashboard (`/app`)**:
  - Repository- and date-range-reactive KPIs (`7d`, `30d`, `90d`), risk distribution chart, commit activity bar chart, risk score trend chart, searchable/sortable high-risk files table, recent commit feed, and quick actions.
- **Repository Analyzer (`/app/repositories`)**:
  - Repository cards, branch selector, simulated scan sequence, recent scans ledger, and `"Add Repository (Demo)"` modal with validation.
- **Commit Intelligence (`/app/commits`)**:
  - Filterable/sortable commit history, commit risk explanation, recommended tests, and `JetBrains Mono` collapsible `CodeDiffViewer` with deep linking (`?commit=`).
- **File Risk Explorer (`/app/files`)**:
  - Searchable/sortable module table, churn trend sparklines, factor breakdowns, related commits, and deep linking (`?file=`).
- **Dependency Intelligence (`/app/dependencies`)**:
  - Interactive SVG dependency graph with 1-hop/2-hop traversal, module search highlighting, zoom/reset controls, and blast-radius inspector.
- **Model Insights & SHAP Explainability (`/app/model-insights`)**:
  - Model specification card, illustrative evaluation metrics (Accuracy, Precision, Recall, F1, ROC-AUC), Confusion Matrix, ROC/PR curves, global feature importance, and interactive commit-level SHAP Waterfall (`Why This Change Is Risky`).
- **Analysis History (`/app/history`)**:
  - Historical risk timeline, searchable/filterable evaluation ledger, run inspector, and side-by-side 2-run comparison.
- **Workspace Settings (`/app/settings`)**:
  - Demo profile, local browser-persisted workspace and notification preferences (`localStorage`), reset confirmation dialog, and explicit model/data limitations.

## 4. Technology Stack

- **Framework**: React 19, TypeScript
- **Build Tool**: Vite 8 (with Rolldown route-level lazy loading & manual vendor chunks)
- **Styling**: Tailwind CSS v4 + custom CSS design tokens (`#F3F1E8`, `#EAE7DC`, `#191A17`, `#C65E3D`, `#1B1C19`)
- **Motion & Icons**: Framer Motion (`MotionConfig reducedMotion="user"`), Lucide React
- **Routing**: React Router v7
- **Linting & Type Checking**: Oxlint, TypeScript (`tsc -b`)

## 5. Architecture Overview

The frontend separates:
1. **Marketing Experience (`/`)**: Editorial landing flow introducing the diagnostic thesis, workflow, and methodology, with direct entry into the Demo Workspace.
2. **Application Shell (`AppLayout`)**: Persistent dark graphite navigation rail and warm ivory topbar managing active repository context across nested routes.
3. **Typed Demo Data Layer (`src/data/`)**: Normalized illustrative datasets ensuring consistent repository IDs, commit hashes, file paths, risk scores, and historical records across all screens.
4. **Cross-Screen Deep Linking**: Clicking files, commits, or nodes navigates directly between Dashboard, Repository Analyzer, Commit Intelligence, File Risk Explorer, Dependency Intelligence, Model Insights, and Analysis History via query parameters (`?commit=`, `?file=`).

## 6. Frontend Folder Structure

```text
frontend/
  public/
    favicon.svg
  src/
    components/
      app/            # Sidebar, Topbar, Breadcrumbs, Popovers, PageHeader, States
      commits/        # CommitSummaryStrip, CommitHistoryList, CommitDetailPanel, CodeDiffViewer
      common/         # BrandMark, EditorialButton, MotionReveal, PreviewModal, SectionMarker
      dashboard/      # DashboardHeader, MetricCard, RiskDistributionChart, Activity/Trend charts, Tables
      dependencies/   # DependencyControls, DependencyGraphCanvas, DependencyInspector
      files/          # FileRiskSummaryStrip, FileRiskTable, FileDetailPanel
      history/        # HistorySummaryStrip, HistoryTimelineChart, HistoryTable, Detail & Compare panels
      marketing/      # Navbar, HeroSection, ForensicDashboardPreview, ProductShowcase, Workflow, Features, Methodology, Risk, About, Footer
      model-insights/ # ModelOverviewCard, EvaluationMetricsGrid, PerformanceCharts, GlobalFeatureImportance, ShapExplanation
      repositories/   # RepositoryListPanel, RepositoryDetailPanel, AddRepositoryModal, RecentScansPanel
      visualizations/ # Shared RiskScale, ShapAttribution, DependencyGraph, MlPipeline, CommitTimeline
    data/             # Typed illustrative datasets (appShellData, dashboardData, repositoryData, commitData, fileRiskData, dependencyData, modelInsightsData, analysisHistoryData, landingData, marketingData)
    layouts/          # MarketingLayout, AppLayout, workspaceContext
    pages/
      app/            # AppOverviewPage, RepositoriesPage, CommitIntelligencePage, FileRiskExplorerPage, DependencyGraphPage, ModelInsightsPage, AnalysisHistoryPage, SettingsPage
      LandingPage.tsx
      NotFoundPage.tsx
    styles/           # tokens.css, index.css
    App.tsx
    main.tsx
  index.html
  package.json
  vite.config.ts
```

## 7. Application Routes

| Route | View | Purpose |
| --- | --- | --- |
| `/` | Marketing Website | Editorial landing page and interactive product showcase |
| `/app` | Main Dashboard | Repository risk KPIs, distribution, trends, high-risk files, recent commits |
| `/app/repositories` | Repository Analyzer | Repository selection, branch inspection, simulated scan, add demo repo |
| `/app/commits` | Commit Intelligence | Filterable commit log, risk explanation, `CodeDiffViewer` (`?commit=`) |
| `/app/files` | File Risk Explorer | Ranked file-risk table, factor breakdown, churn trend (`?file=`) |
| `/app/dependencies` | Dependency Intelligence | Interactive SVG call graph & blast-radius inspector (`?file=`) |
| `/app/model-insights` | Model Intelligence | Illustrative benchmark metrics, ROC/PR/CM charts, SHAP waterfall (`?commit=`) |
| `/app/history` | Analysis History | Historical timeline, audit ledger, side-by-side run comparison |
| `/app/settings` | Settings | Local browser demo preferences and limitations overview |
| `*` | Not Found (`404`) | Editorial fallback route linking back to `/` and `/app` |

## 8. Installation & Local Development

Prerequisites: **Node.js 20+** and **pnpm** (or npm).

```bash
cd frontend
pnpm install
pnpm dev
```

Open the local URL printed by Vite (typically `http://localhost:5173`).

## 9. Build & Lint Commands

```bash
cd frontend
pnpm run lint   # Run oxlint across src/
pnpm run build  # Type-check with tsc -b and build production bundle in dist/
pnpm run preview # Preview the production build locally
```

## 10. Demo Data & Limitations

- **No Backend or Database**: All data resides in typed TypeScript fixtures under `frontend/src/data/`.
- **No Real GitHub OAuth / Cloning**: `"Analyze Repository"` and `"Add Repository"` simulate UI state locally without remote repository access.
- **No Trained ML Model or Live SHAP**: All risk scores, ROC/PR curves, confusion matrix counts, and SHAP waterfall values are illustrative UI examples—not outputs from a trained model.

## 11. Future Scope

- Backend REST/GraphQL service for GitHub App webhook ingestion and commit/AST metric extraction.
- Trained defect-prediction pipeline (Random Forest / XGBoost) evaluated on chronological software engineering benchmarks.
- Real-time TreeSHAP attribution computation and automated PR review comment integration.

## 12. Stage 3 Architecture Notes

### Experimental model caching (`app/ml/experimental_model_cache.py`)
Loaded `.joblib` pipelines are cached by `(artifact_path, sha256)` key in a process-local LRU store (capacity 8). Hash is verified on every load and re-verified on cache retrieval. The `joblib.load()` call runs outside the cache lock so concurrent requests are never serialised on disk I/O. Cache entries are invalidated when the registry entry's hash changes or `invalidate()` is called explicitly.

### Concurrency and locking
The `_EXP_PRED_LOCK` that previously serialised all experimental prediction requests has been removed. Per-request feature computation and model inference are stateless; shared state access (registry reads, model cache) uses fine-grained locks inside their respective modules. `AnalysisHistoryStore` retains its `_STORE_LOCK` for JSONL append atomicity.

### Request ID propagation (`app/core/request_id.py`)
Every HTTP request receives a correlation ID via ASGI middleware (outermost layer). An incoming `X-Request-ID` header is accepted if it matches `[A-Za-z0-9._-]{1,64}`; invalid or absent values produce a fresh UUID4 hex. The ID is returned in the `X-Request-ID` response header and injected into every log record as the `%(request_id)s` field.

### JSONL history pagination (`storage/history_store.py`)
`list_records(limit, offset)` returns `(records, total_matched)`. Memory usage is O(limit) for the returned window. Malformed lines are logged at WARNING and skipped. Hard limit: 500 records per request. The `GET /api/v1/history` endpoint exposes `offset`, `returned_count`, and `total_count` fields.

### ML dependency versions (pinned in `requirements.txt`)
scikit-learn 1.9.1 · numpy 2.5.5 · scipy 1.18.1 · joblib 1.6.0 · xgboost 3.4.1 (match production training environment exactly). SHAP is range-pinned (`>=0.46.0,<1.0.0`) as it does not affect `.joblib` pickle format.

## 12. Screenshots

> Screenshots are not included in this repository yet. To capture screenshots locally, run `cd frontend && pnpm dev` and inspect `/` and `/app` across desktop (`1440px`) and mobile (`390px`) viewports:
> - `[Placeholder: Editorial Marketing Landing Page (/)]`
> - `[Placeholder: Main Analytics Dashboard (/app)]`
> - `[Placeholder: Dependency Intelligence & SHAP Waterfall (/app/dependencies, /app/model-insights)]`

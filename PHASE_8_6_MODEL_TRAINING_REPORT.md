# Phase 8.6 — Machine Learning Model Training & Evaluation Report

## 1. Executive Summary

Phase 8.6 trained, evaluated, compared, and persisted three real machine learning models (`Logistic Regression`, `Random Forest`, and `XGBoost 3.4.1`) on the chronological `fastapi/fastapi` dataset (`6,802` supervised commits across `68` strictly point-in-time features).

- **Selected candidate (selected strictly on validation):** **Random Forest** (`validation PR-AUC = 0.646382`, `validation ROC-AUC = 0.995084`, `validation F1 = 0.571429` at frozen threshold `0.70`, supported by inner training temporal CV `mean PR-AUC = 0.398061`).
- **Unknown-label protection:** `1,390` `unknown` commits were cleanly excluded from supervised training without conversion to negatives.
- **Test isolation:** Decision thresholds (`0.65`, `0.70`, `0.90`) and model selection were frozen strictly from validation before evaluating test performance (`test` was never touched for tuning or selection).
- **Upstream integrity & suite verification:** Raw commits, SZZ labels, and engineered features SHA-256 checksums verified untouched; full backend suite passed (`33 passed, 3 warnings in 31.66s`). No SHAP explainers or frontend changes were introduced.

---

## 2. Dataset Preparation & Preprocessing Strategy

- **Source datasets:** `backend/data/processed/fastapi/features/commit_features.jsonl` (`8,192` records), cross-verified via `commit_sha` against `commit_labels.jsonl` and `feature_schema.json`.
- **Feature count & leakage exclusion:** Retained `68` numeric commit, developer history, file history, change entropy, pre-commit Python AST, and temporal features. Excluded identifiers, timestamps, labels, confidence tiers, provenance metadata, raw text, and post-commit fields (`EXCLUDED_LEAKAGE_AND_META_FIELDS` in `ml/preprocessing/dataset_prep.py`).
- **Missing-value handling (training-only):**
  - Linear baseline (`logistic_regression`): `SimpleImputer(strategy="median", add_indicator=True)` + `StandardScaler()` fitted strictly on `X_train`.
  - Tree models (`random_forest`, `xgboost`): `SimpleImputer(strategy="median", add_indicator=True)` fitted strictly on `X_train` (missing indicators retain signal for first-time contributors, new files, and non-Python commits without pre-commit AST).

---

## 3. Chronological Split Strategy & Per-Split Class Distribution

Records were sorted deterministically ascending by `(commit_timestamp_epoch, commit_sha)` targeting `70%` train / `15%` validation / `15%` test while keeping equal-timestamp commits in the same split:

| Split | Records | Positives (`1`) | Proxy Negatives (`0`) | Positive Rate | UTC Time Span | Note / Warning |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **Train (`70%`)** | `4,761` | `39` | `4,722` | `0.819%` | `2018-12-05` .. `2024-11-10` | Fitted preprocessing & class weights |
| **Validation (`15%`)** | `1,021` | `4` | `1,017` | `0.392%` | `2024-11-10` .. `2025-11-10` | Contains only `4` positives (< 10); high sampling variance for threshold/calibration |
| **Test (`15%`)** | `1,020` | `27` | `993` | `2.647%` | `2025-11-10` .. `2026-10-21` | Held out strictly until thresholds frozen |
| **Excluded (`unknown`)** | `1,390` | — | — | — | Recent `<180d` + uncertain | Excluded from supervised training |

---

## 4. Class Imbalance Strategy

With `39` positives and `4,722` proxy negatives in `train` (`121.08:1` negative-to-positive ratio):

- **Training class weights (computed strictly on `y_train`):** `weight_0 = 0.504130`, `weight_1 = 61.038462`, `scale_pos_weight = 121.076923`.
- **Algorithmic weighting:**
  - Logistic Regression: `class_weight="balanced"`
  - Random Forest: `class_weight="balanced_subsample"`
  - XGBoost: `scale_pos_weight=121.076923` and `eval_metric="aucpr"`
- **SMOTE decision:** SMOTE was intentionally **not** applied because interpolating across only `39` training positives in a sparse 68-feature space (where AST features are legitimately null for ~84% of commits) risks synthesizing unrealistic commit hybrids.

---

## 5. Model Configurations

1. **Logistic Regression (`logistic_regression`, baseline):** `C=0.5`, `max_iter=2000`, `class_weight="balanced"`, `solver="lbfgs"`, `random_state=42`.
2. **Random Forest (`random_forest`):** `n_estimators=300`, `max_depth=10`, `min_samples_leaf=5`, `class_weight="balanced_subsample"`, `random_state=42`.
3. **XGBoost (`xgboost 3.4.1`):** Cleanly installed and verified (`n_estimators=250`, `max_depth=4`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`, `min_child_weight=3`, `scale_pos_weight=121.076923`, `eval_metric="aucpr"`, `random_state=42`).

---

## 6. Evaluation Metrics, Confusion Matrices & Comparison

### Inner Training Temporal CV (3 Expanding Folds inside `X_train` Only)

| Model | Fold PR-AUCs | Mean Train CV PR-AUC |
| --- | --- | ---: |
| Logistic Regression | `[0.0613, 0.3175, 0.2343]` | `0.204385` |
| **Random Forest** | `[0.0529, 0.4524, 0.6889]` | **`0.398061`** |
| XGBoost | `[0.0399, 0.3746, 0.5042]` | `0.306212` |

### Validation Performance (Used for Model & Threshold Selection; `n=1,021`, `pos=4`)

| Model | Frozen Threshold | PR-AUC | ROC-AUC | Precision | Recall | F1 | FPR | Brier Score | CM (`tn/fp/fn/tp`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Logistic Regression | `0.65` | `0.287959` | `0.930433` | `0.2000` | `0.2500` | `0.2222` | `0.00393` | `0.008426` | `1013 / 4 / 3 / 1` |
| **Random Forest** | **`0.70`** | **`0.646382`** | **`0.995084`** | `0.6667` | `0.5000` | **`0.5714`** | `0.00098` | `0.007209` | `1016 / 1 / 2 / 2` |
| XGBoost (`3.4.1`) | `0.90` | `0.639401` | `0.992380` | `0.6667` | `0.5000` | `0.5714` | `0.00098` | `0.004914` | `1016 / 1 / 2 / 2` |

### Held-Out Test Performance at Frozen Validation Threshold (`n=1,020`, `pos=27`)

| Model | Frozen Threshold | PR-AUC | ROC-AUC | Precision | Recall | F1 | FPR | Brier Score | CM (`tn/fp/fn/tp`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Logistic Regression | `0.65` | `0.293927` | `0.797359` | `0.3600` | `0.3333` | `0.3462` | `0.01611` | `0.031033` | `977 / 16 / 18 / 9` |
| **Random Forest (Selected)** | `0.70` | `0.421891` | **`0.972064`** | `0.6667` | `0.0741` | `0.1333` | `0.00101` | **`0.024496`** | `992 / 1 / 25 / 2` |
| XGBoost (`3.4.1`) | `0.90` | **`0.476623`** | `0.966954` | **`0.7000`** | `0.2593` | **`0.3784`** | `0.00302` | `0.027518` | `990 / 3 / 20 / 7` |

*(Calibration note: `calibration_reliable=false` on validation due to `n_pos=4`, while on test `calibration_reliable=true` with mean absolute bin errors `0.0209` [LR], `0.0736` [RF], and `0.0246` [XGB].)*

---

## 7. Threshold Selection & Candidate Justification

- **Threshold strategy:** Evaluated candidate thresholds across fixed grid points (`0.05..0.90`) plus validation probability quantiles, selecting maximum validation `F1` subject to `false_positive_rate <= 0.30` and `recall > 0`, rather than blindly assuming `0.50`. Selected thresholds (`0.65` LR, `0.70` RF, `0.90` XGB) were frozen prior to running test predictions.
- **Selected candidate (`random_forest`):** Achieved the highest validation `PR-AUC` (`0.646382`), highest validation `ROC-AUC` (`0.995084`), highest validation `F1` (`0.571429`), and best inner training temporal CV `PR-AUC` (`0.398061`), while also achieving the lowest test Brier score (`0.024496`) and highest test `ROC-AUC` (`0.972064`).
- **Observed test behavior:** Although Random Forest ranked test positives strongly (`ROC-AUC = 0.972`), freezing its threshold at `0.70` on the tiny 4-positive validation window made test recall conservative (`2/27 = 7.4%` at `66.7%` precision), whereas XGBoost achieved higher test PR-AUC (`0.477`) and test recall (`7/27 = 25.9%` at `70%` precision). Because test metrics are strictly excluded from selection/tuning, Random Forest remains the selected artifact, and recalibrating probabilities / expanding multi-repository validation data is flagged for subsequent iteration.

---

## 8. Saved Artifacts (`backend/artifacts/models/`)

- Models & Preprocessor: `logistic_regression_pipeline.joblib`, `random_forest_pipeline.joblib`, `xgboost_pipeline.joblib`, `selected_model_pipeline.joblib`, `preprocessing_pipeline.joblib`
- Reports & Metadata: `feature_columns.json`, `training_config.json`, `model_comparison.json`, `evaluation_metrics.json`, `confusion_matrices.json`, `threshold_selection_report.json`, `model_metadata.json`
- Provenance Manifests: `backend/artifacts/models/training_provenance_manifest.json` and `backend/data/manifests/fastapi_model_training_manifest.json` (SHA-256 verified across all `12` generated artifacts and `5` input artifacts).

---

## 9. Limitations & Reproducibility

1. **Small Positive Count & Validation Sparsity:** Only `70` SZZ positives exist overall and `4` in the chronological validation slice, creating noticeable variance in validation threshold calibration (`0.70` overly strict on test despite `0.972` ROC-AUC).
2. **Single-Repository Scope:** Trained exclusively on `fastapi/fastapi`; cross-repository generalization cannot be claimed without leave-one-repository-out training on additional Python/TS projects.
3. **Proxy Negatives:** Negative labels (`0`) represent `>= 180` days without traced bug fixes, not absolute absence of latent bugs.

### Reproduction Command (from `backend/`)
```powershell
.\.venv\Scripts\python.exe scripts/train_models.py --repo-id fastapi
```
### Backend Test Verification (from `backend/`)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
- **Result:** `33 passed, 3 warnings in 31.66s` (`0` failures, `0` skipped; includes `4` dedicated Phase 8.6 tests in `tests/test_ml_training.py`).

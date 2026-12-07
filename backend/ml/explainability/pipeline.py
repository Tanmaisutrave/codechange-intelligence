"""Global and local SHAP explainability orchestrator for trained CodeChange models."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
import shap

from ml.datasets.provenance import compute_sha256, write_provenance_manifest
from ml.explainability.explanation_text import (
    build_human_readable_summary,
    format_contributor_statement,
)
from ml.explainability.feature_mapping import (
    aggregate_shap_to_base_features,
    raw_dict_to_matrix,
)
from ml.explainability.plots import (
    save_global_bar_plot,
    save_local_force_plot,
    save_local_waterfall_plot,
    save_summary_beeswarm_plot,
)
from ml.explainability.shap_explainer import (
    ModelShapExplainer,
    ShapComputationResult,
    extract_training_background,
)
from ml.preprocessing.dataset_prep import load_jsonl

EXPLAINABILITY_VERSION = "0.1.0"
ADDITIVITY_TOLERANCE = 1e-4


def format_local_commit_explanation(
    *,
    commit_record: dict[str, Any],
    shap_result: ShapComputationResult,
    row_index: int,
    explainer: ModelShapExplainer,
    selected_threshold: float,
    top_k: int = 5,
    include_transformed: bool = True,
) -> dict[str, Any]:
    """Build structured local explanation dictionary for one commit record."""
    raw_features = dict(commit_record.get("features") or {})
    sv_row = shap_result.shap_values_transformed[row_index]
    prob = float(shap_result.predicted_probabilities[row_index])
    reconstructed = float(shap_result.reconstructed_probabilities[row_index])
    add_err = float(shap_result.additivity_abs_errors[row_index])
    pred_cls = int(prob >= float(selected_threshold))

    rolled = aggregate_shap_to_base_features(sv_row, raw_features, explainer.mapping)

    positives = sorted(
        [v for v in rolled.values() if v["shap_value"] > 0],
        key=lambda item: item["shap_value"],
        reverse=True,
    )[:top_k]
    negatives = sorted(
        [v for v in rolled.values() if v["shap_value"] < 0],
        key=lambda item: item["shap_value"],
    )[:top_k]

    for item in positives:
        item["statement"] = format_contributor_statement(
            item, output_space=shap_result.output_space
        )
    for item in negatives:
        item["statement"] = format_contributor_statement(
            item, output_space=shap_result.output_space
        )

    summary = build_human_readable_summary(
        predicted_probability=prob,
        selected_threshold=selected_threshold,
        predicted_class=pred_cls,
        model_name=shap_result.model_name,
        output_space=shap_result.output_space,
        top_positive=positives,
        top_negative=negatives,
    )

    payload: dict[str, Any] = {
        "commit_sha": str(commit_record["commit_sha"]),
        "repository_id": str(commit_record["repository_id"]),
        "predicted_risk_probability": round(prob, 8),
        "selected_threshold": float(selected_threshold),
        "predicted_class": pred_cls,
        "model_name": shap_result.model_name,
        "explainer_method": shap_result.explainer_method,
        "output_space": shap_result.output_space,
        "base_value": round(float(shap_result.base_value), 8),
        "shap_values": {
            col: rolled[col]["shap_value"]
            for col in explainer.mapping.base_feature_columns
        },
        "feature_values": {
            col: raw_features.get(col) for col in explainer.mapping.base_feature_columns
        },
        "top_positive_contributors": positives,
        "top_negative_contributors": negatives,
        "explanation_summary": summary,
        "additivity_check": {
            "reconstructed_probability": round(reconstructed, 8),
            "additivity_abs_error": round(add_err, 10),
            "tolerance": ADDITIVITY_TOLERANCE,
            "passed": bool(add_err <= ADDITIVITY_TOLERANCE),
        },
    }
    if include_transformed:
        payload["shap_values_transformed"] = {
            name: round(float(sv_row[i]), 8)
            for i, name in enumerate(explainer.mapping.transformed_feature_names)
        }
    return payload


def _compute_global_importance_stats(
    *,
    shap_result: ShapComputationResult,
    records: Sequence[dict[str, Any]],
    explainer: ModelShapExplainer,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_cols = explainer.mapping.base_feature_columns
    n_rows = len(records)
    n_base = len(base_cols)

    # Aggregate 83 transformed SHAP columns cleanly back to 68 base features per sample.
    base_sv_matrix = np.zeros((n_rows, n_base), dtype=np.float64)
    raw_val_matrix = np.empty((n_rows, n_base), dtype=np.float64)

    for i, rec in enumerate(records):
        raw_feats = rec.get("features") or {}
        sv_row = shap_result.shap_values_transformed[i]
        for j, col in enumerate(base_cols):
            base_sv_matrix[i, j] = float(sv_row[j])
            v = raw_feats.get(col)
            raw_val_matrix[i, j] = float(v) if isinstance(v, (int, float)) else np.nan
        for trans_idx, base_idx in explainer.mapping.indicator_to_base_index.items():
            base_sv_matrix[i, base_idx] += float(sv_row[trans_idx])

    ranked: list[dict[str, Any]] = []
    for j, col in enumerate(base_cols):
        vals = base_sv_matrix[:, j]
        pos_vals = vals[vals > 0]
        neg_vals = vals[vals < 0]
        ranked.append(
            {
                "feature": col,
                "mean_abs_shap": round(float(np.mean(np.abs(vals))), 8),
                "mean_shap": round(float(np.mean(vals)), 8),
                "std_shap": round(float(np.std(vals)), 8),
                "min_shap": round(float(np.min(vals)), 8),
                "max_shap": round(float(np.max(vals)), 8),
                "positive_share": round(float(np.mean(vals > 0)), 6),
                "negative_share": round(float(np.mean(vals < 0)), 6),
                "mean_positive_impact": (
                    round(float(np.mean(pos_vals)), 8) if len(pos_vals) else 0.0
                ),
                "mean_negative_impact": (
                    round(float(np.mean(neg_vals)), 8) if len(neg_vals) else 0.0
                ),
            }
        )

    ranked.sort(key=lambda item: item["mean_abs_shap"], reverse=True)
    for rank_idx, item in enumerate(ranked, start=1):
        item["rank"] = rank_idx

    max_add_err = float(np.max(shap_result.additivity_abs_errors)) if n_rows else 0.0
    mean_add_err = float(np.mean(shap_result.additivity_abs_errors)) if n_rows else 0.0

    summary_stats = {
        "model_name": shap_result.model_name,
        "explainer_method": shap_result.explainer_method,
        "output_space": shap_result.output_space,
        "base_value": round(float(shap_result.base_value), 8),
        "samples_explained": n_rows,
        "base_feature_count": n_base,
        "transformed_feature_count": len(explainer.mapping.transformed_feature_names),
        "additivity_validation": {
            "max_abs_error": round(max_add_err, 10),
            "mean_abs_error": round(mean_add_err, 10),
            "tolerance": ADDITIVITY_TOLERANCE,
            "passed": bool(max_add_err <= ADDITIVITY_TOLERANCE),
        },
        "probability_distribution": {
            "min": round(float(np.min(shap_result.predicted_probabilities)), 6),
            "median": round(float(np.median(shap_result.predicted_probabilities)), 6),
            "mean": round(float(np.mean(shap_result.predicted_probabilities)), 6),
            "p95": round(float(np.quantile(shap_result.predicted_probabilities, 0.95)), 6),
            "max": round(float(np.max(shap_result.predicted_probabilities)), 6),
        },
        "top_10_features": [item["feature"] for item in ranked[:10]],
        "_base_sv_matrix": base_sv_matrix,
        "_raw_val_matrix": raw_val_matrix,
    }
    return ranked, summary_stats


def _select_explain_subset(
    feature_records: Sequence[dict[str, Any]],
    *,
    explain_count: int,
    random_state: int,
    target_commit_sha: str | None = None,
) -> list[dict[str, Any]]:
    """Select representative commits prioritizing positives, target commit, and held-out recent slice."""
    by_sha = {str(r["commit_sha"]): r for r in feature_records}
    selected_shas: list[str] = []
    seen: set[str] = set()

    def _add(rec: dict[str, Any]) -> None:
        s = str(rec["commit_sha"])
        if s not in seen:
            seen.add(s)
            selected_shas.append(s)

    if target_commit_sha:
        if target_commit_sha not in by_sha:
            raise KeyError(f"Requested commit_sha '{target_commit_sha}' not found in feature dataset.")
        _add(by_sha[target_commit_sha])

    # Include positive labeled commits first so defect-inducing explanations are well covered.
    for rec in feature_records:
        if rec.get("label") == 1 and len(selected_shas) < explain_count:
            _add(rec)

    # Deterministically sample remaining budget from chronological records
    rng = np.random.default_rng(random_state)
    remaining_indices = [
        i for i, r in enumerate(feature_records) if str(r["commit_sha"]) not in seen
    ]
    need = max(0, explain_count - len(selected_shas))
    if need > 0 and remaining_indices:
        take = min(need, len(remaining_indices))
        chosen = np.sort(rng.choice(remaining_indices, size=take, replace=False))
        for idx in chosen:
            _add(feature_records[int(idx)])

    return [by_sha[s] for s in selected_shas]


def run_explainability_pipeline(
    *,
    repo_id: str,
    models_dir: Path,
    features_jsonl: Path,
    output_dir: Path,
    model_name: str = "selected",
    commit_sha: str | None = None,
    background_size: int = 100,
    explain_count: int = 250,
    random_state: int = 42,
    compare_all_models: bool = True,
    mirror_manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Run global + local SHAP explainability and persist artifacts & plots."""
    model_metadata = json.loads((models_dir / "model_metadata.json").read_text(encoding="utf-8"))
    feature_cols_doc = json.loads((models_dir / "feature_columns.json").read_text(encoding="utf-8"))
    training_config = json.loads((models_dir / "training_config.json").read_text(encoding="utf-8"))
    model_comparison = json.loads((models_dir / "model_comparison.json").read_text(encoding="utf-8"))

    feature_columns: list[str] = list(feature_cols_doc["feature_columns"])
    selected_model_name = str(model_metadata["selected_model_name"])
    primary_model_name = (
        selected_model_name if model_name == "selected" else model_name
    )

    thresholds_by_model = {
        m["name"]: float(m["frozen_threshold"])
        for m in model_comparison.get("models", [])
        if m.get("status") == "trained"
    }
    thresholds_by_model.setdefault(
        selected_model_name, float(model_metadata["selected_threshold"])
    )

    split_cfg = training_config.get("split_strategy", {})
    train_ratio = float(split_cfg.get("train_ratio", 0.70))
    val_ratio = float(split_cfg.get("val_ratio", 0.15))

    feature_records = load_jsonl(features_jsonl)
    X_bg_raw, _y_bg, bg_info = extract_training_background(
        feature_records=feature_records,
        feature_columns=feature_columns,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        background_size=background_size,
        random_state=random_state,
    )

    # Determine which models to explain
    models_to_run: list[str] = [primary_model_name]
    if compare_all_models:
        for candidate_name in ("random_forest", "xgboost", "logistic_regression"):
            p = models_dir / f"{candidate_name}_pipeline.joblib"
            if candidate_name not in models_to_run and p.exists():
                models_to_run.append(candidate_name)

    explain_subset = _select_explain_subset(
        feature_records,
        explain_count=explain_count,
        random_state=random_state,
        target_commit_sha=commit_sha,
    )
    X_explain_raw = np.vstack(
        [
            raw_dict_to_matrix(r.get("features") or {}, feature_columns)
            for r in explain_subset
        ]
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = output_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    global_importance_by_model: dict[str, list[dict[str, Any]]] = {}
    global_summary_by_model: dict[str, Any] = {}
    saved_plots: list[Path] = []
    primary_local_records: list[dict[str, Any]] = []
    primary_explainer: ModelShapExplainer | None = None
    primary_shap_res: ShapComputationResult | None = None
    primary_model_file: Path | None = None

    for m_name in models_to_run:
        m_path = (
            models_dir / "selected_model_pipeline.joblib"
            if model_name == "selected" and m_name == primary_model_name
            else models_dir / f"{m_name}_pipeline.joblib"
        )
        if not m_path.exists():
            raise FileNotFoundError(f"Saved model pipeline not found: {m_path}")

        pipeline = joblib.load(m_path)
        explainer = ModelShapExplainer(
            model_name=m_name,
            pipeline=pipeline,
            base_feature_columns=feature_columns,
            background_raw=X_bg_raw,
        )
        shap_res = explainer.explain_matrix(X_explain_raw)
        ranked, summary_stats = _compute_global_importance_stats(
            shap_result=shap_res,
            records=explain_subset,
            explainer=explainer,
        )

        base_sv_matrix = summary_stats.pop("_base_sv_matrix")
        raw_val_matrix = summary_stats.pop("_raw_val_matrix")

        global_importance_by_model[m_name] = ranked
        global_summary_by_model[m_name] = summary_stats

        # Generate global plots for primary model (and global bar comparison for all)
        bar_plot = plots_dir / f"shap_global_bar_{m_name}.png"
        save_global_bar_plot(
            shap_values_matrix=base_sv_matrix,
            feature_names=feature_columns,
            output_path=bar_plot,
            title=f"Global Mean |SHAP| Importance — {m_name}",
        )
        saved_plots.append(bar_plot)

        if m_name == primary_model_name:
            primary_explainer = explainer
            primary_shap_res = shap_res
            primary_model_file = m_path

            beeswarm_plot = plots_dir / f"shap_summary_beeswarm_{m_name}.png"
            save_summary_beeswarm_plot(
                shap_values_matrix=base_sv_matrix,
                feature_values_matrix=raw_val_matrix,
                feature_names=feature_columns,
                output_path=beeswarm_plot,
                title=f"SHAP Summary Beeswarm — {m_name}",
                seed=random_state,
            )
            saved_plots.append(beeswarm_plot)

            thr = thresholds_by_model.get(m_name, 0.5)
            for idx, rec in enumerate(explain_subset):
                primary_local_records.append(
                    format_local_commit_explanation(
                        commit_record=rec,
                        shap_result=shap_res,
                        row_index=idx,
                        explainer=explainer,
                        selected_threshold=thr,
                    )
                )

    assert primary_explainer is not None and primary_shap_res is not None and primary_model_file is not None

    # Pick up to 3 representative commits for local waterfall & force plots:
    # target commit_sha (if supplied), highest predicted risk commit, and median/low-risk commit.
    plot_indices: list[int] = []
    if commit_sha:
        plot_indices.append(0)
    sorted_by_prob = np.argsort(primary_shap_res.predicted_probabilities)
    high_idx = int(sorted_by_prob[-1])
    low_idx = int(sorted_by_prob[len(sorted_by_prob) // 2])
    for cand_idx in (high_idx, low_idx):
        if cand_idx not in plot_indices:
            plot_indices.append(cand_idx)

    force_plot_notes: list[str] = []
    # Recompute base matrices cleanly for local plot rendering
    primary_base_sv = np.zeros(
        (len(explain_subset), len(feature_columns)), dtype=np.float64
    )
    primary_raw_vals = np.empty(
        (len(explain_subset), len(feature_columns)), dtype=np.float64
    )
    for i, rec in enumerate(explain_subset):
        rf = rec.get("features") or {}
        sv_r = primary_shap_res.shap_values_transformed[i]
        for j, col in enumerate(feature_columns):
            primary_base_sv[i, j] = float(sv_r[j])
            val = rf.get(col)
            primary_raw_vals[i, j] = float(val) if isinstance(val, (int, float)) else np.nan
        for trans_idx, base_idx in primary_explainer.mapping.indicator_to_base_index.items():
            primary_base_sv[i, base_idx] += float(sv_r[trans_idx])

    for p_idx in plot_indices[:3]:
        c_sha = str(explain_subset[p_idx]["commit_sha"])
        prob_val = float(primary_shap_res.predicted_probabilities[p_idx])
        wf_path = plots_dir / f"local_waterfall_{c_sha[:10]}.png"
        save_local_waterfall_plot(
            base_value=primary_shap_res.base_value,
            shap_row=primary_base_sv[p_idx],
            data_row=primary_raw_vals[p_idx],
            feature_names=feature_columns,
            output_path=wf_path,
            title=f"Local SHAP Waterfall — {c_sha[:10]} (P={prob_val:.3f})",
        )
        saved_plots.append(wf_path)

        if p_idx == plot_indices[0]:
            fp_path = plots_dir / f"local_force_{c_sha[:10]}.png"
            ok_fp, fp_msg = save_local_force_plot(
                base_value=primary_shap_res.base_value,
                shap_row=primary_base_sv[p_idx],
                data_row=primary_raw_vals[p_idx],
                feature_names=feature_columns,
                output_path=fp_path,
            )
            if ok_fp:
                saved_plots.append(fp_path)
            elif fp_msg:
                force_plot_notes.append(fp_msg)

    # Save JSON and JSONL explainability outputs
    global_imp_path = output_dir / "global_feature_importance.json"
    global_imp_doc = {
        "repository_id": repo_id,
        "primary_model": primary_model_name,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "models_compared": models_to_run,
        "primary_ranking": global_importance_by_model[primary_model_name],
        "by_model": global_importance_by_model,
    }
    global_imp_path.write_text(json.dumps(global_imp_doc, indent=2), encoding="utf-8")

    global_sum_path = output_dir / "global_shap_summary.json"
    global_sum_doc = {
        "repository_id": repo_id,
        "primary_model": primary_model_name,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "background_sampling": bg_info,
        "models": global_summary_by_model,
    }
    global_sum_path.write_text(json.dumps(global_sum_doc, indent=2), encoding="utf-8")

    local_jsonl_path = output_dir / "local_commit_explanations.jsonl"
    with local_jsonl_path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in primary_local_records:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    schema_path = models_dir / "feature_columns.json"
    metadata_path = output_dir / "explainability_metadata.json"
    metadata_doc = {
        "pipeline_version": EXPLAINABILITY_VERSION,
        "repository_id": repo_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "shap_version": str(getattr(shap, "__version__", "unknown")),
        "primary_model_name": primary_model_name,
        "primary_model_path": str(primary_model_file),
        "primary_model_sha256": compute_sha256(primary_model_file),
        "feature_schema_path": str(schema_path),
        "feature_schema_sha256": compute_sha256(schema_path),
        "explanation_method": primary_explainer.explainer_method,
        "output_space": primary_explainer.output_space,
        "base_feature_count": len(feature_columns),
        "transformed_feature_count": len(primary_explainer.mapping.transformed_feature_names),
        "background_sample": bg_info,
        "commits_explained": len(primary_local_records),
        "additivity_validation": {
            m: global_summary_by_model[m]["additivity_validation"]
            for m in models_to_run
        },
        "plots_generated": [str(p) for p in saved_plots],
        "plot_notes": force_plot_notes,
        "non_causal_notice": "SHAP explanations quantify feature associations learned by the model and do not imply defect causality.",
    }
    metadata_path.write_text(json.dumps(metadata_doc, indent=2), encoding="utf-8")

    manifest_path = output_dir / "explainability_manifest.json"
    artifacts = [
        global_imp_path,
        global_sum_path,
        local_jsonl_path,
        metadata_path,
        *saved_plots,
    ]
    manifest_params = {
        "pipeline_version": EXPLAINABILITY_VERSION,
        "shap_version": str(getattr(shap, "__version__", "unknown")),
        "primary_model": primary_model_name,
        "models_compared": models_to_run,
        "commits_explained": len(primary_local_records),
        "background_size": bg_info["actual_background_size"],
        "random_state": random_state,
        "additivity_passed_all": all(
            global_summary_by_model[m]["additivity_validation"]["passed"]
            for m in models_to_run
        ),
    }
    notes = [
        "Background samples drawn strictly from chronological training split; test split never used for background.",
        "Transformed feature space (including missingness indicators) validated 1:1 against classifier.n_features_in_.",
    ]
    write_provenance_manifest(
        manifest_path,
        stage="shap_model_explainability",
        repository=repo_id,
        parameters=manifest_params,
        artifacts=artifacts,
        notes=notes,
    )
    if mirror_manifest_path is not None:
        write_provenance_manifest(
            mirror_manifest_path,
            stage="shap_model_explainability",
            repository=repo_id,
            parameters=manifest_params,
            artifacts=artifacts,
            notes=notes,
        )

    result: dict[str, Any] = {
        "repository": repo_id,
        "primary_model": primary_model_name,
        "models_compared": models_to_run,
        "commits_explained": len(primary_local_records),
        "additivity_passed": manifest_params["additivity_passed_all"],
        "max_additivity_error": global_summary_by_model[primary_model_name][
            "additivity_validation"
        ]["max_abs_error"],
        "top_5_features": [r["feature"] for r in global_importance_by_model[primary_model_name][:5]],
        "plots_count": len(saved_plots),
        "output_dir": str(output_dir),
        "manifest_path": str(manifest_path),
    }
    if commit_sha and primary_local_records:
        result["requested_commit_explanation"] = primary_local_records[0]
    return result

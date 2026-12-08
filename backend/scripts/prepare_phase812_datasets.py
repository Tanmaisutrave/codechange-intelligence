"""CLI to build isolated Phase 8.12 cross-language feature datasets and save versioned schemas."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.ml.cross_language_features import (  # noqa: E402
    LANG_AGNOSTIC_SCHEMA_DEFINITIONS,
    LANG_AWARE_SCHEMA_DEFINITIONS,
    PARSER_AVAILABILITY_FLAGS,
    SCHEMA_REGISTRY,
    SCHEMA_SET_A_ID,
    SCHEMA_SET_B_ID,
    SCHEMA_SET_C_ID,
    build_cross_language_feature_dataset,
    validate_cross_language_records,
)
from app.ml.language_parsers import ParserRegistry  # noqa: E402
from ml.datasets.provenance import compute_sha256  # noqa: E402
from scripts.build_features import _load_commits, _load_jsonl  # noqa: E402


def _save_versioned_schemas(schemas_dir: Path) -> None:
    schemas_dir.mkdir(parents=True, exist_ok=True)
    for schema_id, defs in SCHEMA_REGISTRY.items():
        payload = {
            "schema_version": schema_id,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "feature_count": len(defs),
            "feature_columns": [d["name"] for d in defs],
            "features": defs,
        }
        (schemas_dir / f"{schema_id}.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )

    set_a_no_ast = [
        d["name"] for d in SCHEMA_REGISTRY[SCHEMA_SET_A_ID] if d["group"] != "ast"
    ]
    set_c_no_parser_flags = [
        d["name"]
        for d in SCHEMA_REGISTRY[SCHEMA_SET_C_ID]
        if d["name"] not in PARSER_AVAILABILITY_FLAGS
    ]
    ablation_doc = {
        "schema_version": "robustness_ablation_v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "variants": {
            "D1_baseline_no_indicators": {
                "base_schema": SCHEMA_SET_A_ID,
                "feature_count": len(SCHEMA_REGISTRY[SCHEMA_SET_A_ID]),
                "add_missing_indicator": False,
                "imputation_strategy": "training_median",
            },
            "D2_baseline_drop_python_ast": {
                "base_schema": SCHEMA_SET_A_ID,
                "feature_count": len(set_a_no_ast),
                "feature_columns": set_a_no_ast,
                "add_missing_indicator": True,
                "imputation_strategy": "training_median",
            },
            "D3_lang_agnostic_no_indicators": {
                "base_schema": SCHEMA_SET_B_ID,
                "feature_count": len(LANG_AGNOSTIC_SCHEMA_DEFINITIONS),
                "add_missing_indicator": False,
                "imputation_strategy": "training_median",
            },
            "D4_lang_aware_no_indicators": {
                "base_schema": SCHEMA_SET_C_ID,
                "feature_count": len(LANG_AWARE_SCHEMA_DEFINITIONS),
                "add_missing_indicator": False,
                "imputation_strategy": "training_median",
            },
            "D5_lang_aware_drop_parser_flags": {
                "base_schema": SCHEMA_SET_C_ID,
                "feature_count": len(set_c_no_parser_flags),
                "feature_columns": set_c_no_parser_flags,
                "add_missing_indicator": True,
                "imputation_strategy": "training_median",
            },
            "D6_lang_aware_within_lang_imputation": {
                "base_schema": SCHEMA_SET_C_ID,
                "feature_count": len(LANG_AWARE_SCHEMA_DEFINITIONS),
                "add_missing_indicator": True,
                "imputation_strategy": "within_language_training_median",
            },
        },
    }
    (schemas_dir / "robustness_ablation_v1.json").write_text(
        json.dumps(ablation_doc, indent=2), encoding="utf-8"
    )


def _repo_inputs(repo_id: str) -> dict[str, Path]:
    if repo_id == "fastapi":
        return {
            "repo_dir": ROOT_DIR / "data" / "raw" / "fastapi" / "repo",
            "commits_jsonl": ROOT_DIR / "data" / "raw" / "fastapi" / "commits.jsonl",
            "labels_jsonl": ROOT_DIR / "data" / "processed" / "fastapi" / "commit_labels.jsonl",
            "traces_jsonl": ROOT_DIR / "data" / "processed" / "fastapi" / "szz_traces.jsonl",
            "fixes_jsonl": ROOT_DIR / "data" / "processed" / "fastapi" / "verified_bug_fixes.jsonl",
        }
    base = ROOT_DIR / "data" / "evaluation" / repo_id
    return {
        "repo_dir": base / "repo",
        "commits_jsonl": base / "commits.jsonl",
        "labels_jsonl": base / "szz" / "commit_labels.jsonl",
        "traces_jsonl": base / "szz" / "szz_traces.jsonl",
        "fixes_jsonl": base / "szz" / "verified_bug_fixes.jsonl",
    }


def _summarize_repo_records(
    *,
    repo_id: str,
    records: list[dict[str, Any]],
    validation: dict[str, Any],
    commits_sha256: str,
    labels_sha256: str,
) -> dict[str, Any]:
    lang_hist: dict[str, int] = {}
    parsed_commits = 0
    parse_error_commits = 0
    unavailable_commits = 0
    pos = 0
    neg = 0
    unk = 0

    for rec in records:
        pl = str(rec.get("primary_language") or "Unknown")
        lang_hist[pl] = lang_hist.get(pl, 0) + 1
        feats = rec["features"]
        if (feats.get("struct_parsed_files_count") or 0) > 0:
            parsed_commits += 1
        if (feats.get("struct_parse_errors") or 0) > 0:
            parse_error_commits += 1
        if (feats.get("struct_parser_unavailable_files") or 0) > 0:
            unavailable_commits += 1
        lbl = rec["label"]
        if lbl == 1:
            pos += 1
        elif lbl == 0:
            neg += 1
        else:
            unk += 1

    return {
        "repository_id": repo_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_commits": len(records),
        "positive_count": pos,
        "negative_count": neg,
        "unknown_count": unk,
        "eligible_count": pos + neg,
        "positive_prevalence": round(pos / (pos + neg), 6) if (pos + neg) else 0.0,
        "primary_language_counts": dict(sorted(lang_hist.items(), key=lambda kv: -kv[1])),
        "commits_with_structural_parse": parsed_commits,
        "commits_with_parse_errors": parse_error_commits,
        "commits_with_parser_unavailable": unavailable_commits,
        "structural_commit_coverage_ratio": round(parsed_commits / len(records), 4) if records else 0.0,
        "validation_passed": validation["passed"],
        "feature_count": validation["feature_count"],
        "input_commits_sha256": commits_sha256,
        "input_labels_sha256": labels_sha256,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare isolated Phase 8.12 cross-language datasets."
    )
    parser.add_argument(
        "--repos",
        nargs="+",
        default=["httpx", "click", "hono", "fastapi"],
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    exp_root = ROOT_DIR / "artifacts" / "experiments" / "phase_8_12"
    schemas_dir = exp_root / "feature_schemas"
    datasets_meta_dir = exp_root / "feature_datasets"
    eval_data_root = ROOT_DIR / "data" / "evaluation" / "phase_8_12"

    _save_versioned_schemas(schemas_dir)
    datasets_meta_dir.mkdir(parents=True, exist_ok=True)
    eval_data_root.mkdir(parents=True, exist_ok=True)

    with ParserRegistry() as preg:
        parser_caps = preg.capability_summary()

    manifest_repos: list[dict[str, Any]] = []
    for repo_id in args.repos:
        out_dir = eval_data_root / repo_id
        out_dir.mkdir(parents=True, exist_ok=True)
        out_jsonl = out_dir / "commit_features_cross_lang.jsonl"
        out_summary = out_dir / "dataset_summary.json"

        if out_jsonl.exists() and out_summary.exists() and not args.force:
            existing_sum = json.loads(out_summary.read_text(encoding="utf-8"))
            manifest_repos.append(existing_sum)
            print(f"[{repo_id}] Reusing cached Phase 8.12 dataset ({existing_sum['total_commits']} commits).")
            continue

        paths = _repo_inputs(repo_id)
        commits = _load_commits(paths["commits_jsonl"])
        label_rows = _load_jsonl(paths["labels_jsonl"])
        labels_by_sha = {str(r["commit_sha"]): r for r in label_rows if "commit_sha" in r}
        traces = _load_jsonl(paths["traces_jsonl"]) if paths["traces_jsonl"].exists() else []
        fixes = _load_jsonl(paths["fixes_jsonl"]) if paths["fixes_jsonl"].exists() else []
        verified_fix_shas = {
            str(f["commit_sha"])
            for f in fixes
            if f.get("verification_status") == "verified" and f.get("commit_sha")
        }

        print(f"[{repo_id}] Extracting diff hunks and cross-language features ({len(commits)} commits)...")
        records, _defs = build_cross_language_feature_dataset(
            commits=commits,
            labels_by_sha=labels_by_sha,
            repo_dir=paths["repo_dir"],
            traces=traces,
            verified_fix_shas=verified_fix_shas,
        )
        validation = validate_cross_language_records(records, schema_id=SCHEMA_SET_C_ID)
        if not validation["passed"]:
            raise RuntimeError(
                f"Validation failed for Phase 8.12 '{repo_id}': {validation['errors']}"
            )

        with out_jsonl.open("w", encoding="utf-8", newline="\n") as fh:
            for rec in records:
                fh.write(json.dumps(rec) + "\n")

        summary = _summarize_repo_records(
            repo_id=repo_id,
            records=records,
            validation=validation,
            commits_sha256=compute_sha256(paths["commits_jsonl"]),
            labels_sha256=compute_sha256(paths["labels_jsonl"]),
        )
        summary["output_features_sha256"] = compute_sha256(out_jsonl)
        out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        manifest_repos.append(summary)
        print(
            f"[{repo_id}] Done: commits={summary['total_commits']}, "
            f"struct_cov={summary['structural_commit_coverage_ratio']}, "
            f"parse_errs={summary['commits_with_parse_errors']}"
        )

    manifest_doc = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "parser_capabilities": parser_caps,
        "repositories": manifest_repos,
    }
    (datasets_meta_dir / "phase812_datasets_manifest.json").write_text(
        json.dumps(manifest_doc, indent=2), encoding="utf-8"
    )
    print(json.dumps({"status": "completed", "repositories": len(manifest_repos)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

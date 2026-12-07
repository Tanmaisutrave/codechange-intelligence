"""CLI entrypoint for Phase 8.7 SHAP model explainability (global & local)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from ml.explainability.pipeline import run_explainability_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Phase 8.7 global & local SHAP model explainability."
    )
    parser.add_argument("--repo-id", default="fastapi")
    parser.add_argument(
        "--model-name",
        default="selected",
        choices=["selected", "random_forest", "xgboost", "logistic_regression"],
        help="Model artifact to explain as primary model.",
    )
    parser.add_argument(
        "--commit-sha",
        default=None,
        help="Optional 40-char commit SHA to prioritize and output local explanation.",
    )
    parser.add_argument("--background-size", type=int, default=100)
    parser.add_argument("--explain-count", type=int, default=250)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument(
        "--single-model-only",
        action="store_true",
        help="Skip global SHAP comparison on secondary candidate models.",
    )
    parser.add_argument("--models-dir", type=Path, default=None)
    parser.add_argument("--features-jsonl", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()

    models_dir = args.models_dir or (settings.artifacts_dir / "models")
    features_jsonl = args.features_jsonl or (
        settings.processed_data_dir / args.repo_id / "features" / "commit_features.jsonl"
    )
    output_dir = args.output_dir or (settings.artifacts_dir / "explainability")

    summary = run_explainability_pipeline(
        repo_id=args.repo_id,
        models_dir=models_dir,
        features_jsonl=features_jsonl,
        output_dir=output_dir,
        model_name=args.model_name,
        commit_sha=args.commit_sha,
        background_size=args.background_size,
        explain_count=args.explain_count,
        random_state=args.random_state,
        compare_all_models=not args.single_model_only,
        mirror_manifest_path=settings.manifests_dir
        / f"{args.repo_id}_shap_explainability_manifest.json",
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

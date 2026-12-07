"""CLI entrypoint for Phase 8.6 ML model training and evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from ml.training.pipeline import run_training_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Train, evaluate, compare, and save defect prediction ML models."
    )
    parser.add_argument("--repo-id", default="fastapi")
    parser.add_argument("--features-jsonl", type=Path, default=None)
    parser.add_argument("--schema-json", type=Path, default=None)
    parser.add_argument("--labels-jsonl", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--max-fpr", type=float, default=0.30)
    parser.add_argument("--random-state", type=int, default=42)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    proc_dir = settings.processed_data_dir / args.repo_id
    feat_dir = proc_dir / "features"

    summary = run_training_pipeline(
        repo_id=args.repo_id,
        features_jsonl=args.features_jsonl or (feat_dir / "commit_features.jsonl"),
        schema_json=args.schema_json or (feat_dir / "feature_schema.json"),
        labels_jsonl=args.labels_jsonl or (proc_dir / "commit_labels.jsonl"),
        output_dir=args.output_dir or (settings.artifacts_dir / "models"),
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        max_fpr=args.max_fpr,
        random_state=args.random_state,
        input_manifests=[
            feat_dir / "feature_build_manifest.json",
            settings.manifests_dir / f"{args.repo_id}_szz_labeling_manifest.json",
        ],
        mirror_manifest_path=settings.manifests_dir
        / f"{args.repo_id}_model_training_manifest.json",
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

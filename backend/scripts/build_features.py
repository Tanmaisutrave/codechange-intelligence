"""CLI entrypoint for Phase 8.5 point-in-time feature engineering."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Sequence

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from ml.datasets.git_extractor import (
    ChangedFileRecord,
    ExtractedCommitRecord,
    get_repository_head_sha,
)
from ml.datasets.provenance import compute_sha256, write_provenance_manifest
from ml.features.feature_builder import (
    ALL_FEATURE_GROUPS,
    build_commit_feature_dataset,
)
from ml.features.feature_validator import validate_feature_dataset

FEATURE_PIPELINE_VERSION = "0.1.0"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            records.append(json.loads(stripped))
    return records


def _load_commits(commits_jsonl: Path) -> list[ExtractedCommitRecord]:
    rows = _load_jsonl(commits_jsonl)
    commits: list[ExtractedCommitRecord] = []
    for row in rows:
        changed = [
            ChangedFileRecord(
                path=str(cf["path"]),
                previous_path=cf.get("previous_path"),
                status=str(cf["status"]),
                additions=int(cf["additions"]),
                deletions=int(cf["deletions"]),
                is_binary=bool(cf.get("is_binary", False)),
            )
            for cf in row.get("changed_files", [])
        ]
        commits.append(
            ExtractedCommitRecord(
                repository_id=str(row["repository_id"]),
                commit_sha=str(row["commit_sha"]),
                parent_shas=[str(p) for p in row.get("parent_shas", [])],
                author_name=str(row.get("author_name") or ""),
                author_email=str(row.get("author_email") or ""),
                author_timestamp_epoch=int(row["author_timestamp_epoch"]),
                author_timestamp_iso=str(row["author_timestamp_iso"]),
                committer_name=str(row.get("committer_name") or ""),
                committer_email=str(row.get("committer_email") or ""),
                committer_timestamp_epoch=int(row["committer_timestamp_epoch"]),
                committer_timestamp_iso=str(row["committer_timestamp_iso"]),
                message=str(row.get("message") or ""),
                changed_files=changed,
            )
        )
    return commits


def run_feature_pipeline(
    *,
    repo_id: str,
    repo_dir: Path,
    commits_jsonl: Path,
    labels_jsonl: Path,
    traces_jsonl: Path | None,
    fixes_jsonl: Path | None,
    output_dir: Path,
    input_manifests: Sequence[Path] = (),
    enabled_groups: Sequence[str] | None = None,
    mirror_manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Execute deterministic, leakage-safe feature extraction and validation."""
    groups = tuple(enabled_groups or ALL_FEATURE_GROUPS)
    commits = _load_commits(commits_jsonl)
    label_rows = _load_jsonl(labels_jsonl)
    labels_by_sha = {str(r["commit_sha"]): r for r in label_rows if "commit_sha" in r}

    traces = _load_jsonl(traces_jsonl) if (traces_jsonl and traces_jsonl.exists()) else []
    fixes = _load_jsonl(fixes_jsonl) if (fixes_jsonl and fixes_jsonl.exists()) else []
    verified_fix_shas = {
        str(f["commit_sha"])
        for f in fixes
        if f.get("verification_status") == "verified" and f.get("commit_sha")
    }

    earliest_fix_confirm = min(
        (
            int(tr["fixing_commit_timestamp_epoch"])
            for tr in traces
            if tr.get("szz_status") == "accepted"
            and tr.get("fixing_commit_timestamp_epoch") is not None
        ),
        default=None,
    )

    earliest_verified_fix = min(
        (
            int(c.author_timestamp_epoch)
            for c in commits
            if c.commit_sha in verified_fix_shas
        ),
        default=None,
    )

    records, schema_defs = build_commit_feature_dataset(
        commits=commits,
        labels_by_sha=labels_by_sha,
        repo_dir=repo_dir,
        traces=traces,
        verified_fix_shas=verified_fix_shas,
        enabled_groups=groups,
    )

    quality = validate_feature_dataset(
        repository_id=repo_id,
        records=records,
        schema_defs=schema_defs,
        expected_commit_count=len(commits),
        commits=commits,
        earliest_fix_confirm_epoch=earliest_fix_confirm,
        earliest_verified_fix_epoch=earliest_verified_fix,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    features_path = output_dir / "commit_features.jsonl"
    schema_path = output_dir / "feature_schema.json"
    summary_path = output_dir / "feature_quality_summary.json"
    manifest_path = output_dir / "feature_build_manifest.json"

    with features_path.open("w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    schema_payload = {
        "schema_version": "1.0",
        "repository_id": repo_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "timestamp_definition": "author_timestamp_epoch (UTC seconds from commits.jsonl)",
        "same_timestamp_rule": "Commits sharing timestamp T read only historical state from commits strictly < T before advancing trackers.",
        "enabled_groups": list(groups),
        "feature_count": len(schema_defs),
        "record_metadata_fields": [
            "repository_id",
            "commit_sha",
            "commit_timestamp_epoch",
            "commit_timestamp_utc",
            "timestamp_definition",
            "label",
            "label_confidence",
            "label_status",
            "label_reason",
            "is_proxy_negative",
            "eligible_for_supervised_training",
            "observation_end_date",
        ],
        "features": schema_defs,
    }
    schema_path.write_text(json.dumps(schema_payload, indent=2), encoding="utf-8")
    summary_path.write_text(
        json.dumps(quality.to_dict(), indent=2), encoding="utf-8"
    )

    input_references: list[dict[str, Any]] = [
        {"role": "commits_dataset", "path": str(commits_jsonl), "sha256": compute_sha256(commits_jsonl)},
        {"role": "labels_dataset", "path": str(labels_jsonl), "sha256": compute_sha256(labels_jsonl)},
    ]
    if traces_jsonl and traces_jsonl.exists():
        input_references.append(
            {"role": "szz_traces", "path": str(traces_jsonl), "sha256": compute_sha256(traces_jsonl)}
        )
    if fixes_jsonl and fixes_jsonl.exists():
        input_references.append(
            {"role": "verified_bug_fixes", "path": str(fixes_jsonl), "sha256": compute_sha256(fixes_jsonl)}
        )
    for mp in input_manifests:
        if mp.exists():
            input_references.append(
                {"role": "upstream_manifest", "path": str(mp), "sha256": compute_sha256(mp)}
            )

    head_sha = get_repository_head_sha(repo_dir) if repo_dir.exists() else None
    manifest_params = {
        "pipeline_version": FEATURE_PIPELINE_VERSION,
        "enabled_groups": list(groups),
        "feature_count": quality.feature_count,
        "total_feature_records": quality.total_feature_records,
        "positive_count": quality.positive_count,
        "proxy_negative_count": quality.proxy_negative_count,
        "unknown_count": quality.unknown_count,
        "validation_passed": quality.passed,
        "leakage_checks_passed": quality.leakage_checks_passed,
        "timestamp_definition": "author_timestamp_epoch_utc",
        "input_references": input_references,
    }
    artifacts = [features_path, schema_path, summary_path]
    notes = [
        "All historical developer, file, entropy, bug-confirmation, and temporal features strictly use commits < commit_timestamp_epoch.",
        "Python AST complexity metrics are extracted solely from pre-commit parent_shas[0] versions; non-Python and added files remain null rather than fabricated.",
        "Three label states (1, 0, unknown) are preserved without converting unknown to negative.",
    ]

    write_provenance_manifest(
        manifest_path,
        stage="commit_feature_engineering",
        repository=repo_id,
        head_sha=head_sha,
        parameters=manifest_params,
        artifacts=artifacts,
        notes=notes,
    )
    if mirror_manifest_path is not None:
        write_provenance_manifest(
            mirror_manifest_path,
            stage="commit_feature_engineering",
            repository=repo_id,
            head_sha=head_sha,
            parameters=manifest_params,
            artifacts=artifacts,
            notes=notes,
        )

    return {
        "repository": repo_id,
        "validation_passed": quality.passed,
        "leakage_checks_passed": quality.leakage_checks_passed,
        "total_commits": quality.total_input_commits,
        "total_feature_records": quality.total_feature_records,
        "feature_count": quality.feature_count,
        "positive_count": quality.positive_count,
        "proxy_negative_count": quality.proxy_negative_count,
        "unknown_count": quality.unknown_count,
        "invalid_value_count": quality.invalid_value_count,
        "output_dir": str(output_dir),
        "manifest_path": str(manifest_path),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build Phase 8.5 point-in-time feature dataset for CodeChange Intelligence."
    )
    parser.add_argument("--repo-id", default="fastapi")
    parser.add_argument("--repo-dir", type=Path, default=None)
    parser.add_argument("--commits-jsonl", type=Path, default=None)
    parser.add_argument("--labels-jsonl", type=Path, default=None)
    parser.add_argument("--traces-jsonl", type=Path, default=None)
    parser.add_argument("--fixes-jsonl", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument(
        "--groups",
        nargs="+",
        choices=list(ALL_FEATURE_GROUPS),
        default=list(ALL_FEATURE_GROUPS),
        help="Optional subset of feature groups to compute.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    raw_repo_dir = settings.raw_data_dir / args.repo_id
    proc_repo_dir = settings.processed_data_dir / args.repo_id

    result = run_feature_pipeline(
        repo_id=args.repo_id,
        repo_dir=args.repo_dir or (raw_repo_dir / "repo"),
        commits_jsonl=args.commits_jsonl or (raw_repo_dir / "commits.jsonl"),
        labels_jsonl=args.labels_jsonl or (proc_repo_dir / "commit_labels.jsonl"),
        traces_jsonl=args.traces_jsonl or (proc_repo_dir / "szz_traces.jsonl"),
        fixes_jsonl=args.fixes_jsonl or (proc_repo_dir / "verified_bug_fixes.jsonl"),
        output_dir=args.output_dir or (proc_repo_dir / "features"),
        input_manifests=[
            settings.manifests_dir / f"{args.repo_id}_git_extract.json",
            settings.manifests_dir / f"{args.repo_id}_szz_labeling_manifest.json",
            proc_repo_dir / "provenance_manifest.json",
        ],
        enabled_groups=args.groups,
        mirror_manifest_path=settings.manifests_dir
        / f"{args.repo_id}_feature_build_manifest.json",
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

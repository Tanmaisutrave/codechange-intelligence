"""CLI entrypoint for Phase 8.4 Refined SZZ Defect Label Generation."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from ml.datasets.git_extractor import (
    ChangedFileRecord,
    ExtractedCommitRecord,
    get_repository_head_sha,
)
from ml.datasets.provenance import write_provenance_manifest
from ml.labeling.bug_fix_identifier import identify_bug_fixing_commits
from ml.labeling.label_generator import generate_commit_labels
from ml.labeling.label_validator import validate_szz_outputs
from ml.labeling.szz_tracer import trace_bug_fixing_commits

SZZ_PIPELINE_VERSION = "0.2.0"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            records.append(json.loads(stripped))
    return records


def _load_extracted_commits(commits_jsonl: Path) -> list[ExtractedCommitRecord]:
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
                author_timestamp_iso=str(
                    row.get("author_timestamp_iso") or row.get("author_timestamp_utc") or ""
                ),
                committer_name=str(row.get("committer_name") or ""),
                committer_email=str(row.get("committer_email") or ""),
                committer_timestamp_epoch=int(row["committer_timestamp_epoch"]),
                committer_timestamp_iso=str(
                    row.get("committer_timestamp_iso")
                    or row.get("committer_timestamp_utc")
                    or ""
                ),
                message=str(row.get("message") or ""),
                changed_files=changed,
            )
        )
    return commits


def _write_jsonl(path: Path, items: list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for item in items:
            payload = item.to_dict() if hasattr(item, "to_dict") else dict(item)
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def run_labeling_pipeline(
    *,
    repo_id: str,
    repo_dir: Path,
    commits_jsonl: Path,
    issues_jsonl: Path,
    pull_requests_jsonl: Path,
    github_manifest_path: Path | None,
    output_dir: Path,
    manifest_path: Path,
    observation_window_days: int = 180,
    max_fix_files: int = 25,
    max_changed_lines_per_fix: int = 800,
    max_candidates_for_confident_blame: int = 5,
) -> dict[str, Any]:
    """Execute end-to-end Phase 8.4 SZZ labeling and validation."""
    commits = _load_extracted_commits(commits_jsonl)
    issues = _load_jsonl(issues_jsonl)
    pull_requests = _load_jsonl(pull_requests_jsonl)

    github_complete = False
    issue_tracking_verified = len(issues) > 0 or len(pull_requests) > 0
    extra_limitations: list[str] = []

    if github_manifest_path and github_manifest_path.exists():
        gh_manifest = json.loads(github_manifest_path.read_text(encoding="utf-8"))
        gh_params = gh_manifest.get("parameters", {})
        github_complete = bool(gh_params.get("pagination_complete", False))
        repo_meta = gh_params.get("repository_metadata") or {}
        if repo_meta and "has_issues" in repo_meta:
            issue_tracking_verified = bool(repo_meta.get("has_issues"))
        if not github_complete:
            extra_limitations.append(
                f"GitHub acquisition was incomplete ({gh_params.get('retrieval_status')}); label recall may be reduced."
            )

    fixing_candidates = identify_bug_fixing_commits(
        commits,
        issues,
        pull_requests,
        max_fix_files=max_fix_files,
    )

    traces, tracing_stats = trace_bug_fixing_commits(
        repo_dir,
        commits,
        fixing_candidates,
        max_changed_lines_per_fix=max_changed_lines_per_fix,
        max_candidates_for_confident_blame=max_candidates_for_confident_blame,
    )

    snapshot_epoch = max((c.author_timestamp_epoch for c in commits), default=0)
    commit_labels = generate_commit_labels(
        commits,
        fixing_candidates,
        traces,
        snapshot_epoch=snapshot_epoch,
        observation_window_days=observation_window_days,
        issue_tracking_verified=issue_tracking_verified,
        github_acquisition_complete=github_complete,
    )

    quality_report = validate_szz_outputs(
        repository_id=repo_id,
        labels=commit_labels,
        fixing_candidates=fixing_candidates,
        traces=traces,
        tracing_stats=tracing_stats,
        observation_window_days=observation_window_days,
        snapshot_epoch=snapshot_epoch,
        additional_limitations=extra_limitations,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    fixes_path = output_dir / "verified_bug_fixes.jsonl"
    traces_path = output_dir / "szz_traces.jsonl"
    labels_path = output_dir / "commit_labels.jsonl"
    summary_path = output_dir / "label_quality_summary.json"
    local_manifest_path = output_dir / "provenance_manifest.json"

    _write_jsonl(fixes_path, fixing_candidates)
    _write_jsonl(traces_path, traces)
    _write_jsonl(labels_path, commit_labels)
    summary_path.write_text(
        json.dumps(quality_report.to_dict(), indent=2),
        encoding="utf-8",
    )

    head_sha = get_repository_head_sha(repo_dir)
    manifest_params = {
        "pipeline_version": SZZ_PIPELINE_VERSION,
        "observation_window_days": observation_window_days,
        "snapshot_epoch": snapshot_epoch,
        "github_acquisition_complete": github_complete,
        "issue_tracking_verified": issue_tracking_verified,
        "max_fix_files": max_fix_files,
        "max_changed_lines_per_fix": max_changed_lines_per_fix,
        "max_candidates_for_confident_blame": max_candidates_for_confident_blame,
        "tracing_stats": asdict(tracing_stats),
        "validation_passed": quality_report.passed,
        "positive_labels": quality_report.positive_labels,
        "negative_labels": quality_report.negative_labels,
        "unknown_labels": quality_report.unknown_labels,
    }
    artifacts = [fixes_path, traces_path, labels_path, summary_path]

    write_provenance_manifest(
        manifest_path,
        stage="szz_defect_label_generation",
        repository=repo_id,
        head_sha=head_sha,
        parameters=manifest_params,
        artifacts=artifacts,
        notes=quality_report.limitations,
    )
    write_provenance_manifest(
        local_manifest_path,
        stage="szz_defect_label_generation",
        repository=repo_id,
        head_sha=head_sha,
        parameters=manifest_params,
        artifacts=artifacts,
        notes=quality_report.limitations,
    )

    return {
        "repository": repo_id,
        "validation_passed": quality_report.passed,
        "total_commits": quality_report.total_commits,
        "positive_labels": quality_report.positive_labels,
        "negative_labels": quality_report.negative_labels,
        "unknown_labels": quality_report.unknown_labels,
        "verified_fixing_commits": quality_report.verified_fixing_commits,
        "rejected_fixing_candidates": quality_report.rejected_fixing_candidates,
        "uncertain_fixing_candidates": quality_report.uncertain_fixing_candidates,
        "total_szz_traces": quality_report.total_szz_traces,
        "accepted_szz_traces": quality_report.accepted_szz_traces,
        "output_dir": str(output_dir),
        "manifest_path": str(manifest_path),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Phase 8.4 Refined SZZ defect labeling pipeline."
    )
    parser.add_argument("--repo-id", default="fastapi")
    parser.add_argument("--repo-dir", type=Path, default=None)
    parser.add_argument("--commits-jsonl", type=Path, default=None)
    parser.add_argument("--issues-jsonl", type=Path, default=None)
    parser.add_argument("--pull-requests-jsonl", type=Path, default=None)
    parser.add_argument("--github-manifest", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--manifest-path", type=Path, default=None)
    parser.add_argument("--observation-days", type=int, default=180)
    parser.add_argument("--max-fix-files", type=int, default=25)
    parser.add_argument("--max-changed-lines", type=int, default=800)
    parser.add_argument("--max-candidates-per-fix", type=int, default=5)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    raw_repo_dir = settings.raw_data_dir / args.repo_id

    result = run_labeling_pipeline(
        repo_id=args.repo_id,
        repo_dir=args.repo_dir or (raw_repo_dir / "repo"),
        commits_jsonl=args.commits_jsonl or (raw_repo_dir / "commits.jsonl"),
        issues_jsonl=args.issues_jsonl or (raw_repo_dir / "issues.jsonl"),
        pull_requests_jsonl=args.pull_requests_jsonl or (raw_repo_dir / "pull_requests.jsonl"),
        github_manifest_path=args.github_manifest
        or (settings.manifests_dir / f"{args.repo_id}_github_acquisition_manifest.json"),
        output_dir=args.output_dir or (settings.processed_data_dir / args.repo_id),
        manifest_path=args.manifest_path
        or (settings.manifests_dir / f"{args.repo_id}_szz_labeling_manifest.json"),
        observation_window_days=args.observation_days,
        max_fix_files=args.max_fix_files,
        max_changed_lines_per_fix=args.max_changed_lines,
        max_candidates_for_confident_blame=args.max_candidates_per_fix,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

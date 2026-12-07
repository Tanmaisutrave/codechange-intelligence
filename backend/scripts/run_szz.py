from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from app.core.config import get_settings
from ml.datasets.git_extractor import extract_commits, get_repository_head_sha
from ml.datasets.provenance import write_provenance_manifest
from ml.labeling.szz_labeler import (
    BugIssueReference,
    parse_iso_to_epoch,
    run_refined_szz_labeling,
    save_szz_labels_jsonl,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Refined SZZ commit labeling on a cloned repository and fetched issues JSONL."
    )
    parser.add_argument("--repo-dir", type=Path, required=True, help="Local cloned Git repository path.")
    parser.add_argument("--repo-id", required=True, help="Repository identifier.")
    parser.add_argument("--issues-jsonl", type=Path, required=True, help="Path to fetched issues.jsonl.")
    parser.add_argument("--output", type=Path, default=None, help="Output path for SZZ labels JSONL.")
    parser.add_argument("--observation-days", type=int, default=180, help="Minimum observation window in days.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    output_path = args.output or (settings.processed_data_dir / f"{args.repo_id}_szz_labels.jsonl")
    manifest_path = settings.manifests_dir / f"{args.repo_id}_szz_manifest.json"

    bug_issues: dict[int, BugIssueReference] = {}
    with args.issues_jsonl.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            if item.get("is_bug_labeled"):
                num = int(item["issue_number"])
                bug_issues[num] = BugIssueReference(
                    issue_number=num,
                    created_at_epoch=parse_iso_to_epoch(item["created_at"]),
                    is_bug_labeled=True,
                )

    commits = extract_commits(args.repo_dir, repository_id=args.repo_id)
    head_sha = get_repository_head_sha(args.repo_dir)
    labels, summary = run_refined_szz_labeling(
        args.repo_dir,
        commits,
        bug_issues,
        observation_window_days=args.observation_days,
        issue_tracking_verified=len(bug_issues) > 0,
    )
    save_szz_labels_jsonl(labels, output_path)
    write_provenance_manifest(
        manifest_path,
        stage="refined_szz_labeling",
        repository=args.repo_id,
        head_sha=head_sha,
        parameters=asdict(summary),
        artifacts=[output_path],
        notes=summary.limitations,
    )
    print(
        f"SZZ complete for {args.repo_id}: 1={summary.positive_count}, "
        f"0={summary.negative_count}, unknown={summary.unknown_count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from ml.datasets.git_extractor import (
    GitExtractionError,
    clone_or_update_repository,
    extract_commits,
    get_default_branch,
    get_repository_head_sha,
    save_commits_csv,
    save_commits_jsonl,
)
from ml.datasets.provenance import write_provenance_manifest

SCRIPT_VERSION = "0.1.0"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Clone a Git repository (with full history) and extract commit records."
    )
    parser.add_argument("--repo-url", required=True, help="Git repository URL or local path.")
    parser.add_argument("--repo-id", required=True, help="Short repository identifier.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for extracted commits and clone cache.",
    )
    parser.add_argument(
        "--format",
        choices=("jsonl", "csv"),
        default="jsonl",
        help="Output serialization format.",
    )
    parser.add_argument("--branch", default=None, help="Optional branch ref to extract.")
    parser.add_argument("--max-commits", type=int, default=None, help="Optional max commit limit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    output_dir = args.output_dir or (settings.raw_data_dir / args.repo_id)
    clone_dir = output_dir / "repo"

    try:
        clone_or_update_repository(args.repo_url, clone_dir, bare=False)
        head_sha = get_repository_head_sha(clone_dir)
        resolved_branch = args.branch or get_default_branch(clone_dir)
        commits = extract_commits(
            clone_dir,
            repository_id=args.repo_id,
            branch=args.branch,
            max_commits=args.max_commits,
        )
        out_file = (
            output_dir / "commits.jsonl"
            if args.format == "jsonl"
            else output_dir / "commits.csv"
        )
        if args.format == "jsonl":
            save_commits_jsonl(commits, out_file)
        else:
            save_commits_csv(commits, out_file)

        manifest_file = settings.manifests_dir / f"{args.repo_id}_git_extract.json"
        write_provenance_manifest(
            manifest_file,
            stage="git_commit_extraction",
            source_url=args.repo_url,
            repository=args.repo_id,
            head_sha=head_sha,
            parameters={
                "script_version": SCRIPT_VERSION,
                "format": args.format,
                "branch": resolved_branch,
                "max_commits": args.max_commits,
                "commit_count": len(commits),
            },
            artifacts=[out_file],
        )
        print(f"Extracted {len(commits)} commits -> {out_file} (manifest: {manifest_file})")
        return 0
    except GitExtractionError as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

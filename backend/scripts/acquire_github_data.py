"""CLI script to acquire real GitHub issue and pull request metadata.

Usage (from backend/):
  python scripts/acquire_github_data.py --owner tiangolo --repo fastapi
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from app.services.github_acquisition import acquire_github_repository_data
from app.services.github_service import GitHubService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Acquire real GitHub issues and pull requests with provenance."
    )
    parser.add_argument("--owner", default="tiangolo", help="GitHub repository owner.")
    parser.add_argument("--repo", default="fastapi", help="GitHub repository name.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to write issues.jsonl and pull_requests.jsonl (default: data/raw/<repo>).",
    )
    parser.add_argument(
        "--manifest-path",
        type=Path,
        default=None,
        help="Path for provenance manifest JSON (default: data/manifests/<repo>_github_acquisition_manifest.json).",
    )
    parser.add_argument(
        "--state",
        default="all",
        choices=["open", "closed", "all"],
        help="GitHub issue/PR state filter.",
    )
    parser.add_argument("--per-page", type=int, default=100, help="Items per API page (1-100).")
    parser.add_argument(
        "--max-issue-pages",
        type=int,
        default=10,
        help="Maximum issue pages to retrieve.",
    )
    parser.add_argument(
        "--max-pr-pages",
        type=int,
        default=10,
        help="Maximum pull request pages to retrieve.",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=2,
        help="Maximum retries on transient network or 5xx errors.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=25.0,
        help="HTTP request timeout in seconds.",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = get_settings()

    output_dir = args.output_dir or (settings.raw_data_dir / args.repo)
    manifest_path = args.manifest_path or (
        settings.manifests_dir / f"{args.repo}_github_acquisition_manifest.json"
    )
    token = settings.github_token.strip() if settings.github_token else None

    with GitHubService(
        token=token,
        timeout_seconds=args.timeout_seconds,
        max_retries=args.max_retries,
    ) as service:
        summary = acquire_github_repository_data(
            owner=args.owner,
            repo=args.repo,
            output_dir=output_dir,
            manifest_path=manifest_path,
            service=service,
            authenticated=bool(token),
            state=args.state,
            per_page=args.per_page,
            max_issue_pages=args.max_issue_pages,
            max_pr_pages=args.max_pr_pages,
        )

    print(json.dumps(summary.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import json
from pathlib import Path
from app.core.config import get_settings
from app.services.github_service import GitHubAPIError, GitHubService
from ml.datasets.provenance import write_provenance_manifest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch paginated GitHub issues and detect bug-labeled reports."
    )
    parser.add_argument("--owner", required=True, help="GitHub repository owner.")
    parser.add_argument("--repo", required=True, help="GitHub repository name.")
    parser.add_argument("--max-pages", type=int, default=5, help="Max issue pages to fetch.")
    parser.add_argument("--output", type=Path, default=None, help="Output JSONL path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    output_path = args.output or (settings.raw_data_dir / args.repo / "issues.jsonl")
    manifest_path = settings.manifests_dir / f"{args.repo}_issues_manifest.json"

    try:
        with GitHubService(token=settings.github_token) as gh:
            issues = gh.fetch_issues(
                args.owner,
                args.repo,
                state="all",
                max_pages=args.max_pages,
            )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            for item in issues:
                handle.write(json.dumps(item.to_dict()) + "\n")

        bug_count = sum(1 for i in issues if i.is_bug_labeled)
        write_provenance_manifest(
            manifest_path,
            stage="github_issue_acquisition",
            source_url=f"https://github.com/{args.owner}/{args.repo}",
            repository=f"{args.owner}/{args.repo}",
            parameters={"max_pages": args.max_pages, "issue_count": len(issues), "bug_labeled_count": bug_count},
            artifacts=[output_path],
        )
        print(f"Fetched {len(issues)} issues ({bug_count} bug-labeled) -> {output_path}")
        return 0
    except GitHubAPIError as exc:
        print(f"ERROR: GitHub issue acquisition failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

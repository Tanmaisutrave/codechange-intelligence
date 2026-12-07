from __future__ import annotations

import argparse
from pathlib import Path
from app.core.config import get_settings
from app.services.github_service import GitHubService
from ml.datasets.repo_inspector import (
    inspect_candidate_repository,
    load_candidate_repositories,
    save_inspection_results,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect configured candidate GitHub repositories and record suitability + provenance."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "ml" / "datasets" / "candidates.json",
        help="Path to candidate repositories JSON config.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSON path for inspection results.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    criteria, candidates = load_candidate_repositories(args.config)
    output_path = args.output or (settings.processed_data_dir / "candidate_inspection.json")
    manifest_path = settings.manifests_dir / "candidate_inspection_manifest.json"

    with GitHubService(token=settings.github_token) as gh:
        results = []
        for candidate in candidates:
            local_clone = settings.raw_data_dir / candidate.id / "repo"
            res = inspect_candidate_repository(
                candidate,
                github_service=gh,
                local_clone_dir=local_clone if local_clone.exists() else None,
                criteria=criteria,
            )
            results.append(res)
            status_label = "PASS" if res.suitability_passed else f"CHECK ({res.inspection_status})"
            print(f"[{status_label}] {res.owner}/{res.name} | license={res.license_spdx} | err={res.error_message}")

    save_inspection_results(results, output_path, manifest_path)
    print(f"Saved inspection report -> {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

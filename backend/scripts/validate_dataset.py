from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from ml.datasets.data_validator import validate_commits_jsonl


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate extracted commits.jsonl integrity and repository consistency."
    )
    parser.add_argument(
        "--commits-jsonl",
        type=Path,
        required=True,
        help="Path to commits.jsonl dataset.",
    )
    parser.add_argument(
        "--repo-dir",
        type=Path,
        default=None,
        help="Optional local cloned repository directory for consistency checks.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Optional provenance manifest JSON for consistency checks.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional output JSON report path.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()

    report = validate_commits_jsonl(
        args.commits_jsonl,
        repo_dir=args.repo_dir,
        manifest_path=args.manifest,
    )

    out_path = args.output_json or (
        settings.processed_data_dir / f"{args.commits_jsonl.parent.name}_data_quality.json"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    print(
        f"Validation {'PASSED' if report.passed else 'FAILED'} | "
        f"commits={report.total_commits} (unique={report.unique_commits}, dup={report.duplicate_commits}) | "
        f"files={report.total_changed_files} | errors={report.error_count} | warnings={report.warning_count}"
    )
    print(f"Report saved -> {out_path}")
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Acquire and label Java (google/gson) and Go (labstack/echo) benchmarks strictly under Phase 8.13."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

load_dotenv(BACKEND_ROOT / ".env", override=True)

from app.ml.cross_language_features import (  # noqa: E402
    SCHEMA_SET_C_ID,
    build_cross_language_feature_dataset,
    validate_cross_language_records,
)
from app.services.github_service import GitHubService  # noqa: E402
from ml.datasets.provenance import compute_sha256  # noqa: E402
from scripts.build_features import _load_commits, _load_jsonl  # noqa: E402
from scripts.prepare_eval_datasets import prepare_one_repository  # noqa: E402

JAVA_GO_TARGETS: dict[str, tuple[str, str, str, str]] = {
    "gson": ("google", "gson", "https://github.com/google/gson.git", "Java"),
    "echo": ("labstack", "echo", "https://github.com/labstack/echo.git", "Go"),
}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare isolated Phase 8.13 Java and Go labeled benchmarks."
    )
    parser.add_argument(
        "--repos",
        nargs="+",
        default=["gson", "echo"],
        choices=list(JAVA_GO_TARGETS.keys()),
    )
    args = parser.parse_args()

    token = os.getenv("GITHUB_TOKEN")
    eval_root = BACKEND_ROOT / "data" / "evaluation" / "phase_8_13"
    exp_bench_dir = BACKEND_ROOT / "artifacts" / "experiments" / "phase_8_13" / "benchmarks"
    eval_root.mkdir(parents=True, exist_ok=True)
    exp_bench_dir.mkdir(parents=True, exist_ok=True)

    github_service = GitHubService(token=token)
    manifest_rows: list[dict[str, Any]] = []

    for repo_id in args.repos:
        owner, name, url, ecosystem = JAVA_GO_TARGETS[repo_id]
        repo_base = eval_root / repo_id
        prep_summary_path = repo_base / "eval_prep_summary.json"
        if prep_summary_path.exists() and (repo_base / "commits.jsonl").exists() and (repo_base / "szz" / "commit_labels.jsonl").exists():
            print(f"[{repo_id}] Reusing existing prepared base dataset...", flush=True)
            base_summary = json.loads(prep_summary_path.read_text(encoding="utf-8"))
        else:
            base_summary = prepare_one_repository(
                repo_id=repo_id,
                owner=owner,
                name=name,
                url=url,
                eval_root=eval_root,
                github_service=github_service,
                authenticated=bool(token),
            )

        # Now extract unified Phase 8.12/8.13 cross-language features using tree-sitter Java/Go
        xl_jsonl = repo_base / "commit_features_cross_lang.jsonl"
        xl_summary_path = repo_base / "cross_lang_summary.json"

        if xl_jsonl.exists():
            print(f"[{repo_id}] Reusing existing cross-language features ({ecosystem})...", flush=True)
            records = _load_jsonl(xl_jsonl)
            validation = validate_cross_language_records(records, schema_id=SCHEMA_SET_C_ID)
        else:
            commits = _load_commits(repo_base / "commits.jsonl")
            label_rows = _load_jsonl(repo_base / "szz" / "commit_labels.jsonl")
            labels_by_sha = {str(r["commit_sha"]): r for r in label_rows if "commit_sha" in r}
            traces_path = repo_base / "szz" / "szz_traces.jsonl"
            fixes_path = repo_base / "szz" / "verified_bug_fixes.jsonl"
            traces = _load_jsonl(traces_path) if traces_path.exists() else []
            fixes = _load_jsonl(fixes_path) if fixes_path.exists() else []
            verified_fix_shas = {
                str(f["commit_sha"])
                for f in fixes
                if f.get("verification_status") == "verified" and f.get("commit_sha")
            }

            print(f"[{repo_id}] Building cross-language features ({ecosystem}, {len(commits)} commits)...", flush=True)
            records, _defs = build_cross_language_feature_dataset(
                commits=commits,
                labels_by_sha=labels_by_sha,
                repo_dir=repo_base / "repo",
                traces=traces,
                verified_fix_shas=verified_fix_shas,
            )
            validation = validate_cross_language_records(records, schema_id=SCHEMA_SET_C_ID)
            if not validation["passed"]:
                raise RuntimeError(
                    f"Cross-language validation failed for '{repo_id}': {validation['errors']}"
                )

            with xl_jsonl.open("w", encoding="utf-8", newline="\n") as fh:
                for rec in records:
                    fh.write(json.dumps(rec) + "\n")

        parsed_commits = sum(
            1 for r in records if (r["features"].get("struct_parsed_files_count") or 0) > 0
        )
        parse_err_commits = sum(
            1 for r in records if (r["features"].get("struct_parse_errors") or 0) > 0
        )
        xl_summary = {
            "repository_id": repo_id,
            "full_name": f"{owner}/{name}",
            "ecosystem_language": ecosystem,
            "total_commits": len(records),
            "positive_count": int(base_summary["label_summary"]["positive_labels"]),
            "negative_count": int(base_summary["label_summary"]["negative_labels"]),
            "unknown_count": int(base_summary["label_summary"]["unknown_labels"]),
            "eligible_count": int(base_summary["label_summary"]["positive_labels"])
            + int(base_summary["label_summary"]["negative_labels"]),
            "issues_count": base_summary["issues_count"],
            "pull_requests_count": base_summary["pull_requests_count"],
            "github_complete": base_summary["github_complete"],
            "commits_with_structural_parse": parsed_commits,
            "commits_with_parse_errors": parse_err_commits,
            "structural_commit_coverage_ratio": round(parsed_commits / len(records), 4)
            if records
            else 0.0,
            "cross_lang_validation_passed": validation["passed"],
            "feature_count": validation["feature_count"],
            "output_features_sha256": compute_sha256(xl_jsonl),
        }
        xl_summary_path.write_text(json.dumps(xl_summary, indent=2), encoding="utf-8")
        manifest_rows.append(xl_summary)
        print(
            f"[{repo_id}] Cross-lang done: commits={xl_summary['total_commits']}, "
            f"pos={xl_summary['positive_count']}, neg={xl_summary['negative_count']}, "
            f"unk={xl_summary['unknown_count']}, struct_cov={xl_summary['structural_commit_coverage_ratio']}, "
            f"parse_errs={parse_err_commits}"
        )

    manifest_doc = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "rejected_go_candidates_screened": [
            {"full_name": "gofiber/fiber", "reason": "0 closed issues labeled 'bug'"},
            {"full_name": "spf13/cobra", "reason": "0 closed issues labeled 'bug'"},
            {"full_name": "caddyserver/caddy", "reason": "0 closed issues labeled 'bug'"},
            {"full_name": "gin-gonic/gin", "reason": "Only 3 closed issues labeled 'bug'"},
            {"full_name": "go-chi/chi", "reason": "Only 1 closed issue labeled 'bug'"},
        ],
        "rejected_java_candidates_screened": [
            {"full_name": "FasterXML/jackson-core", "reason": "0 closed issues labeled 'bug'"},
            {"full_name": "square/retrofit", "reason": "HTTP 301 / moved repo"},
        ],
        "repositories": manifest_rows,
    }
    (exp_bench_dir / "java_go_datasets_manifest.json").write_text(
        json.dumps(manifest_doc, indent=2), encoding="utf-8"
    )
    print(json.dumps({"status": "completed", "repositories": manifest_rows}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

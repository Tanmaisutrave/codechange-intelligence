"""Acquire full Git history, GitHub issues/PRs, SZZ labels, and 68 features for cross-repo evaluation.

Stores isolated datasets under ``backend/data/evaluation/<repo_id>/`` without touching
``backend/data/raw/fastapi/``, ``backend/data/processed/fastapi/``, or ``backend/artifacts/models/``.
"""

from __future__ import annotations

import argparse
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

from app.core.config import get_settings
from app.services.github_acquisition import acquire_github_repository_data
from app.services.github_service import GitHubService
from ml.datasets.data_validator import validate_commits_jsonl
from ml.datasets.git_extractor import (
    clone_or_update_repository,
    extract_commits,
    get_default_branch,
    get_repository_head_sha,
    save_commits_jsonl,
)
from ml.datasets.provenance import write_provenance_manifest
from scripts.build_features import run_feature_pipeline
from scripts.run_szz_labeling import run_labeling_pipeline

TARGET_EVAL_REPOS: dict[str, tuple[str, str, str]] = {
    "httpx": ("encode", "httpx", "https://github.com/encode/httpx.git"),
    "click": ("pallets", "click", "https://github.com/pallets/click.git"),
    "hono": ("honojs", "hono", "https://github.com/honojs/hono.git"),
}


def prepare_one_repository(
    *,
    repo_id: str,
    owner: str,
    name: str,
    url: str,
    eval_root: Path,
    github_service: GitHubService,
    authenticated: bool,
    observation_window_days: int = 180,
) -> dict[str, Any]:
    base_dir = eval_root / repo_id
    repo_dir = base_dir / "repo"
    commits_jsonl = base_dir / "commits.jsonl"
    git_manifest = base_dir / "manifests" / "git_extract.json"
    gh_manifest = base_dir / "manifests" / "github_acquisition_manifest.json"
    szz_dir = base_dir / "szz"
    szz_manifest = base_dir / "manifests" / "szz_labeling_manifest.json"
    features_dir = base_dir / "features"

    feat_summary_path = features_dir / "feature_quality_summary.json"
    if (features_dir / "commit_features.jsonl").exists() and (szz_dir / "label_quality_summary.json").exists() and feat_summary_path.exists():
        print(f"[{repo_id}] Existing complete evaluation dataset found; summarizing without re-fetching.")
        szz_summary = json.loads((szz_dir / "label_quality_summary.json").read_text(encoding="utf-8"))
        feat_summary = json.loads(feat_summary_path.read_text(encoding="utf-8"))
        gh_doc = json.loads(gh_manifest.read_text(encoding="utf-8")) if gh_manifest.exists() else {}
        gh_p = gh_doc.get("parameters", {})
        branch = get_default_branch(repo_dir)
        head_sha = get_repository_head_sha(repo_dir)
        summary = {
            "repository_id": repo_id,
            "full_name": f"{owner}/{name}",
            "source_url": url,
            "branch": branch,
            "head_sha": head_sha,
            "total_commits": szz_summary["total_commits"],
            "issues_count": (gh_p.get("issues") or {}).get("record_count"),
            "pull_requests_count": (gh_p.get("pull_requests") or {}).get("record_count"),
            "github_complete": bool(gh_p.get("pagination_complete", False)),
            "label_summary": szz_summary,
            "feature_validation_passed": bool(feat_summary.get("passed", False)),
            "leakage_checks_passed": bool(feat_summary.get("leakage_checks_passed", False)),
            "feature_count": int(feat_summary.get("feature_count", 68)),
        }
        (base_dir / "eval_prep_summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        print(
            f"[{repo_id}] Done (cached): commits={summary['total_commits']} pos={szz_summary['positive_labels']} "
            f"neg={szz_summary['negative_labels']} unk={szz_summary['unknown_labels']} "
            f"feat_ok={summary['feature_validation_passed']}"
        )
        return summary

    print(f"[{repo_id}] 1/4 Cloning/updating {url} ...")
    clone_or_update_repository(url, repo_dir, bare=False, allow_local_path=False)
    branch = get_default_branch(repo_dir)
    head_sha = get_repository_head_sha(repo_dir)

    commits = extract_commits(repo_dir, repository_id=repo_id)
    save_commits_jsonl(commits, commits_jsonl)
    write_provenance_manifest(
        git_manifest,
        stage="eval_git_commit_extraction",
        source_url=url,
        repository=f"{owner}/{name}",
        head_sha=head_sha,
        parameters={"branch": branch, "commit_count": len(commits)},
        artifacts=[commits_jsonl],
    )
    dq = validate_commits_jsonl(
        commits_jsonl, repo_dir=repo_dir, manifest_path=git_manifest
    )
    if not dq.passed:
        raise RuntimeError(f"[{repo_id}] Commit validation failed ({dq.error_count} errors).")

    print(f"[{repo_id}] 2/4 Acquiring GitHub issues & PRs for {owner}/{name} ...")
    gh_summary = acquire_github_repository_data(
        owner=owner,
        repo=name,
        output_dir=base_dir,
        manifest_path=gh_manifest,
        service=github_service,
        authenticated=authenticated,
        state="all",
        per_page=100,
    )

    print(f"[{repo_id}] 3/4 Running Refined SZZ labeling ({len(commits)} commits) ...")
    szz_res = run_labeling_pipeline(
        repo_id=repo_id,
        repo_dir=repo_dir,
        commits_jsonl=commits_jsonl,
        issues_jsonl=base_dir / "issues.jsonl",
        pull_requests_jsonl=base_dir / "pull_requests.jsonl",
        github_manifest_path=gh_manifest,
        output_dir=szz_dir,
        manifest_path=szz_manifest,
        observation_window_days=observation_window_days,
    )

    print(f"[{repo_id}] 4/4 Building 68-feature dataset ...")
    feat_res = run_feature_pipeline(
        repo_id=repo_id,
        repo_dir=repo_dir,
        commits_jsonl=commits_jsonl,
        labels_jsonl=szz_dir / "commit_labels.jsonl",
        traces_jsonl=szz_dir / "szz_traces.jsonl",
        fixes_jsonl=szz_dir / "verified_bug_fixes.jsonl",
        output_dir=features_dir,
        input_manifests=[git_manifest, gh_manifest, szz_manifest],
    )

    summary = {
        "repository_id": repo_id,
        "full_name": f"{owner}/{name}",
        "source_url": url,
        "branch": branch,
        "head_sha": head_sha,
        "total_commits": len(commits),
        "issues_count": gh_summary.issues_count,
        "pull_requests_count": gh_summary.pull_requests_count,
        "github_complete": gh_summary.pagination_complete,
        "label_summary": szz_res,
        "feature_validation_passed": bool(feat_res["validation_passed"]),
        "leakage_checks_passed": bool(feat_res["leakage_checks_passed"]),
        "feature_count": int(feat_res["feature_count"]),
    }
    (base_dir / "eval_prep_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(
        f"[{repo_id}] Done: commits={len(commits)} pos={szz_res['positive_labels']} "
        f"neg={szz_res['negative_labels']} unk={szz_res['unknown_labels']} "
        f"feat_ok={feat_res['validation_passed']}"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repos",
        nargs="+",
        default=["httpx", "click", "hono"],
        choices=sorted(TARGET_EVAL_REPOS.keys()),
    )
    args = parser.parse_args()

    settings = get_settings()
    eval_root = settings.data_dir / "evaluation"
    eval_root.mkdir(parents=True, exist_ok=True)
    token = (os.getenv("GITHUB_TOKEN") or settings.github_token or "").strip() or None

    summaries: list[dict[str, Any]] = []
    with GitHubService(token=token, timeout_seconds=30.0, max_retries=3) as svc:
        for repo_id in args.repos:
            owner, name, url = TARGET_EVAL_REPOS[repo_id]
            summaries.append(
                prepare_one_repository(
                    repo_id=repo_id,
                    owner=owner,
                    name=name,
                    url=url,
                    eval_root=eval_root,
                    github_service=svc,
                    authenticated=bool(token),
                    observation_window_days=settings.observation_window_days,
                )
            )

    (eval_root / "datasets_manifest.json").write_text(
        json.dumps({"datasets": summaries}, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

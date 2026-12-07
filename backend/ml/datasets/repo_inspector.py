from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from typing import Any
from app.services.github_service import GitHubAPIError, GitHubService
from ml.datasets.git_extractor import is_valid_git_repo
from ml.datasets.provenance import write_provenance_manifest

PERMISSIVE_SPDX = frozenset(
    {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"}
)


@dataclass(slots=True)
class CandidateRepoConfig:
    id: str
    owner: str
    name: str
    url: str
    primary_language: str
    notes: str


@dataclass(slots=True)
class RepositoryInspectionResult:
    id: str
    owner: str
    name: str
    url: str
    inspection_status: str
    license_spdx: str | None
    default_branch: str | None
    commit_count: int | None
    age_days: int | None
    created_at_utc: str | None
    has_issues: bool | None
    open_issues_count: int | None
    suitability_passed: bool
    suitability_reasons: list[str]
    error_message: str | None = None


def load_candidate_repositories(config_path: Path) -> tuple[dict[str, Any], list[CandidateRepoConfig]]:
    """Load candidate repository definitions and selection criteria from JSON."""
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    criteria = raw.get("selection_criteria", {})
    repos = [
        CandidateRepoConfig(
            id=item["id"],
            owner=item["owner"],
            name=item["name"],
            url=item["url"],
            primary_language=item.get("primary_language", "Unknown"),
            notes=item.get("notes", ""),
        )
        for item in raw.get("repositories", [])
    ]
    return criteria, repos


def _inspect_local_git_stats(repo_dir: Path) -> tuple[int | None, int | None, str | None]:
    """Return (commit_count, age_days, first_commit_iso) from a local git clone."""
    if not is_valid_git_repo(repo_dir):
        return None, None, None

    count_proc = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        shell=False,
    )
    commit_count = (
        int(count_proc.stdout.strip())
        if count_proc.returncode == 0 and count_proc.stdout.strip().isdigit()
        else None
    )

    first_proc = subprocess.run(
        ["git", "log", "--reverse", "--format=%at", "-n", "1"],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        shell=False,
    )
    if first_proc.returncode == 0 and first_proc.stdout.strip().isdigit():
        first_epoch = int(first_proc.stdout.strip())
        first_dt = datetime.fromtimestamp(first_epoch, tz=timezone.utc)
        age_days = (datetime.now(timezone.utc) - first_dt).days
        return commit_count, age_days, first_dt.isoformat()
    return commit_count, None, None


def inspect_candidate_repository(
    candidate: CandidateRepoConfig,
    *,
    github_service: GitHubService | None,
    local_clone_dir: Path | None = None,
    criteria: dict[str, Any] | None = None,
) -> RepositoryInspectionResult:
    """Inspect repository suitability from GitHub API and/or local Git clone without fabricating missing data."""
    criteria = criteria or {}
    min_commits = int(criteria.get("min_commits", 2000))
    min_age_days = int(criteria.get("min_age_days", 1095))
    allowed_licenses = set(criteria.get("permissive_spdx_licenses", PERMISSIVE_SPDX))

    license_spdx: str | None = None
    default_branch: str | None = None
    has_issues: bool | None = None
    open_issues_count: int | None = None
    created_at_utc: str | None = None
    age_days: int | None = None
    commit_count: int | None = None
    errors: list[str] = []

    if github_service is not None:
        try:
            meta = github_service.fetch_repository_metadata(candidate.owner, candidate.name)
            license_spdx = meta.get("license_spdx")
            default_branch = meta.get("default_branch")
            has_issues = meta.get("has_issues")
            open_issues_count = meta.get("open_issues_count")
            created_at_utc = meta.get("created_at")
            if created_at_utc:
                created_dt = datetime.fromisoformat(created_at_utc.replace("Z", "+00:00"))
                age_days = (datetime.now(timezone.utc) - created_dt).days
        except GitHubAPIError as exc:
            errors.append(str(exc))

    if local_clone_dir is not None:
        local_count, local_age, first_iso = _inspect_local_git_stats(local_clone_dir)
        if local_count is not None:
            commit_count = local_count
        if age_days is None and local_age is not None:
            age_days = local_age
        if created_at_utc is None and first_iso is not None:
            created_at_utc = first_iso

    reasons: list[str] = []
    if license_spdx is None:
        reasons.append("License could not be verified (API unavailable or missing SPDX).")
    elif license_spdx not in allowed_licenses:
        reasons.append(f"License '{license_spdx}' is not in allowed permissive list.")

    if commit_count is None:
        reasons.append("Commit count unavailable (requires local clone).")
    elif commit_count < min_commits:
        reasons.append(f"Commit count {commit_count} is below threshold {min_commits}.")

    if age_days is None:
        reasons.append("Repository age could not be determined.")
    elif age_days < min_age_days:
        reasons.append(f"Repository age {age_days}d is below {min_age_days}d.")

    if has_issues is False:
        reasons.append("GitHub issue tracking is disabled.")
    elif has_issues is None:
        reasons.append("Issue tracking availability could not be verified.")

    status = "inspected" if not errors else "partial_or_failed"
    suitability_passed = len(reasons) == 0 and len(errors) == 0

    return RepositoryInspectionResult(
        id=candidate.id,
        owner=candidate.owner,
        name=candidate.name,
        url=candidate.url,
        inspection_status=status,
        license_spdx=license_spdx,
        default_branch=default_branch,
        commit_count=commit_count,
        age_days=age_days,
        created_at_utc=created_at_utc,
        has_issues=has_issues,
        open_issues_count=open_issues_count,
        suitability_passed=suitability_passed,
        suitability_reasons=reasons,
        error_message="; ".join(errors) if errors else None,
    )


def save_inspection_results(
    results: list[RepositoryInspectionResult],
    output_path: Path,
    manifest_path: Path,
) -> Path:
    """Save repository inspection results and create provenance manifest."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "results": [asdict(r) for r in results],
    }
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    write_provenance_manifest(
        manifest_path,
        stage="candidate_repository_inspection",
        parameters={"candidate_count": len(results)},
        artifacts=[output_path],
        notes=[
            "Results reflect actual verified API/clone checks only; missing fields indicate unverified checks."
        ],
    )
    return output_path

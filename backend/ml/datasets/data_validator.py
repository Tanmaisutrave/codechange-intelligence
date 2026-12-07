from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from typing import Any

from ml.datasets.provenance import compute_sha256

_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
_GIT_OCTAL_ESCAPE_RE = re.compile(r"\\[0-7]{3}")
VALID_FILE_STATUSES = frozenset({"added", "modified", "deleted", "renamed"})


@dataclass(slots=True)
class ValidationIssue:
    line_number: int
    severity: str  # "error" | "warning"
    code: str
    message: str
    commit_sha: str | None = None


@dataclass(slots=True)
class RepositoryConsistencyReport:
    checked: bool
    jsonl_commit_count: int
    git_rev_list_count: int | None
    manifest_commit_count: int | None
    repo_head_sha: str | None
    manifest_head_sha: str | None
    artifact_sha256_actual: str | None
    artifact_sha256_manifest: str | None
    counts_match: bool
    head_shas_match: bool
    artifact_hash_matches: bool
    discrepancies: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DataQualityReport:
    dataset_path: str
    validated_at_utc: str
    passed: bool
    total_lines: int
    valid_json_lines: int
    invalid_json_lines: int
    total_commits: int
    unique_commits: int
    duplicate_commits: int
    commits_with_no_changed_files: int
    merge_commits_with_no_changed_files: int
    non_merge_commits_with_no_changed_files: int
    commits_with_missing_timestamps: int
    commits_with_empty_messages: int
    commits_with_merge_parents: int
    root_commits: int
    commits_with_binary_files: int
    total_changed_files: int
    non_ascii_utf8_paths: int
    escaped_octal_paths: int
    file_status_distribution: dict[str, int]
    total_additions: int
    total_deletions: int
    earliest_author_date_utc: str | None
    latest_author_date_utc: str | None
    earliest_committer_date_utc: str | None
    latest_committer_date_utc: str | None
    consistency: RepositoryConsistencyReport
    error_count: int
    warning_count: int
    errors: list[ValidationIssue] = field(default_factory=list)
    warnings: list[ValidationIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_valid_iso_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _validate_utf8_path(path: Any) -> tuple[bool, bool, bool]:
    """Return (is_valid_utf8, has_non_ascii, has_octal_escape)."""
    if not isinstance(path, str) or not path:
        return False, False, False
    try:
        path.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        return False, False, False
    has_non_ascii = any(ord(ch) > 127 for ch in path)
    has_octal_escape = bool(_GIT_OCTAL_ESCAPE_RE.search(path))
    return True, has_non_ascii, has_octal_escape


def _run_git_inspect(args: list[str], cwd: Path) -> str | None:
    if not cwd.exists():
        return None
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        shell=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def check_repository_consistency(
    commits_jsonl: Path,
    *,
    jsonl_commit_count: int,
    repo_dir: Path | None = None,
    manifest_path: Path | None = None,
) -> RepositoryConsistencyReport:
    """Compare JSONL counts/SHAs against the Git repository and provenance manifest."""
    git_count: int | None = None
    repo_head: str | None = None
    manifest_count: int | None = None
    manifest_head: str | None = None
    manifest_sha256: str | None = None
    actual_sha256: str | None = None
    discrepancies: list[str] = []

    if repo_dir is not None:
        raw_count = _run_git_inspect(["rev-list", "--count", "HEAD"], cwd=repo_dir)
        if raw_count and raw_count.isdigit():
            git_count = int(raw_count)
        else:
            discrepancies.append(f"Could not read git rev-list count from '{repo_dir}'.")

        repo_head = _run_git_inspect(["rev-parse", "HEAD"], cwd=repo_dir)
        if not repo_head:
            discrepancies.append(f"Could not read HEAD SHA from '{repo_dir}'.")

    if manifest_path is not None:
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                params = manifest.get("parameters") or {}
                if isinstance(params.get("commit_count"), int):
                    manifest_count = params["commit_count"]
                manifest_head = manifest.get("head_sha")
                artifacts = manifest.get("artifacts") or []
                if artifacts and isinstance(artifacts[0], dict):
                    manifest_sha256 = artifacts[0].get("sha256")
            except (OSError, json.JSONDecodeError) as exc:
                discrepancies.append(f"Failed to parse manifest '{manifest_path}': {exc}")
        else:
            discrepancies.append(f"Manifest file not found: '{manifest_path}'.")

    if commits_jsonl.exists():
        actual_sha256 = compute_sha256(commits_jsonl)

    counts_match = True
    if git_count is not None and jsonl_commit_count != git_count:
        counts_match = False
        discrepancies.append(
            f"JSONL count ({jsonl_commit_count}) != git rev-list count ({git_count})."
        )
    if manifest_count is not None and jsonl_commit_count != manifest_count:
        counts_match = False
        discrepancies.append(
            f"JSONL count ({jsonl_commit_count}) != manifest commit_count ({manifest_count})."
        )
    if git_count is not None and manifest_count is not None and git_count != manifest_count:
        counts_match = False
        discrepancies.append(
            f"git rev-list count ({git_count}) != manifest commit_count ({manifest_count})."
        )

    head_shas_match = True
    if repo_head is not None and manifest_head is not None and repo_head != manifest_head:
        head_shas_match = False
        discrepancies.append(
            f"Repo HEAD ({repo_head}) != manifest head_sha ({manifest_head})."
        )

    artifact_hash_matches = True
    if actual_sha256 is not None and manifest_sha256 is not None:
        if actual_sha256 != manifest_sha256:
            artifact_hash_matches = False
            discrepancies.append(
                f"JSONL SHA-256 ({actual_sha256}) != manifest SHA-256 ({manifest_sha256})."
            )

    checked = repo_dir is not None or manifest_path is not None
    return RepositoryConsistencyReport(
        checked=checked,
        jsonl_commit_count=jsonl_commit_count,
        git_rev_list_count=git_count,
        manifest_commit_count=manifest_count,
        repo_head_sha=repo_head,
        manifest_head_sha=manifest_head,
        artifact_sha256_actual=actual_sha256,
        artifact_sha256_manifest=manifest_sha256,
        counts_match=counts_match,
        head_shas_match=head_shas_match,
        artifact_hash_matches=artifact_hash_matches,
        discrepancies=discrepancies,
    )


def validate_commits_jsonl(
    commits_jsonl: Path,
    *,
    repo_dir: Path | None = None,
    manifest_path: Path | None = None,
) -> DataQualityReport:
    """Validate every record in commits.jsonl without silently discarding invalid records."""
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    total_lines = 0
    valid_json_lines = 0
    invalid_json_lines = 0

    seen_shas: set[str] = set()
    duplicate_commits = 0
    commits_with_no_changed_files = 0
    merge_no_files = 0
    non_merge_no_files = 0
    commits_with_missing_timestamps = 0
    commits_with_empty_messages = 0
    commits_with_merge_parents = 0
    root_commits = 0
    commits_with_binary_files = 0

    total_changed_files = 0
    non_ascii_utf8_paths = 0
    escaped_octal_paths = 0
    status_counter: Counter[str] = Counter()
    total_additions = 0
    total_deletions = 0

    author_epochs: list[int] = []
    committer_epochs: list[int] = []

    with commits_jsonl.open("r", encoding="utf-8", errors="strict") as handle:
        for line_num, raw_line in enumerate(handle, start=1):
            total_lines += 1
            stripped = raw_line.rstrip("\r\n")
            if not stripped.strip():
                invalid_json_lines += 1
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="blank_line",
                        message="Blank line encountered in JSONL stream.",
                    )
                )
                continue

            try:
                rec = json.loads(stripped)
            except json.JSONDecodeError as exc:
                invalid_json_lines += 1
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="invalid_json",
                        message=f"Malformed JSON: {exc}",
                    )
                )
                continue

            if not isinstance(rec, dict):
                invalid_json_lines += 1
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="non_object_record",
                        message="JSON line is not an object.",
                    )
                )
                continue

            valid_json_lines += 1
            commit_sha = rec.get("commit_sha")

            # Commit SHA validation
            if not isinstance(commit_sha, str) or not _SHA40_RE.match(commit_sha):
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="invalid_commit_sha",
                        message=f"Invalid 40-char commit SHA: {commit_sha!r}",
                        commit_sha=str(commit_sha),
                    )
                )
            else:
                if commit_sha in seen_shas:
                    duplicate_commits += 1
                    errors.append(
                        ValidationIssue(
                            line_number=line_num,
                            severity="error",
                            code="duplicate_commit_sha",
                            message=f"Duplicate commit SHA: {commit_sha}",
                            commit_sha=commit_sha,
                        )
                    )
                else:
                    seen_shas.add(commit_sha)

            # Parent SHA validation
            parent_shas = rec.get("parent_shas")
            is_merge = False
            if not isinstance(parent_shas, list):
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="invalid_parent_shas",
                        message="parent_shas must be a list.",
                        commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                    )
                )
            else:
                if len(parent_shas) == 0:
                    root_commits += 1
                elif len(parent_shas) > 1:
                    commits_with_merge_parents += 1
                    is_merge = True
                for p_sha in parent_shas:
                    if not isinstance(p_sha, str) or not _SHA40_RE.match(p_sha):
                        errors.append(
                            ValidationIssue(
                                line_number=line_num,
                                severity="error",
                                code="invalid_parent_sha_value",
                                message=f"Invalid parent SHA value: {p_sha!r}",
                                commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                            )
                        )

            # Timestamp validation
            a_epoch = rec.get("author_timestamp_epoch")
            a_iso = rec.get("author_timestamp_iso")
            c_epoch = rec.get("committer_timestamp_epoch")
            c_iso = rec.get("committer_timestamp_iso")

            ts_missing = False
            if not isinstance(a_epoch, int) or isinstance(a_epoch, bool) or not _is_valid_iso_timestamp(a_iso):
                ts_missing = True
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="invalid_author_timestamp",
                        message=f"Invalid author timestamp: epoch={a_epoch!r}, iso={a_iso!r}",
                        commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                    )
                )
            else:
                author_epochs.append(a_epoch)

            if not isinstance(c_epoch, int) or isinstance(c_epoch, bool) or not _is_valid_iso_timestamp(c_iso):
                ts_missing = True
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="invalid_committer_timestamp",
                        message=f"Invalid committer timestamp: epoch={c_epoch!r}, iso={c_iso!r}",
                        commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                    )
                )
            else:
                committer_epochs.append(c_epoch)

            if ts_missing:
                commits_with_missing_timestamps += 1

            # Commit message validation
            msg = rec.get("message")
            if not isinstance(msg, str) or not msg.strip():
                commits_with_empty_messages += 1
                warnings.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="warning",
                        code="empty_commit_message",
                        message="Commit has an empty commit message.",
                        commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                    )
                )

            # Changed-file validation
            changed_files = rec.get("changed_files")
            if not isinstance(changed_files, list):
                errors.append(
                    ValidationIssue(
                        line_number=line_num,
                        severity="error",
                        code="invalid_changed_files",
                        message="changed_files must be a list.",
                        commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                    )
                )
                continue

            if len(changed_files) == 0:
                commits_with_no_changed_files += 1
                if is_merge:
                    merge_no_files += 1
                else:
                    non_merge_no_files += 1
                    warnings.append(
                        ValidationIssue(
                            line_number=line_num,
                            severity="warning",
                            code="empty_non_merge_commit",
                            message="Non-merge commit has zero changed files.",
                            commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                        )
                    )

            commit_has_binary = False
            for cf in changed_files:
                if not isinstance(cf, dict):
                    errors.append(
                        ValidationIssue(
                            line_number=line_num,
                            severity="error",
                            code="invalid_file_entry",
                            message="Changed-file entry must be an object.",
                            commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                        )
                    )
                    continue

                total_changed_files += 1
                fpath = cf.get("path")
                valid_utf8, non_ascii, octal_esc = _validate_utf8_path(fpath)
                if not valid_utf8:
                    errors.append(
                        ValidationIssue(
                            line_number=line_num,
                            severity="error",
                            code="invalid_file_path",
                            message=f"Invalid or non-UTF8 file path: {fpath!r}",
                            commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                        )
                    )
                else:
                    if non_ascii:
                        non_ascii_utf8_paths += 1
                    if octal_esc:
                        escaped_octal_paths += 1
                        warnings.append(
                            ValidationIssue(
                                line_number=line_num,
                                severity="warning",
                                code="escaped_octal_path",
                                message=f"Path appears octal-escaped: {fpath}",
                                commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                            )
                        )

                status = cf.get("status")
                if not isinstance(status, str) or status not in VALID_FILE_STATUSES:
                    errors.append(
                        ValidationIssue(
                            line_number=line_num,
                            severity="error",
                            code="invalid_file_status",
                            message=f"Invalid file status {status!r} for {fpath!r}",
                            commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                        )
                    )
                else:
                    status_counter[status] += 1
                    if status == "renamed" and not cf.get("previous_path"):
                        warnings.append(
                            ValidationIssue(
                                line_number=line_num,
                                severity="warning",
                                code="missing_previous_path_on_rename",
                                message=f"Renamed entry missing previous_path: {fpath}",
                                commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                            )
                        )

                adds = cf.get("additions")
                dels = cf.get("deletions")
                if (
                    not isinstance(adds, int)
                    or isinstance(adds, bool)
                    or adds < 0
                    or not isinstance(dels, int)
                    or isinstance(dels, bool)
                    or dels < 0
                ):
                    errors.append(
                        ValidationIssue(
                            line_number=line_num,
                            severity="error",
                            code="negative_or_invalid_line_counts",
                            message=f"Invalid additions={adds!r}/deletions={dels!r} for {fpath!r}",
                            commit_sha=commit_sha if isinstance(commit_sha, str) else None,
                        )
                    )
                else:
                    total_additions += adds
                    total_deletions += dels

                if cf.get("is_binary") is True:
                    commit_has_binary = True

            if commit_has_binary:
                commits_with_binary_files += 1

    consistency = check_repository_consistency(
        commits_jsonl,
        jsonl_commit_count=valid_json_lines,
        repo_dir=repo_dir,
        manifest_path=manifest_path,
    )
    for msg_text in consistency.discrepancies:
        errors.append(
            ValidationIssue(
                line_number=0,
                severity="error",
                code="repository_consistency_mismatch",
                message=msg_text,
            )
        )

    def _fmt_epoch(ep: int | None) -> str | None:
        if ep is None:
            return None
        return datetime.fromtimestamp(ep, tz=timezone.utc).isoformat()

    passed = len(errors) == 0

    return DataQualityReport(
        dataset_path=str(commits_jsonl),
        validated_at_utc=datetime.now(timezone.utc).isoformat(),
        passed=passed,
        total_lines=total_lines,
        valid_json_lines=valid_json_lines,
        invalid_json_lines=invalid_json_lines,
        total_commits=valid_json_lines,
        unique_commits=len(seen_shas),
        duplicate_commits=duplicate_commits,
        commits_with_no_changed_files=commits_with_no_changed_files,
        merge_commits_with_no_changed_files=merge_no_files,
        non_merge_commits_with_no_changed_files=non_merge_no_files,
        commits_with_missing_timestamps=commits_with_missing_timestamps,
        commits_with_empty_messages=commits_with_empty_messages,
        commits_with_merge_parents=commits_with_merge_parents,
        root_commits=root_commits,
        commits_with_binary_files=commits_with_binary_files,
        total_changed_files=total_changed_files,
        non_ascii_utf8_paths=non_ascii_utf8_paths,
        escaped_octal_paths=escaped_octal_paths,
        file_status_distribution=dict(status_counter),
        total_additions=total_additions,
        total_deletions=total_deletions,
        earliest_author_date_utc=_fmt_epoch(min(author_epochs) if author_epochs else None),
        latest_author_date_utc=_fmt_epoch(max(author_epochs) if author_epochs else None),
        earliest_committer_date_utc=_fmt_epoch(min(committer_epochs) if committer_epochs else None),
        latest_committer_date_utc=_fmt_epoch(max(committer_epochs) if committer_epochs else None),
        consistency=consistency,
        error_count=len(errors),
        warning_count=len(warnings),
        errors=errors,
        warnings=warnings,
    )

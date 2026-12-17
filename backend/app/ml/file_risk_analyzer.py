"""Deterministic, non-ML heuristic file-level risk indicator engine.

This module aggregates verifiable per-file historical Git metrics, language-aware
structural AST complexity, and internal/external dependency coupling metrics into
a transparent, reproducible ``0-100`` composite indicator.

Important boundary:
- Production ML model ``baseline_v1_68`` operates strictly at the commit level.
- Scores emitted here are heuristic indicators (never ML defect probabilities) and
  must not be mixed with commit-level ML prediction outputs.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
import math
import os
from pathlib import Path, PurePosixPath
import posixpath
from typing import Any, Literal, Sequence

from app.ml.dependency_extractor import (
    SUPPORTED_DEPENDENCY_LANGUAGES,
    RepositoryDependencyExtractionResult,
    extract_repository_dependencies,
)
from app.ml.language_detection import detect_file_language
from app.ml.language_parsers.base import FileStructuralMetrics, LanguageParser
from app.ml.language_parsers.go_parser import GoTreeSitterParser
from app.ml.language_parsers.java_parser import JavaTreeSitterParser
from app.ml.language_parsers.python_parser import PythonStructuralParser
from app.ml.language_parsers.ts_js_tree_sitter import (
    JavaScriptTreeSitterParser,
    TypeScriptTreeSitterParser,
)
from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.features.developer_features import resolve_author_identity

FileRiskClassification = Literal[
    "Critical",
    "High",
    "Medium",
    "Low",
    "Insufficient Data",
]

INDICATOR_TYPE = "heuristic_static_historical_indicator"
FORMULA_VERSION = "file_risk_v1"

SIGNAL_WEIGHTS: dict[str, float] = {
    "historical_churn": 0.35,
    "structural_complexity": 0.30,
    "dependency_coupling": 0.20,
    "ownership_dispersion": 0.15,
}
MIN_REQUIRED_SIGNAL_WEIGHT = 0.30

_THIRTY_DAYS_SECONDS = 30 * 86400
_MAX_SOURCE_FILE_BYTES = 2 * 1024 * 1024
_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".next",
        ".nuxt",
        "dist",
        "build",
        "target",
        "coverage",
    }
)


@dataclass(slots=True, frozen=True)
class FileMetricsInput:
    """Validated/raw per-file metrics collected for file-level risk scoring."""

    file_path: str
    language: str | None = None
    category: str | None = None
    is_binary: bool = False
    commit_count: int | None = None
    recent_commits_30d: int | None = None
    lines_added_total: int | None = None
    lines_deleted_total: int | None = None
    total_churn: int | None = None
    distinct_authors_count: int | None = None
    last_modified_epoch: int | None = None
    last_modified_utc: str | None = None
    loc: int | None = None
    function_count: int | None = None
    max_nesting_depth: int | None = None
    cyclomatic_complexity: int | None = None
    max_function_length: int | None = None
    file_size_bytes: int | None = None
    incoming_dependencies: int | None = None
    outgoing_dependencies: int | None = None
    in_circular_dependency: bool = False
    structural_parse_status: str | None = None


@dataclass(slots=True, frozen=True)
class FileRiskFactor:
    """Individual normalized contributing factor inside a file risk assessment."""

    factor_key: str
    label: str
    normalized_score: float
    weight: float
    weighted_contribution: float
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class FileAvailableMetrics:
    """Sanitized file-level measurements actually observed for a file."""

    commit_count: int | None
    recent_commits_30d: int | None
    lines_added_total: int | None
    lines_deleted_total: int | None
    total_churn: int | None
    avg_churn_per_commit: float | None
    distinct_authors_count: int | None
    last_modified_utc: str | None
    loc: int | None
    function_count: int | None
    max_nesting_depth: int | None
    cyclomatic_complexity: int | None
    max_function_length: int | None
    file_size_bytes: int | None
    incoming_dependencies: int | None
    outgoing_dependencies: int | None
    total_dependencies: int | None
    in_circular_dependency: bool
    structural_parse_status: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class FileRiskAssessment:
    """Structured per-file heuristic risk output (explicitly non-ML)."""

    file_path: str
    file_name: str
    language: str
    indicator_type: str
    formula_version: str
    risk_score: float | None
    risk_classification: FileRiskClassification
    signal_coverage_ratio: float
    available_signals: tuple[str, ...]
    missing_signals: tuple[str, ...]
    supporting_factors: tuple[FileRiskFactor, ...]
    metrics: FileAvailableMetrics
    validation_warnings: tuple[str, ...] = ()
    limitation_note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "file_name": self.file_name,
            "language": self.language,
            "indicator_type": self.indicator_type,
            "formula_version": self.formula_version,
            "risk_score": self.risk_score,
            "risk_classification": self.risk_classification,
            "signal_coverage_ratio": self.signal_coverage_ratio,
            "available_signals": list(self.available_signals),
            "missing_signals": list(self.missing_signals),
            "supporting_factors": [f.to_dict() for f in self.supporting_factors],
            "metrics": self.metrics.to_dict(),
            "validation_warnings": list(self.validation_warnings),
            "limitation_note": self.limitation_note,
        }


@dataclass(slots=True, frozen=True)
class RepositoryFileRiskAnalysis:
    """Complete deterministic repository-wide file risk analysis result."""

    repository_id: str | None
    indicator_type: str
    formula_version: str
    files_analyzed: int
    classified_files_count: int
    insufficient_data_files_count: int
    classification_counts: dict[str, int]
    language_counts: dict[str, int]
    files: list[FileRiskAssessment]

    def to_dict(self) -> dict[str, Any]:
        return {
            "repository_id": self.repository_id,
            "indicator_type": self.indicator_type,
            "formula_version": self.formula_version,
            "files_analyzed": self.files_analyzed,
            "classified_files_count": self.classified_files_count,
            "insufficient_data_files_count": self.insufficient_data_files_count,
            "classification_counts": dict(self.classification_counts),
            "language_counts": dict(self.language_counts),
            "files": [item.to_dict() for item in self.files],
        }


def sanitize_relative_file_path(raw_path: str) -> str:
    """Normalize a repository-relative POSIX path and block traversal/unsafe paths."""
    if not isinstance(raw_path, str):
        raise ValueError("File path must be a string.")
    if "\x00" in raw_path:
        raise ValueError("File path contains null bytes.")
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        raise ValueError("File path cannot be empty.")
    if cleaned.startswith("/") or (len(cleaned) >= 2 and cleaned[1] == ":" and cleaned[0].isalpha()):
        raise ValueError(f"Absolute file paths are not allowed: {raw_path!r}")
    parts = [p for p in cleaned.split("/") if p not in {"", "."}]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Unsafe relative file path rejected: {raw_path!r}")
    norm = posixpath.normpath("/".join(parts))
    if norm in {"", "."} or norm.startswith("../"):
        raise ValueError(f"Invalid normalized relative file path: {raw_path!r}")
    return norm


def _validate_non_negative_int(
    value: Any,
    *,
    field_name: str,
    warnings: list[str],
    minimum: int = 0,
) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        warnings.append(f"Ignored invalid non-numeric value for '{field_name}'.")
        return None
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value) or not value.is_integer():
            warnings.append(f"Ignored non-integer or non-finite value for '{field_name}'.")
            return None
        int_val = int(value)
    else:
        int_val = value
    if int_val < minimum:
        warnings.append(f"Ignored out-of-range value ({int_val}) for '{field_name}'.")
        return None
    return int_val


def classify_file_risk_score(score: float | None) -> FileRiskClassification:
    """Map deterministic 0–100 indicator score to an explicit classification tier."""
    if score is None:
        return "Insufficient Data"
    if score >= 70.0:
        return "Critical"
    if score >= 45.0:
        return "High"
    if score >= 22.0:
        return "Medium"
    return "Low"


def _log_saturate(value: int | float, scale_cap: float) -> float:
    if value <= 0 or scale_cap <= 0:
        return 0.0
    return min(1.0, math.log1p(float(value)) / math.log1p(scale_cap))


def compute_file_risk_assessment(metrics_in: FileMetricsInput) -> FileRiskAssessment:
    """Compute a transparent, deterministic heuristic risk indicator for a single file.

    Returns ``risk_score=None`` and ``risk_classification="Insufficient Data"`` when
    available valid signals fall below ``MIN_REQUIRED_SIGNAL_WEIGHT`` (0.30).
    """
    clean_path = sanitize_relative_file_path(metrics_in.file_path)
    file_name = PurePosixPath(clean_path).name or clean_path

    det_lang, det_cat, _ = detect_file_language(
        clean_path,
        is_binary=bool(metrics_in.is_binary),
    )
    if metrics_in.language and metrics_in.language.strip():
        language = metrics_in.language.strip()
    else:
        language = det_lang
    effective_category = (metrics_in.category or det_cat or "unknown").strip().lower()
    is_documentation = effective_category == "documentation" or clean_path.lower().endswith(
        (".rst", ".txt", ".adoc")
    )

    warnings: list[str] = []

    commit_count = _validate_non_negative_int(
        metrics_in.commit_count, field_name="commit_count", warnings=warnings
    )
    recent_30d = _validate_non_negative_int(
        metrics_in.recent_commits_30d, field_name="recent_commits_30d", warnings=warnings
    )
    added = _validate_non_negative_int(
        metrics_in.lines_added_total, field_name="lines_added_total", warnings=warnings
    )
    deleted = _validate_non_negative_int(
        metrics_in.lines_deleted_total, field_name="lines_deleted_total", warnings=warnings
    )
    total_churn = _validate_non_negative_int(
        metrics_in.total_churn, field_name="total_churn", warnings=warnings
    )
    if total_churn is None and added is not None and deleted is not None:
        total_churn = added + deleted

    authors = _validate_non_negative_int(
        metrics_in.distinct_authors_count,
        field_name="distinct_authors_count",
        warnings=warnings,
    )
    loc = _validate_non_negative_int(metrics_in.loc, field_name="loc", warnings=warnings)
    fn_count = _validate_non_negative_int(
        metrics_in.function_count, field_name="function_count", warnings=warnings
    )
    max_depth = _validate_non_negative_int(
        metrics_in.max_nesting_depth, field_name="max_nesting_depth", warnings=warnings
    )
    cc = _validate_non_negative_int(
        metrics_in.cyclomatic_complexity,
        field_name="cyclomatic_complexity",
        warnings=warnings,
        minimum=1,
    )
    max_fn_len = _validate_non_negative_int(
        metrics_in.max_function_length, field_name="max_function_length", warnings=warnings
    )
    size_bytes = _validate_non_negative_int(
        metrics_in.file_size_bytes, field_name="file_size_bytes", warnings=warnings
    )
    inc_deps = _validate_non_negative_int(
        metrics_in.incoming_dependencies,
        field_name="incoming_dependencies",
        warnings=warnings,
    )
    out_deps = _validate_non_negative_int(
        metrics_in.outgoing_dependencies,
        field_name="outgoing_dependencies",
        warnings=warnings,
    )

    in_cycle = bool(metrics_in.in_circular_dependency)
    total_deps = (
        (inc_deps or 0) + (out_deps or 0)
        if (inc_deps is not None or out_deps is not None)
        else None
    )
    avg_churn = (
        round(total_churn / commit_count, 2)
        if (commit_count is not None and commit_count > 0 and total_churn is not None)
        else None
    )

    if metrics_in.is_binary:
        warnings.append("Binary file: structural complexity and line churn metrics excluded.")

    raw_signals: dict[str, tuple[float, str, str]] = {}

    # 1. Historical churn & modification frequency (requires observed commit_count > 0)
    if commit_count is not None and commit_count > 0:
        s_freq = _log_saturate(commit_count, 25.0)
        churn_val = total_churn if total_churn is not None else 0
        s_churn = _log_saturate(churn_val, 1500.0)
        burst_val = recent_30d if recent_30d is not None else 0
        s_burst = _log_saturate(burst_val, 8.0)

        if total_churn is not None and recent_30d is not None:
            s_hist = 0.45 * s_freq + 0.35 * s_churn + 0.20 * s_burst
        elif total_churn is not None:
            s_hist = 0.55 * s_freq + 0.45 * s_churn
        else:
            s_hist = s_freq

        evidence_parts = [f"{commit_count} commit(s)"]
        if total_churn is not None:
            evidence_parts.append(f"{total_churn} lines churned")
        if recent_30d is not None:
            evidence_parts.append(f"{recent_30d} edit(s) in last 30d")
        raw_signals["historical_churn"] = (
            min(1.0, max(0.0, s_hist)),
            "Historical Change Churn",
            ", ".join(evidence_parts),
        )

    # 2. Structural code complexity (requires valid non-binary AST complexity signals)
    if not metrics_in.is_binary and (cc is not None or max_depth is not None):
        comp_terms: list[tuple[float, float]] = []
        ev_parts: list[str] = []
        if cc is not None:
            s_cc = _log_saturate(max(0, cc - 1), 30.0)
            comp_terms.append((0.50, s_cc))
            ev_parts.append(f"cyclomatic complexity {cc}")
        if max_depth is not None:
            s_nest = min(1.0, float(max_depth) / 7.0)
            comp_terms.append((0.30, s_nest))
            ev_parts.append(f"max nesting depth {max_depth}")
        if loc is not None and loc > 0:
            s_loc = _log_saturate(loc, 500.0)
            comp_terms.append((0.20, s_loc))
            ev_parts.append(f"{loc} non-empty LOC")
        w_comp = sum(w for w, _ in comp_terms)
        s_struct = sum(w * v for w, v in comp_terms) / w_comp if w_comp > 0 else 0.0
        raw_signals["structural_complexity"] = (
            min(1.0, max(0.0, s_struct)),
            "Structural Code Complexity",
            ", ".join(ev_parts),
        )

    # 3. Dependency coupling (only when dependency graph metrics exist)
    if inc_deps is not None or out_deps is not None:
        eff_in = inc_deps or 0
        eff_out = out_deps or 0
        s_in = _log_saturate(eff_in, 12.0)
        s_out = _log_saturate(eff_out, 15.0)
        cycle_bonus = 0.20 if in_cycle else 0.0
        s_dep = min(1.0, 0.65 * s_in + 0.25 * s_out + cycle_bonus)
        dep_ev = f"{eff_in} incoming caller(s), {eff_out} outgoing target(s)"
        if in_cycle:
            dep_ev += " (participates in circular dependency)"
        raw_signals["dependency_coupling"] = (
            s_dep,
            "Dependency Graph Coupling",
            dep_ev,
        )

    # 4. Ownership / contributor dispersion (requires at least 1 observed author)
    if authors is not None and authors >= 1:
        s_auth = _log_saturate(max(0, authors - 1), 6.0)
        raw_signals["ownership_dispersion"] = (
            min(1.0, max(0.0, s_auth)),
            "Contributor Dispersion",
            f"{authors} distinct historical contributor(s)",
        )

    available_signals = tuple(k for k in SIGNAL_WEIGHTS if k in raw_signals)
    missing_signals = tuple(k for k in SIGNAL_WEIGHTS if k not in raw_signals)
    avail_weight = sum(SIGNAL_WEIGHTS[k] for k in available_signals)

    factors: list[FileRiskFactor] = []
    risk_score: float | None = None
    limitation_note: str | None = None

    if metrics_in.is_binary:
        limitation_note = (
            "Binary file excluded from source code defect-risk classification."
        )
    elif is_documentation:
        limitation_note = (
            "Documentation file excluded from code defect-risk classification to avoid "
            "misleading churn-only scores."
        )
    elif avail_weight >= MIN_REQUIRED_SIGNAL_WEIGHT:
        weighted_sum = 0.0
        for key in available_signals:
            s_val, label, evidence = raw_signals[key]
            norm_weight = SIGNAL_WEIGHTS[key] / avail_weight
            contrib = norm_weight * s_val * 100.0
            weighted_sum += contrib
            factors.append(
                FileRiskFactor(
                    factor_key=key,
                    label=label,
                    normalized_score=round(s_val, 4),
                    weight=round(norm_weight, 4),
                    weighted_contribution=round(contrib, 2),
                    evidence=evidence,
                )
            )
        factors.sort(key=lambda item: (-item.weighted_contribution, item.factor_key))
        risk_score = round(min(100.0, max(0.0, weighted_sum)), 2)
        if missing_signals:
            limitation_note = (
                "Composite heuristic indicator re-normalized across available signals "
                f"(missing: {', '.join(missing_signals)}). Not a commit-level ML probability."
            )
        else:
            limitation_note = (
                "Heuristic historical/static indicator across observed metrics; "
                "distinct from commit-level ML defect probabilities."
            )
    else:
        limitation_note = (
            "Insufficient verifiable file-level metrics to compute a reliable risk indicator "
            f"(available weight {avail_weight:.2f} < minimum {MIN_REQUIRED_SIGNAL_WEIGHT:.2f})."
        )

    metrics_obj = FileAvailableMetrics(
        commit_count=commit_count,
        recent_commits_30d=recent_30d,
        lines_added_total=added,
        lines_deleted_total=deleted,
        total_churn=total_churn,
        avg_churn_per_commit=avg_churn,
        distinct_authors_count=authors,
        last_modified_utc=metrics_in.last_modified_utc,
        loc=loc,
        function_count=fn_count,
        max_nesting_depth=max_depth,
        cyclomatic_complexity=cc,
        max_function_length=max_fn_len,
        file_size_bytes=size_bytes,
        incoming_dependencies=inc_deps,
        outgoing_dependencies=out_deps,
        total_dependencies=total_deps,
        in_circular_dependency=in_cycle,
        structural_parse_status=metrics_in.structural_parse_status,
    )

    return FileRiskAssessment(
        file_path=clean_path,
        file_name=file_name,
        language=language,
        indicator_type=INDICATOR_TYPE,
        formula_version=FORMULA_VERSION,
        risk_score=risk_score,
        risk_classification=classify_file_risk_score(risk_score),
        signal_coverage_ratio=round(avail_weight, 4),
        available_signals=available_signals,
        missing_signals=missing_signals,
        supporting_factors=tuple(factors),
        metrics=metrics_obj,
        validation_warnings=tuple(warnings),
        limitation_note=limitation_note,
    )


@dataclass(slots=True)
class _AggregatedHistory:
    commit_epochs: list[int] = field(default_factory=list)
    lines_added_total: int = 0
    lines_deleted_total: int = 0
    authors: set[str] = field(default_factory=set)
    last_epoch: int | None = None
    last_iso: str | None = None
    is_binary_seen: bool = False


def _aggregate_commit_history_per_file(
    commits: Sequence[ExtractedCommitRecord],
) -> tuple[dict[str, _AggregatedHistory], int]:
    """Aggregate verifiable per-file modification history chronologically with rename tracking."""
    ordered = sorted(
        commits,
        key=lambda c: (int(c.author_timestamp_epoch), c.commit_sha),
    )
    if not ordered:
        return ({}, 0)

    by_file: dict[str, _AggregatedHistory] = {}
    latest_repo_epoch = max(int(c.author_timestamp_epoch) for c in ordered)

    for commit in ordered:
        t_c = int(commit.author_timestamp_epoch)
        author_id, _author_src = resolve_author_identity(commit)
        for cf in commit.changed_files:
            try:
                norm_path = sanitize_relative_file_path(cf.path)
            except ValueError:
                continue

            prev_norm: str | None = None
            if cf.previous_path:
                try:
                    prev_norm = sanitize_relative_file_path(cf.previous_path)
                except ValueError:
                    prev_norm = None

            if norm_path in by_file:
                acc = by_file[norm_path]
            elif prev_norm and prev_norm in by_file:
                prior = by_file.pop(prev_norm)
                acc = prior
                by_file[norm_path] = acc
            else:
                acc = _AggregatedHistory()
                by_file[norm_path] = acc

            acc.commit_epochs.append(t_c)
            acc.lines_added_total += max(0, int(cf.additions))
            acc.lines_deleted_total += max(0, int(cf.deletions))
            if author_id:
                acc.authors.add(author_id)
            if acc.last_epoch is None or t_c >= acc.last_epoch:
                acc.last_epoch = t_c
                acc.last_iso = commit.author_timestamp_iso
            if cf.is_binary:
                acc.is_binary_seen = True

    return (by_file, latest_repo_epoch)


def _discover_working_tree_files(repo_dir: Path) -> set[str]:
    files_set: set[str] = set()
    if not repo_dir.exists() or not repo_dir.is_dir():
        return files_set
    for root, dirs, files in os.walk(repo_dir, followlinks=False):
        dirs[:] = sorted(
            d
            for d in dirs
            if d not in _SKIP_DIRS and not (Path(root) / d).is_symlink()
        )
        rel_dir = Path(root).relative_to(repo_dir)
        for fname in sorted(files):
            fpath = Path(root) / fname
            if fpath.is_symlink():
                continue
            try:
                norm = sanitize_relative_file_path((rel_dir / fname).as_posix())
            except ValueError:
                continue
            files_set.add(norm)
    return files_set


def _build_structural_parsers() -> dict[str, LanguageParser]:
    parsers: list[LanguageParser] = [
        PythonStructuralParser(),
        JavaScriptTreeSitterParser(),
        TypeScriptTreeSitterParser(),
        JavaTreeSitterParser(),
        GoTreeSitterParser(),
    ]
    by_lang: dict[str, LanguageParser] = {}
    for parser in parsers:
        for lang in parser.supported_languages:
            by_lang[lang] = parser
    return by_lang


def _parse_structural_file(
    file_path: Path,
    *,
    rel_posix: str,
    parsers_by_lang: dict[str, LanguageParser],
) -> tuple[FileStructuralMetrics | None, int | None, str, str, bool]:
    try:
        if file_path.is_symlink() or not file_path.is_file():
            lang, cat, _ = detect_file_language(rel_posix)
            return (None, None, lang, cat, False)
        size_bytes = file_path.stat().st_size
    except OSError:
        lang, cat, _ = detect_file_language(rel_posix)
        return (None, None, lang, cat, False)

    if size_bytes > _MAX_SOURCE_FILE_BYTES:
        lang, cat, _ = detect_file_language(rel_posix)
        return (None, size_bytes, lang, cat, False)

    try:
        raw_bytes = file_path.read_bytes()
    except OSError:
        lang, cat, _ = detect_file_language(rel_posix)
        return (None, size_bytes, lang, cat, False)

    is_binary = b"\x00" in raw_bytes[:8192]
    first_line = ""
    if not is_binary:
        first_line = raw_bytes.split(b"\n", 1)[0].decode("utf-8", errors="replace")

    lang, cat, _ = detect_file_language(
        rel_posix,
        is_binary=is_binary,
        header_text=first_line,
    )
    if is_binary or cat != "source_code":
        return (None, size_bytes, lang, cat, is_binary)

    parser = parsers_by_lang.get(lang)
    if parser is None or not parser.is_available():
        return (None, size_bytes, lang, cat, False)

    source_text = raw_bytes.decode("utf-8", errors="replace")
    parsed = parser.parse(source_text, language=lang, filename=rel_posix)
    return (parsed, size_bytes, lang, cat, False)


def analyze_repository_file_risks(
    commits: Sequence[ExtractedCommitRecord],
    *,
    repository_id: str | None = None,
    repo_dir: Path | None = None,
    dependency_extraction: RepositoryDependencyExtractionResult | None = None,
    max_files: int = 5000,
) -> RepositoryFileRiskAnalysis:
    """Aggregate verifiable file history, structural complexity, and coupling per file.

    When ``repo_dir`` is supplied, only non-deleted files present in the current
    repository snapshot (plus historical metrics from ``commits``) are analyzed. When
    ``repo_dir`` is omitted, files observed across ``commits`` are assessed strictly from
    verifiable commit history metrics without fabricating complexity or coupling.
    """
    hist_map, latest_epoch = _aggregate_commit_history_per_file(commits)
    cutoff_30d = latest_epoch - _THIRTY_DAYS_SECONDS

    dep_res = dependency_extraction
    if dep_res is None and repo_dir is not None and repo_dir.exists():
        try:
            dep_res = extract_repository_dependencies(repo_dir)
        except Exception:
            dep_res = None

    dep_in: dict[str, int] = defaultdict(int)
    dep_out: dict[str, int] = defaultdict(int)
    cycle_files: set[str] = set()
    has_dep_data = dep_res is not None
    if dep_res is not None:
        for rel in dep_res.relationships:
            dep_out[rel.source_file] += 1
            if rel.resolution_status == "internal":
                dep_in[rel.target] += 1
        for cycle in dep_res.circular_dependencies:
            for item in cycle:
                cycle_files.add(item)

    working_files: set[str] = _discover_working_tree_files(repo_dir) if repo_dir else set()
    if working_files:
        candidate_paths = sorted(working_files)[:max(1, max_files)]
    else:
        candidate_paths = sorted(hist_map.keys())[:max(1, max_files)]

    parsers_by_lang = _build_structural_parsers() if working_files else {}

    assessments: list[FileRiskAssessment] = []
    class_counts: dict[str, int] = defaultdict(int)
    lang_counts: dict[str, int] = defaultdict(int)

    for rel_posix in candidate_paths:
        hist = hist_map.get(rel_posix)
        recent_30d = (
            sum(1 for ep in hist.commit_epochs if ep >= cutoff_30d)
            if hist is not None
            else None
        )

        struct_metrics: FileStructuralMetrics | None = None
        size_bytes: int | None = None
        is_binary = hist.is_binary_seen if hist is not None else False
        lang, cat, _ = detect_file_language(rel_posix, is_binary=is_binary)

        if repo_dir is not None and rel_posix in working_files:
            struct_metrics, size_bytes, det_lang, det_cat, disk_binary = _parse_structural_file(
                repo_dir / rel_posix,
                rel_posix=rel_posix,
                parsers_by_lang=parsers_by_lang,
            )
            lang = det_lang
            cat = det_cat
            is_binary = is_binary or disk_binary

        # Supply dependency counts only for languages covered by dependency extraction or files with actual incoming imports
        inc_val: int | None = None
        out_val: int | None = None
        if has_dep_data and not is_binary and (lang in SUPPORTED_DEPENDENCY_LANGUAGES or rel_posix in dep_in):
            inc_val = dep_in.get(rel_posix, 0)
            out_val = dep_out.get(rel_posix, 0)

        max_fn_len = (
            max(struct_metrics.function_lengths)
            if struct_metrics and struct_metrics.function_lengths
            else None
        )
        metrics_input = FileMetricsInput(
            file_path=rel_posix,
            language=lang,
            category=cat,
            is_binary=is_binary,
            commit_count=len(hist.commit_epochs) if hist is not None else None,
            recent_commits_30d=recent_30d,
            lines_added_total=hist.lines_added_total if hist is not None else None,
            lines_deleted_total=hist.lines_deleted_total if hist is not None else None,
            total_churn=(
                hist.lines_added_total + hist.lines_deleted_total
                if hist is not None
                else None
            ),
            distinct_authors_count=len(hist.authors) if hist is not None else None,
            last_modified_epoch=hist.last_epoch if hist is not None else None,
            last_modified_utc=hist.last_iso if hist is not None else None,
            loc=struct_metrics.loc if struct_metrics and struct_metrics.status == "parsed" else None,
            function_count=(
                struct_metrics.function_count
                if struct_metrics and struct_metrics.status == "parsed"
                else None
            ),
            max_nesting_depth=(
                struct_metrics.max_nesting_depth
                if struct_metrics and struct_metrics.status == "parsed"
                else None
            ),
            cyclomatic_complexity=(
                struct_metrics.cyclomatic_complexity
                if struct_metrics and struct_metrics.status == "parsed"
                else None
            ),
            max_function_length=max_fn_len,
            file_size_bytes=size_bytes,
            incoming_dependencies=inc_val,
            outgoing_dependencies=out_val,
            in_circular_dependency=rel_posix in cycle_files,
            structural_parse_status=struct_metrics.status if struct_metrics else None,
        )
        assessment = compute_file_risk_assessment(metrics_input)
        assessments.append(assessment)
        class_counts[assessment.risk_classification] += 1
        lang_counts[assessment.language] += 1

    # Rank highest-risk classified files first, then insufficient-data files deterministically
    assessments.sort(
        key=lambda a: (
            0 if a.risk_score is not None else 1,
            -(a.risk_score if a.risk_score is not None else -1.0),
            -(a.metrics.total_churn or 0),
            a.file_path,
        )
    )
    classified_count = sum(1 for a in assessments if a.risk_score is not None)
    insufficient_count = len(assessments) - classified_count

    return RepositoryFileRiskAnalysis(
        repository_id=repository_id,
        indicator_type=INDICATOR_TYPE,
        formula_version=FORMULA_VERSION,
        files_analyzed=len(assessments),
        classified_files_count=classified_count,
        insufficient_data_files_count=insufficient_count,
        classification_counts=dict(sorted(class_counts.items())),
        language_counts=dict(sorted(lang_counts.items())),
        files=assessments,
    )

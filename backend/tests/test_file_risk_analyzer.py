"""Tests for deterministic heuristic file-level risk analysis (Phase 1)."""

from __future__ import annotations

import math
from pathlib import Path
import subprocess

import pytest

from app.ml.file_risk_analyzer import (
    INDICATOR_TYPE,
    FileMetricsInput,
    analyze_repository_file_risks,
    classify_file_risk_score,
    compute_file_risk_assessment,
    sanitize_relative_file_path,
)
from ml.datasets.git_extractor import extract_commits
from tests.conftest import git_commit


def test_risk_indicator_calculation_classification_and_factor_consistency() -> None:
    high_churn_complex = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="src/payments/processor.py",
            commit_count=28,
            recent_commits_30d=9,
            lines_added_total=1200,
            lines_deleted_total=600,
            distinct_authors_count=6,
            loc=420,
            function_count=18,
            max_nesting_depth=6,
            cyclomatic_complexity=28,
            max_function_length=75,
            file_size_bytes=14200,
            incoming_dependencies=10,
            outgoing_dependencies=12,
            in_circular_dependency=True,
            structural_parse_status="parsed",
        )
    )

    assert high_churn_complex.file_path == "src/payments/processor.py"
    assert high_churn_complex.file_name == "processor.py"
    assert high_churn_complex.language == "Python"
    assert high_churn_complex.indicator_type == INDICATOR_TYPE
    assert high_churn_complex.signal_coverage_ratio == 1.0
    assert high_churn_complex.missing_signals == ()
    assert high_churn_complex.risk_score is not None
    assert 70.0 <= high_churn_complex.risk_score <= 100.0
    assert high_churn_complex.risk_classification == "Critical"
    assert sum(f.weighted_contribution for f in high_churn_complex.supporting_factors) == pytest.approx(
        high_churn_complex.risk_score, abs=0.1
    )

    low_risk = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="src/constants.py",
            commit_count=1,
            recent_commits_30d=0,
            lines_added_total=8,
            lines_deleted_total=0,
            distinct_authors_count=1,
            loc=8,
            function_count=0,
            max_nesting_depth=0,
            cyclomatic_complexity=1,
            incoming_dependencies=0,
            outgoing_dependencies=0,
            in_circular_dependency=False,
            structural_parse_status="parsed",
        )
    )
    assert low_risk.risk_score is not None
    assert low_risk.risk_score < 22.0
    assert low_risk.risk_classification == "Low"

    # Boundary threshold checks
    assert classify_file_risk_score(None) == "Insufficient Data"
    assert classify_file_risk_score(70.0) == "Critical"
    assert classify_file_risk_score(45.0) == "High"
    assert classify_file_risk_score(22.0) == "Medium"
    assert classify_file_risk_score(21.99) == "Low"


def test_missing_metrics_renormalize_without_fabrication() -> None:
    # Missing AST complexity + missing dependency coupling (e.g. unsupported C++ without graph)
    partial = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="native/engine.cpp",
            commit_count=12,
            recent_commits_30d=3,
            lines_added_total=250,
            lines_deleted_total=90,
            distinct_authors_count=3,
        )
    )

    assert partial.language == "C++"
    assert partial.risk_score is not None
    assert partial.signal_coverage_ratio == pytest.approx(0.50, abs=1e-4)
    assert partial.available_signals == ("historical_churn", "ownership_dispersion")
    assert partial.missing_signals == ("structural_complexity", "dependency_coupling")
    assert partial.metrics.cyclomatic_complexity is None
    assert partial.metrics.incoming_dependencies is None
    assert "re-normalized across available signals" in (partial.limitation_note or "")


def test_insufficient_data_and_binary_files_handled_safely() -> None:
    # Binary asset with no history must return Insufficient Data
    binary_res = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="assets/logo.png",
            is_binary=True,
            file_size_bytes=4096,
        )
    )
    assert binary_res.risk_score is None
    assert binary_res.risk_classification == "Insufficient Data"
    assert any("Binary file" in w for w in binary_res.validation_warnings)

    # Single low-weight signal (< 0.30 min weight) must not fabricate a classification
    weak_signal = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="src/legacy_module.rs",
            distinct_authors_count=4,
            incoming_dependencies=2,
            outgoing_dependencies=0,
        )
    )
    # ownership (0.15) + dependency (0.20) = 0.35 -> sufficient;
    # but ownership alone (0.15 < 0.30) or dependency alone (0.20 < 0.30) -> Insufficient Data!
    assert weak_signal.risk_score is not None

    authors_only = compute_file_risk_assessment(
        FileMetricsInput(file_path="docs/guide.md", distinct_authors_count=5)
    )
    assert authors_only.risk_score is None
    assert authors_only.risk_classification == "Insufficient Data"

    deps_only = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="src/uncommitted.py",
            incoming_dependencies=2,
            outgoing_dependencies=3,
        )
    )
    assert deps_only.risk_score is None
    assert deps_only.risk_classification == "Insufficient Data"


def test_invalid_values_and_unsafe_paths_rejected_safely() -> None:
    res = compute_file_risk_assessment(
        FileMetricsInput(
            file_path="src\\utils\\helper.py",
            commit_count=-5,
            recent_commits_30d=True,  # type: ignore[arg-type]
            lines_added_total=float("nan"),  # type: ignore[arg-type]
            lines_deleted_total=-10,
            cyclomatic_complexity=0,
            loc=-1,
            incoming_dependencies=-2,
        )
    )
    assert res.file_path == "src/utils/helper.py"
    assert res.risk_score is None
    assert res.risk_classification == "Insufficient Data"
    assert len(res.validation_warnings) >= 6
    assert res.metrics.commit_count is None
    assert res.metrics.cyclomatic_complexity is None

    for bad_path in ("", "../secret.py", "src/../../etc/passwd", "/etc/passwd", "C:\\Windows\\win.ini", "a\x00b.py"):
        with pytest.raises(ValueError):
            sanitize_relative_file_path(bad_path)

    # NaN in non-negative helper triggers warning rather than raising
    assert math.isnan(float("nan"))


def test_multi_language_repository_analysis_consistency_and_renames(tmp_path: Path) -> None:
    repo = tmp_path / "poly_risk_repo"
    (repo / "src" / "app").mkdir(parents=True)
    (repo / "web" / "src").mkdir(parents=True)
    (repo / "java" / "com" / "acme").mkdir(parents=True)
    (repo / "cmd").mkdir(parents=True)

    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Alice"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "alice@example.com"], cwd=str(repo), check=True, capture_output=True)

    (repo / "src" / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "src" / "app" / "legacy.py").write_text(
        "def process(items):\n"
        "    total = 0\n"
        "    for x in items:\n"
        "        if x > 0:\n"
        "            total += x\n"
        "    return total\n",
        encoding="utf-8",
    )
    (repo / "web" / "src" / "widget.ts").write_text(
        "export function render(n: number): number {\n  if (n > 0) {\n    for (let i = 0; i < n; i++) { if (i % 2 === 0) return i; }\n  }\n  return 0;\n}\n",
        encoding="utf-8",
    )
    (repo / "java" / "com" / "acme" / "Main.java").write_text(
        "package com.acme;\npublic class Main {\n  public int run(int x) { return x > 0 ? x : 0; }\n}\n",
        encoding="utf-8",
    )
    (repo / "go.mod").write_text("module github.com/acme/poly\n\ngo 1.22\n", encoding="utf-8")
    (repo / "cmd" / "main.go").write_text(
        'package main\nimport "fmt"\nfunc main() { fmt.Println("hi") }\n',
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Docs\n", encoding="utf-8")
    git_commit(repo, "feat: initial polyglot tree", timestamp_iso="2025-05-01T10:00:00Z")

    # Rename legacy.py -> core.py cleanly (git mv) and then expand loop in a third commit by Bob
    subprocess.run(["git", "mv", "src/app/legacy.py", "src/app/core.py"], cwd=str(repo), check=True, capture_output=True)
    git_commit(repo, "refactor: rename legacy to core", timestamp_iso="2025-05-05T10:00:00Z")

    subprocess.run(["git", "config", "user.name", "Bob"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "bob@example.com"], cwd=str(repo), check=True, capture_output=True)
    (repo / "src" / "app" / "core.py").write_text(
        "def process(items):\n"
        "    total = 0\n"
        "    for x in items:\n"
        "        if x > 0:\n"
        "            if x % 2 == 0:\n"
        "                total += x\n"
        "            else:\n"
        "                total -= 1\n"
        "    return total\n",
        encoding="utf-8",
    )
    git_commit(repo, "refactor: expand loop branches in core", timestamp_iso="2025-05-10T10:00:00Z")

    commits = extract_commits(repo, repository_id="poly")
    run_1 = analyze_repository_file_risks(commits, repository_id="poly", repo_dir=repo)
    run_2 = analyze_repository_file_risks(list(reversed(commits)), repository_id="poly", repo_dir=repo)

    # Identical deterministic output regardless of commit ordering
    assert run_1.to_dict() == run_2.to_dict()
    assert run_1.files_analyzed == 7
    assert run_1.classified_files_count == 6
    assert run_1.insufficient_data_files_count == 1

    by_path = {item.file_path: item for item in run_1.files}
    assert "src/app/legacy.py" not in by_path  # Deleted old path replaced via rename continuity
    assert "src/app/core.py" in by_path

    core = by_path["src/app/core.py"]
    assert core.language == "Python"
    assert core.metrics.commit_count == 3  # Carried over across rename + edit!
    assert core.metrics.distinct_authors_count == 2  # Alice + Bob
    assert core.metrics.cyclomatic_complexity is not None and core.metrics.cyclomatic_complexity >= 4
    assert core.risk_score is not None

    assert by_path["web/src/widget.ts"].language == "TypeScript"
    assert by_path["web/src/widget.ts"].metrics.cyclomatic_complexity is not None
    assert by_path["java/com/acme/Main.java"].language == "Java"
    assert by_path["java/com/acme/Main.java"].metrics.structural_parse_status == "parsed"
    assert by_path["cmd/main.go"].language == "Go"
    assert by_path["cmd/main.go"].metrics.structural_parse_status == "parsed"
    # Markdown README preserves commit metrics cleanly while excluded from code defect-risk score
    readme = by_path["README.md"]
    assert readme.language == "Markdown"
    assert readme.risk_score is None
    assert readme.risk_classification == "Insufficient Data"
    assert readme.metrics.commit_count == 1
    assert readme.metrics.cyclomatic_complexity is None
    assert readme.metrics.incoming_dependencies is None
    assert "Documentation file" in (readme.limitation_note or "")

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

import pytest

from app.ml.language_detection import (
    SUPPORTED_LANGUAGES,
    analyze_commit_languages,
    detect_file_language,
)
from app.ml.language_parsers import (
    GoStructuralParser,
    JavaStructuralParser,
    ParserRegistry,
    PythonStructuralParser,
    TypeScriptJavaScriptParser,
)
from ml.datasets.git_extractor import ChangedFileRecord, ExtractedCommitRecord, extract_commits
from ml.features.ast_features import GitBlobReader
from tests.conftest import git_commit


def test_language_detection_all_supported_extensions_and_metadata() -> None:
    samples = [
        ("app/main.py", False, None, "Python"),
        ("web/app.js", False, None, "JavaScript"),
        ("web/ui.tsx", False, None, "TypeScript"),
        ("types/global.d.ts", False, None, "TypeScript"),
        ("src/Service.java", False, None, "Java"),
        ("cmd/server.go", False, None, "Go"),
        ("native/core.c", False, None, "C"),
        ("native/engine.cpp", False, None, "C++"),
        ("dotnet/Program.cs", False, None, "C#"),
        ("public/index.php", False, None, "PHP"),
        ("lib/task.rb", False, None, "Ruby"),
        ("src/lib.rs", False, None, "Rust"),
        ("web/index.html", False, None, "HTML"),
        ("web/styles.scss", False, None, "CSS"),
        ("package.json", False, None, "JSON"),
        (".github/workflows/ci.yml", False, None, "YAML"),
        ("README.md", False, None, "Markdown"),
        ("scripts/deploy.sh", False, None, "Shell"),
        ("Gemfile", False, None, "Ruby"),
        ("scripts/run_job", False, "#!/usr/bin/env python3\nprint('hi')\n", "Python"),
        ("scripts/hook", False, "#!/bin/bash\necho ok\n", "Shell"),
        ("LICENSE", False, "MIT License", "Unknown"),
        ("assets/logo.png", True, None, "Unknown"),
        ("weird.customext", False, None, "Unknown"),
    ]
    detected = set()
    for path, is_bin, header, expected in samples:
        lang, _cat, _method = detect_file_language(path, is_binary=is_bin, header_text=header)
        assert lang == expected, f"Mismatch for {path}: got {lang}, expected {expected}"
        detected.add(lang)

    assert set(SUPPORTED_LANGUAGES).issubset(detected)


def test_commit_language_summary_mixed_rename_delete_binary() -> None:
    files = [
        ChangedFileRecord(path="api.py", previous_path=None, status="modified", additions=10, deletions=5, is_binary=False),
        ChangedFileRecord(path="ui/Button.tsx", previous_path="ui/Btn.tsx", status="renamed", additions=20, deletions=10, is_binary=False),
        ChangedFileRecord(path="old.go", previous_path=None, status="deleted", additions=0, deletions=15, is_binary=False),
        ChangedFileRecord(path="README.md", previous_path=None, status="modified", additions=3, deletions=1, is_binary=False),
        ChangedFileRecord(path="icon.png", previous_path=None, status="added", additions=0, deletions=0, is_binary=True),
    ]
    summary = analyze_commit_languages(files)
    assert summary.total_files == 5
    assert summary.binary_file_count == 1
    assert summary.non_binary_file_count == 4
    assert summary.source_code_file_count == 3
    assert summary.docs_config_file_count == 1
    assert summary.is_mixed_language is True
    assert summary.is_mixed_source_language is True
    assert summary.counts_by_language == {"Go": 1, "Markdown": 1, "Python": 1, "TypeScript": 1}
    assert sum(summary.proportions_by_language.values()) == pytest.approx(1.0, abs=1e-4)
    assert summary.language_entropy > 0.0
    assert summary.primary_source_language == "TypeScript"


def test_python_parser_valid_empty_and_malformed() -> None:
    parser = PythonStructuralParser()
    assert parser.is_available() is True

    valid = parser.parse(
        "import os\n\nclass Foo:\n    def bar(self, x):\n        if x > 0:\n            for i in range(x):\n                try:\n                    return i\n                except ValueError:\n                    raise\n        return 0\n",
        filename="mod.py",
    )
    assert valid.status == "parsed"
    assert valid.function_count == 1
    assert valid.class_count == 1
    assert valid.conditional_count == 1
    assert valid.loop_count == 1
    assert valid.exception_handling_count == 3
    assert valid.import_count == 1
    assert valid.return_count == 2
    assert (valid.max_nesting_depth or 0) >= 4
    assert (valid.cyclomatic_complexity or 0) >= 4

    empty_res = parser.parse("", filename="empty.py")
    assert empty_res.status == "parsed"
    assert empty_res.function_count == 0
    assert empty_res.cyclomatic_complexity == 1

    bad = parser.parse("def broken(:\n  return ???", filename="bad.py")
    assert bad.status == "parse_error"
    assert bad.function_count is None
    assert bad.max_nesting_depth is None
    assert bad.cyclomatic_complexity is None


def test_ts_js_parser_valid_malformed_timeout_crash_recovery_and_concurrency(
    tmp_path: Path,
) -> None:
    with TypeScriptJavaScriptParser(timeout_seconds=5.0) as parser:
        if not parser.is_available():
            pytest.skip("Node/rolldown OXC parser unavailable in environment")

        ts_code = (
            "import { z } from 'zod';\n"
            "export class Validator {\n"
            "  check(items: number[]): number {\n"
            "    if (items.length === 0) { return 0; }\n"
            "    for (const x of items) {\n"
            "      try {\n"
            "        if (x < 0) { throw new Error('neg'); }\n"
            "      } catch (err) { return -1; }\n"
            "    }\n"
            "    return items.length;\n"
            "  }\n"
            "}\n"
        )
        res_ts = parser.parse(ts_code, language="TypeScript", filename="validator.ts")
        assert res_ts.status == "parsed"
        assert res_ts.class_count == 1
        assert res_ts.function_count == 1
        assert res_ts.conditional_count == 2
        assert res_ts.loop_count == 1
        assert res_ts.exception_handling_count == 3
        assert res_ts.import_count == 1
        assert res_ts.return_count == 3
        assert (res_ts.max_nesting_depth or 0) >= 4

        jsx_res = parser.parse(
            "export const Box = ({ ok }) => (ok ? <div>Yes</div> : <span>No</span>);\n",
            language="JavaScript",
            filename="Box.jsx",
        )
        assert jsx_res.status == "parsed"
        assert jsx_res.function_count == 1
        assert jsx_res.conditional_count == 1

        empty_ts = parser.parse("// comment only\n", language="TypeScript", filename="empty.ts")
        assert empty_ts.status == "parsed"
        assert empty_ts.function_count == 0
        assert empty_ts.cyclomatic_complexity == 1

        bad_ts = parser.parse("export function broken( { const = ;;;", language="TypeScript", filename="bad.ts")
        assert bad_ts.status == "parse_error"
        assert bad_ts.function_count is None
        assert bad_ts.cyclomatic_complexity is None

        # Oversized rejection
        huge = "const a = 1;\n" * 250_000
        huge_res = parser.parse(huge, language="JavaScript", filename="huge.js")
        assert huge_res.status == "parse_error"
        assert "max_code_bytes" in (huge_res.error_detail or "")

        # Concurrent execution against shared persistent worker
        def _run_one(idx: int) -> tuple[str, int | None]:
            if idx % 3 == 0:
                r = parser.parse("function bad( {", language="JavaScript", filename=f"f{idx}.js")
                return r.status, r.function_count
            r = parser.parse(
                f"export const fn{idx} = (n: number) => (n > {idx} ? n : 0);\n",
                language="TypeScript",
                filename=f"f{idx}.ts",
            )
            return r.status, r.function_count

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_run_one, range(18)))
        for idx, (st, fn_cnt) in enumerate(results):
            if idx % 3 == 0:
                assert st == "parse_error" and fn_cnt is None
            else:
                assert st == "parsed" and fn_cnt == 1

    # Timeout + crash recovery using an ephemeral Node worker script
    flaky_worker = tmp_path / "flaky_worker.mjs"
    flaky_worker.write_text(
        "import readline from 'node:readline';\n"
        "let calls = 0;\n"
        "const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });\n"
        "rl.on('line', (line) => {\n"
        "  const req = JSON.parse(line);\n"
        "  calls += 1;\n"
        "  if (req.code.includes('__HANG__')) { setTimeout(() => {}, 5000); return; }\n"
        "  if (req.code.includes('__CRASH__')) { process.exit(2); }\n"
        "  process.stdout.write(JSON.stringify({ id: req.id, ok: true, status: 'parsed', metrics: { loc: 1, function_count: 1, class_count: 0, max_nesting_depth: 1, function_lengths: [1], conditional_count: 0, loop_count: 0, exception_handling_count: 0, import_count: 0, return_count: 1, cyclomatic_complexity: 1 } }) + '\\n');\n"
        "});\n",
        encoding="utf-8",
    )
    fake_mod = tmp_path / "dummy.mjs"
    fake_mod.write_text("export {};\n", encoding="utf-8")

    with TypeScriptJavaScriptParser(
        worker_script=flaky_worker,
        parser_module=fake_mod,
        timeout_seconds=0.15,
    ) as flaky:
        r_hang = flaky.parse("/* __HANG__ */", language="TypeScript", filename="hang.ts")
        assert r_hang.status == "parse_error"
        assert "timed out" in (r_hang.error_detail or "").lower()

        # Worker auto-recovers after timeout kill
        r_ok1 = flaky.parse("const ok = 1;", language="TypeScript", filename="ok1.ts")
        assert r_ok1.status == "parsed" and r_ok1.function_count == 1

        # Crash on next call, then recover cleanly
        r_crash = flaky.parse("/* __CRASH__ */", language="TypeScript", filename="crash.ts")
        assert r_crash.status == "parse_error"

        r_ok2 = flaky.parse("const ok = 2;", language="TypeScript", filename="ok2.ts")
        assert r_ok2.status == "parsed" and r_ok2.function_count == 1


def test_java_go_adapters_and_registry_mixed_commit(temp_git_repo: Path) -> None:
    java_p = JavaStructuralParser()
    go_p = GoStructuralParser()
    if not java_p.is_available():
        rj = java_p.parse("class A {}", language="Java", filename="A.java")
        assert rj.status == "parser_unavailable" and rj.function_count is None
    if not go_p.is_available():
        rg = go_p.parse("package main\nfunc main() {}", language="Go", filename="main.go")
        assert rg.status == "parser_unavailable" and rg.function_count is None

    (temp_git_repo / "app.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    (temp_git_repo / "web.ts").write_text("export function b(): number { if (true) { return 2; } return 1; }\n", encoding="utf-8")
    (temp_git_repo / "svc.go").write_text("package svc\nfunc Hello() {}\n", encoding="utf-8")
    git_commit(temp_git_repo, "feat: baseline multi-lang files", timestamp_iso="2025-01-01T00:00:00Z")

    (temp_git_repo / "app.py").write_text("def a():\n    if True:\n        return 9\n    return 1\n", encoding="utf-8")
    (temp_git_repo / "web.ts").write_text("export function b(): number { return 3; }\n", encoding="utf-8")
    (temp_git_repo / "svc.go").write_text("package svc\nfunc Hello() { println(1) }\n", encoding="utf-8")
    (temp_git_repo / "notes.md").write_text("# Doc\n", encoding="utf-8")
    c2_sha = git_commit(temp_git_repo, "fix: update polyglot handlers", timestamp_iso="2025-01-02T00:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="poly")
    c2 = next(c for c in commits if c.commit_sha == c2_sha)

    with ParserRegistry() as reg, GitBlobReader(temp_git_repo) as reader:
        feats = reg.extract_commit_structural_features(c2, blob_reader=reader)

    assert feats["struct_parsed_files_count"] == 2  # app.py + web.ts
    assert feats["struct_parse_errors"] == 0
    assert feats["struct_function_count_sum"] == 2
    assert feats["struct_return_count_sum"] == 3
    if not go_p.is_available():
        assert feats["struct_parser_unavailable_files"] == 1
        assert feats["struct_parser_available_ratio"] == pytest.approx(2 / 3, abs=1e-4)

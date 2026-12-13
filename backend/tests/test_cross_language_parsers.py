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


def test_java_and_go_tree_sitter_valid_malformed_unavailable_and_threaded() -> None:
    from app.ml.language_parsers import GoTreeSitterParser, JavaTreeSitterParser

    # 1. Unavailable simulation must return parser_unavailable and None metrics (zero fabrication)
    unavail_java = JavaTreeSitterParser(language_loader=lambda: None)
    assert unavail_java.is_available() is False
    rj_unavail = unavail_java.parse("class A { int x() { return 1; } }")
    assert rj_unavail.status == "parser_unavailable"
    assert rj_unavail.function_count is None
    assert rj_unavail.cyclomatic_complexity is None

    unavail_go = GoTreeSitterParser(language_loader=lambda: None)
    assert unavail_go.is_available() is False
    rg_unavail = unavail_go.parse("package main\nfunc main() {}")
    assert rg_unavail.status == "parser_unavailable"
    assert rg_unavail.function_count is None

    # 2. Live tree-sitter-java and tree-sitter-go tests
    java_p = JavaTreeSitterParser()
    go_p = GoTreeSitterParser()
    assert java_p.is_available() is True
    assert go_p.is_available() is True

    java_ok = java_p.parse(
        "import java.util.List;\n"
        "public class OrderService {\n"
        "  public OrderService() {}\n"
        "  public int compute(int n) {\n"
        "    if (n > 0) {\n"
        "      for (int i = 0; i < n; i++) {\n"
        "        try { return i > 1 ? i : 0; } catch (Exception e) { throw new RuntimeException(e); }\n"
        "      }\n"
        "    }\n"
        "    return 0;\n"
        "  }\n"
        "}\n"
    )
    assert java_ok.status == "parsed"
    assert java_ok.class_count == 1
    assert java_ok.function_count == 2  # constructor + method
    assert java_ok.conditional_count == 2  # if + ternary
    assert java_ok.loop_count == 1
    assert java_ok.exception_handling_count == 3  # try + catch + throw
    assert java_ok.import_count == 1
    assert java_ok.return_count == 2
    assert (java_ok.max_nesting_depth or 0) >= 4

    java_bad = java_p.parse("public class Broken { void x( { if ((( ; }")
    assert java_bad.status == "parse_error"
    assert java_bad.function_count is None
    assert java_bad.cyclomatic_complexity is None

    go_ok = go_p.parse(
        'package main\nimport "fmt"\n'
        "type Config struct { Port int }\n"
        "type Runner interface { Run() }\n"
        "func (c *Config) Check(x int) int {\n"
        "  if x > 0 {\n"
        "    for i := 0; i < x; i++ { fmt.Println(i) }\n"
        "  }\n"
        "  switch x { case 1: return 1; default: return 0 }\n"
        "}\n"
    )
    assert go_ok.status == "parsed"
    assert go_ok.class_count == 2  # struct_type + interface_type
    assert go_ok.function_count == 1
    assert go_ok.conditional_count == 2  # if + switch
    assert go_ok.loop_count == 1
    assert go_ok.exception_handling_count == 0
    assert go_ok.import_count == 1
    assert go_ok.return_count == 2

    go_bad = go_p.parse("package main\nfunc broken( { if === }")
    assert go_bad.status == "parse_error"
    assert go_bad.function_count is None

    # AST node / size resource limit check
    tiny_limit = JavaTreeSitterParser(max_ast_nodes=5)
    assert tiny_limit.parse("class Big { void f() { int a = 1 + 2; } }").status == "parse_error"

    # Concurrent multi-thread parsing safety
    def _parse_poly(idx: int) -> tuple[str, str]:
        if idx % 2 == 0:
            r = java_p.parse(f"class T{idx} {{ int m() {{ return {idx}; }} }}")
            return r.status, str(r.function_count)
        r = go_p.parse(f"package p\nfunc F{idx}() int {{ return {idx} }}")
        return r.status, str(r.function_count)

    with ThreadPoolExecutor(max_workers=4) as pool:
        res_list = list(pool.map(_parse_poly, range(16)))
    assert all(st == "parsed" and cnt == "1" for st, cnt in res_list)


def test_java_go_adapters_and_registry_mixed_commit(temp_git_repo: Path) -> None:
    (temp_git_repo / "app.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    (temp_git_repo / "web.ts").write_text("export function b(): number { if (true) { return 2; } return 1; }\n", encoding="utf-8")
    (temp_git_repo / "Svc.java").write_text("public class Svc { int run() { return 1; } }\n", encoding="utf-8")
    (temp_git_repo / "svc.go").write_text("package svc\nfunc Hello() int { return 1 }\n", encoding="utf-8")
    git_commit(temp_git_repo, "feat: baseline 4-lang files", timestamp_iso="2025-01-01T00:00:00Z")

    (temp_git_repo / "app.py").write_text("def a():\n    if True:\n        return 9\n    return 1\n", encoding="utf-8")
    (temp_git_repo / "web.ts").write_text("export function b(): number { return 3; }\n", encoding="utf-8")
    (temp_git_repo / "Svc.java").write_text("public class Svc { int run() { return 2; } }\n", encoding="utf-8")
    (temp_git_repo / "svc.go").write_text("package svc\nfunc Hello() int { return 2 }\n", encoding="utf-8")
    (temp_git_repo / "notes.md").write_text("# Doc\n", encoding="utf-8")
    c2_sha = git_commit(temp_git_repo, "fix: update polyglot handlers", timestamp_iso="2025-01-02T00:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="poly")
    c2 = next(c for c in commits if c.commit_sha == c2_sha)

    with ParserRegistry() as reg, GitBlobReader(temp_git_repo) as reader:
        feats = reg.extract_commit_structural_features(c2, blob_reader=reader)

    assert feats["struct_parsed_files_count"] == 4  # app.py + web.ts + Svc.java + svc.go
    assert feats["struct_parse_errors"] == 0
    assert feats["struct_parser_unavailable_files"] == 0
    assert feats["struct_parser_available_ratio"] == 1.0
    assert feats["struct_function_count_sum"] == 4
    assert feats["struct_class_count_sum"] == 1
    assert feats["struct_return_count_sum"] == 5


def test_ts_js_parser_env_overrides(tmp_path: Path, monkeypatch) -> None:
    """TS_PARSER_MODULE_PATH / TS_PARSER_NODE_EXECUTABLE must control parser resolution (Docker strategy)."""
    # Valid module override is honored exactly.
    fake = tmp_path / "parse-ast-index.mjs"
    fake.write_text("export {};\n", encoding="utf-8")
    monkeypatch.setenv("TS_PARSER_MODULE_PATH", str(fake))
    parser = TypeScriptJavaScriptParser()
    assert parser.parser_module == fake

    # A module path that is set but missing must degrade honestly to unavailable.
    monkeypatch.setenv("TS_PARSER_MODULE_PATH", str(tmp_path / "missing.mjs"))
    broken = TypeScriptJavaScriptParser()
    assert broken.parser_module is None
    assert broken.is_available() is False
    res = broken.parse("const a = 1;", language="TypeScript", filename="a.ts")
    assert res.status == "parser_unavailable"
    assert "TS_PARSER_MODULE_PATH" in (res.error_detail or "")

    # Explicit node executable override is honored; broken path disables the runtime.
    import shutil as _shutil

    node = _shutil.which("node")
    if node:
        monkeypatch.setenv("TS_PARSER_NODE_EXECUTABLE", node)
        p = TypeScriptJavaScriptParser()
        assert p._node_exe == node
    monkeypatch.setenv("TS_PARSER_NODE_EXECUTABLE", str(tmp_path / "no-node"))
    p2 = TypeScriptJavaScriptParser()
    assert p2._node_exe is None
    assert p2.is_available() is False


def test_tree_sitter_js_ts_fallback_and_registry_without_node(
    temp_git_repo: Path,
    tmp_path: Path,
    monkeypatch,
    caplog,
) -> None:
    """Pure-Python tree-sitter JS/TS parsers must sustain ParserRegistry when Node/rolldown is absent."""
    from app.ml.language_parsers import (
        JavaScriptTreeSitterParser,
        TypeScriptTreeSitterParser,
    )

    # 1. Direct TS / TSX / JS / JSX parsing and malformed syntax null-preservation
    js_p = JavaScriptTreeSitterParser()
    ts_p = TypeScriptTreeSitterParser()
    assert js_p.is_available() is True
    assert ts_p.is_available() is True

    ts_res = ts_p.parse(
        "import { z } from 'zod';\n"
        "export class Service {\n"
        "  run(x: number): number {\n"
        "    if (x > 0) { return x; }\n"
        "    return 0;\n"
        "  }\n"
        "}\n",
        filename="service.ts",
    )
    assert ts_res.status == "parsed"
    assert ts_res.class_count == 1
    assert ts_res.function_count == 1
    assert ts_res.conditional_count == 1
    assert ts_res.import_count == 1
    assert ts_res.return_count == 2

    tsx_res = ts_p.parse(
        "export const Badge = ({ ok }: { ok: boolean }) => (ok ? <span>Ok</span> : <span>No</span>);\n",
        filename="Badge.tsx",
    )
    assert tsx_res.status == "parsed"
    assert tsx_res.function_count == 1
    assert tsx_res.conditional_count == 1

    js_res = js_p.parse(
        "function pick(v) { switch (v) { case 1: return 10; default: return 0; } }\n",
        filename="pick.js",
    )
    assert js_res.status == "parsed"
    assert js_res.function_count == 1
    assert js_res.conditional_count == 1
    assert js_res.return_count == 2

    ts_bad = ts_p.parse("export function broken( { const = ;;;", filename="broken.ts")
    assert ts_bad.status == "parse_error"
    assert ts_bad.function_count is None
    assert ts_bad.cyclomatic_complexity is None

    ts_unavail = TypeScriptTreeSitterParser(language_loader=lambda: None)
    assert ts_unavail.is_available() is False
    assert ts_unavail.parse("const a = 1;").status == "parser_unavailable"

    # 2. Simulate CI environment without frontend/node_modules or Node executable
    monkeypatch.setenv("TS_PARSER_MODULE_PATH", str(tmp_path / "missing-rolldown.mjs"))
    monkeypatch.setenv("TS_PARSER_NODE_EXECUTABLE", str(tmp_path / "missing-node"))

    (temp_git_repo / "app.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    (temp_git_repo / "web.ts").write_text("export function b(): number { return 1; }\n", encoding="utf-8")
    (temp_git_repo / "Svc.java").write_text("public class Svc { int run() { return 1; } }\n", encoding="utf-8")
    (temp_git_repo / "svc.go").write_text("package svc\nfunc Hello() int { return 1 }\n", encoding="utf-8")
    git_commit(temp_git_repo, "feat: baseline", timestamp_iso="2025-01-01T00:00:00Z")

    (temp_git_repo / "app.py").write_text("def a():\n    return 2\n", encoding="utf-8")
    (temp_git_repo / "web.ts").write_text("export function b(): number { if (true) { return 2; } return 0; }\n", encoding="utf-8")
    (temp_git_repo / "Svc.java").write_text("public class Svc { int run() { return 2; } }\n", encoding="utf-8")
    (temp_git_repo / "svc.go").write_text("package svc\nfunc Hello() int { return 2 }\n", encoding="utf-8")
    c2_sha = git_commit(temp_git_repo, "fix: update polyglot", timestamp_iso="2025-01-02T00:00:00Z")

    commits = extract_commits(temp_git_repo, repository_id="ci-poly")
    c2 = next(c for c in commits if c.commit_sha == c2_sha)

    with caplog.at_level("INFO", logger="codechange.parsers"):
        with ParserRegistry() as reg, GitBlobReader(temp_git_repo) as reader:
            caps = reg.capability_summary()
            assert caps["TypeScript"]["parser_name"] == "tree_sitter_typescript"
            assert caps["TypeScript"]["available"] is True
            assert caps["JavaScript"]["parser_name"] == "tree_sitter_javascript"
            assert caps["JavaScript"]["available"] is True
            feats = reg.extract_commit_structural_features(c2, blob_reader=reader)

    assert "using tree-sitter fallback" in caplog.text
    assert feats["struct_parsed_files_count"] == 4
    assert feats["struct_parser_unavailable_files"] == 0
    assert feats["struct_parse_errors"] == 0
    assert feats["struct_function_count_sum"] == 4
    assert feats["struct_class_count_sum"] == 1

"""Regression tests for real AST / Tree-sitter repository dependency extraction (Phase 1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.ml.dependency_extractor import (
    ExtractedDependencyRelationship,
    extract_repository_dependencies,
    find_circular_dependencies,
)


def _edge_tuples(rels: list[ExtractedDependencyRelationship]) -> set[tuple[str, str, str, str]]:
    return {(r.source_file, r.target, r.language, r.resolution_status) for r in rels}


def test_python_imports_and_resolution(tmp_path: Path) -> None:
    repo = tmp_path / "py_repo"
    (repo / "src" / "app").mkdir(parents=True)
    (repo / "src" / "app" / "__init__.py").write_text("from .core import config\n", encoding="utf-8")
    (repo / "src" / "app" / "core").mkdir()
    (repo / "src" / "app" / "core" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "src" / "app" / "core" / "config.py").write_text(
        "import os\n"
        "from typing import Any\n"
        "import pydantic\n",
        encoding="utf-8",
    )
    (repo / "src" / "app" / "service.py").write_text(
        "import app.core.config\n"
        "from . import helper, missing_mod\n"
        "from ..nonexistent import Ghost\n"
        "from fastapi.responses import JSONResponse\n",
        encoding="utf-8",
    )
    (repo / "src" / "app" / "helper.py").write_text(
        "from .core.config import os\n",
        encoding="utf-8",
    )

    result = extract_repository_dependencies(repo)

    assert result.files_scanned == 5
    assert result.files_parsed == 5
    assert result.files_failed == 0
    assert result.language_counts == {"Python": 5}

    edges = _edge_tuples(result.relationships)
    # Internal relationships
    assert ("src/app/__init__.py", "src/app/core/config.py", "Python", "internal") in edges
    assert ("src/app/service.py", "src/app/core/config.py", "Python", "internal") in edges
    assert ("src/app/service.py", "src/app/helper.py", "Python", "internal") in edges
    assert ("src/app/helper.py", "src/app/core/config.py", "Python", "internal") in edges

    # External stdlib / third-party packages
    assert ("src/app/core/config.py", "os", "Python", "external") in edges
    assert ("src/app/core/config.py", "typing", "Python", "external") in edges
    assert ("src/app/core/config.py", "pydantic", "Python", "external") in edges
    assert ("src/app/service.py", "fastapi", "Python", "external") in edges

    # Unresolved relative / escaped imports
    assert ("src/app/service.py", ".missing_mod", "Python", "unresolved") in edges
    assert ("src/app/service.py", "..nonexistent", "Python", "unresolved") in edges


def test_javascript_imports_exports_and_require(tmp_path: Path) -> None:
    repo = tmp_path / "js_repo"
    (repo / "src" / "utils").mkdir(parents=True)
    (repo / "src" / "utils" / "index.js").write_text(
        "export { formatDate } from './date.js';\n"
        "export * from './missing.js';\n",
        encoding="utf-8",
    )
    (repo / "src" / "utils" / "date.js").write_text(
        "const path = require('node:path');\n"
        "export function formatDate() { return path.sep; }\n",
        encoding="utf-8",
    )
    (repo / "src" / "index.js").write_text(
        "import React from 'react';\n"
        "import { join } from 'lodash/fp';\n"
        "import { Client } from '@acme/sdk/client';\n"
        "import utils from './utils';\n"
        "const lazy = () => import('./utils/date');\n"
        "const cfg = require('../outside');\n",
        encoding="utf-8",
    )

    result = extract_repository_dependencies(repo)

    assert result.files_scanned == 3
    assert result.files_parsed == 3
    assert result.files_failed == 0
    assert result.language_counts == {"JavaScript": 3}

    edges = _edge_tuples(result.relationships)
    assert ("src/utils/index.js", "src/utils/date.js", "JavaScript", "internal") in edges
    assert ("src/index.js", "src/utils/index.js", "JavaScript", "internal") in edges
    assert ("src/index.js", "src/utils/date.js", "JavaScript", "internal") in edges

    assert ("src/utils/date.js", "node:path", "JavaScript", "external") in edges
    assert ("src/index.js", "react", "JavaScript", "external") in edges
    assert ("src/index.js", "lodash", "JavaScript", "external") in edges
    assert ("src/index.js", "@acme/sdk", "JavaScript", "external") in edges

    assert ("src/utils/index.js", "./missing.js", "JavaScript", "unresolved") in edges
    assert ("src/index.js", "../outside", "JavaScript", "unresolved") in edges

    dep_types = {(r.source_file, r.target): r.dependency_type for r in result.relationships}
    assert dep_types[("src/utils/index.js", "src/utils/date.js")] == "es_reexport"
    assert dep_types[("src/index.js", "src/utils/index.js")] == "es_import"
    assert dep_types[("src/index.js", "src/utils/date.js")] == "dynamic_import"
    assert dep_types[("src/utils/date.js", "node:path")] == "commonjs_require"


def test_typescript_imports_tsx_tsconfig_aliases_and_esm_ext_mapping(tmp_path: Path) -> None:
    repo = tmp_path / "ts_repo"
    (repo / "src" / "components").mkdir(parents=True)
    (repo / "src" / "lib").mkdir(parents=True)
    (repo / "tsconfig.json").write_text(
        '{\n'
        '  // tsconfig with comments\n'
        '  "compilerOptions": {\n'
        '    "baseUrl": ".",\n'
        '    "paths": {\n'
        '      "@/*": ["src/*"]\n'
        '    }\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )
    (repo / "src" / "lib" / "types.ts").write_text(
        "export interface RiskItem { score: number; }\n",
        encoding="utf-8",
    )
    (repo / "src" / "lib" / "api.ts").write_text(
        "import type { RiskItem } from './types.js';\n"
        "export type { RiskItem } from './types.js';\n"
        "import legacy = require('./legacy');\n"
        "export const msg = 'not an import';\n",
        encoding="utf-8",
    )
    (repo / "src" / "lib" / "legacy.ts").write_text("export = {};\n", encoding="utf-8")
    (repo / "src" / "components" / "RiskBadge.tsx").write_text(
        "import { Hono } from 'hono';\n"
        "import { msg } from '@/lib/api';\n"
        "import missing from '@/lib/doesNotExist';\n"
        "export function RiskBadge() { return <span>{msg}</span>; }\n",
        encoding="utf-8",
    )

    result = extract_repository_dependencies(repo)

    assert result.files_scanned == 4
    assert result.files_parsed == 4
    assert result.files_failed == 0
    assert result.language_counts == {"TypeScript": 4}

    edges = _edge_tuples(result.relationships)
    assert ("src/lib/api.ts", "src/lib/types.ts", "TypeScript", "internal") in edges
    assert ("src/lib/api.ts", "src/lib/legacy.ts", "TypeScript", "internal") in edges
    assert ("src/components/RiskBadge.tsx", "src/lib/api.ts", "TypeScript", "internal") in edges
    assert ("src/components/RiskBadge.tsx", "hono", "TypeScript", "external") in edges
    assert ("src/components/RiskBadge.tsx", "@/lib/doesNotExist", "TypeScript", "unresolved") in edges
    # Verify non-reexport string literal `export const msg = 'not an import'` was never extracted
    assert all(r.target != "not an import" for r in result.relationships)


def test_java_package_static_and_wildcard_imports(tmp_path: Path) -> None:
    repo = tmp_path / "java_repo"
    java_base = repo / "src" / "main" / "java" / "com" / "acme"
    (java_base / "app").mkdir(parents=True)
    (java_base / "model").mkdir(parents=True)
    (java_base / "util").mkdir(parents=True)

    (java_base / "model" / "Commit.java").write_text(
        "package com.acme.model;\npublic class Commit {}\n",
        encoding="utf-8",
    )
    (java_base / "model" / "RiskScore.java").write_text(
        "package com.acme.model;\npublic class RiskScore {}\n",
        encoding="utf-8",
    )
    (java_base / "util" / "Hashes.java").write_text(
        "package com.acme.util;\npublic class Hashes { public static String sha() { return \"\"; } }\n",
        encoding="utf-8",
    )
    (java_base / "app" / "Analyzer.java").write_text(
        "package com.acme.app;\n"
        "import java.util.List;\n"
        "import com.acme.model.*;\n"
        "import static com.acme.util.Hashes.sha;\n"
        "import com.acme.missing.MissingService;\n"
        "public class Analyzer {}\n",
        encoding="utf-8",
    )

    result = extract_repository_dependencies(repo)

    assert result.files_scanned == 4
    assert result.files_parsed == 4
    assert result.files_failed == 0
    assert result.language_counts == {"Java": 4}

    analyzer_src = "src/main/java/com/acme/app/Analyzer.java"
    edges = _edge_tuples(result.relationships)
    assert (analyzer_src, "src/main/java/com/acme/model/Commit.java", "Java", "internal") in edges
    assert (analyzer_src, "src/main/java/com/acme/model/RiskScore.java", "Java", "internal") in edges
    assert (analyzer_src, "src/main/java/com/acme/util/Hashes.java", "Java", "internal") in edges
    assert (analyzer_src, "java.util.List", "Java", "external") in edges
    assert (analyzer_src, "com.acme.missing.MissingService", "Java", "unresolved") in edges


def test_go_module_and_stdlib_imports(tmp_path: Path) -> None:
    repo = tmp_path / "go_repo"
    (repo / "internal" / "auth").mkdir(parents=True)
    (repo / "cmd" / "server").mkdir(parents=True)

    (repo / "go.mod").write_text("module github.com/acme/scanner\n\ngo 1.22\n", encoding="utf-8")
    (repo / "internal" / "auth" / "token.go").write_text(
        'package auth\nimport "crypto/sha256"\nfunc Token() string { _ = sha256.Size; return "" }\n',
        encoding="utf-8",
    )
    (repo / "internal" / "auth" / "token_test.go").write_text(
        'package auth\nimport "testing"\nfunc TestToken(t *testing.T) {}\n',
        encoding="utf-8",
    )
    (repo / "cmd" / "server" / "main.go").write_text(
        "package main\n"
        "import (\n"
        '    "fmt"\n'
        '    _ "github.com/gin-gonic/gin"\n'
        '    "github.com/acme/scanner/internal/auth"\n'
        '    "github.com/acme/scanner/internal/missingpkg"\n'
        ")\n"
        "func main() { fmt.Println(auth.Token()) }\n",
        encoding="utf-8",
    )

    result = extract_repository_dependencies(repo)

    assert result.files_scanned == 3
    assert result.files_parsed == 3
    assert result.files_failed == 0
    assert result.language_counts == {"Go": 3}

    edges = _edge_tuples(result.relationships)
    main_src = "cmd/server/main.go"
    # Resolves internal package import to production .go file without pulling in _test.go
    assert (main_src, "internal/auth/token.go", "Go", "internal") in edges
    assert (main_src, "internal/auth/token_test.go", "Go", "internal") not in edges
    assert (main_src, "fmt", "Go", "external") in edges
    assert (main_src, "github.com/gin-gonic/gin", "Go", "external") in edges
    assert (main_src, "github.com/acme/scanner/internal/missingpkg", "Go", "unresolved") in edges


def test_duplicate_imports_are_deduplicated(tmp_path: Path) -> None:
    repo = tmp_path / "dup_repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "pkg" / "utils.py").write_text("X = 1\nY = 2\n", encoding="utf-8")
    (repo / "pkg" / "main.py").write_text(
        "import os\n"
        "import os\n"
        "from os import path\n"
        "from .utils import X\n"
        "from .utils import Y\n"
        "import pkg.utils\n",
        encoding="utf-8",
    )

    result = extract_repository_dependencies(repo)

    main_edges = [r for r in result.relationships if r.source_file == "pkg/main.py"]
    assert len(main_edges) == 2
    assert _edge_tuples(main_edges) == {
        ("pkg/main.py", "os", "Python", "external"),
        ("pkg/main.py", "pkg/utils.py", "Python", "internal"),
    }


def test_circular_dependencies_supported_without_infinite_traversal(tmp_path: Path) -> None:
    repo = tmp_path / "cycle_repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "a.ts").write_text("import { b } from './b';\nexport const a = b;\n", encoding="utf-8")
    (repo / "src" / "b.ts").write_text("import { c } from './c';\nexport const b = c;\n", encoding="utf-8")
    (repo / "src" / "c.ts").write_text("import { a } from './a';\nexport const c = a;\n", encoding="utf-8")
    (repo / "src" / "self.ts").write_text("import './self';\n", encoding="utf-8")

    result = extract_repository_dependencies(repo)

    assert result.files_scanned == 4
    assert result.files_parsed == 4
    assert result.internal_edges_count == 4
    assert result.circular_dependencies == [
        ["src/self.ts"],
        ["src/a.ts", "src/b.ts", "src/c.ts"],
    ]

    # Iterative SCC traversal must also handle deep chains without RecursionError
    chain_len = 1500
    deep_edges = [
        ExtractedDependencyRelationship(
            source_file=f"f{i}.py",
            target=f"f{(i + 1) % chain_len}.py",
            raw_specifier=f"f{(i + 1) % chain_len}",
            dependency_type="import",
            language="Python",
            resolution_status="internal",
        )
        for i in range(chain_len)
    ]
    deep_cycles = find_circular_dependencies(deep_edges)
    assert len(deep_cycles) == 1
    assert len(deep_cycles[0]) == chain_len


def test_empty_malformed_and_missing_repositories(tmp_path: Path) -> None:
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    empty_res = extract_repository_dependencies(empty_repo)
    assert empty_res.files_scanned == 0
    assert empty_res.files_parsed == 0
    assert empty_res.files_failed == 0
    assert empty_res.relationships == []
    assert empty_res.circular_dependencies == []

    # Repository with malformed file does not fabricate relationships and tracks files_failed
    broken_repo = tmp_path / "broken_repo"
    broken_repo.mkdir()
    (broken_repo / "README.md").write_text("# Docs only\n", encoding="utf-8")
    (broken_repo / "bad.py").write_text("import os\ndef broken(:\n", encoding="utf-8")
    broken_res = extract_repository_dependencies(broken_repo)
    assert broken_res.files_scanned == 1
    assert broken_res.files_parsed == 0
    assert broken_res.files_failed == 1
    assert broken_res.relationships == []

    with pytest.raises(FileNotFoundError):
        extract_repository_dependencies(tmp_path / "does_not_exist")


def test_jsx_unescaped_ampersand_and_non_package_docs_subfolder_regression(tmp_path: Path) -> None:
    # 1. Valid React JSX with bare `&` text recovers cleanly for top-level imports, while broken import line is ignored
    js_repo = tmp_path / "jsx_repo"
    (js_repo / "src" / "data").mkdir(parents=True)
    (js_repo / "src" / "data" / "items.js").write_text("export const items = [];\n", encoding="utf-8")
    (js_repo / "src" / "Certs.jsx").write_text(
        "import { motion } from 'framer-motion';\n"
        "import { items } from './data/items';\n"
        "export default function Certs() { return <p>Credentials & Recognition {items.length}</p>; }\n",
        encoding="utf-8",
    )
    (js_repo / "src" / "BrokenImport.jsx").write_text(
        "import { bad from './missing_quote';\n",
        encoding="utf-8",
    )
    js_res = extract_repository_dependencies(js_repo)
    js_edges = _edge_tuples(js_res.relationships)
    assert ("src/Certs.jsx", "framer-motion", "JavaScript", "external") in js_edges
    assert ("src/Certs.jsx", "src/data/items.js", "JavaScript", "internal") in js_edges
    assert all(r.source_file != "src/BrokenImport.jsx" for r in js_res.relationships)

    # 2. Docs subfolder matching external package name without __init__.py does NOT shadow external package status
    py_repo = tmp_path / "docs_shadow_repo"
    (py_repo / "docs_src" / "custom_resp").mkdir(parents=True)
    (py_repo / "docs_src" / "custom_resp" / "__init__.py").write_text("", encoding="utf-8")
    (py_repo / "docs_src" / "opentelemetry").mkdir(parents=True)
    (py_repo / "docs_src" / "opentelemetry" / "tutorial.py").write_text(
        "import opentelemetry.trace\n",
        encoding="utf-8",
    )
    py_res = extract_repository_dependencies(py_repo)
    assert _edge_tuples(py_res.relationships) == {
        ("docs_src/opentelemetry/tutorial.py", "opentelemetry", "Python", "external")
    }

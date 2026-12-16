"""AST and Tree-sitter based file-to-file dependency extraction and resolution."""

from __future__ import annotations

import ast
from collections import defaultdict
from dataclasses import asdict, dataclass
import json
import logging
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import sys
from typing import Any, Literal

from app.ml.language_detection import detect_file_language
from app.ml.language_parsers.go_parser import GoTreeSitterParser
from app.ml.language_parsers.java_parser import JavaTreeSitterParser
from app.ml.language_parsers.ts_js_tree_sitter import (
    JavaScriptTreeSitterParser,
    TypeScriptTreeSitterParser,
)

logger = logging.getLogger("codechange.dependencies")

DependencyType = Literal[
    "import",
    "from_import",
    "relative_import",
    "es_import",
    "es_reexport",
    "commonjs_require",
    "dynamic_import",
    "package_import",
    "static_import",
    "wildcard_import",
    "go_import",
]

ResolutionStatus = Literal["internal", "external", "unresolved"]

SUPPORTED_DEPENDENCY_LANGUAGES: frozenset[str] = frozenset(
    {"Python", "JavaScript", "TypeScript", "Java", "Go"}
)

_SKIP_DIR_NAMES: frozenset[str] = frozenset(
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

_MAX_SOURCE_FILE_BYTES = 2 * 1024 * 1024

_JS_EXTENSIONS: tuple[str, ...] = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".json")
_TS_EXTENSIONS: tuple[str, ...] = (
    ".ts",
    ".tsx",
    ".mts",
    ".cts",
    ".d.ts",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".json",
)
_TS_EXT_REMAP: dict[str, tuple[str, ...]] = {
    ".js": (".ts", ".tsx", ".mts", ".js"),
    ".jsx": (".tsx", ".jsx"),
    ".mjs": (".mts", ".mjs"),
    ".cjs": (".cts", ".cjs"),
}

_GO_MOD_RE = re.compile(r'^\s*module\s+"?([^\s"]+)"?', re.MULTILINE)
_JAVA_PACKAGE_RE = re.compile(r"^\s*package\s+([A-Za-z_][\w.]*)\s*;", re.MULTILINE)
_JSONC_LINE_COMMENT_RE = re.compile(r"(?m)//.*$")
_JSONC_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)


@dataclass(slots=True, frozen=True)
class RawImportReference:
    """Intermediate extracted import prior to repository resolution."""

    raw_specifier: str
    dependency_type: DependencyType
    language: str
    relative_level: int = 0
    imported_names: tuple[str, ...] = ()
    is_static: bool = False
    is_wildcard: bool = False


@dataclass(slots=True, frozen=True)
class ExtractedDependencyRelationship:
    """Canonical resolved or external/unresolved file dependency relationship."""

    source_file: str
    target: str
    raw_specifier: str
    dependency_type: DependencyType
    language: str
    resolution_status: ResolutionStatus

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class RepositoryDependencyExtractionResult:
    """Deterministic repository dependency graph extraction output."""

    files_scanned: int
    files_parsed: int
    files_failed: int
    language_counts: dict[str, int]
    relationships: list[ExtractedDependencyRelationship]
    circular_dependencies: list[list[str]]

    @property
    def edges_count(self) -> int:
        return len(self.relationships)

    @property
    def internal_edges_count(self) -> int:
        return sum(1 for r in self.relationships if r.resolution_status == "internal")

    @property
    def external_edges_count(self) -> int:
        return sum(1 for r in self.relationships if r.resolution_status == "external")

    @property
    def unresolved_edges_count(self) -> int:
        return sum(1 for r in self.relationships if r.resolution_status == "unresolved")

    def to_dict(self) -> dict[str, Any]:
        return {
            "files_scanned": self.files_scanned,
            "files_parsed": self.files_parsed,
            "files_failed": self.files_failed,
            "edges_count": self.edges_count,
            "internal_edges_count": self.internal_edges_count,
            "external_edges_count": self.external_edges_count,
            "unresolved_edges_count": self.unresolved_edges_count,
            "language_counts": dict(self.language_counts),
            "relationships": [rel.to_dict() for rel in self.relationships],
            "circular_dependencies": [list(cyc) for cyc in self.circular_dependencies],
        }


def _normalize_rel_posix(path_str: str) -> str:
    clean = path_str.replace("\\", "/").lstrip("/")
    return posixpath.normpath(clean) if clean else ""


def _read_text_file_safe(path: Path) -> str | None:
    try:
        if path.is_symlink():
            return None
        size = path.stat().st_size
        if size > _MAX_SOURCE_FILE_BYTES:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw[:8192]:
        return None
    return raw.decode("utf-8", errors="replace")


def _extract_python_imports(source_code: str, filename: str) -> tuple[list[RawImportReference], bool]:
    try:
        tree = ast.parse(source_code, filename=filename or "module.py")
    except (SyntaxError, ValueError, TypeError):
        return ([], False)

    refs: list[RawImportReference] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = (alias.name or "").strip()
                if name:
                    refs.append(
                        RawImportReference(
                            raw_specifier=name,
                            dependency_type="import",
                            language="Python",
                            relative_level=0,
                        )
                    )
        elif isinstance(node, ast.ImportFrom):
            level = int(getattr(node, "level", 0) or 0)
            module = (node.module or "").strip()
            names = tuple(
                alias.name.strip()
                for alias in node.names
                if getattr(alias, "name", None) and alias.name.strip()
            )
            if level > 0:
                raw_spec = f"{'.' * level}{module}" if module else "." * level
                refs.append(
                    RawImportReference(
                        raw_specifier=raw_spec,
                        dependency_type="relative_import",
                        language="Python",
                        relative_level=level,
                        imported_names=names,
                    )
                )
            elif module:
                refs.append(
                    RawImportReference(
                        raw_specifier=module,
                        dependency_type="from_import",
                        language="Python",
                        relative_level=0,
                        imported_names=names,
                    )
                )
    return (refs, True)


def _node_text(node: object, code_bytes: bytes) -> str:
    return code_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="replace")  # type: ignore[attr-defined]


def _extract_js_string_literal(node: object, code_bytes: bytes) -> str | None:
    node_type = getattr(node, "type", "")
    if node_type == "string":
        fragments = [
            _node_text(ch, code_bytes)
            for ch in getattr(node, "children", ())
            if getattr(ch, "type", "") == "string_fragment"
        ]
        if fragments:
            return "".join(fragments)
        raw = _node_text(node, code_bytes).strip()
        if len(raw) >= 2 and raw[0] in {"'", '"'} and raw[-1] == raw[0]:
            return raw[1:-1]
        return None
    if node_type == "template_string":
        children = list(getattr(node, "children", ()))
        if any(getattr(ch, "type", "") == "template_substitution" for ch in children):
            return None
        fragments = [
            _node_text(ch, code_bytes)
            for ch in children
            if getattr(ch, "type", "") == "string_fragment"
        ]
        if fragments:
            return "".join(fragments)
        raw = _node_text(node, code_bytes).strip()
        if len(raw) >= 2 and raw[0] == "`" and raw[-1] == "`":
            return raw[1:-1]
    return None


def _extract_js_ts_imports(
    source_code: str,
    *,
    language: str,
    filename: str,
    js_parser: JavaScriptTreeSitterParser,
    ts_parser: TypeScriptTreeSitterParser,
) -> tuple[list[RawImportReference], bool]:
    parser = ts_parser if language == "TypeScript" else js_parser
    tree, code_bytes, status, _err = parser.parse_syntax_tree(
        source_code,
        language=language,
        filename=filename,
        allow_error_recovery=True,
    )
    if tree is None or code_bytes is None or status != "parsed":
        return ([], False)

    root = tree.root_node  # type: ignore[attr-defined]
    if getattr(root, "type", "") == "ERROR":
        return ([], False)

    refs: list[RawImportReference] = []
    stack: list[object] = [root]
    while stack:
        node = stack.pop()
        ntype = getattr(node, "type", "")
        if ntype == "ERROR":
            continue

        if ntype == "import_statement":
            if getattr(node, "has_error", False):
                continue
            req_clause = next(
                (ch for ch in getattr(node, "children", ()) if getattr(ch, "type", "") == "import_require_clause"),
                None,
            )
            if req_clause is not None:
                str_node = next(
                    (ch for ch in getattr(req_clause, "children", ()) if getattr(ch, "type", "") == "string"),
                    None,
                )
                spec = _extract_js_string_literal(str_node, code_bytes) if str_node is not None else None
                if spec:
                    refs.append(
                        RawImportReference(
                            raw_specifier=spec,
                            dependency_type="commonjs_require",
                            language=language,
                        )
                    )
            else:
                src_node = node.child_by_field_name("source")  # type: ignore[attr-defined]
                if src_node is None:
                    src_node = next(
                        (ch for ch in getattr(node, "children", ()) if getattr(ch, "type", "") == "string"),
                        None,
                    )
                spec = _extract_js_string_literal(src_node, code_bytes) if src_node is not None else None
                if spec:
                    refs.append(
                        RawImportReference(
                            raw_specifier=spec,
                            dependency_type="es_import",
                            language=language,
                        )
                    )

        elif ntype == "export_statement":
            if getattr(node, "has_error", False):
                continue
            src_node = node.child_by_field_name("source")  # type: ignore[attr-defined]
            if src_node is None:
                src_node = next(
                    (ch for ch in getattr(node, "children", ()) if getattr(ch, "type", "") == "string"),
                    None,
                )
            spec = _extract_js_string_literal(src_node, code_bytes) if src_node is not None else None
            if spec:
                refs.append(
                    RawImportReference(
                        raw_specifier=spec,
                        dependency_type="es_reexport",
                        language=language,
                    )
                )

        elif ntype == "call_expression":
            if getattr(node, "has_error", False):
                continue
            fn_node = node.child_by_field_name("function")  # type: ignore[attr-defined]
            args_node = node.child_by_field_name("arguments")  # type: ignore[attr-defined]
            if fn_node is not None and args_node is not None:
                fn_type = getattr(fn_node, "type", "")
                dep_type: DependencyType | None = None
                if fn_type == "identifier" and _node_text(fn_node, code_bytes) == "require":
                    dep_type = "commonjs_require"
                elif fn_type == "import":
                    dep_type = "dynamic_import"
                if dep_type is not None:
                    named_args = list(getattr(args_node, "named_children", ()))
                    if named_args:
                        spec = _extract_js_string_literal(named_args[0], code_bytes)
                        if spec:
                            refs.append(
                                RawImportReference(
                                    raw_specifier=spec,
                                    dependency_type=dep_type,
                                    language=language,
                                )
                            )

        children = getattr(node, "children", ())
        for child in reversed(children):
            stack.append(child)

    return (refs, True)


def _extract_java_imports(
    source_code: str,
    *,
    filename: str,
    java_parser: JavaTreeSitterParser,
) -> tuple[list[RawImportReference], bool]:
    tree, code_bytes, status, _err = java_parser.parse_syntax_tree(
        source_code,
        language="Java",
        filename=filename,
    )
    if tree is None or code_bytes is None or status != "parsed":
        return ([], False)

    refs: list[RawImportReference] = []
    stack: list[object] = [tree.root_node]  # type: ignore[attr-defined]
    while stack:
        node = stack.pop()
        if getattr(node, "type", "") == "import_declaration":
            children = list(getattr(node, "children", ()))
            is_static = any(getattr(ch, "type", "") == "static" for ch in children)
            is_wildcard = any(getattr(ch, "type", "") == "asterisk" for ch in children)
            name_node = next(
                (
                    ch
                    for ch in children
                    if getattr(ch, "type", "") in {"scoped_identifier", "identifier"}
                ),
                None,
            )
            if name_node is not None:
                pkg_name = _node_text(name_node, code_bytes).strip()
                if pkg_name:
                    raw_spec = f"{pkg_name}.*" if is_wildcard else pkg_name
                    dep_type: DependencyType = (
                        "wildcard_import"
                        if is_wildcard
                        else ("static_import" if is_static else "package_import")
                    )
                    refs.append(
                        RawImportReference(
                            raw_specifier=raw_spec,
                            dependency_type=dep_type,
                            language="Java",
                            is_static=is_static,
                            is_wildcard=is_wildcard,
                        )
                    )
            continue

        for child in reversed(getattr(node, "children", ())):
            stack.append(child)

    return (refs, True)


def _extract_go_imports(
    source_code: str,
    *,
    filename: str,
    go_parser: GoTreeSitterParser,
) -> tuple[list[RawImportReference], bool]:
    tree, code_bytes, status, _err = go_parser.parse_syntax_tree(
        source_code,
        language="Go",
        filename=filename,
    )
    if tree is None or code_bytes is None or status != "parsed":
        return ([], False)

    refs: list[RawImportReference] = []
    stack: list[object] = [tree.root_node]  # type: ignore[attr-defined]
    while stack:
        node = stack.pop()
        if getattr(node, "type", "") == "import_spec":
            path_node = node.child_by_field_name("path")  # type: ignore[attr-defined]
            if path_node is None:
                path_node = next(
                    (
                        ch
                        for ch in getattr(node, "children", ())
                        if getattr(ch, "type", "") in {"interpreted_string_literal", "raw_string_literal"}
                    ),
                    None,
                )
            if path_node is not None:
                raw_literal = _node_text(path_node, code_bytes).strip()
                spec = raw_literal[1:-1] if len(raw_literal) >= 2 and raw_literal[0] in {'"', "`"} else raw_literal
                if spec:
                    refs.append(
                        RawImportReference(
                            raw_specifier=spec,
                            dependency_type="go_import",
                            language="Go",
                        )
                    )
            continue

        for child in reversed(getattr(node, "children", ())):
            stack.append(child)

    return (refs, True)


@dataclass(slots=True)
class _RepositoryIndexContext:
    all_files: set[str]
    sorted_files: list[str]
    python_roots: tuple[str, ...]
    internal_python_packages: set[str]
    java_roots: tuple[str, ...]
    internal_java_prefixes: set[str]
    go_modules: list[tuple[str, str]]
    go_files_by_dir: dict[str, list[str]]
    ts_aliases: list[tuple[str, list[str]]]
    ts_base_url: str | None


def _parse_json_lenient(text: str) -> dict[str, Any] | None:
    cleaned = _JSONC_BLOCK_COMMENT_RE.sub("", text)
    cleaned = _JSONC_LINE_COMMENT_RE.sub("", cleaned)
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        return None


def _build_repository_context(repo_dir: Path) -> _RepositoryIndexContext:
    all_files: set[str] = set()
    for root, dirs, files in os.walk(repo_dir, followlinks=False):
        dirs[:] = sorted(
            d
            for d in dirs
            if d not in _SKIP_DIR_NAMES and not (Path(root) / d).is_symlink()
        )
        rel_dir = Path(root).relative_to(repo_dir)
        for fname in sorted(files):
            fpath = Path(root) / fname
            if fpath.is_symlink():
                continue
            rel_posix = _normalize_rel_posix((rel_dir / fname).as_posix())
            if rel_posix:
                all_files.add(rel_posix)

    sorted_files = sorted(all_files)

    # Python import roots: repo root, optional "src", and parent dirs of package __init__.py roots.
    init_dirs = {
        posixpath.dirname(f)
        for f in sorted_files
        if posixpath.basename(f) in {"__init__.py", "__init__.pyi"}
    }
    python_roots_set: set[str] = {""}
    if any(f.startswith("src/") for f in sorted_files):
        python_roots_set.add("src")
    for pkg_dir in init_dirs:
        parent_dir = posixpath.dirname(pkg_dir)
        if parent_dir not in init_dirs:
            python_roots_set.add(parent_dir)

    internal_python_packages: set[str] = set()
    for f in sorted_files:
        if not f.endswith((".py", ".pyi")):
            continue
        for root_prefix in python_roots_set:
            if not root_prefix:
                first_part = f.split("/", 1)[0]
                if "/" not in f and first_part.endswith((".py", ".pyi")):
                    internal_python_packages.add(first_part.removesuffix(".py").removesuffix(".pyi"))
                elif "/" in f and first_part in init_dirs:
                    internal_python_packages.add(first_part)
            elif f.startswith(root_prefix + "/"):
                sub = f[len(root_prefix) + 1 :]
                first_part = sub.split("/", 1)[0]
                pkg_dir = f"{root_prefix}/{first_part}"
                if "/" not in sub and first_part.endswith((".py", ".pyi")):
                    internal_python_packages.add(first_part.removesuffix(".py").removesuffix(".pyi"))
                elif "/" in sub and pkg_dir in init_dirs:
                    internal_python_packages.add(first_part)

    # Java roots & internal declared package prefixes
    java_roots_set: set[str] = {""}
    for candidate in ("src", "src/main/java", "src/test/java", "app/src/main/java"):
        if any(f.startswith(candidate + "/") and f.endswith(".java") for f in sorted_files):
            java_roots_set.add(candidate)

    internal_java_prefixes: set[str] = set()
    for f in sorted_files:
        if not f.endswith(".java"):
            continue
        text = _read_text_file_safe(repo_dir / f)
        if not text:
            continue
        match = _JAVA_PACKAGE_RE.search(text)
        if not match:
            continue
        pkg = match.group(1)
        internal_java_prefixes.add(pkg)
        pkg_parts = pkg.split(".")
        if len(pkg_parts) >= 2:
            internal_java_prefixes.add(".".join(pkg_parts[:2]))
        expected_suffix = pkg.replace(".", "/") + "/" + posixpath.basename(f)
        if f.endswith("/" + expected_suffix):
            inferred_root = f[: -len(expected_suffix) - 1]
            java_roots_set.add(inferred_root)
        elif f == expected_suffix:
            java_roots_set.add("")

    # Go modules and package directories
    go_modules: list[tuple[str, str]] = []
    go_files_by_dir: dict[str, list[str]] = defaultdict(list)
    for f in sorted_files:
        if posixpath.basename(f) == "go.mod":
            text = _read_text_file_safe(repo_dir / f)
            if text:
                cleaned_mod = "\n".join(line.split("//", 1)[0] for line in text.splitlines())
                m = _GO_MOD_RE.search(cleaned_mod)
                if m:
                    mod_dir = posixpath.dirname(f)
                    go_modules.append((mod_dir, m.group(1).rstrip("/")))
        elif f.endswith(".go"):
            go_files_by_dir[posixpath.dirname(f)].append(f)

    go_modules.sort(key=lambda item: len(item[1]), reverse=True)

    # TypeScript / JavaScript tsconfig.json or jsconfig.json paths
    ts_aliases: list[tuple[str, list[str]]] = []
    ts_base_url: str | None = None
    for cfg_name in ("tsconfig.json", "jsconfig.json"):
        if cfg_name in all_files:
            cfg_text = _read_text_file_safe(repo_dir / cfg_name)
            cfg_obj = _parse_json_lenient(cfg_text) if cfg_text else None
            if cfg_obj and isinstance(cfg_obj.get("compilerOptions"), dict):
                co = cfg_obj["compilerOptions"]
                raw_base = co.get("baseUrl")
                if isinstance(raw_base, str) and raw_base.strip():
                    norm_base = _normalize_rel_posix(raw_base.strip())
                    ts_base_url = "" if norm_base == "." else norm_base
                raw_paths = co.get("paths")
                if isinstance(raw_paths, dict):
                    for pat, targets in raw_paths.items():
                        if isinstance(pat, str) and isinstance(targets, list):
                            clean_targets = [str(t) for t in targets if isinstance(t, str)]
                            if clean_targets:
                                ts_aliases.append((pat, clean_targets))
                break

    return _RepositoryIndexContext(
        all_files=all_files,
        sorted_files=sorted_files,
        python_roots=tuple(sorted(python_roots_set, key=lambda r: (len(r), r))),
        internal_python_packages=internal_python_packages,
        java_roots=tuple(sorted(java_roots_set, key=lambda r: (len(r), r))),
        internal_java_prefixes=internal_java_prefixes,
        go_modules=go_modules,
        go_files_by_dir=dict(go_files_by_dir),
        ts_aliases=ts_aliases,
        ts_base_url=ts_base_url,
    )


def _lookup_python_module_path(
    base_parts: list[str],
    ctx: _RepositoryIndexContext,
    roots: tuple[str, ...],
) -> str | None:
    if not base_parts:
        return None
    rel_module = "/".join(base_parts)
    candidates = [
        f"{rel_module}.py",
        f"{rel_module}.pyi",
        f"{rel_module}/__init__.py",
        f"{rel_module}/__init__.pyi",
    ]
    for root in roots:
        for cand in candidates:
            full = f"{root}/{cand}" if root else cand
            norm = _normalize_rel_posix(full)
            if norm in ctx.all_files:
                return norm
    return None


def _normalize_external_python_pkg(raw_specifier: str) -> str:
    return raw_specifier.split(".", 1)[0]


def _resolve_python_ref(
    source_file: str,
    ref: RawImportReference,
    ctx: _RepositoryIndexContext,
) -> list[ExtractedDependencyRelationship]:
    source_dir = posixpath.dirname(source_file)

    if ref.relative_level > 0:
        dir_parts = [p for p in source_dir.split("/") if p]
        up_steps = ref.relative_level - 1
        if up_steps > len(dir_parts):
            return [
                ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=ref.raw_specifier,
                    raw_specifier=ref.raw_specifier,
                    dependency_type=ref.dependency_type,
                    language="Python",
                    resolution_status="unresolved",
                )
            ]
        anchor_parts = dir_parts[: len(dir_parts) - up_steps]
        module_parts = [p for p in ref.raw_specifier.lstrip(".").split(".") if p]
        base_parts = anchor_parts + module_parts

        resolved_targets: list[str] = []
        if not module_parts:
            out: list[ExtractedDependencyRelationship] = []
            for item in ref.imported_names:
                if item == "*":
                    hit = _lookup_python_module_path(base_parts, ctx, ("",))
                    if hit:
                        out.append(
                            ExtractedDependencyRelationship(
                                source_file=source_file,
                                target=hit,
                                raw_specifier=ref.raw_specifier,
                                dependency_type=ref.dependency_type,
                                language="Python",
                                resolution_status="internal",
                            )
                        )
                    else:
                        out.append(
                            ExtractedDependencyRelationship(
                                source_file=source_file,
                                target=f"{'.' * ref.relative_level}*",
                                raw_specifier=ref.raw_specifier,
                                dependency_type=ref.dependency_type,
                                language="Python",
                                resolution_status="unresolved",
                            )
                        )
                else:
                    hit = _lookup_python_module_path(base_parts + [item], ctx, ("",))
                    item_spec = f"{'.' * ref.relative_level}{item}"
                    if hit:
                        out.append(
                            ExtractedDependencyRelationship(
                                source_file=source_file,
                                target=hit,
                                raw_specifier=item_spec,
                                dependency_type=ref.dependency_type,
                                language="Python",
                                resolution_status="internal",
                            )
                        )
                    else:
                        out.append(
                            ExtractedDependencyRelationship(
                                source_file=source_file,
                                target=item_spec,
                                raw_specifier=item_spec,
                                dependency_type=ref.dependency_type,
                                language="Python",
                                resolution_status="unresolved",
                            )
                        )
            return out

        for item in ref.imported_names:
            if item != "*":
                sub_hit = _lookup_python_module_path(base_parts + [item], ctx, ("",))
                if sub_hit:
                    resolved_targets.append(sub_hit)
        if not resolved_targets:
            mod_hit = _lookup_python_module_path(base_parts, ctx, ("",))
            if mod_hit:
                resolved_targets.append(mod_hit)

        if resolved_targets:
            return [
                ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=t,
                    raw_specifier=ref.raw_specifier,
                    dependency_type=ref.dependency_type,
                    language="Python",
                    resolution_status="internal",
                )
                for t in resolved_targets
            ]
        return [
            ExtractedDependencyRelationship(
                source_file=source_file,
                target=ref.raw_specifier,
                raw_specifier=ref.raw_specifier,
                dependency_type=ref.dependency_type,
                language="Python",
                resolution_status="unresolved",
            )
        ]

    # Absolute import (level == 0)
    mod_parts = [p for p in ref.raw_specifier.split(".") if p]
    top_pkg = mod_parts[0]
    roots = ctx.python_roots
    has_init_in_source_dir = (
        f"{source_dir}/__init__.py" if source_dir else "__init__.py"
    ) in ctx.all_files
    if (
        source_dir
        and not has_init_in_source_dir
        and top_pkg not in sys.stdlib_module_names
        and source_dir not in roots
    ):
        roots = (*roots, source_dir)

    resolved_targets = []
    if ref.dependency_type == "from_import":
        for item in ref.imported_names:
            if item != "*":
                sub_hit = _lookup_python_module_path(mod_parts + [item], ctx, roots)
                if sub_hit:
                    resolved_targets.append(sub_hit)
        if not resolved_targets:
            mod_hit = _lookup_python_module_path(mod_parts, ctx, roots)
            if mod_hit:
                resolved_targets.append(mod_hit)
    else:
        mod_hit = _lookup_python_module_path(mod_parts, ctx, roots)
        if mod_hit:
            resolved_targets.append(mod_hit)

    if resolved_targets:
        return [
            ExtractedDependencyRelationship(
                source_file=source_file,
                target=t,
                raw_specifier=ref.raw_specifier,
                dependency_type=ref.dependency_type,
                language="Python",
                resolution_status="internal",
            )
            for t in resolved_targets
        ]

    if top_pkg in ctx.internal_python_packages and top_pkg not in sys.stdlib_module_names:
        return [
            ExtractedDependencyRelationship(
                source_file=source_file,
                target=ref.raw_specifier,
                raw_specifier=ref.raw_specifier,
                dependency_type=ref.dependency_type,
                language="Python",
                resolution_status="unresolved",
            )
        ]

    return [
        ExtractedDependencyRelationship(
            source_file=source_file,
            target=_normalize_external_python_pkg(ref.raw_specifier),
            raw_specifier=ref.raw_specifier,
            dependency_type=ref.dependency_type,
            language="Python",
            resolution_status="external",
        )
    ]


def _probe_js_ts_file(
    candidate_posix: str,
    *,
    is_typescript: bool,
    ctx: _RepositoryIndexContext,
) -> str | None:
    norm = _normalize_rel_posix(candidate_posix)
    if not norm or norm == ".." or norm.startswith("../"):
        return None
    if norm in ctx.all_files:
        return norm

    exts = _TS_EXTENSIONS if is_typescript else _JS_EXTENSIONS
    _, current_ext = posixpath.splitext(norm)
    if current_ext and current_ext in _TS_EXT_REMAP and is_typescript:
        stem = norm[: -len(current_ext)]
        for alt_ext in _TS_EXT_REMAP[current_ext]:
            if stem + alt_ext in ctx.all_files:
                return stem + alt_ext

    for ext in exts:
        if norm + ext in ctx.all_files:
            return norm + ext
    for ext in exts:
        idx = f"{norm}/index{ext}"
        if idx in ctx.all_files:
            return idx
    return None


def _normalize_external_npm_pkg(specifier: str) -> str:
    if specifier.startswith("node:"):
        return specifier
    if specifier.startswith("@"):
        parts = specifier.split("/")
        return "/".join(parts[:2]) if len(parts) >= 2 else specifier
    return specifier.split("/", 1)[0]


def _resolve_js_ts_ref(
    source_file: str,
    ref: RawImportReference,
    ctx: _RepositoryIndexContext,
) -> ExtractedDependencyRelationship:
    clean_spec = ref.raw_specifier.split("?", 1)[0].split("#", 1)[0].strip()
    is_ts = ref.language == "TypeScript"
    source_dir = posixpath.dirname(source_file)

    is_relative = (
        clean_spec.startswith("./")
        or clean_spec.startswith("../")
        or clean_spec in {".", ".."}
        or (clean_spec.startswith("/") and not clean_spec.startswith("//"))
    )
    if is_relative:
        if clean_spec.startswith("/"):
            joined = clean_spec.lstrip("/")
        else:
            joined = posixpath.normpath(posixpath.join(source_dir, clean_spec) if source_dir else clean_spec)
        resolved = _probe_js_ts_file(joined, is_typescript=is_ts, ctx=ctx)
        if resolved:
            return ExtractedDependencyRelationship(
                source_file=source_file,
                target=resolved,
                raw_specifier=ref.raw_specifier,
                dependency_type=ref.dependency_type,
                language=ref.language,
                resolution_status="internal",
            )
        return ExtractedDependencyRelationship(
            source_file=source_file,
            target=ref.raw_specifier,
            raw_specifier=ref.raw_specifier,
            dependency_type=ref.dependency_type,
            language=ref.language,
            resolution_status="unresolved",
        )

    # Configured tsconfig/jsconfig alias resolution
    for pattern, targets in ctx.ts_aliases:
        if "*" in pattern:
            prefix, suffix = pattern.split("*", 1)
            if clean_spec.startswith(prefix) and clean_spec.endswith(suffix):
                matched_part = clean_spec[len(prefix) : len(clean_spec) - len(suffix) if suffix else None]
                for target_pat in targets:
                    candidate = target_pat.replace("*", matched_part)
                    if ctx.ts_base_url:
                        candidate = posixpath.join(ctx.ts_base_url, candidate)
                    resolved = _probe_js_ts_file(candidate, is_typescript=is_ts, ctx=ctx)
                    if resolved:
                        return ExtractedDependencyRelationship(
                            source_file=source_file,
                            target=resolved,
                            raw_specifier=ref.raw_specifier,
                            dependency_type=ref.dependency_type,
                            language=ref.language,
                            resolution_status="internal",
                        )
                return ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=ref.raw_specifier,
                    raw_specifier=ref.raw_specifier,
                    dependency_type=ref.dependency_type,
                    language=ref.language,
                    resolution_status="unresolved",
                )
        elif clean_spec == pattern:
            for target_pat in targets:
                candidate = posixpath.join(ctx.ts_base_url, target_pat) if ctx.ts_base_url else target_pat
                resolved = _probe_js_ts_file(candidate, is_typescript=is_ts, ctx=ctx)
                if resolved:
                    return ExtractedDependencyRelationship(
                        source_file=source_file,
                        target=resolved,
                        raw_specifier=ref.raw_specifier,
                        dependency_type=ref.dependency_type,
                        language=ref.language,
                        resolution_status="internal",
                    )
            return ExtractedDependencyRelationship(
                source_file=source_file,
                target=ref.raw_specifier,
                raw_specifier=ref.raw_specifier,
                dependency_type=ref.dependency_type,
                language=ref.language,
                resolution_status="unresolved",
            )

    if ctx.ts_base_url is not None:
        base_candidate = posixpath.join(ctx.ts_base_url, clean_spec) if ctx.ts_base_url else clean_spec
        resolved = _probe_js_ts_file(base_candidate, is_typescript=is_ts, ctx=ctx)
        if resolved:
            return ExtractedDependencyRelationship(
                source_file=source_file,
                target=resolved,
                raw_specifier=ref.raw_specifier,
                dependency_type=ref.dependency_type,
                language=ref.language,
                resolution_status="internal",
            )

    return ExtractedDependencyRelationship(
        source_file=source_file,
        target=_normalize_external_npm_pkg(clean_spec),
        raw_specifier=ref.raw_specifier,
        dependency_type=ref.dependency_type,
        language=ref.language,
        resolution_status="external",
    )


def _resolve_java_ref(
    source_file: str,
    ref: RawImportReference,
    ctx: _RepositoryIndexContext,
) -> list[ExtractedDependencyRelationship]:
    spec_base = ref.raw_specifier[:-2] if ref.is_wildcard and ref.raw_specifier.endswith(".*") else ref.raw_specifier
    pkg_rel = spec_base.replace(".", "/")

    if ref.is_wildcard:
        hits: list[str] = []
        for root in ctx.java_roots:
            dir_prefix = f"{root}/{pkg_rel}/" if root else f"{pkg_rel}/"
            for f in ctx.sorted_files:
                if f.startswith(dir_prefix) and "/" not in f[len(dir_prefix) :] and f.endswith(".java"):
                    if f != source_file:
                        hits.append(f)
        if hits:
            return [
                ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=h,
                    raw_specifier=ref.raw_specifier,
                    dependency_type=ref.dependency_type,
                    language="Java",
                    resolution_status="internal",
                )
                for h in hits
            ]
    else:
        cand_paths = [f"{pkg_rel}.java"]
        if ref.is_static and "/" in pkg_rel:
            cand_paths.append(f"{pkg_rel.rsplit('/', 1)[0]}.java")
        for root in ctx.java_roots:
            for cand in cand_paths:
                full = _normalize_rel_posix(f"{root}/{cand}" if root else cand)
                if full in ctx.all_files:
                    return [
                        ExtractedDependencyRelationship(
                            source_file=source_file,
                            target=full,
                            raw_specifier=ref.raw_specifier,
                            dependency_type=ref.dependency_type,
                            language="Java",
                            resolution_status="internal",
                        )
                    ]

    is_internal_ns = any(
        spec_base == prefix or spec_base.startswith(prefix + ".")
        for prefix in ctx.internal_java_prefixes
    )
    return [
        ExtractedDependencyRelationship(
            source_file=source_file,
            target=ref.raw_specifier,
            raw_specifier=ref.raw_specifier,
            dependency_type=ref.dependency_type,
            language="Java",
            resolution_status="unresolved" if is_internal_ns else "external",
        )
    ]


def _pick_go_package_targets(dir_posix: str, source_file: str, ctx: _RepositoryIndexContext) -> list[str]:
    files = ctx.go_files_by_dir.get(dir_posix, [])
    if not files:
        return []
    non_test = [f for f in files if not f.endswith("_test.go") and f != source_file]
    if non_test:
        return non_test
    return [f for f in files if f != source_file]


def _resolve_go_ref(
    source_file: str,
    ref: RawImportReference,
    ctx: _RepositoryIndexContext,
) -> list[ExtractedDependencyRelationship]:
    spec = ref.raw_specifier.strip()
    source_dir = posixpath.dirname(source_file)

    if spec.startswith("./") or spec.startswith("../") or spec in {".", ".."}:
        joined = posixpath.normpath(posixpath.join(source_dir, spec) if source_dir else spec)
        if joined == ".." or joined.startswith("../"):
            return [
                ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=spec,
                    raw_specifier=spec,
                    dependency_type="go_import",
                    language="Go",
                    resolution_status="unresolved",
                )
            ]
        target_dir = "" if joined == "." else joined
        targets = _pick_go_package_targets(target_dir, source_file, ctx)
        if targets:
            return [
                ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=t,
                    raw_specifier=spec,
                    dependency_type="go_import",
                    language="Go",
                    resolution_status="internal",
                )
                for t in targets
            ]
        return [
            ExtractedDependencyRelationship(
                source_file=source_file,
                target=spec,
                raw_specifier=spec,
                dependency_type="go_import",
                language="Go",
                resolution_status="unresolved",
            )
        ]

    for mod_dir, mod_path in ctx.go_modules:
        if spec == mod_path or spec.startswith(mod_path + "/"):
            sub = spec[len(mod_path) :].lstrip("/")
            pkg_dir = _normalize_rel_posix(posixpath.join(mod_dir, sub) if mod_dir and sub else (mod_dir or sub))
            pkg_dir = "" if pkg_dir == "." else pkg_dir
            targets = _pick_go_package_targets(pkg_dir, source_file, ctx)
            if targets:
                return [
                    ExtractedDependencyRelationship(
                        source_file=source_file,
                        target=t,
                        raw_specifier=spec,
                        dependency_type="go_import",
                        language="Go",
                        resolution_status="internal",
                    )
                    for t in targets
                ]
            return [
                ExtractedDependencyRelationship(
                    source_file=source_file,
                    target=spec,
                    raw_specifier=spec,
                    dependency_type="go_import",
                    language="Go",
                    resolution_status="unresolved",
                )
            ]

    return [
        ExtractedDependencyRelationship(
            source_file=source_file,
            target=spec,
            raw_specifier=spec,
            dependency_type="go_import",
            language="Go",
            resolution_status="external",
        )
    ]


def find_circular_dependencies(
    relationships: list[ExtractedDependencyRelationship],
) -> list[list[str]]:
    """Iteratively find circular dependency cycles (Tarjan SCC) without recursion limits."""
    adj: dict[str, list[str]] = defaultdict(list)
    nodes: set[str] = set()
    self_loops: set[str] = set()
    for rel in relationships:
        if rel.resolution_status != "internal":
            continue
        nodes.add(rel.source_file)
        nodes.add(rel.target)
        if rel.source_file == rel.target:
            self_loops.add(rel.source_file)
        else:
            adj[rel.source_file].append(rel.target)

    for src in adj:
        adj[src] = sorted(set(adj[src]))

    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    tarjan_stack: list[str] = []
    on_stack: set[str] = set()
    sccs: list[list[str]] = []

    for start in sorted(nodes):
        if start in indices:
            continue
        call_stack: list[tuple[str, int]] = [(start, 0)]
        indices[start] = index_counter
        lowlink[start] = index_counter
        index_counter += 1
        tarjan_stack.append(start)
        on_stack.add(start)

        while call_stack:
            v, child_idx = call_stack[-1]
            neighbors = adj.get(v, ())
            if child_idx < len(neighbors):
                call_stack[-1] = (v, child_idx + 1)
                w = neighbors[child_idx]
                if w not in indices:
                    indices[w] = index_counter
                    lowlink[w] = index_counter
                    index_counter += 1
                    tarjan_stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, 0))
                elif w in on_stack:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]
                if lowlink[v] == indices[v]:
                    comp: list[str] = []
                    while True:
                        member = tarjan_stack.pop()
                        on_stack.discard(member)
                        comp.append(member)
                        if member == v:
                            break
                    if len(comp) > 1 or v in self_loops:
                        sccs.append(sorted(comp))

    return sorted(sccs, key=lambda cycle: (len(cycle), cycle[0]))


def extract_repository_dependencies(repo_dir: Path) -> RepositoryDependencyExtractionResult:
    """Extract, resolve, and deduplicate file dependencies from an indexed repository tree."""
    root = Path(repo_dir)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Repository directory does not exist: '{repo_dir}'")

    ctx = _build_repository_context(root)
    js_parser = JavaScriptTreeSitterParser()
    ts_parser = TypeScriptTreeSitterParser()
    java_parser = JavaTreeSitterParser()
    go_parser = GoTreeSitterParser()

    files_scanned = 0
    files_parsed = 0
    files_failed = 0
    language_counts: dict[str, int] = defaultdict(int)
    dedup_map: dict[tuple[str, str, ResolutionStatus], ExtractedDependencyRelationship] = {}

    for rel_path in ctx.sorted_files:
        lang, category, _method = detect_file_language(rel_path)
        if lang not in SUPPORTED_DEPENDENCY_LANGUAGES or category != "source_code":
            continue

        files_scanned += 1
        language_counts[lang] += 1
        source_code = _read_text_file_safe(root / rel_path)
        if source_code is None:
            files_failed += 1
            continue

        if lang == "Python":
            raw_refs, parsed_ok = _extract_python_imports(source_code, rel_path)
        elif lang in {"JavaScript", "TypeScript"}:
            raw_refs, parsed_ok = _extract_js_ts_imports(
                source_code,
                language=lang,
                filename=rel_path,
                js_parser=js_parser,
                ts_parser=ts_parser,
            )
        elif lang == "Java":
            raw_refs, parsed_ok = _extract_java_imports(
                source_code,
                filename=rel_path,
                java_parser=java_parser,
            )
        elif lang == "Go":
            raw_refs, parsed_ok = _extract_go_imports(
                source_code,
                filename=rel_path,
                go_parser=go_parser,
            )
        else:  # pragma: no cover - guarded by SUPPORTED_DEPENDENCY_LANGUAGES
            continue

        if not parsed_ok:
            files_failed += 1
            continue
        files_parsed += 1

        resolved_list: list[ExtractedDependencyRelationship] = []
        for raw_ref in raw_refs:
            if lang == "Python":
                resolved_list.extend(_resolve_python_ref(rel_path, raw_ref, ctx))
            elif lang in {"JavaScript", "TypeScript"}:
                resolved_list.append(_resolve_js_ts_ref(rel_path, raw_ref, ctx))
            elif lang == "Java":
                resolved_list.extend(_resolve_java_ref(rel_path, raw_ref, ctx))
            elif lang == "Go":
                resolved_list.extend(_resolve_go_ref(rel_path, raw_ref, ctx))

        for rel in resolved_list:
            key = (rel.source_file, rel.target, rel.resolution_status)
            if key not in dedup_map:
                dedup_map[key] = rel

    relationships = sorted(
        dedup_map.values(),
        key=lambda r: (r.source_file, r.resolution_status, r.target, r.dependency_type),
    )
    circular = find_circular_dependencies(relationships)

    return RepositoryDependencyExtractionResult(
        files_scanned=files_scanned,
        files_parsed=files_parsed,
        files_failed=files_failed,
        language_counts=dict(sorted(language_counts.items())),
        relationships=relationships,
        circular_dependencies=circular,
    )

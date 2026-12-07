"""Transparent path and diff-change filtering for Refined SZZ labeling."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Any


_DOC_EXTENSIONS = frozenset({".md", ".rst", ".txt", ".adoc", ".mdx"})
_DOC_DIRS = frozenset({"docs", "doc", "documentation", "docs_src", "site"})
_DOC_FILENAMES = ("readme", "changelog", "license", "contributing", "code_of_conduct", "security")

_TEST_DIRS = frozenset({"tests", "test", "__tests__", "spec", "specs", "testing", "fixtures"})
_TEST_SUFFIXES = (
    ".test.ts",
    ".test.tsx",
    ".test.js",
    ".test.jsx",
    ".spec.ts",
    ".spec.tsx",
    ".spec.js",
    ".spec.jsx",
    "_test.py",
    "_test.go",
)

_GENERATED_DIRS = frozenset({"dist", "build", "generated", "__generated__", "coverage"})
_GENERATED_SUFFIXES = (
    ".min.js",
    ".min.css",
    ".pb2.py",
    ".pb2.pyi",
    ".lock",
    ".generated.ts",
    ".generated.py",
    "_generated.go",
)
_GENERATED_FILENAMES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "uv.lock",
        "pdm.lock",
        "pipfile.lock",
    }
)

_CI_CONFIG_DIRS = frozenset({".github", ".gitlab", ".circleci", ".vscode", ".devcontainer"})
_CI_CONFIG_FILENAMES = frozenset(
    {
        ".gitignore",
        ".gitattributes",
        ".editorconfig",
        ".flake8",
        ".prettierrc",
        ".pre-commit-config.yaml",
        ".coveragerc",
        "codecov.yml",
        ".codecov.yml",
    }
)

_COMMENT_LINE_RE = re.compile(r"^\s*(?:#|//|/\*|\*/|\*(?:\s|$)|<!--|-->)")


@dataclass(slots=True, frozen=True)
class PathFilterResult:
    file_path: str
    is_excluded: bool
    category: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_file_path(file_path: str, *, is_binary: bool = False) -> PathFilterResult:
    """Classify whether a file path should be excluded from SZZ blame tracing."""
    normalized = file_path.replace("\\", "/").strip()
    if not normalized:
        return PathFilterResult(
            file_path=file_path,
            is_excluded=True,
            category="invalid_path",
            reason="Empty or invalid file path.",
        )

    if is_binary:
        return PathFilterResult(
            file_path=normalized,
            is_excluded=True,
            category="binary_file",
            reason="Binary file diff cannot be traced with line-level git blame.",
        )

    lower = normalized.lower()
    parts = [p for p in lower.split("/") if p]
    name = parts[-1] if parts else lower
    parent_dirs = set(parts[:-1])

    if parent_dirs & _DOC_DIRS or Path(name).suffix in _DOC_EXTENSIONS or name.startswith(_DOC_FILENAMES):
        return PathFilterResult(
            file_path=normalized,
            is_excluded=True,
            category="documentation",
            reason="Documentation-only path excluded from production bug-inducing blame.",
        )

    if (
        parent_dirs & _TEST_DIRS
        or name.startswith("test_")
        or name == "conftest.py"
        or name.endswith(_TEST_SUFFIXES)
    ):
        return PathFilterResult(
            file_path=normalized,
            is_excluded=True,
            category="test_code",
            reason="Test-only file excluded from production defect introduction tracing.",
        )

    if (
        parent_dirs & _GENERATED_DIRS
        or name in _GENERATED_FILENAMES
        or name.endswith(_GENERATED_SUFFIXES)
    ):
        return PathFilterResult(
            file_path=normalized,
            is_excluded=True,
            category="generated_or_lockfile",
            reason="Generated artifact or dependency lockfile excluded from manual defect blame.",
        )

    if parent_dirs & _CI_CONFIG_DIRS or name in _CI_CONFIG_FILENAMES:
        return PathFilterResult(
            file_path=normalized,
            is_excluded=True,
            category="non_production_config",
            reason="CI/editor/lint configuration file excluded from runtime production blame.",
        )

    return PathFilterResult(
        file_path=normalized,
        is_excluded=False,
        category="production_code",
        reason="Production source file eligible for SZZ diff and blame analysis.",
    )


def is_non_production_path(file_path: str) -> bool:
    """Return True if path is reliably documentation, test, generated, or CI config."""
    return classify_file_path(file_path).is_excluded


def _normalize_for_formatting_check(text: str) -> str:
    # Normalize whitespace, trailing commas, and quote styles used by Black/Ruff/Prettier.
    compact = re.sub(r"\s+", "", text)
    compact = compact.replace('"', "'").replace(",", "")
    return compact


def inspect_hunk_change_nature(raw_diff_text: str, ws_ignored_diff_text: str) -> tuple[bool, str]:
    """Determine if a diff contains substantive code changes or cosmetic-only edits.

    Returns ``(is_cosmetic_only, category_reason)`` where ``category_reason`` is one of:
    - ``substantive_code_change``
    - ``whitespace_only``
    - ``comment_only``
    - ``formatting_only``
    - ``empty_diff``
    """
    raw_changed = [
        ln
        for ln in raw_diff_text.splitlines()
        if (ln.startswith("+") or ln.startswith("-"))
        and not ln.startswith("+++")
        and not ln.startswith("---")
    ]
    if not raw_changed:
        return True, "empty_diff"

    ws_removed: list[str] = []
    ws_added: list[str] = []
    for ln in ws_ignored_diff_text.splitlines():
        if ln.startswith("---") or ln.startswith("+++"):
            continue
        if ln.startswith("-"):
            ws_removed.append(ln[1:])
        elif ln.startswith("+"):
            ws_added.append(ln[1:])

    if not ws_removed and not ws_added:
        return True, "whitespace_only"

    all_nonempty_changed = [s for s in (ws_removed + ws_added) if s.strip()]
    if all_nonempty_changed and all(_COMMENT_LINE_RE.match(s) for s in all_nonempty_changed):
        return True, "comment_only"

    if ws_removed and ws_added:
        norm_old = _normalize_for_formatting_check("".join(ws_removed))
        norm_new = _normalize_for_formatting_check("".join(ws_added))
        if norm_old == norm_new:
            return True, "formatting_only"

    return False, "substantive_code_change"

"""Pre-commit parent-version Python AST complexity extraction."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
from typing import Any

from ml.datasets.git_extractor import ExtractedCommitRecord

_PYTHON_EXTENSIONS = frozenset({".py", ".pyi"})
_NESTING_NODE_TYPES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
    ast.ExceptHandler,
    ast.FunctionDef,
    ast.AsyncFunctionDef,
    ast.ClassDef,
)
# Python 3.10+ structural pattern matching node if available
if hasattr(ast, "Match"):
    _NESTING_NODE_TYPES = _NESTING_NODE_TYPES + (ast.Match,)  # type: ignore[assignment]


@dataclass(slots=True, frozen=True)
class PythonFileAstMetrics:
    function_count: int
    class_count: int
    max_nesting_depth: int
    function_lengths: list[int]
    conditional_count: int
    loop_count: int
    exception_handling_count: int
    import_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_python_ast_metrics(source_code: str) -> PythonFileAstMetrics | None:
    """Parse Python source text into structural AST complexity counts."""
    try:
        tree = ast.parse(source_code)
    except (SyntaxError, ValueError, TypeError):
        return None

    function_count = 0
    class_count = 0
    function_lengths: list[int] = []
    conditional_count = 0
    loop_count = 0
    exception_count = 0
    import_count = 0

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_count += 1
            start_l = getattr(node, "lineno", None)
            end_l = getattr(node, "end_lineno", None)
            if isinstance(start_l, int) and isinstance(end_l, int) and end_l >= start_l:
                function_lengths.append(end_l - start_l + 1)
        elif isinstance(node, ast.ClassDef):
            class_count += 1
        elif isinstance(node, (ast.If, ast.IfExp)):
            conditional_count += 1
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            loop_count += 1
        elif isinstance(node, (ast.Try, ast.ExceptHandler, ast.Raise)):
            exception_count += 1
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            import_count += 1

    def _max_depth(node: ast.AST, current_depth: int) -> int:
        next_depth = (
            current_depth + 1
            if isinstance(node, _NESTING_NODE_TYPES)
            else current_depth
        )
        best = next_depth
        for child in ast.iter_child_nodes(node):
            child_depth = _max_depth(child, next_depth)
            if child_depth > best:
                best = child_depth
        return best

    max_nesting_depth = _max_depth(tree, 0)

    return PythonFileAstMetrics(
        function_count=function_count,
        class_count=class_count,
        max_nesting_depth=max_nesting_depth,
        function_lengths=function_lengths,
        conditional_count=conditional_count,
        loop_count=loop_count,
        exception_handling_count=exception_count,
        import_count=import_count,
    )


class GitBlobReader:
    """Fast persistent ``git cat-file --batch`` blob reader scoped to a repository."""

    def __init__(self, repo_dir: Path) -> None:
        self.repo_dir = repo_dir
        self._proc: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> GitBlobReader:
        self._proc = subprocess.Popen(
            ["git", "cat-file", "--batch"],
            cwd=str(self.repo_dir),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return self

    def __exit__(self, *_args: object) -> None:
        if self._proc is not None:
            if self._proc.stdin:
                self._proc.stdin.close()
            if self._proc.stdout:
                self._proc.stdout.close()
            if self._proc.stderr:
                self._proc.stderr.close()
            self._proc.wait(timeout=5)
            self._proc = None

    def read_blob_text(self, tree_ish_sha: str, file_path: str) -> str | None:
        """Read UTF-8 text of ``tree_ish_sha:file_path``; return None if missing or binary."""
        if not tree_ish_sha or not file_path:
            return None
        spec = f"{tree_ish_sha}:{file_path}\n".encode("utf-8")
        if self._proc is None or self._proc.stdin is None or self._proc.stdout is None:
            with GitBlobReader(self.repo_dir) as reader:
                return reader.read_blob_text(tree_ish_sha, file_path)

        self._proc.stdin.write(spec)
        self._proc.stdin.flush()
        header_line = self._proc.stdout.readline()
        if not header_line:
            return None
        header = header_line.decode("utf-8", errors="replace").strip()
        if header.endswith(" missing") or " missing" in header:
            return None
        parts = header.split()
        if len(parts) < 3:
            return None
        obj_type = parts[1]
        try:
            size = int(parts[2])
        except ValueError:
            return None

        payload = self._proc.stdout.read(size)
        # Consume trailing newline emitted by cat-file --batch
        self._proc.stdout.read(1)
        if obj_type != "blob":
            return None
        if b"\x00" in payload[:8192]:
            return None
        return payload.decode("utf-8", errors="replace")


def extract_precommit_ast_features(
    commit: ExtractedCommitRecord,
    *,
    blob_reader: GitBlobReader | None,
) -> dict[str, Any]:
    """Compute pre-commit Python AST complexity from parent_shas[0] versions.

    New files without a parent version and non-Python files are never fabricated
    with dummy 0 AST scores; when no eligible pre-commit Python file exists, all
    complexity metrics remain ``None``.
    """
    parent_sha = commit.parent_shas[0] if commit.parent_shas else None
    py_analyzed = 0
    unsupported_or_new = 0
    parse_errors = 0

    fn_counts: list[int] = []
    cls_counts: list[int] = []
    max_depths: list[int] = []
    all_fn_lengths: list[int] = []
    cond_counts: list[int] = []
    loop_counts: list[int] = []
    exc_counts: list[int] = []
    imp_counts: list[int] = []

    for cf in commit.changed_files:
        norm_path = (cf.path or "").replace("\\", "/").strip()
        prev_path = (
            cf.previous_path.replace("\\", "/").strip()
            if cf.previous_path
            else None
        )
        target_path = prev_path if (cf.status == "renamed" and prev_path) else norm_path
        ext = Path(target_path).suffix.lower() if target_path else ""

        if (
            parent_sha is None
            or cf.status == "added"
            or cf.is_binary
            or ext not in _PYTHON_EXTENSIONS
            or blob_reader is None
        ):
            unsupported_or_new += 1
            continue

        source = blob_reader.read_blob_text(parent_sha, target_path)
        if source is None:
            unsupported_or_new += 1
            continue

        metrics = compute_python_ast_metrics(source)
        if metrics is None:
            parse_errors += 1
            continue

        py_analyzed += 1
        fn_counts.append(metrics.function_count)
        cls_counts.append(metrics.class_count)
        max_depths.append(metrics.max_nesting_depth)
        all_fn_lengths.extend(metrics.function_lengths)
        cond_counts.append(metrics.conditional_count)
        loop_counts.append(metrics.loop_count)
        exc_counts.append(metrics.exception_handling_count)
        imp_counts.append(metrics.import_count)

    if py_analyzed == 0:
        return {
            "ast_py_files_analyzed": 0,
            "ast_unsupported_or_new_files": unsupported_or_new,
            "ast_parse_errors": parse_errors,
            "ast_function_count_sum": None,
            "ast_class_count_sum": None,
            "ast_max_nesting_depth_max": None,
            "ast_avg_function_length_mean": None,
            "ast_max_function_length_max": None,
            "ast_conditional_count_sum": None,
            "ast_loop_count_sum": None,
            "ast_exception_handling_count_sum": None,
            "ast_import_count_sum": None,
        }

    return {
        "ast_py_files_analyzed": py_analyzed,
        "ast_unsupported_or_new_files": unsupported_or_new,
        "ast_parse_errors": parse_errors,
        "ast_function_count_sum": sum(fn_counts),
        "ast_class_count_sum": sum(cls_counts),
        "ast_max_nesting_depth_max": max(max_depths),
        "ast_avg_function_length_mean": (
            round(sum(all_fn_lengths) / len(all_fn_lengths), 6)
            if all_fn_lengths
            else None
        ),
        "ast_max_function_length_max": max(all_fn_lengths) if all_fn_lengths else None,
        "ast_conditional_count_sum": sum(cond_counts),
        "ast_loop_count_sum": sum(loop_counts),
        "ast_exception_handling_count_sum": sum(exc_counts),
        "ast_import_count_sum": sum(imp_counts),
    }

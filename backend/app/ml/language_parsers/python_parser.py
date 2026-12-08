"""Python AST structural parser built on Python's standard library ``ast``."""

from __future__ import annotations

import ast

from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    empty_unavailable_metrics,
)

_NESTING_NODES = (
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
if hasattr(ast, "Match"):
    _NESTING_NODES = _NESTING_NODES + (ast.Match,)  # type: ignore[assignment]


class PythonStructuralParser:
    """Modular parser for Python source files using ``ast.parse``."""

    supported_languages: tuple[str, ...] = ("Python",)
    parser_name: str = "python_stdlib_ast"

    def is_available(self) -> bool:
        return True

    def parse(
        self,
        source_code: str,
        *,
        language: str = "Python",
        filename: str = "module.py",
    ) -> FileStructuralMetrics:
        if "\x00" in source_code:
            return empty_unavailable_metrics(
                language=language,
                status="parse_error",
                parser_name=self.parser_name,
                error_detail="Null bytes encountered in source file.",
            )
        try:
            tree = ast.parse(source_code, filename=filename or "module.py")
        except (SyntaxError, ValueError, TypeError) as exc:
            return empty_unavailable_metrics(
                language=language,
                status="parse_error",
                parser_name=self.parser_name,
                error_detail=f"{type(exc).__name__}: {exc}",
            )

        function_count = 0
        class_count = 0
        function_lengths: list[int] = []
        conditional_count = 0
        loop_count = 0
        exception_count = 0
        import_count = 0
        return_count = 0
        decision_points = 0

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
                decision_points += 1
            elif hasattr(ast, "Match") and isinstance(node, ast.Match):  # type: ignore[arg-type]
                conditional_count += 1
                decision_points += max(1, len(getattr(node, "cases", [])))
            elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
                loop_count += 1
                decision_points += 1
            elif isinstance(node, (ast.Try, ast.ExceptHandler, ast.Raise)):
                exception_count += 1
                if isinstance(node, ast.ExceptHandler):
                    decision_points += 1
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                import_count += 1
            elif isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom)):
                return_count += 1
            elif isinstance(node, ast.BoolOp):
                decision_points += max(0, len(node.values) - 1)
            elif isinstance(node, ast.comprehension):
                decision_points += len(node.ifs)

        def _max_depth(node: ast.AST, depth: int) -> int:
            next_d = depth + 1 if isinstance(node, _NESTING_NODES) else depth
            best = next_d
            for child in ast.iter_child_nodes(node):
                d = _max_depth(child, next_d)
                if d > best:
                    best = d
            return best

        loc = sum(1 for ln in source_code.splitlines() if ln.strip())
        return FileStructuralMetrics(
            language=language,
            status="parsed",
            parser_name=self.parser_name,
            loc=loc,
            function_count=function_count,
            class_count=class_count,
            max_nesting_depth=_max_depth(tree, 0),
            function_lengths=function_lengths,
            conditional_count=conditional_count,
            loop_count=loop_count,
            exception_handling_count=exception_count,
            import_count=import_count,
            return_count=return_count,
            cyclomatic_complexity=1 + decision_points,
            error_detail=None,
        )

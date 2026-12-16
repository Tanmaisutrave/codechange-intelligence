"""Thread-safe tree-sitter parser base helper with bounds, syntax error checks, and fallback."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import threading
import time
from typing import Callable, Iterable, Literal

from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    empty_unavailable_metrics,
)

logger = logging.getLogger("codechange.parsers")


@dataclass(slots=True, frozen=True)
class TreeSitterNodeConfig:
    function_types: frozenset[str]
    class_types: frozenset[str]
    nesting_types: frozenset[str]
    conditional_types: frozenset[str]
    case_decision_types: frozenset[str]
    loop_types: frozenset[str]
    exception_types: frozenset[str]
    exception_decision_types: frozenset[str]
    import_types: frozenset[str]
    return_types: frozenset[str]
    boolean_operators: frozenset[str] = frozenset({"&&", "||"})
    logical_node_types: frozenset[str] = frozenset({"binary_expression"})


class BaseTreeSitterParser:
    """Base adapter for thread-safe tree-sitter structural extraction without runtime installs."""

    supported_languages: tuple[str, ...] = ()
    parser_name: str = "tree_sitter_base"
    node_config: TreeSitterNodeConfig

    def __init__(
        self,
        *,
        language_loader: Callable[[], object] | None = None,
        timeout_seconds: float = 3.0,
        max_code_bytes: int = 2 * 1024 * 1024,
        max_ast_nodes: int = 250_000,
    ) -> None:
        self._language_loader = language_loader
        self.timeout_seconds = max(0.05, float(timeout_seconds))
        self.max_code_bytes = int(max_code_bytes)
        self.max_ast_nodes = int(max_ast_nodes)
        self._tls = threading.local()

    def _dialect_for_filename(self, filename: str) -> str:
        _ = filename
        return "default"

    def _build_language_obj(self) -> object | None:
        raise NotImplementedError

    def _build_language_obj_for_dialect(self, dialect: str) -> object | None:
        _ = dialect
        return self._build_language_obj()

    def _get_thread_parser(self, *, filename: str = "") -> object | None:
        dialect = self._dialect_for_filename(filename)
        cached_map: dict[str, object] | None = getattr(self._tls, "parsers", None)
        if cached_map is not None and dialect in cached_map:
            return cached_map[dialect]
        try:
            from tree_sitter import Language, Parser  # type: ignore[import-not-found]
        except ImportError as exc:
            logger.warning("tree-sitter runtime import failed for %s: %s", self.parser_name, exc)
            return None

        raw_lang = (
            self._language_loader()
            if self._language_loader
            else self._build_language_obj_for_dialect(dialect)
        )
        if raw_lang is None:
            return None
        lang_obj = raw_lang if isinstance(raw_lang, Language) else Language(raw_lang)
        parser = Parser(lang_obj)
        if cached_map is None:
            cached_map = {}
            self._tls.parsers = cached_map
        cached_map[dialect] = parser
        return parser

    def is_available(self) -> bool:
        try:
            return self._get_thread_parser() is not None
        except Exception as exc:
            logger.warning("Parser availability check failed for %s: %s", self.parser_name, exc)
            return False

    def parse_syntax_tree(
        self,
        source_code: str,
        *,
        language: str,
        filename: str = "",
        allow_error_recovery: bool = False,
    ) -> tuple[object | None, bytes | None, Literal["parsed", "parse_error", "parser_unavailable"], str | None]:
        """Parse source text into a validated Tree-sitter syntax tree without duplicating setup."""
        parser = None
        try:
            parser = self._get_thread_parser(filename=filename)
        except Exception as exc:
            logger.warning("Tree-sitter initialization error in %s: %s", self.parser_name, exc)
            return (
                None,
                None,
                "parser_unavailable",
                f"Tree-sitter initialization error: {type(exc).__name__}",
            )

        if parser is None:
            return (
                None,
                None,
                "parser_unavailable",
                f"Tree-sitter grammar runtime unavailable for {language}.",
            )

        if "\x00" in source_code:
            return (None, None, "parse_error", "Null bytes encountered in source file.")

        code_bytes = source_code.encode("utf-8", errors="replace")
        if len(code_bytes) > self.max_code_bytes:
            return (
                None,
                None,
                "parse_error",
                f"Source exceeds max_code_bytes limit ({self.max_code_bytes} bytes).",
            )

        try:
            tree = parser.parse(code_bytes)
        except Exception as exc:
            return (None, None, "parse_error", f"{type(exc).__name__}: {exc}")

        root = tree.root_node
        if not allow_error_recovery and getattr(root, "has_error", False):
            return (
                None,
                None,
                "parse_error",
                f"Syntax errors detected by {self.parser_name}.",
            )
        return (tree, code_bytes, "parsed", None)

    def parse(
        self,
        source_code: str,
        *,
        language: str,
        filename: str = "",
    ) -> FileStructuralMetrics:
        tree, code_bytes, status, error_detail = self.parse_syntax_tree(
            source_code,
            language=language,
            filename=filename,
        )
        if tree is None or code_bytes is None or status != "parsed":
            return empty_unavailable_metrics(
                language=language,
                status="parser_unavailable" if status == "parser_unavailable" else "parse_error",
                parser_name=self.parser_name,
                error_detail=error_detail,
            )

        started = time.monotonic()
        root = tree.root_node

        cfg = self.node_config
        function_count = 0
        class_count = 0
        function_lengths: list[int] = []
        conditional_count = 0
        loop_count = 0
        exception_count = 0
        import_count = 0
        return_count = 0
        decision_points = 0
        max_depth = 0
        visited = 0

        # Iterative DFS avoids RecursionError on deeply nested code
        stack: list[tuple[object, int]] = [(root, 0)]
        while stack:
            if (visited & 1023) == 0 and (time.monotonic() - started) > self.timeout_seconds:
                return empty_unavailable_metrics(
                    language=language,
                    status="parse_error",
                    parser_name=self.parser_name,
                    error_detail=f"Parser traversal timed out after {self.timeout_seconds:.2f}s.",
                )
            visited += 1
            if visited > self.max_ast_nodes:
                return empty_unavailable_metrics(
                    language=language,
                    status="parse_error",
                    parser_name=self.parser_name,
                    error_detail=f"AST exceeded max node limit ({self.max_ast_nodes}).",
                )

            node, depth = stack.pop()
            ntype = getattr(node, "type", "")
            if ntype == "ERROR" or getattr(node, "is_missing", False):
                return empty_unavailable_metrics(
                    language=language,
                    status="parse_error",
                    parser_name=self.parser_name,
                    error_detail=f"Syntax error node '{ntype}' detected by {self.parser_name}.",
                )

            is_named = bool(getattr(node, "is_named", True))
            next_depth = depth + 1 if (is_named and ntype in cfg.nesting_types) else depth
            if next_depth > max_depth:
                max_depth = next_depth

            if is_named:
                if ntype in cfg.function_types:
                    function_count += 1
                    sp = getattr(node, "start_point", (0, 0))
                    ep = getattr(node, "end_point", (0, 0))
                    function_lengths.append(max(1, int(ep[0]) - int(sp[0]) + 1))
                elif ntype in cfg.class_types:
                    class_count += 1
                elif ntype in cfg.conditional_types:
                    conditional_count += 1
                    if ntype not in {
                        "switch_statement",
                        "switch_expression",
                        "expression_switch_statement",
                        "type_switch_statement",
                        "select_statement",
                    }:
                        decision_points += 1
                elif ntype in cfg.case_decision_types:
                    decision_points += 1
                elif ntype in cfg.loop_types:
                    loop_count += 1
                    decision_points += 1
                elif ntype in cfg.exception_types:
                    exception_count += 1
                    if ntype in cfg.exception_decision_types:
                        decision_points += 1
                elif ntype in cfg.import_types:
                    import_count += 1
                elif ntype in cfg.return_types:
                    return_count += 1

                if ntype in cfg.logical_node_types:
                    op_node = node.child_by_field_name("operator") if hasattr(node, "child_by_field_name") else None
                    if op_node is not None:
                        op_bytes = code_bytes[op_node.start_byte : op_node.end_byte]
                        if op_bytes.decode("utf-8", errors="ignore") in cfg.boolean_operators:
                            decision_points += 1

            children: Iterable[object] = getattr(node, "children", ()) or ()
            for ch in children:
                stack.append((ch, next_depth))

        loc = sum(1 for ln in source_code.splitlines() if ln.strip())
        return FileStructuralMetrics(
            language=language,
            status="parsed",
            parser_name=self.parser_name,
            loc=loc,
            function_count=function_count,
            class_count=class_count,
            max_nesting_depth=max_depth,
            function_lengths=function_lengths,
            conditional_count=conditional_count,
            loop_count=loop_count,
            exception_handling_count=exception_count,
            import_count=import_count,
            return_count=return_count,
            cyclomatic_complexity=1 + decision_points,
            error_detail=None,
        )

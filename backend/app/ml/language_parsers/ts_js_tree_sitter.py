"""Pure-Python tree-sitter fallback structural AST parsers for JavaScript and TypeScript."""

from __future__ import annotations

import logging

from app.ml.language_parsers.base import FileStructuralMetrics
from app.ml.language_parsers.tree_sitter_base import (
    BaseTreeSitterParser,
    TreeSitterNodeConfig,
)

logger = logging.getLogger("codechange.parsers")

_JS_TS_CONFIG = TreeSitterNodeConfig(
    function_types=frozenset(
        {
            "function_declaration",
            "function_expression",
            "arrow_function",
            "method_definition",
            "generator_function_declaration",
            "generator_function",
        }
    ),
    class_types=frozenset({"class_declaration", "class", "abstract_class_declaration"}),
    nesting_types=frozenset(
        {
            "function_declaration",
            "function_expression",
            "arrow_function",
            "method_definition",
            "generator_function_declaration",
            "generator_function",
            "class_declaration",
            "class",
            "abstract_class_declaration",
            "if_statement",
            "switch_statement",
            "for_statement",
            "for_in_statement",
            "while_statement",
            "do_statement",
            "try_statement",
            "catch_clause",
        }
    ),
    conditional_types=frozenset(
        {"if_statement", "ternary_expression", "switch_statement"}
    ),
    case_decision_types=frozenset({"switch_case"}),
    loop_types=frozenset(
        {"for_statement", "for_in_statement", "while_statement", "do_statement"}
    ),
    exception_types=frozenset({"try_statement", "catch_clause", "throw_statement"}),
    exception_decision_types=frozenset({"catch_clause"}),
    import_types=frozenset({"import_statement"}),
    return_types=frozenset({"return_statement", "yield_expression"}),
    boolean_operators=frozenset({"&&", "||", "??"}),
    logical_node_types=frozenset({"binary_expression"}),
)


class JavaScriptTreeSitterParser(BaseTreeSitterParser):
    """Modular pure-Python JavaScript/JSX parser using pinned tree-sitter-javascript."""

    supported_languages: tuple[str, ...] = ("JavaScript",)
    parser_name: str = "tree_sitter_javascript"
    node_config = _JS_TS_CONFIG

    def _build_language_obj(self) -> object | None:
        try:
            import tree_sitter_javascript  # type: ignore[import-not-found]
        except ImportError as exc:
            logger.warning("tree-sitter-javascript grammar unavailable: %s", exc)
            return None
        return tree_sitter_javascript.language()

    def parse(
        self,
        source_code: str,
        *,
        language: str = "JavaScript",
        filename: str = "module.js",
    ) -> FileStructuralMetrics:
        return super().parse(source_code, language=language, filename=filename)


class TypeScriptTreeSitterParser(BaseTreeSitterParser):
    """Modular pure-Python TypeScript/TSX parser using pinned tree-sitter-typescript."""

    supported_languages: tuple[str, ...] = ("TypeScript",)
    parser_name: str = "tree_sitter_typescript"
    node_config = _JS_TS_CONFIG

    def _dialect_for_filename(self, filename: str) -> str:
        lower = (filename or "").strip().lower()
        return "tsx" if lower.endswith(".tsx") else "ts"

    def _build_language_obj(self) -> object | None:
        return self._build_language_obj_for_dialect("ts")

    def _build_language_obj_for_dialect(self, dialect: str) -> object | None:
        try:
            import tree_sitter_typescript  # type: ignore[import-not-found]
        except ImportError as exc:
            logger.warning("tree-sitter-typescript grammar unavailable: %s", exc)
            return None
        if dialect == "tsx":
            return tree_sitter_typescript.language_tsx()
        return tree_sitter_typescript.language_typescript()

    def parse(
        self,
        source_code: str,
        *,
        language: str = "TypeScript",
        filename: str = "module.ts",
    ) -> FileStructuralMetrics:
        return super().parse(source_code, language=language, filename=filename)

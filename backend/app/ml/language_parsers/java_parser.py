"""Java structural AST parser backed by tree-sitter-java."""

from __future__ import annotations

from app.ml.language_parsers.base import FileStructuralMetrics
from app.ml.language_parsers.tree_sitter_base import (
    BaseTreeSitterParser,
    TreeSitterNodeConfig,
)

_JAVA_CONFIG = TreeSitterNodeConfig(
    function_types=frozenset(
        {"method_declaration", "constructor_declaration", "compact_constructor_declaration"}
    ),
    class_types=frozenset(
        {"class_declaration", "interface_declaration", "enum_declaration", "record_declaration"}
    ),
    nesting_types=frozenset(
        {
            "class_declaration",
            "interface_declaration",
            "enum_declaration",
            "record_declaration",
            "method_declaration",
            "constructor_declaration",
            "compact_constructor_declaration",
            "if_statement",
            "for_statement",
            "enhanced_for_statement",
            "while_statement",
            "do_statement",
            "switch_expression",
            "try_statement",
            "try_with_resources_statement",
            "catch_clause",
        }
    ),
    conditional_types=frozenset(
        {"if_statement", "ternary_expression", "switch_expression"}
    ),
    case_decision_types=frozenset({"switch_block_statement_group", "switch_rule"}),
    loop_types=frozenset(
        {"for_statement", "enhanced_for_statement", "while_statement", "do_statement"}
    ),
    exception_types=frozenset(
        {"try_statement", "try_with_resources_statement", "catch_clause", "throw_statement"}
    ),
    exception_decision_types=frozenset({"catch_clause"}),
    import_types=frozenset({"import_declaration"}),
    return_types=frozenset({"return_statement"}),
    logical_node_types=frozenset({"binary_expression"}),
)


class JavaTreeSitterParser(BaseTreeSitterParser):
    """Modular Java parser using pinned tree-sitter-java grammar."""

    supported_languages: tuple[str, ...] = ("Java",)
    parser_name: str = "tree_sitter_java"
    node_config = _JAVA_CONFIG

    def _build_language_obj(self) -> object | None:
        try:
            import tree_sitter_java  # type: ignore[import-not-found]
        except ImportError:
            return None
        return tree_sitter_java.language()

    def parse(
        self,
        source_code: str,
        *,
        language: str = "Java",
        filename: str = "Main.java",
    ) -> FileStructuralMetrics:
        return super().parse(source_code, language=language, filename=filename)

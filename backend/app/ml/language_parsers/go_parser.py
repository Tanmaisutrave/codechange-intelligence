"""Go structural AST parser backed by tree-sitter-go."""

from __future__ import annotations

from app.ml.language_parsers.base import FileStructuralMetrics
from app.ml.language_parsers.tree_sitter_base import (
    BaseTreeSitterParser,
    TreeSitterNodeConfig,
)

# Go does not have try/catch exceptions; defer/panic are distinct from Java/Python exception blocks.
# Note that struct/interface type specs serve as Go's closest equivalent to type/class definitions.
_GO_CONFIG = TreeSitterNodeConfig(
    function_types=frozenset(
        {"function_declaration", "method_declaration", "func_literal"}
    ),
    class_types=frozenset({"struct_type", "interface_type"}),
    nesting_types=frozenset(
        {
            "function_declaration",
            "method_declaration",
            "func_literal",
            "if_statement",
            "for_statement",
            "expression_switch_statement",
            "type_switch_statement",
            "select_statement",
        }
    ),
    conditional_types=frozenset(
        {
            "if_statement",
            "expression_switch_statement",
            "type_switch_statement",
            "select_statement",
        }
    ),
    case_decision_types=frozenset(
        {"expression_case", "type_case", "communication_case"}
    ),
    loop_types=frozenset({"for_statement"}),
    exception_types=frozenset(),
    exception_decision_types=frozenset(),
    import_types=frozenset({"import_spec"}),
    return_types=frozenset({"return_statement"}),
    logical_node_types=frozenset({"binary_expression"}),
)


class GoTreeSitterParser(BaseTreeSitterParser):
    """Modular Go parser using pinned tree-sitter-go grammar."""

    supported_languages: tuple[str, ...] = ("Go",)
    parser_name: str = "tree_sitter_go"
    node_config = _GO_CONFIG

    def _build_language_obj(self) -> object | None:
        try:
            import tree_sitter_go  # type: ignore[import-not-found]
        except ImportError:
            return None
        return tree_sitter_go.language()

    def parse(
        self,
        source_code: str,
        *,
        language: str = "Go",
        filename: str = "main.go",
    ) -> FileStructuralMetrics:
        return super().parse(source_code, language=language, filename=filename)

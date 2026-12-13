"""Modular cross-language structural AST parsers for Phase 8.12."""

from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    LanguageParser,
    ParseStatus,
    empty_unavailable_metrics,
)
from app.ml.language_parsers.go_parser import GoTreeSitterParser
from app.ml.language_parsers.java_go_parsers import (
    GoStructuralParser,
    JavaStructuralParser,
)
from app.ml.language_parsers.java_parser import JavaTreeSitterParser
from app.ml.language_parsers.python_parser import PythonStructuralParser
from app.ml.language_parsers.registry import STRUCTURAL_METRIC_FIELDS, ParserRegistry
from app.ml.language_parsers.tree_sitter_base import (
    BaseTreeSitterParser,
    TreeSitterNodeConfig,
)
from app.ml.language_parsers.ts_js_parser import TypeScriptJavaScriptParser
from app.ml.language_parsers.ts_js_tree_sitter import (
    JavaScriptTreeSitterParser,
    TypeScriptTreeSitterParser,
)

__all__ = [
    "BaseTreeSitterParser",
    "FileStructuralMetrics",
    "GoStructuralParser",
    "GoTreeSitterParser",
    "JavaStructuralParser",
    "JavaScriptTreeSitterParser",
    "JavaTreeSitterParser",
    "LanguageParser",
    "ParseStatus",
    "ParserRegistry",
    "PythonStructuralParser",
    "STRUCTURAL_METRIC_FIELDS",
    "TreeSitterNodeConfig",
    "TypeScriptJavaScriptParser",
    "TypeScriptTreeSitterParser",
    "empty_unavailable_metrics",
]

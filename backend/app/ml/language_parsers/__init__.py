"""Modular cross-language structural AST parsers for Phase 8.12."""

from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    LanguageParser,
    ParseStatus,
    empty_unavailable_metrics,
)
from app.ml.language_parsers.java_go_parsers import (
    GoStructuralParser,
    JavaStructuralParser,
)
from app.ml.language_parsers.python_parser import PythonStructuralParser
from app.ml.language_parsers.registry import STRUCTURAL_METRIC_FIELDS, ParserRegistry
from app.ml.language_parsers.ts_js_parser import TypeScriptJavaScriptParser

__all__ = [
    "FileStructuralMetrics",
    "GoStructuralParser",
    "JavaStructuralParser",
    "LanguageParser",
    "ParseStatus",
    "ParserRegistry",
    "PythonStructuralParser",
    "STRUCTURAL_METRIC_FIELDS",
    "TypeScriptJavaScriptParser",
    "empty_unavailable_metrics",
]

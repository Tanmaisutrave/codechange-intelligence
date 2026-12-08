"""Java and Go structural parser exports backed by tree-sitter adapters."""

from __future__ import annotations

from app.ml.language_parsers.go_parser import GoTreeSitterParser as GoStructuralParser
from app.ml.language_parsers.java_parser import (
    JavaTreeSitterParser as JavaStructuralParser,
)

__all__ = ["GoStructuralParser", "JavaStructuralParser"]

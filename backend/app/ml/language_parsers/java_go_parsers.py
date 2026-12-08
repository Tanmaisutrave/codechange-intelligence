"""Modular Java and Go structural parser availability adapters."""

from __future__ import annotations

import importlib.util
import shutil

from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    empty_unavailable_metrics,
)


class JavaStructuralParser:
    """Java structural adapter probing optional runtime libraries (javalang / tree-sitter-java)."""

    supported_languages: tuple[str, ...] = ("Java",)
    parser_name: str = "java_optional_adapter"

    def is_available(self) -> bool:
        return (
            importlib.util.find_spec("javalang") is not None
            or importlib.util.find_spec("tree_sitter_java") is not None
        )

    def parse(
        self,
        source_code: str,
        *,
        language: str = "Java",
        filename: str = "Main.java",
    ) -> FileStructuralMetrics:
        _ = source_code, filename
        return empty_unavailable_metrics(
            language=language,
            status="parser_unavailable",
            parser_name=self.parser_name,
            error_detail="No Java AST runtime (javalang / tree-sitter-java) installed in backend environment.",
        )


class GoStructuralParser:
    """Go structural adapter probing optional runtime toolchain (go/parser or tree-sitter-go)."""

    supported_languages: tuple[str, ...] = ("Go",)
    parser_name: str = "go_optional_adapter"

    def is_available(self) -> bool:
        return (
            importlib.util.find_spec("tree_sitter_go") is not None
            or shutil.which("go") is not None
        )

    def parse(
        self,
        source_code: str,
        *,
        language: str = "Go",
        filename: str = "main.go",
    ) -> FileStructuralMetrics:
        _ = source_code, filename
        return empty_unavailable_metrics(
            language=language,
            status="parser_unavailable",
            parser_name=self.parser_name,
            error_detail="No Go AST runtime (go / tree-sitter-go) installed in backend environment.",
        )

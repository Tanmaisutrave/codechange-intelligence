"""Common structural parser interfaces and output schema."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal, Protocol

ParseStatus = Literal["parsed", "parse_error", "parser_unavailable", "unsupported"]


@dataclass(slots=True, frozen=True)
class FileStructuralMetrics:
    """Common cross-language structural measurements for a single file blob.

    When ``status != "parsed"``, all complexity measurements remain ``None`` rather than
    fabricating zero complexity.
    """

    language: str
    status: ParseStatus
    parser_name: str
    loc: int | None
    function_count: int | None
    class_count: int | None
    max_nesting_depth: int | None
    function_lengths: list[int] | None
    conditional_count: int | None
    loop_count: int | None
    exception_handling_count: int | None
    import_count: int | None
    return_count: int | None
    cyclomatic_complexity: int | None
    error_detail: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def empty_unavailable_metrics(
    *,
    language: str,
    status: Literal["parse_error", "parser_unavailable", "unsupported"],
    parser_name: str,
    error_detail: str | None = None,
) -> FileStructuralMetrics:
    return FileStructuralMetrics(
        language=language,
        status=status,
        parser_name=parser_name,
        loc=None,
        function_count=None,
        class_count=None,
        max_nesting_depth=None,
        function_lengths=None,
        conditional_count=None,
        loop_count=None,
        exception_handling_count=None,
        import_count=None,
        return_count=None,
        cyclomatic_complexity=None,
        error_detail=error_detail,
    )


class LanguageParser(Protocol):
    supported_languages: tuple[str, ...]
    parser_name: str

    def is_available(self) -> bool: ...

    def parse(
        self,
        source_code: str,
        *,
        language: str,
        filename: str = "",
    ) -> FileStructuralMetrics: ...

"""Unified parser registry and commit-level cross-language structural feature extraction."""

from __future__ import annotations

import logging
from typing import Any

from app.ml.language_detection import analyze_commit_languages
from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    LanguageParser,
    empty_unavailable_metrics,
)
from app.ml.language_parsers.go_parser import GoTreeSitterParser
from app.ml.language_parsers.java_parser import JavaTreeSitterParser
from app.ml.language_parsers.python_parser import PythonStructuralParser
from app.ml.language_parsers.ts_js_parser import TypeScriptJavaScriptParser
from app.ml.language_parsers.ts_js_tree_sitter import (
    JavaScriptTreeSitterParser,
    TypeScriptTreeSitterParser,
)
from ml.datasets.git_extractor import ExtractedCommitRecord
from ml.features.ast_features import GitBlobReader

logger = logging.getLogger("codechange.parsers")

STRUCTURAL_METRIC_FIELDS: tuple[str, ...] = (
    "struct_parsed_files_count",
    "struct_parse_errors",
    "struct_parser_unavailable_files",
    "struct_unsupported_or_new_files",
    "struct_parser_available_ratio",
    "struct_coverage_ratio",
    "struct_parse_success_ratio",
    "struct_precommit_loc_sum",
    "struct_function_count_sum",
    "struct_class_count_sum",
    "struct_max_nesting_depth_max",
    "struct_avg_function_length_mean",
    "struct_max_function_length_max",
    "struct_conditional_count_sum",
    "struct_loop_count_sum",
    "struct_exception_handling_count_sum",
    "struct_import_count_sum",
    "struct_return_count_sum",
    "struct_cyclomatic_complexity_max",
    "struct_cyclomatic_complexity_mean",
)


class ParserRegistry:
    """Dispatches pre-commit file blobs to modular language-specific AST parsers."""

    def __init__(self, parsers: list[LanguageParser] | None = None) -> None:
        self._ts_js_parser: TypeScriptJavaScriptParser | None = None
        if parsers is None:
            node_ts_js = TypeScriptJavaScriptParser()
            js_ts_parsers: list[LanguageParser]
            if node_ts_js.is_available():
                self._ts_js_parser = node_ts_js
                js_ts_parsers = [node_ts_js]
            else:
                js_fallback = JavaScriptTreeSitterParser()
                ts_fallback = TypeScriptTreeSitterParser()
                logger.info(
                    "Node/rolldown OXC parser unavailable; using tree-sitter fallback "
                    "(js_available=%s, ts_available=%s).",
                    js_fallback.is_available(),
                    ts_fallback.is_available(),
                )
                js_ts_parsers = [js_fallback, ts_fallback]
            parsers = [
                PythonStructuralParser(),
                *js_ts_parsers,
                JavaTreeSitterParser(),
                GoTreeSitterParser(),
            ]
        self._by_language: dict[str, LanguageParser] = {}
        for parser in parsers:
            for lang in parser.supported_languages:
                self._by_language[lang] = parser

    def __enter__(self) -> ParserRegistry:
        if self._ts_js_parser is not None:
            self._ts_js_parser.__enter__()
        return self

    def __exit__(self, *_args: object) -> None:
        self.shutdown()

    def shutdown(self) -> None:
        if self._ts_js_parser is not None:
            self._ts_js_parser.shutdown()

    def get_parser(self, language: str) -> LanguageParser | None:
        return self._by_language.get(language)

    def capability_summary(self) -> dict[str, dict[str, Any]]:
        summary: dict[str, dict[str, Any]] = {}
        for lang, parser in sorted(self._by_language.items()):
            summary[lang] = {
                "parser_name": parser.parser_name,
                "available": parser.is_available(),
            }
        return summary

    def parse_source(
        self,
        source_code: str,
        *,
        language: str,
        filename: str = "",
    ) -> FileStructuralMetrics:
        parser = self.get_parser(language)
        if parser is None:
            return empty_unavailable_metrics(
                language=language,
                status="unsupported",
                parser_name="none",
                error_detail=f"No structural parser registered for language '{language}'.",
            )
        if not parser.is_available():
            return empty_unavailable_metrics(
                language=language,
                status="parser_unavailable",
                parser_name=parser.parser_name,
                error_detail=f"Registered parser '{parser.parser_name}' for '{language}' is unavailable.",
            )
        return parser.parse(source_code, language=language, filename=filename)

    def extract_commit_structural_features(
        self,
        commit: ExtractedCommitRecord,
        *,
        blob_reader: GitBlobReader | None,
    ) -> dict[str, Any]:
        """Extract unified cross-language structural metrics from parent[0] blobs."""
        parent_sha = commit.parent_shas[0] if commit.parent_shas else None
        lang_summary = analyze_commit_languages(
            commit.changed_files,
            use_precommit_path_for_rename=True,
        )

        parsed_count = 0
        parse_errors = 0
        unavailable_count = 0
        unsupported_or_new = 0
        eligible_source_count = 0
        parser_available_count = 0

        locs: list[int] = []
        fn_counts: list[int] = []
        cls_counts: list[int] = []
        max_depths: list[int] = []
        all_fn_lengths: list[int] = []
        cond_counts: list[int] = []
        loop_counts: list[int] = []
        exc_counts: list[int] = []
        imp_counts: list[int] = []
        ret_counts: list[int] = []
        cyclos: list[int] = []

        for f_res in lang_summary.file_results:
            if (
                parent_sha is None
                or f_res.status == "added"
                or f_res.is_binary
                or f_res.category != "source_code"
                or blob_reader is None
            ):
                unsupported_or_new += 1
                continue

            parser = self.get_parser(f_res.language)
            if parser is None:
                unsupported_or_new += 1
                continue

            eligible_source_count += 1
            if not parser.is_available():
                unavailable_count += 1
                continue

            parser_available_count += 1
            source_text = blob_reader.read_blob_text(parent_sha, f_res.effective_path)
            if source_text is None:
                unsupported_or_new += 1
                continue

            res = parser.parse(
                source_text,
                language=f_res.language,
                filename=f_res.effective_path,
            )
            if res.status == "parse_error":
                parse_errors += 1
                continue
            if res.status != "parsed":
                unavailable_count += 1
                continue

            parsed_count += 1
            locs.append(int(res.loc or 0))
            fn_counts.append(int(res.function_count or 0))
            cls_counts.append(int(res.class_count or 0))
            max_depths.append(int(res.max_nesting_depth or 0))
            if res.function_lengths:
                all_fn_lengths.extend(res.function_lengths)
            cond_counts.append(int(res.conditional_count or 0))
            loop_counts.append(int(res.loop_count or 0))
            exc_counts.append(int(res.exception_handling_count or 0))
            imp_counts.append(int(res.import_count or 0))
            ret_counts.append(int(res.return_count or 0))
            cyclos.append(int(res.cyclomatic_complexity or 1))

        total_files = len(commit.changed_files)
        parser_avail_ratio = (
            round(parser_available_count / eligible_source_count, 6)
            if eligible_source_count > 0
            else 0.0
        )
        struct_coverage_ratio = (
            round(parsed_count / total_files, 6)
            if total_files > 0
            else 0.0
        )
        attempted_parses = parsed_count + parse_errors
        parse_success_ratio = (
            round(parsed_count / attempted_parses, 6)
            if attempted_parses > 0
            else None
        )

        if parsed_count == 0:
            return {
                "struct_parsed_files_count": 0,
                "struct_parse_errors": parse_errors,
                "struct_parser_unavailable_files": unavailable_count,
                "struct_unsupported_or_new_files": unsupported_or_new,
                "struct_parser_available_ratio": parser_avail_ratio,
                "struct_coverage_ratio": 0.0,
                "struct_parse_success_ratio": parse_success_ratio,
                "struct_precommit_loc_sum": None,
                "struct_function_count_sum": None,
                "struct_class_count_sum": None,
                "struct_max_nesting_depth_max": None,
                "struct_avg_function_length_mean": None,
                "struct_max_function_length_max": None,
                "struct_conditional_count_sum": None,
                "struct_loop_count_sum": None,
                "struct_exception_handling_count_sum": None,
                "struct_import_count_sum": None,
                "struct_return_count_sum": None,
                "struct_cyclomatic_complexity_max": None,
                "struct_cyclomatic_complexity_mean": None,
            }

        return {
            "struct_parsed_files_count": parsed_count,
            "struct_parse_errors": parse_errors,
            "struct_parser_unavailable_files": unavailable_count,
            "struct_unsupported_or_new_files": unsupported_or_new,
            "struct_parser_available_ratio": parser_avail_ratio,
            "struct_coverage_ratio": struct_coverage_ratio,
            "struct_parse_success_ratio": parse_success_ratio,
            "struct_precommit_loc_sum": sum(locs),
            "struct_function_count_sum": sum(fn_counts),
            "struct_class_count_sum": sum(cls_counts),
            "struct_max_nesting_depth_max": max(max_depths),
            "struct_avg_function_length_mean": (
                round(sum(all_fn_lengths) / len(all_fn_lengths), 6)
                if all_fn_lengths
                else None
            ),
            "struct_max_function_length_max": max(all_fn_lengths) if all_fn_lengths else None,
            "struct_conditional_count_sum": sum(cond_counts),
            "struct_loop_count_sum": sum(loop_counts),
            "struct_exception_handling_count_sum": sum(exc_counts),
            "struct_import_count_sum": sum(imp_counts),
            "struct_return_count_sum": sum(ret_counts),
            "struct_cyclomatic_complexity_max": max(cyclos),
            "struct_cyclomatic_complexity_mean": round(sum(cyclos) / len(cyclos), 6),
        }

"""Deterministic per-file and commit-level programming language detection."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from pathlib import PurePosixPath
import re
from typing import Any, Literal, Sequence

from ml.datasets.git_extractor import ChangedFileRecord

LanguageCategory = Literal[
    "source_code",
    "markup_style",
    "data_config",
    "documentation",
    "binary",
    "unknown",
]

DetectionMethod = Literal[
    "binary_flag",
    "extension",
    "exact_filename",
    "shebang",
    "unknown",
]

SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "Python",
    "JavaScript",
    "TypeScript",
    "Java",
    "Go",
    "C",
    "C++",
    "C#",
    "PHP",
    "Ruby",
    "Rust",
    "HTML",
    "CSS",
    "JSON",
    "YAML",
    "Markdown",
    "Shell",
    "Unknown",
)

SOURCE_CODE_LANGUAGES: frozenset[str] = frozenset(
    {
        "Python",
        "JavaScript",
        "TypeScript",
        "Java",
        "Go",
        "C",
        "C++",
        "C#",
        "PHP",
        "Ruby",
        "Rust",
        "Shell",
    }
)

_EXTENSION_TO_LANG: dict[str, tuple[str, LanguageCategory]] = {
    ".py": ("Python", "source_code"),
    ".pyi": ("Python", "source_code"),
    ".pyw": ("Python", "source_code"),
    ".js": ("JavaScript", "source_code"),
    ".jsx": ("JavaScript", "source_code"),
    ".mjs": ("JavaScript", "source_code"),
    ".cjs": ("JavaScript", "source_code"),
    ".ts": ("TypeScript", "source_code"),
    ".tsx": ("TypeScript", "source_code"),
    ".mts": ("TypeScript", "source_code"),
    ".cts": ("TypeScript", "source_code"),
    ".java": ("Java", "source_code"),
    ".go": ("Go", "source_code"),
    ".c": ("C", "source_code"),
    ".h": ("C", "source_code"),
    ".cpp": ("C++", "source_code"),
    ".cc": ("C++", "source_code"),
    ".cxx": ("C++", "source_code"),
    ".hpp": ("C++", "source_code"),
    ".hh": ("C++", "source_code"),
    ".hxx": ("C++", "source_code"),
    ".cs": ("C#", "source_code"),
    ".csx": ("C#", "source_code"),
    ".php": ("PHP", "source_code"),
    ".phtml": ("PHP", "source_code"),
    ".rb": ("Ruby", "source_code"),
    ".rake": ("Ruby", "source_code"),
    ".gemspec": ("Ruby", "source_code"),
    ".rs": ("Rust", "source_code"),
    ".html": ("HTML", "markup_style"),
    ".htm": ("HTML", "markup_style"),
    ".xhtml": ("HTML", "markup_style"),
    ".css": ("CSS", "markup_style"),
    ".scss": ("CSS", "markup_style"),
    ".sass": ("CSS", "markup_style"),
    ".less": ("CSS", "markup_style"),
    ".json": ("JSON", "data_config"),
    ".jsonc": ("JSON", "data_config"),
    ".json5": ("JSON", "data_config"),
    ".jsonl": ("JSON", "data_config"),
    ".yaml": ("YAML", "data_config"),
    ".yml": ("YAML", "data_config"),
    ".md": ("Markdown", "documentation"),
    ".markdown": ("Markdown", "documentation"),
    ".mdx": ("Markdown", "documentation"),
    ".sh": ("Shell", "source_code"),
    ".bash": ("Shell", "source_code"),
    ".zsh": ("Shell", "source_code"),
    ".ksh": ("Shell", "source_code"),
    ".fish": ("Shell", "source_code"),
}

_EXACT_FILENAME_TO_LANG: dict[str, tuple[str, LanguageCategory]] = {
    "gemfile": ("Ruby", "source_code"),
    "rakefile": ("Ruby", "source_code"),
    "vagrantfile": ("Ruby", "source_code"),
    ".bashrc": ("Shell", "source_code"),
    ".bash_profile": ("Shell", "source_code"),
    ".zshrc": ("Shell", "source_code"),
    ".profile": ("Shell", "source_code"),
    ".eslintrc": ("JSON", "data_config"),
    ".prettierrc": ("JSON", "data_config"),
}

_SHEBANG_PATTERNS: tuple[tuple[re.Pattern[str], str, LanguageCategory], ...] = (
    (re.compile(r"^#!.*\bpython[23]?(?:\.\d+)?\b", re.IGNORECASE), "Python", "source_code"),
    (re.compile(r"^#!.*\b(?:node|nodejs|deno|bun)\b", re.IGNORECASE), "JavaScript", "source_code"),
    (re.compile(r"^#!.*\b(?:ts-node|tsx)\b", re.IGNORECASE), "TypeScript", "source_code"),
    (re.compile(r"^#!.*\b(?:bash|sh|zsh|dash|ksh|fish)\b", re.IGNORECASE), "Shell", "source_code"),
    (re.compile(r"^#!.*\bruby\b", re.IGNORECASE), "Ruby", "source_code"),
    (re.compile(r"^#!.*\bphp\b", re.IGNORECASE), "PHP", "source_code"),
)


@dataclass(slots=True, frozen=True)
class FileLanguageResult:
    path: str
    effective_path: str
    status: str
    is_binary: bool
    language: str
    category: LanguageCategory
    detection_method: DetectionMethod
    churn: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CommitLanguageSummary:
    total_files: int
    binary_file_count: int
    non_binary_file_count: int
    source_code_file_count: int
    docs_config_file_count: int
    unknown_file_count: int
    distinct_languages_count: int
    distinct_source_languages_count: int
    is_mixed_language: bool
    is_mixed_source_language: bool
    primary_language: str
    primary_source_language: str
    language_entropy: float
    counts_by_language: dict[str, int]
    churn_by_language: dict[str, int]
    proportions_by_language: dict[str, float]
    churn_proportions_by_language: dict[str, float]
    file_results: list[FileLanguageResult]

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        return out


def _detect_from_shebang(header_text: str | None) -> tuple[str, LanguageCategory] | None:
    if not header_text:
        return None
    first_line = header_text.splitlines()[0].strip() if header_text.splitlines() else ""
    if not first_line.startswith("#!"):
        return None
    for pat, lang, cat in _SHEBANG_PATTERNS:
        if pat.search(first_line):
            return lang, cat
    return None


def detect_file_language(
    path: str,
    *,
    is_binary: bool = False,
    header_text: str | None = None,
) -> tuple[str, LanguageCategory, DetectionMethod]:
    """Detect language cleanly using binary flag, extensions, exact filenames, or shebangs.

    Never guesses from repository-level primary language; unrecognized files stay ``Unknown``.
    """
    if is_binary:
        return "Unknown", "binary", "binary_flag"

    norm = (path or "").replace("\\", "/").strip()
    if not norm:
        return "Unknown", "unknown", "unknown"

    posix = PurePosixPath(norm)
    name_lower = posix.name.lower()

    # Exact filenames take precedence for extensionless configs/dotfiles
    if name_lower in _EXACT_FILENAME_TO_LANG:
        lang, cat = _EXACT_FILENAME_TO_LANG[name_lower]
        return lang, cat, "exact_filename"

    # Handle multi-part declaration extension explicitly (.d.ts -> TypeScript)
    if name_lower.endswith(".d.ts") or name_lower.endswith(".d.mts") or name_lower.endswith(".d.cts"):
        return "TypeScript", "source_code", "extension"

    suffix = posix.suffix.lower()
    if suffix and suffix in _EXTENSION_TO_LANG:
        lang, cat = _EXTENSION_TO_LANG[suffix]
        return lang, cat, "extension"

    # Extensionless (or unknown suffix) reliable shebang detection
    if not suffix and header_text:
        shebang_hit = _detect_from_shebang(header_text)
        if shebang_hit is not None:
            lang, cat = shebang_hit
            return lang, cat, "shebang"

    return "Unknown", "unknown", "unknown"


def _shannon_entropy_norm(weights: Sequence[int | float]) -> float:
    positives = [float(w) for w in weights if w > 0]
    k = len(positives)
    if k <= 1:
        return 0.0
    total = sum(positives)
    if total <= 0.0:
        return 0.0
    ent = 0.0
    for w in positives:
        p = w / total
        ent -= p * math.log2(p)
    return round(min(1.0, max(0.0, ent / math.log2(k))), 6)


def analyze_commit_languages(
    changed_files: Sequence[ChangedFileRecord],
    *,
    use_precommit_path_for_rename: bool = False,
    header_lookup: dict[str, str] | None = None,
) -> CommitLanguageSummary:
    """Compute per-file language classifications and commit-level proportions/entropy."""
    file_results: list[FileLanguageResult] = []
    counts: dict[str, int] = {}
    churns: dict[str, int] = {}
    source_counts: dict[str, int] = {}

    binary_count = 0
    source_count = 0
    docs_cfg_count = 0
    unknown_count = 0

    for cf in changed_files:
        norm_path = (cf.path or "").replace("\\", "/").strip()
        prev_path = (
            cf.previous_path.replace("\\", "/").strip() if cf.previous_path else None
        )
        eff_path = (
            prev_path
            if (use_precommit_path_for_rename and cf.status == "renamed" and prev_path)
            else norm_path
        )
        header = header_lookup.get(eff_path) if header_lookup else None
        lang, cat, method = detect_file_language(
            eff_path, is_binary=bool(cf.is_binary), header_text=header
        )
        churn = max(0, int(cf.additions)) + max(0, int(cf.deletions))

        file_results.append(
            FileLanguageResult(
                path=norm_path,
                effective_path=eff_path,
                status=str(cf.status or "modified"),
                is_binary=bool(cf.is_binary),
                language=lang,
                category=cat,
                detection_method=method,
                churn=churn,
            )
        )

        if cf.is_binary:
            binary_count += 1
            continue

        counts[lang] = counts.get(lang, 0) + 1
        churns[lang] = churns.get(lang, 0) + churn

        if cat == "source_code":
            source_count += 1
            source_counts[lang] = source_counts.get(lang, 0) + 1
        elif cat in {"documentation", "data_config", "markup_style"}:
            docs_cfg_count += 1
        else:
            unknown_count += 1

    total_files = len(changed_files)
    non_binary = total_files - binary_count

    proportions = {
        lang: round(cnt / non_binary, 6)
        for lang, cnt in sorted(counts.items())
        if non_binary > 0
    }
    total_non_bin_churn = sum(churns.values())
    churn_proportions = {
        lang: round(ch / total_non_bin_churn, 6)
        for lang, ch in sorted(churns.items())
        if total_non_bin_churn > 0
    }

    named_langs = {k for k in counts if k != "Unknown"}
    if source_counts:
        primary_source = sorted(
            source_counts.items(),
            key=lambda kv: (-kv[1], -churns.get(kv[0], 0), kv[0]),
        )[0][0]
    else:
        primary_source = "Unknown"

    if counts:
        primary_lang = sorted(
            counts.items(),
            key=lambda kv: (-kv[1], -churns.get(kv[0], 0), kv[0]),
        )[0][0]
    else:
        primary_lang = "Unknown"

    # Entropy across non-binary language file weights (or churn weights if present)
    ent_weights = list(churns.values()) if total_non_bin_churn > 0 else list(counts.values())
    lang_entropy = _shannon_entropy_norm(ent_weights)

    return CommitLanguageSummary(
        total_files=total_files,
        binary_file_count=binary_count,
        non_binary_file_count=non_binary,
        source_code_file_count=source_count,
        docs_config_file_count=docs_cfg_count,
        unknown_file_count=unknown_count,
        distinct_languages_count=len(named_langs),
        distinct_source_languages_count=len(source_counts),
        is_mixed_language=len(named_langs) > 1,
        is_mixed_source_language=len(source_counts) > 1,
        primary_language=primary_lang,
        primary_source_language=primary_source,
        language_entropy=lang_entropy,
        counts_by_language=dict(sorted(counts.items())),
        churn_by_language=dict(sorted(churns.items())),
        proportions_by_language=proportions,
        churn_proportions_by_language=churn_proportions,
        file_results=file_results,
    )

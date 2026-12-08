"""Hardened persistent Node OXC AST parser for JavaScript and TypeScript."""

from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
from typing import Any

from app.ml.language_parsers.base import (
    FileStructuralMetrics,
    empty_unavailable_metrics,
)

_DEFAULT_WORKER = Path(__file__).resolve().with_name("ts_ast_worker.mjs")
_REPO_ROOT = Path(__file__).resolve().parents[4]

# Container/deployment overrides:
#   TS_PARSER_MODULE_PATH  — absolute path to rolldown's parse-ast-index.mjs
#   TS_PARSER_NODE_EXECUTABLE — absolute path to the Node.js binary
_MODULE_ENV = "TS_PARSER_MODULE_PATH"
_NODE_ENV = "TS_PARSER_NODE_EXECUTABLE"


def _locate_parse_ast_module() -> Path | None:
    """Resolve the rolldown OXC parse-ast module.

    Order of precedence:
    1. Explicit TS_PARSER_MODULE_PATH environment override (used by Docker,
       where frontend/node_modules is not present in the backend image).
    2. Repository-local pnpm store under frontend/node_modules/.pnpm.
    """
    env_path = os.environ.get(_MODULE_ENV, "").strip()
    if env_path:
        candidate = Path(env_path)
        if candidate.is_file():
            return candidate
        return None
    pnpm_dir = _REPO_ROOT / "frontend" / "node_modules" / ".pnpm"
    if pnpm_dir.exists():
        for entry in sorted(pnpm_dir.glob("rolldown@*")):
            candidate = entry / "node_modules" / "rolldown" / "dist" / "parse-ast-index.mjs"
            if candidate.exists():
                return candidate
    return None


def _resolve_node_executable() -> str | None:
    """Resolve the Node.js runtime, honoring an explicit environment override."""
    env_node = os.environ.get(_NODE_ENV, "").strip()
    if env_node:
        candidate = Path(env_node)
        return str(candidate) if candidate.is_file() else None
    return shutil.which("node")


class TypeScriptJavaScriptParser:
    """Thread-safe persistent Node IPC parser supporting JS, JSX, TS, and TSX.

    Handles timeouts cleanly via background stdout queue reads, terminates and
    restarts crashed or hung workers automatically, blocks oversized/binary inputs,
    and distinguishes parse errors from parser unavailability.
    """

    supported_languages: tuple[str, ...] = ("JavaScript", "TypeScript")
    parser_name: str = "node_rolldown_oxc_ast"

    def __init__(
        self,
        *,
        worker_script: Path | None = None,
        parser_module: Path | None = None,
        timeout_seconds: float = 5.0,
        max_code_bytes: int = 2 * 1024 * 1024,
    ) -> None:
        self.worker_script = worker_script or _DEFAULT_WORKER
        self.parser_module = parser_module or _locate_parse_ast_module()
        self.timeout_seconds = max(0.05, float(timeout_seconds))
        self.max_code_bytes = int(max_code_bytes)

        self._lock = threading.RLock()
        self._proc: subprocess.Popen[str] | None = None
        self._stdout_queue: queue.Queue[str | None] = queue.Queue()
        self._reader_thread: threading.Thread | None = None
        self._next_id = 1
        self._node_exe = _resolve_node_executable()

    def is_available(self) -> bool:
        return (
            self._node_exe is not None
            and self.worker_script.exists()
            and self.parser_module is not None
            and self.parser_module.exists()
        )

    def _enqueue_stdout(self, pipe: Any, out_queue: queue.Queue[str | None]) -> None:
        try:
            for line in iter(pipe.readline, ""):
                out_queue.put(line)
        except Exception:
            pass
        finally:
            out_queue.put(None)

    def _kill_worker_unlocked(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=2)
            except Exception:
                pass
            try:
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()
            except Exception:
                pass
        self._stdout_queue = queue.Queue()
        self._reader_thread = None

    def _ensure_worker_unlocked(self) -> bool:
        if not self.is_available():
            return False
        if self._proc is not None and self._proc.poll() is None:
            return True

        self._kill_worker_unlocked()
        cmd = [str(self._node_exe), str(self.worker_script)]
        if self.parser_module is not None:
            cmd.extend(["--parser-module", str(self.parser_module)])

        self._proc = subprocess.Popen(
            cmd,
            cwd=str(self.worker_script.parent),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
        self._stdout_queue = queue.Queue()
        self._reader_thread = threading.Thread(
            target=self._enqueue_stdout,
            args=(self._proc.stdout, self._stdout_queue),
            daemon=True,
            name="ts-ast-stdout-reader",
        )
        self._reader_thread.start()
        return True

    def shutdown(self) -> None:
        with self._lock:
            self._kill_worker_unlocked()

    def __enter__(self) -> TypeScriptJavaScriptParser:
        with self._lock:
            self._ensure_worker_unlocked()
        return self

    def __exit__(self, *_args: object) -> None:
        self.shutdown()

    def _send_ipc(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if not self._ensure_worker_unlocked():
                return {"ok": False, "status": "parser_unavailable", "error": "Node AST worker unavailable."}

            req_id = self._next_id
            self._next_id += 1
            body = dict(payload)
            body["id"] = req_id

            proc = self._proc
            if proc is None or proc.stdin is None:
                return {"ok": False, "status": "parser_unavailable", "error": "Worker stdin closed."}

            try:
                proc.stdin.write(json.dumps(body) + "\n")
                proc.stdin.flush()
            except Exception as exc:
                self._kill_worker_unlocked()
                return {
                    "ok": False,
                    "status": "parse_error",
                    "error": f"Worker IPC write error: {type(exc).__name__}",
                }

            try:
                line = self._stdout_queue.get(timeout=self.timeout_seconds)
            except queue.Empty:
                self._kill_worker_unlocked()
                return {
                    "ok": False,
                    "status": "parse_error",
                    "error": f"Parser timed out after {self.timeout_seconds:.2f}s.",
                }

            if line is None:
                self._kill_worker_unlocked()
                return {
                    "ok": False,
                    "status": "parse_error",
                    "error": "Node AST worker exited unexpectedly.",
                }

            try:
                resp = json.loads(line)
            except ValueError as exc:
                self._kill_worker_unlocked()
                return {
                    "ok": False,
                    "status": "parse_error",
                    "error": f"Corrupt JSON from AST worker: {exc}",
                }

            if not isinstance(resp, dict) or resp.get("id") != req_id:
                self._kill_worker_unlocked()
                return {
                    "ok": False,
                    "status": "parse_error",
                    "error": "Mismatched IPC response ID; worker recycled.",
                }
            return resp

    def parse(
        self,
        source_code: str,
        *,
        language: str = "TypeScript",
        filename: str = "module.ts",
    ) -> FileStructuralMetrics:
        if not self.is_available():
            return empty_unavailable_metrics(
                language=language,
                status="parser_unavailable",
                parser_name=self.parser_name,
                error_detail=(
                    "Node runtime or rolldown OXC parser unavailable. "
                    f"Set {_MODULE_ENV} (and optionally {_NODE_ENV}) to configure the parser."
                ),
            )

        if "\x00" in source_code:
            return empty_unavailable_metrics(
                language=language,
                status="parse_error",
                parser_name=self.parser_name,
                error_detail="Null bytes encountered in source file.",
            )

        if len(source_code.encode("utf-8", errors="replace")) > self.max_code_bytes:
            return empty_unavailable_metrics(
                language=language,
                status="parse_error",
                parser_name=self.parser_name,
                error_detail=f"Source exceeds max_code_bytes limit ({self.max_code_bytes} bytes).",
            )

        resp = self._send_ipc(
            {
                "filename": filename or ("module.ts" if language == "TypeScript" else "module.js"),
                "language": language,
                "code": source_code,
            }
        )
        if not resp.get("ok"):
            st = "parser_unavailable" if resp.get("status") == "parser_unavailable" else "parse_error"
            return empty_unavailable_metrics(
                language=language,
                status=st,
                parser_name=self.parser_name,
                error_detail=str(resp.get("error") or "Unknown parse failure."),
            )

        m = resp.get("metrics") or {}
        return FileStructuralMetrics(
            language=language,
            status="parsed",
            parser_name=self.parser_name,
            loc=int(m.get("loc", 0)),
            function_count=int(m.get("function_count", 0)),
            class_count=int(m.get("class_count", 0)),
            max_nesting_depth=int(m.get("max_nesting_depth", 0)),
            function_lengths=[int(x) for x in m.get("function_lengths", [])],
            conditional_count=int(m.get("conditional_count", 0)),
            loop_count=int(m.get("loop_count", 0)),
            exception_handling_count=int(m.get("exception_handling_count", 0)),
            import_count=int(m.get("import_count", 0)),
            return_count=int(m.get("return_count", 0)),
            cyclomatic_complexity=int(m.get("cyclomatic_complexity", 1)),
            error_detail=None,
        )

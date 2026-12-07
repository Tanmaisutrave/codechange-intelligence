from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_provenance_manifest(
    manifest_path: Path,
    *,
    stage: str,
    source_url: str | None = None,
    repository: str | None = None,
    head_sha: str | None = None,
    parameters: dict[str, Any] | None = None,
    artifacts: list[Path] | None = None,
    notes: list[str] | None = None,
) -> dict[str, Any]:
    """Create and persist a structured provenance manifest JSON file."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_entries: list[dict[str, Any]] = []

    for artifact in artifacts or []:
        if artifact.exists() and artifact.is_file():
            artifact_entries.append(
                {
                    "path": str(artifact),
                    "size_bytes": artifact.stat().st_size,
                    "sha256": compute_sha256(artifact),
                }
            )

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "stage": stage,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository": repository,
        "source_url": source_url,
        "head_sha": head_sha,
        "parameters": parameters or {},
        "artifacts": artifact_entries,
        "notes": notes or [],
    }

    manifest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload

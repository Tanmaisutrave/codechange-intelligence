import json
from pathlib import Path
from ml.datasets.provenance import compute_sha256, write_provenance_manifest


def test_provenance_manifest_creation(tmp_path: Path) -> None:
    artifact = tmp_path / "sample.jsonl"
    artifact.write_text('{"sha": "abc"}\n', encoding="utf-8")

    manifest_path = tmp_path / "manifests" / "sample_manifest.json"
    payload = write_provenance_manifest(
        manifest_path,
        stage="unit_test_stage",
        source_url="https://github.com/example/repo",
        repository="example/repo",
        head_sha="0123456789abcdef0123456789abcdef01234567",
        parameters={"observation_window_days": 180},
        artifacts=[artifact],
        notes=["Test provenance check"],
    )

    assert manifest_path.exists()
    loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert loaded["stage"] == "unit_test_stage"
    assert loaded["parameters"]["observation_window_days"] == 180
    assert len(loaded["artifacts"]) == 1
    assert loaded["artifacts"][0]["sha256"] == compute_sha256(artifact)
    assert payload["artifacts"][0]["size_bytes"] == artifact.stat().st_size

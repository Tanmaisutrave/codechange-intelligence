from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services.explanation_service import clear_explanation_caches
from app.services.metrics_service import _build_cached_metrics_overview
from app.services.prediction_service import (
    _get_prediction_bundle,
    _load_indexed_features_map,
    classify_risk_category,
)
from app.services.repository_index_service import (
    _load_indexed_commit_sha_map,
    _load_indexed_commits,
    _load_indexed_feature_shas,
)
from ml.datasets.git_extractor import extract_commits
from ml.features.feature_builder import build_commit_feature_dataset
from ml.features.inference_builder import build_inference_features_for_commit
from ml.training.pipeline import run_training_pipeline
from tests.conftest import git_commit
from tests.test_ml_training import _make_synthetic_feature_records


def _clear_caches() -> None:
    _get_prediction_bundle.cache_clear()
    _load_indexed_features_map.cache_clear()
    _load_indexed_commit_sha_map.cache_clear()
    _load_indexed_commits.cache_clear()
    _load_indexed_feature_shas.cache_clear()
    clear_explanation_caches()
    _build_cached_metrics_overview.cache_clear()


def test_online_inference_feature_builder_zero_future_leakage(temp_git_repo: Path) -> None:
    src = temp_git_repo / "app.py"
    src.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    c1 = git_commit(temp_git_repo, "feat: add", timestamp_iso="2025-01-01T00:00:00Z")

    src.write_text("def add(a, b):\n    if a < 0:\n        return 0\n    return a + b\n", encoding="utf-8")
    c2 = git_commit(temp_git_repo, "fix: guard negative", timestamp_iso="2025-02-01T00:00:00Z")

    # Future commit c3 must NEVER affect c2 inference features
    src.write_text("def add(a, b):\n    return 999\n", encoding="utf-8")
    c3_future = git_commit(temp_git_repo, "refactor: rewrite", timestamp_iso="2025-03-01T00:00:00Z")

    commits_all = extract_commits(temp_git_repo, repository_id="inf-test")
    labels_by_sha = {
        c.commit_sha: {
            "repository_id": "inf-test",
            "commit_sha": c.commit_sha,
            "label": 0,
            "confidence": "proxy_negative",
            "label_status": "clean",
            "reason": "clean",
            "observation_end_utc": "2026-01-01T00:00:00+00:00",
        }
        for c in commits_all
    }
    batch_recs, schema_defs = build_commit_feature_dataset(
        commits=commits_all,
        labels_by_sha=labels_by_sha,
        repo_dir=temp_git_repo,
    )
    cols = [d["name"] for d in schema_defs]
    c2_batch = next(r for r in batch_recs if r["commit_sha"] == c2)
    c2_commit = next(c for c in commits_all if c.commit_sha == c2)

    inf_res = build_inference_features_for_commit(
        target_commit=c2_commit,
        commits_history=commits_all,
        repo_dir=temp_git_repo,
        expected_feature_columns=cols,
    )
    assert inf_res.prior_commits_used == 1
    assert inf_res.future_commits_excluded == 1
    assert inf_res.features == c2_batch["features"]
    assert c3_future != c2 and c1 != c2


def test_risk_category_matches_threshold() -> None:
    assert classify_risk_category(0.90, 0.70) == ("Critical", 1, "defect_risk_elevated")
    assert classify_risk_category(0.70, 0.70) == ("High", 1, "defect_risk_elevated")
    assert classify_risk_category(0.50, 0.70) == ("Medium", 0, "below_threshold")
    assert classify_risk_category(0.10, 0.70) == ("Low", 0, "below_threshold")


def test_prediction_repositories_history_metrics_and_error_endpoints(
    temp_git_repo: Path, tmp_path: Path
) -> None:
    _clear_caches()
    # Set up workspace fixture with trained model + repo commits + features
    recs = _make_synthetic_feature_records(120, seed=21)
    # Also create two real commits in temp_git_repo to support commit listing
    f = temp_git_repo / "main.py"
    f.write_text("x = 1\n", encoding="utf-8")
    c_real_1 = git_commit(temp_git_repo, "feat: init", timestamp_iso="2025-01-01T00:00:00Z")
    f.write_text("x = 2\n", encoding="utf-8")
    c_real_2 = git_commit(temp_git_repo, "fix: patch", timestamp_iso="2025-02-01T00:00:00Z")

    # Map synthetic commits with real commits first so feature lookup & repo index align cleanly
    recs[0]["commit_sha"] = c_real_1
    recs[1]["commit_sha"] = c_real_2

    data_dir = tmp_path / "data"
    raw_repo = data_dir / "raw" / "synth"
    feat_dir = data_dir / "processed" / "synth" / "features"
    models_dir = tmp_path / "artifacts" / "models"
    storage_dir = tmp_path / "storage"
    raw_repo.mkdir(parents=True, exist_ok=True)
    feat_dir.mkdir(parents=True, exist_ok=True)

    # Save commits.jsonl containing c_real_2 (newest) and c_real_1
    extracted = extract_commits(temp_git_repo, repository_id="synth")
    (raw_repo / "commits.jsonl").write_text(
        "\n".join(json.dumps(asdict(c)) for c in extracted) + "\n",
        encoding="utf-8",
    )
    feat_path = feat_dir / "commit_features.jsonl"
    feat_path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    run_training_pipeline(
        repo_id="synth",
        features_jsonl=feat_path,
        schema_json=None,
        labels_jsonl=None,
        output_dir=models_dir,
        random_state=42,
    )

    test_settings = Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "artifacts",
        storage_dir=storage_dir,
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)

    # 1) Health + CORS headers
    r_health = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert r_health.status_code == 200
    assert r_health.json()["model_loaded"] is True
    assert r_health.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # 2) Repositories & commits
    r_repos = client.get("/api/v1/repositories")
    assert r_repos.status_code == 200
    assert r_repos.json()["total_count"] == 1
    assert r_repos.json()["repositories"][0]["repository_id"] == "synth"

    r_commits = client.get("/api/v1/repositories/synth/commits")
    assert r_commits.status_code == 200
    assert r_commits.json()["total_commits"] == 2

    # 3) Empty history before predictions
    r_hist0 = client.get("/api/v1/history")
    assert r_hist0.status_code == 200
    assert r_hist0.json()["total_count"] == 0
    assert r_hist0.json()["records"] == []

    # 4) Valid predict + analyze
    r_pred = client.post(
        "/api/v1/predict",
        json={"repository_id": "synth", "commit_sha": c_real_2},
    )
    assert r_pred.status_code == 200
    pred = r_pred.json()
    assert pred["commit_sha"] == c_real_2
    assert 0.0 <= pred["risk_probability"] <= 1.0
    assert pred["probability_calibrated"] is False
    assert pred["feature_count_used"] == 2

    r_anl = client.post(
        "/api/v1/analyze",
        json={"repository_id": "synth", "commit_sha": c_real_1},
    )
    assert r_anl.status_code == 200
    anl = r_anl.json()
    assert anl["file_risk_model_supported"] is False
    assert anl["explanation_available"] is True

    # 5) History now persisted (2 records newest-first)
    r_hist = client.get("/api/v1/history")
    assert r_hist.status_code == 200
    assert r_hist.json()["total_count"] == 2

    # 6) Metrics endpoint returns real saved reports cleanly without artifact_path
    r_metrics = client.get("/api/v1/metrics")
    assert r_metrics.status_code == 200
    assert r_metrics.json()["feature_count"] == 2
    assert all("artifact_path" not in m for m in r_metrics.json()["models"])

    # 7) Error cases: invalid SHA (400), unknown repo (404), invalid feature schema (422), missing model (503)
    assert client.post("/api/v1/predict", json={"repository_id": "synth", "commit_sha": "xyz"}).status_code == 400
    assert client.post("/api/v1/predict", json={"repository_id": "unknown-repo", "commit_sha": c_real_1}).status_code == 404

    # Corrupt feature record (missing required column) -> 422
    bad_recs = list(recs)
    bad_recs[1] = {**bad_recs[1], "features": {"only_one": 1.0}}
    feat_path.write_text("\n".join(json.dumps(r) for r in bad_recs) + "\n", encoding="utf-8")
    _load_indexed_features_map.cache_clear()
    r_bad_schema = client.post(
        "/api/v1/predict",
        json={"repository_id": "synth", "commit_sha": c_real_2},
    )
    assert r_bad_schema.status_code == 422

    # Missing model artifacts -> 503
    _clear_caches()
    broken_settings = Settings(
        data_dir=data_dir,
        artifacts_dir=tmp_path / "missing_models",
        storage_dir=storage_dir,
    )
    app.dependency_overrides[get_settings] = lambda: broken_settings
    r_503 = client.post(
        "/api/v1/predict",
        json={"repository_id": "synth", "commit_sha": c_real_2},
    )
    assert r_503.status_code == 503
    assert str(tmp_path) not in json.dumps(r_503.json())

    # Failed inference calls above must NOT persist any failed records to history
    app.dependency_overrides[get_settings] = lambda: test_settings
    r_hist_after_err = client.get("/api/v1/history")
    assert r_hist_after_err.status_code == 200
    assert r_hist_after_err.json()["total_count"] == 2

    # Restore valid feature dataset after corruption test before repeated analysis check
    feat_path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    _clear_caches()

    # Repeated analysis of the SAME commit from /predict and /analyze preserves distinct records
    r_repeat_pred = client.post(
        "/api/v1/predict",
        json={"repository_id": "synth", "commit_sha": c_real_2},
    )
    assert r_repeat_pred.status_code == 200
    aid_1 = r_repeat_pred.json()["analysis_id"]
    assert aid_1 and aid_1 != pred.get("analysis_id")

    # Idempotency key suppresses accidental burst double-writes on /analyze
    r_idem_1 = client.post(
        "/api/v1/analyze",
        json={"repository_id": "synth", "commit_sha": c_real_2},
        headers={"X-Idempotency-Key": "ui-analyze-burst-001"},
    )
    assert r_idem_1.status_code == 200
    r_idem_2 = client.post(
        "/api/v1/analyze",
        json={"repository_id": "synth", "commit_sha": c_real_2},
        headers={"X-Idempotency-Key": "ui-analyze-burst-001"},
    )
    assert r_idem_2.status_code == 200
    assert r_idem_1.json()["prediction"]["analysis_id"] == r_idem_2.json()["prediction"]["analysis_id"]

    # History now has 4 records (initial 2 + repeated predict + 1 deduplicated analyze)
    r_hist_final = client.get("/api/v1/history")
    assert r_hist_final.status_code == 200
    h_final = r_hist_final.json()
    assert h_final["total_count"] == 4
    assert h_final["has_more"] is False
    assert h_final["records"][0]["analysis_source"] == "analyze"
    assert h_final["records"][0]["prediction_status"] == "succeeded"
    assert h_final["records"][0]["repository_name"] == "synth"
    assert h_final["records"][1]["analysis_source"] == "predict"
    assert len({r["analysis_id"] for r in h_final["records"]}) == 4

    # Legacy missing metadata (unknown repo) reads safely without fabricating repository_name
    history_jsonl = storage_dir / "analysis_history.jsonl"
    with history_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "analysis_id": "anl-legacyrow",
                    "repository_id": "unregistered-legacy",
                    "commit_sha": "f" * 40,
                    "short_sha": "ffffffffff",
                    "commit_timestamp_utc": "2024-01-01T00:00:00+00:00",
                    "author_name": "Legacy",
                    "message_headline": "legacy row",
                    "risk_probability": 0.25,
                    "risk_category": "Low",
                    "predicted_class": 0,
                    "threshold_used": 0.7,
                    "model_name": "random_forest",
                    "model_version": "0.1.0",
                    "probability_calibrated": False,
                    "explanation_available": False,
                    "analyzed_at_utc": "2024-01-02T00:00:00+00:00",
                }
            )
            + "\n"
        )
    r_legacy = client.get("/api/v1/history?repository_id=unregistered-legacy")
    assert r_legacy.status_code == 200
    leg_rec = r_legacy.json()["records"][0]
    assert leg_rec["repository_name"] is None
    assert leg_rec["analysis_source"] == "unknown"
    assert leg_rec["prediction_status"] == "succeeded"

    # Phase 2: Backend search, filters, sorting, pagination, summary counts, and query validation
    r_search = client.get(
        "/api/v1/history",
        params={"search": c_real_2[:12], "page": 1, "page_size": 2},
    )
    assert r_search.status_code == 200
    body_search = r_search.json()
    assert body_search["total_count"] == 3
    assert body_search["returned_count"] == 2
    assert body_search["page"] == 1
    assert body_search["page_size"] == 2
    assert body_search["total_pages"] == 2
    assert body_search["has_next_page"] is True
    assert body_search["has_previous_page"] is False
    # Same commit SHA analyzed 3 times must count as 1 distinct commit
    assert body_search["summary"]["total_records"] == 3
    assert body_search["summary"]["distinct_commits"] == 1
    assert body_search["summary"]["distinct_repositories"] == 1
    assert body_search["summary"]["scope"] == "filtered"

    # Page 2 and backward-compatible limit/offset parity
    r_p2 = client.get(
        "/api/v1/history",
        params={"search": c_real_2[:12], "page": 2, "page_size": 2},
    )
    assert r_p2.status_code == 200
    assert r_p2.json()["returned_count"] == 1
    assert r_p2.json()["has_next_page"] is False
    assert r_p2.json()["has_previous_page"] is True

    r_compat = client.get("/api/v1/history", params={"limit": 2, "offset": 2})
    assert r_compat.status_code == 200
    assert r_compat.json()["total_count"] == 5
    assert r_compat.json()["page"] == 2
    assert r_compat.json()["page_size"] == 2
    assert r_compat.json()["total_pages"] == 3

    # Combined filters + sort_by + summary consistency
    r_combo = client.get(
        "/api/v1/history",
        params={
            "repository_id": "synth",
            "analysis_source": "analyze",
            "sort_by": "risk_probability",
            "sort_order": "asc",
        },
    )
    assert r_combo.status_code == 200
    combo_data = r_combo.json()
    assert combo_data["total_count"] == 2
    assert combo_data["applied_filters"]["analysis_source"] == "analyze"
    assert combo_data["summary"]["total_records"] == 2
    assert (
        combo_data["records"][0]["risk_probability"]
        <= combo_data["records"][1]["risk_probability"]
    )

    # Query validation guards: invalid date range (400), invalid sort/tier (400), invalid page (422)
    assert (
        client.get(
            "/api/v1/history",
            params={"date_from": "2026-12-20", "date_to": "2026-12-01"},
        ).status_code
        == 400
    )
    assert client.get("/api/v1/history", params={"risk_tier": "INVALID"}).status_code == 400
    assert client.get("/api/v1/history", params={"sort_by": "bad_col"}).status_code == 400
    assert client.get("/api/v1/history", params={"page": 0}).status_code == 422
    assert client.get("/api/v1/history", params={"page_size": 501}).status_code == 422
    _clear_caches()

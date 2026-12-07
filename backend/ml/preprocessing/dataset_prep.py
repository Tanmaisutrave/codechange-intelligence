"""Reproducible ML dataset preparation, chronological splitting, and training-only preprocessing."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

EXCLUDED_LEAKAGE_AND_META_FIELDS: frozenset[str] = frozenset(
    {
        "repository_id",
        "commit_sha",
        "commit_timestamp_epoch",
        "commit_timestamp_utc",
        "timestamp_definition",
        "label",
        "label_confidence",
        "label_status",
        "label_reason",
        "is_proxy_negative",
        "eligible_for_supervised_training",
        "observation_end_date",
        "provenance",
        "fixing_commit_shas",
        "issue_numbers",
        "pr_numbers",
        "message",
        "author_name",
        "author_email",
    }
)


@dataclass(slots=True)
class SplitSummary:
    name: str
    count: int
    positive_count: int
    negative_count: int
    positive_rate: float
    start_timestamp_utc: str
    end_timestamp_utc: str
    warning: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PreparedDataset:
    feature_columns: list[str]
    excluded_fields_verified: list[str]
    total_input_records: int
    unknown_excluded_count: int
    eligible_count: int
    X_train: np.ndarray
    y_train: np.ndarray
    train_shas: list[str]
    train_epochs: list[int]
    X_val: np.ndarray
    y_val: np.ndarray
    val_shas: list[str]
    val_epochs: list[int]
    X_test: np.ndarray
    y_test: np.ndarray
    test_shas: list[str]
    test_epochs: list[int]
    split_summaries: dict[str, dict[str, Any]]
    class_weight_info: dict[str, Any]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                records.append(json.loads(stripped))
    return records


def compute_training_class_weights(y_train: np.ndarray) -> dict[str, Any]:
    """Compute balanced binary class weights strictly from training labels."""
    n_total = int(len(y_train))
    n_pos = int(np.sum(y_train == 1))
    n_neg = int(np.sum(y_train == 0))
    if n_pos == 0 or n_neg == 0:
        return {
            "n_train": n_total,
            "n_train_pos": n_pos,
            "n_train_neg": n_neg,
            "weight_0": 1.0,
            "weight_1": 1.0,
            "scale_pos_weight": 1.0,
            "warning": "Training split lacks both classes; fallback unit weights applied.",
        }
    w0 = n_total / (2.0 * n_neg)
    w1 = n_total / (2.0 * n_pos)
    return {
        "n_train": n_total,
        "n_train_pos": n_pos,
        "n_train_neg": n_neg,
        "weight_0": round(float(w0), 6),
        "weight_1": round(float(w1), 6),
        "scale_pos_weight": round(float(n_neg / n_pos), 6),
        "warning": None,
    }


def build_linear_preprocessor() -> Pipeline:
    """Impute missing values (with missing indicators) + standardize for linear models."""
    return Pipeline(
        steps=[
            (
                "imputer",
                SimpleImputer(strategy="median", add_indicator=True),
            ),
            ("scaler", StandardScaler()),
        ]
    )


def build_tree_preprocessor() -> Pipeline:
    """Impute missing values (with explicit missing indicators) for tree ensembles."""
    return Pipeline(
        steps=[
            (
                "imputer",
                SimpleImputer(strategy="median", add_indicator=True),
            ),
        ]
    )


def _records_to_matrix(
    records: Sequence[dict[str, Any]],
    feature_columns: Sequence[str],
) -> tuple[np.ndarray, np.ndarray, list[str], list[int]]:
    n_rows = len(records)
    n_cols = len(feature_columns)
    X = np.empty((n_rows, n_cols), dtype=np.float64)
    y = np.empty(n_rows, dtype=np.int64)
    shas: list[str] = []
    epochs: list[int] = []

    for i, rec in enumerate(records):
        feats = rec.get("features") or {}
        for j, col in enumerate(feature_columns):
            val = feats.get(col)
            if val is None:
                X[i, j] = np.nan
            elif isinstance(val, bool):
                raise ValueError(f"Feature '{col}' has unexpected bool value; numeric required.")
            elif isinstance(val, (int, float)):
                X[i, j] = float(val)
            else:
                raise ValueError(
                    f"Feature '{col}' has non-numeric value {val!r} ({type(val).__name__})."
                )
        lbl = rec["label"]
        if lbl not in (0, 1):
            raise ValueError(f"Ineligible label {lbl!r} found during supervised matrix build.")
        y[i] = int(lbl)
        shas.append(str(rec["commit_sha"]))
        epochs.append(int(rec["commit_timestamp_epoch"]))

    return X, y, shas, epochs


def _build_split_summary(name: str, subset: Sequence[dict[str, Any]]) -> SplitSummary:
    n = len(subset)
    pos = sum(1 for r in subset if r["label"] == 1)
    neg = n - pos
    warn = None
    if pos == 0:
        warn = f"{name} split contains 0 positive defect samples; ranking/AUC metrics are undefined."
    elif pos < 10:
        warn = f"{name} split contains only {pos} positive samples (< 10); metrics and threshold/calibration estimates carry high variance."
    return SplitSummary(
        name=name,
        count=n,
        positive_count=pos,
        negative_count=neg,
        positive_rate=round(pos / n, 6) if n else 0.0,
        start_timestamp_utc=str(subset[0].get("commit_timestamp_utc") or "") if subset else "",
        end_timestamp_utc=str(subset[-1].get("commit_timestamp_utc") or "") if subset else "",
        warning=warn,
    )


def prepare_chronological_dataset(
    *,
    feature_records: Sequence[dict[str, Any]],
    schema_feature_columns: Sequence[str] | None = None,
    labels_by_sha: dict[str, dict[str, Any]] | None = None,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> PreparedDataset:
    """Filter out unknown labels, verify schema/leakage exclusions, and split chronologically."""
    if not (0.0 < train_ratio < 1.0) or not (0.0 < val_ratio < 1.0) or (train_ratio + val_ratio >= 1.0):
        raise ValueError("train_ratio and val_ratio must leave a positive test fraction.")

    seen_shas: set[str] = set()
    eligible: list[dict[str, Any]] = []
    unknown_count = 0

    for rec in feature_records:
        sha = str(rec["commit_sha"])
        if sha in seen_shas:
            raise ValueError(f"Duplicate commit_sha '{sha}' in feature dataset.")
        seen_shas.add(sha)

        if labels_by_sha is not None:
            if sha not in labels_by_sha:
                raise KeyError(f"Commit '{sha}' missing from SZZ label dataset.")
            expected_lbl = labels_by_sha[sha]["label"]
            if rec["label"] != expected_lbl:
                raise ValueError(
                    f"Label mismatch for '{sha}': feature={rec['label']!r}, label_file={expected_lbl!r}."
                )

        lbl = rec.get("label")
        if lbl == "unknown":
            unknown_count += 1
            continue
        if lbl not in (0, 1):
            raise ValueError(f"Unsupported label {lbl!r} for commit '{sha}'.")
        eligible.append(rec)

    if len(eligible) < 3:
        raise ValueError(f"At least 3 supervised commits required for train/val/test split; got {len(eligible)}.")

    # Sort deterministically ascending by commit timestamp (keeps equal timestamps contiguous).
    eligible.sort(key=lambda r: (int(r["commit_timestamp_epoch"]), str(r["commit_sha"])))

    if schema_feature_columns is not None:
        feature_cols = [c for c in schema_feature_columns if c not in EXCLUDED_LEAKAGE_AND_META_FIELDS]
    else:
        raw_keys = list((eligible[0].get("features") or {}).keys())
        feature_cols = [c for c in raw_keys if c not in EXCLUDED_LEAKAGE_AND_META_FIELDS]

    if not feature_cols:
        raise ValueError("No valid numeric feature columns remained after leakage filtering.")

    n = len(eligible)
    raw_i1 = max(1, int(round(n * train_ratio)))
    raw_i2 = max(raw_i1 + 1, int(round(n * (train_ratio + val_ratio))))
    raw_i2 = min(raw_i2, n - 1)

    # Keep equal-timestamp commits in the same split boundary cleanly.
    i1 = raw_i1
    while i1 < raw_i2 and int(eligible[i1]["commit_timestamp_epoch"]) == int(
        eligible[i1 - 1]["commit_timestamp_epoch"]
    ):
        i1 += 1

    i2 = max(i1 + 1, raw_i2)
    while i2 < n - 1 and int(eligible[i2]["commit_timestamp_epoch"]) == int(
        eligible[i2 - 1]["commit_timestamp_epoch"]
    ):
        i2 += 1

    train_recs = eligible[:i1]
    val_recs = eligible[i1:i2]
    test_recs = eligible[i2:]

    if not train_recs or not val_recs or not test_recs:
        raise ValueError(
            f"Chronological split produced an empty partition (train={len(train_recs)}, val={len(val_recs)}, test={len(test_recs)})."
        )

    X_train, y_train, train_shas, train_epochs = _records_to_matrix(train_recs, feature_cols)
    X_val, y_val, val_shas, val_epochs = _records_to_matrix(val_recs, feature_cols)
    X_test, y_test, test_shas, test_epochs = _records_to_matrix(test_recs, feature_cols)

    split_summaries = {
        "train": _build_split_summary("train", train_recs).to_dict(),
        "validation": _build_split_summary("validation", val_recs).to_dict(),
        "test": _build_split_summary("test", test_recs).to_dict(),
    }
    class_weight_info = compute_training_class_weights(y_train)

    return PreparedDataset(
        feature_columns=feature_cols,
        excluded_fields_verified=sorted(EXCLUDED_LEAKAGE_AND_META_FIELDS),
        total_input_records=len(feature_records),
        unknown_excluded_count=unknown_count,
        eligible_count=len(eligible),
        X_train=X_train,
        y_train=y_train,
        train_shas=train_shas,
        train_epochs=train_epochs,
        X_val=X_val,
        y_val=y_val,
        val_shas=val_shas,
        val_epochs=val_epochs,
        X_test=X_test,
        y_test=y_test,
        test_shas=test_shas,
        test_epochs=test_epochs,
        split_summaries=split_summaries,
        class_weight_info=class_weight_info,
    )

"""Preprocessing transformation and exact feature-name recovery for SHAP."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from sklearn.pipeline import Pipeline


@dataclass(slots=True)
class TransformedFeatureMapping:
    """Exact bijection between saved pipeline transformed indices and base feature names."""

    base_feature_columns: list[str]
    transformed_feature_names: list[str]
    indicator_to_base_index: dict[int, int]
    classifier_n_features_in: int

    def validate_shap_width(self, width: int) -> None:
        if width != len(self.transformed_feature_names):
            raise ValueError(
                f"SHAP output width ({width}) does not match transformed feature count "
                f"({len(self.transformed_feature_names)})."
            )
        if width != self.classifier_n_features_in:
            raise ValueError(
                f"SHAP output width ({width}) does not match classifier.n_features_in_ "
                f"({self.classifier_n_features_in})."
            )


def build_transformed_feature_mapping(
    pipeline: Pipeline,
    base_feature_columns: Sequence[str],
) -> TransformedFeatureMapping:
    """Recover exact transformed feature names from a fitted training pipeline."""
    base_cols = list(base_feature_columns)
    if "preprocess" not in pipeline.named_steps or "classifier" not in pipeline.named_steps:
        raise ValueError("Expected pipeline with 'preprocess' and 'classifier' steps.")

    prep = pipeline.named_steps["preprocess"]
    clf = pipeline.named_steps["classifier"]
    clf_n_in = int(getattr(clf, "n_features_in_", len(base_cols)))

    transformed_names = list(base_cols)
    indicator_to_base: dict[int, int] = {}

    imputer = prep.named_steps.get("imputer") if hasattr(prep, "named_steps") else None
    if imputer is not None:
        n_expected_base = int(getattr(imputer, "n_features_in_", len(base_cols)))
        if n_expected_base != len(base_cols):
            raise ValueError(
                f"feature_columns length ({len(base_cols)}) != imputer.n_features_in_ ({n_expected_base})."
            )
        indicator = getattr(imputer, "indicator_", None)
        if indicator is not None and hasattr(indicator, "features_"):
            for orig_idx in indicator.features_:
                orig_idx_int = int(orig_idx)
                trans_idx = len(transformed_names)
                transformed_names.append(f"{base_cols[orig_idx_int]}__is_missing")
                indicator_to_base[trans_idx] = orig_idx_int

    if len(transformed_names) != clf_n_in:
        raise ValueError(
            f"Recovered transformed feature count ({len(transformed_names)}) != classifier input dimension ({clf_n_in})."
        )

    return TransformedFeatureMapping(
        base_feature_columns=base_cols,
        transformed_feature_names=transformed_names,
        indicator_to_base_index=indicator_to_base,
        classifier_n_features_in=clf_n_in,
    )


def raw_dict_to_matrix(
    raw_features: dict[str, Any],
    base_feature_columns: Sequence[str],
) -> np.ndarray:
    """Build exact 1xD float64 matrix preserving column order and explicit NaN missingness."""
    row = np.empty((1, len(base_feature_columns)), dtype=np.float64)
    for j, col in enumerate(base_feature_columns):
        val = raw_features.get(col)
        if val is None:
            row[0, j] = np.nan
        elif isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"Non-numeric value for feature '{col}': {val!r}")
        else:
            row[0, j] = float(val)
    return row


def aggregate_shap_to_base_features(
    shap_row_transformed: np.ndarray,
    raw_features: dict[str, Any],
    mapping: TransformedFeatureMapping,
) -> dict[str, dict[str, Any]]:
    """Aggregate transformed SHAP (including ``__is_missing`` indicators) to original features.

    Note: ``sum(base['shap_value']) == sum(shap_row_transformed)`` identically so
    mathematical additivity is preserved in both transformed and original feature views.
    """
    n_base = len(mapping.base_feature_columns)
    base_vals = [float(shap_row_transformed[j]) for j in range(n_base)]
    indicator_vals = [0.0] * n_base
    for trans_idx, base_idx in mapping.indicator_to_base_index.items():
        indicator_vals[base_idx] += float(shap_row_transformed[trans_idx])

    result: dict[str, dict[str, Any]] = {}
    for j, col in enumerate(mapping.base_feature_columns):
        raw_val = raw_features.get(col)
        total_shap = round(base_vals[j] + indicator_vals[j], 8)
        result[col] = {
            "feature": col,
            "raw_value": raw_val,
            "is_missing": raw_val is None,
            "base_shap": round(base_vals[j], 8),
            "missing_indicator_shap": round(indicator_vals[j], 8),
            "shap_value": total_shap,
        }
    return result

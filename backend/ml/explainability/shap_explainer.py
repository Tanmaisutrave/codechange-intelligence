"""Model-specific SHAP explainers for positive defect-risk probability."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
import shap

from ml.explainability.feature_mapping import (
    TransformedFeatureMapping,
    build_transformed_feature_mapping,
    raw_dict_to_matrix,
)
from ml.preprocessing.dataset_prep import prepare_chronological_dataset


def _sigmoid(x: np.ndarray) -> np.ndarray:
    clipped = np.clip(x, -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def extract_training_background(
    *,
    feature_records: Sequence[dict[str, Any]],
    feature_columns: Sequence[str],
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    background_size: int = 100,
    random_state: int = 42,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Sample a representative background matrix strictly from the training split."""
    prepared = prepare_chronological_dataset(
        feature_records=feature_records,
        schema_feature_columns=feature_columns,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
    )
    X_train = prepared.X_train
    y_train = prepared.y_train
    n_train = len(X_train)

    rng = np.random.default_rng(random_state)
    pos_idx = np.where(y_train == 1)[0]
    neg_idx = np.where(y_train == 0)[0]

    target_total = min(max(1, int(background_size)), n_train)
    # Include training positives plus stratified negatives so rare defect regions are well represented.
    n_pos_take = min(len(pos_idx), max(1, target_total // 4)) if len(pos_idx) > 0 else 0
    n_neg_take = min(len(neg_idx), target_total - n_pos_take)

    chosen_pos = (
        rng.choice(pos_idx, size=n_pos_take, replace=False)
        if n_pos_take > 0
        else np.empty(0, dtype=np.int64)
    )
    chosen_neg = (
        rng.choice(neg_idx, size=n_neg_take, replace=False)
        if n_neg_take > 0
        else np.empty(0, dtype=np.int64)
    )
    chosen = np.sort(np.concatenate([chosen_pos, chosen_neg]))

    info = {
        "source_split": "train_only",
        "random_state": random_state,
        "requested_background_size": background_size,
        "actual_background_size": int(len(chosen)),
        "background_positive_count": int(np.sum(y_train[chosen] == 1)),
        "background_negative_count": int(np.sum(y_train[chosen] == 0)),
        "sampled_train_indices": [int(i) for i in chosen.tolist()],
    }
    return X_train[chosen], y_train[chosen], info


@dataclass(slots=True)
class ShapComputationResult:
    model_name: str
    explainer_method: str
    output_space: str
    base_value: float
    predicted_probabilities: np.ndarray
    shap_values_transformed: np.ndarray
    transformed_values: np.ndarray
    reconstructed_probabilities: np.ndarray
    additivity_abs_errors: np.ndarray


class ModelShapExplainer:
    """Wraps a fitted sklearn pipeline with its exact feature mapping and SHAP explainer."""

    def __init__(
        self,
        *,
        model_name: str,
        pipeline: Any,
        base_feature_columns: Sequence[str],
        background_raw: np.ndarray,
    ) -> None:
        self.model_name = model_name
        self.pipeline = pipeline
        self.mapping: TransformedFeatureMapping = build_transformed_feature_mapping(
            pipeline, base_feature_columns
        )

        clf = pipeline.named_steps["classifier"]
        classes = list(getattr(clf, "classes_", [0, 1]))
        if 1 not in classes:
            raise ValueError(f"Classifier classes {classes} do not contain positive class 1.")
        self.pos_class_idx = classes.index(1)

        bg_transformed = pipeline.named_steps["preprocess"].transform(background_raw)
        self.background_transformed = np.asarray(bg_transformed, dtype=np.float64)

        cls_name = type(clf).__name__
        if cls_name == "RandomForestClassifier":
            self.explainer_method = "TreeExplainer(tree_path_dependent, probability)"
            self.output_space = "probability"
            self._explainer = shap.TreeExplainer(clf)
            raw_ev = np.atleast_1d(self._explainer.expected_value)
            self.base_value = float(
                raw_ev[self.pos_class_idx] if len(raw_ev) > 1 else raw_ev[0]
            )
        elif cls_name == "XGBClassifier":
            self.explainer_method = "TreeExplainer(interventional, model_output='probability')"
            self.output_space = "probability"
            self._explainer = shap.TreeExplainer(
                clf,
                data=self.background_transformed,
                model_output="probability",
            )
            raw_ev = np.atleast_1d(self._explainer.expected_value)
            self.base_value = float(raw_ev[0])
        elif cls_name == "LogisticRegression":
            self.explainer_method = "LinearExplainer(independent, log_odds)"
            self.output_space = "log_odds"
            self._explainer = shap.LinearExplainer(clf, self.background_transformed)
            raw_ev = np.atleast_1d(self._explainer.expected_value)
            self.base_value = float(raw_ev[0])
        else:
            raise ValueError(
                f"Unsupported classifier type for exact SHAP explanation: {cls_name}"
            )

    def explain_matrix(self, X_raw: np.ndarray) -> ShapComputationResult:
        """Compute SHAP contributions for rows in ``X_raw`` preserving column order."""
        Xt = np.asarray(
            self.pipeline.named_steps["preprocess"].transform(X_raw),
            dtype=np.float64,
        )
        probs = np.asarray(self.pipeline.predict_proba(X_raw)[:, self.pos_class_idx], dtype=np.float64)

        sv_raw = self._explainer.shap_values(Xt)
        if isinstance(sv_raw, list):
            sv = np.asarray(sv_raw[self.pos_class_idx], dtype=np.float64)
        else:
            arr = np.asarray(sv_raw, dtype=np.float64)
            if arr.ndim == 3:
                sv = arr[:, :, self.pos_class_idx]
            else:
                sv = arr

        if sv.ndim == 1:
            sv = sv.reshape(1, -1)

        self.mapping.validate_shap_width(sv.shape[1])

        raw_sums = self.base_value + np.sum(sv, axis=1)
        if self.output_space == "log_odds":
            reconstructed = _sigmoid(raw_sums)
        else:
            reconstructed = raw_sums

        errors = np.abs(reconstructed - probs)
        return ShapComputationResult(
            model_name=self.model_name,
            explainer_method=self.explainer_method,
            output_space=self.output_space,
            base_value=self.base_value,
            predicted_probabilities=probs,
            shap_values_transformed=sv,
            transformed_values=Xt,
            reconstructed_probabilities=reconstructed,
            additivity_abs_errors=errors,
        )

    def explain_single_dict(self, raw_features: dict[str, Any]) -> ShapComputationResult:
        row = raw_dict_to_matrix(raw_features, self.mapping.base_feature_columns)
        return self.explain_matrix(row)

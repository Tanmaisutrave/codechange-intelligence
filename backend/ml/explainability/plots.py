"""Reproducible SHAP matplotlib visualization generators (headless Agg)."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shap


def save_global_bar_plot(
    *,
    shap_values_matrix: np.ndarray,
    feature_names: Sequence[str],
    output_path: Path,
    title: str,
    max_display: int = 20,
) -> Path:
    """Save horizontal bar chart of mean absolute SHAP feature importance."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    mean_abs = np.mean(np.abs(shap_values_matrix), axis=0)
    top_idx = np.argsort(mean_abs)[-max_display:]

    names = [feature_names[i] for i in top_idx]
    vals = mean_abs[top_idx]

    plt.figure(figsize=(10, 7), dpi=160)
    plt.barh(names, vals, color="#2563eb", alpha=0.9)
    plt.xlabel("Mean |SHAP value| (impact on predicted defect risk)")
    plt.title(title)
    plt.grid(axis="x", linestyle="--", alpha=0.3)
    plt.tight_layout()
    plt.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close("all")
    return output_path


def save_summary_beeswarm_plot(
    *,
    shap_values_matrix: np.ndarray,
    feature_values_matrix: np.ndarray,
    feature_names: Sequence[str],
    output_path: Path,
    title: str,
    max_display: int = 20,
    seed: int = 42,
) -> Path:
    """Save SHAP summary beeswarm plot using reproducible settings."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.random.seed(seed)
    plt.figure(figsize=(10, 8), dpi=160)
    shap.summary_plot(
        shap_values_matrix,
        features=feature_values_matrix,
        feature_names=list(feature_names),
        max_display=max_display,
        show=False,
    )
    plt.title(title)
    plt.tight_layout()
    plt.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close("all")
    return output_path


def save_local_waterfall_plot(
    *,
    base_value: float,
    shap_row: np.ndarray,
    data_row: np.ndarray,
    feature_names: Sequence[str],
    output_path: Path,
    title: str,
    max_display: int = 15,
) -> Path:
    """Save local SHAP waterfall explanation plot for an individual commit."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    exp = shap.Explanation(
        values=np.asarray(shap_row, dtype=np.float64),
        base_values=float(base_value),
        data=np.asarray(data_row, dtype=np.float64),
        feature_names=list(feature_names),
    )
    plt.figure(figsize=(10, 6), dpi=160)
    shap.plots.waterfall(exp, max_display=max_display, show=False)
    plt.title(title, fontsize=11)
    plt.tight_layout()
    plt.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close("all")
    return output_path


def save_local_force_plot(
    *,
    base_value: float,
    shap_row: np.ndarray,
    data_row: np.ndarray,
    feature_names: Sequence[str],
    output_path: Path,
) -> tuple[bool, str | None]:
    """Render static matplotlib SHAP force plot when supported cleanly."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        rounded_data = np.round(np.asarray(data_row, dtype=np.float64), 3)
        fig = shap.plots.force(
            float(base_value),
            np.asarray(shap_row, dtype=np.float64),
            rounded_data,
            feature_names=list(feature_names),
            matplotlib=True,
            show=False,
        )
        if fig is not None:
            fig.savefig(output_path, dpi=160, bbox_inches="tight")
        else:
            plt.savefig(output_path, dpi=160, bbox_inches="tight")
        plt.close("all")
        return True, None
    except Exception as exc:
        plt.close("all")
        return False, f"Force plot skipped due to matplotlib rendering error: {exc}"

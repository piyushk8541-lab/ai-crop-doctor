"""
baseline_ml.py — Classical Machine Learning Baseline for Crop Disease Classification.

Extracts interpretable handcrafted plant-pathology features:
- HSV color histograms (hue, saturation, value)
- RGB channel moments (mean, std, skewness proxy)
- Plant health ratios (healthy green, yellow chlorosis, brown/dark necrosis, powdery white)
- Texture & edge statistics (Laplacian sharpness, Sobel gradient stats, co-occurrence contrast/homogeneity)

Trains and compares Random Forest and XGBoost (falling back cleanly to
scikit-learn HistGradientBoostingClassifier when xgboost is not installed).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

try:
    import xgboost as xgb

    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False

logger = logging.getLogger(__name__)


def extract_handcrafted_features(image_rgb: np.ndarray, size: int = 128, hist_bins: int = 16) -> np.ndarray:
    """
    Extract a fixed-length float32 feature vector from an HxWx3 RGB uint8 leaf image.

    Returns a 1D vector of length:
      3 * hist_bins (HSV histograms = 48)
      + 6 (RGB mean & std)
      + 6 (HSV mean & std)
      + 5 (pathology color masks: green, yellow, brown_dark, orange_rust, pale_white)
      + 6 (texture: Laplacian var, Sobel mean/std, horizontal/vertical diff contrast & homogeneity)
      = 71 features (default hist_bins=16).
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError(f"Expected HxWx3 RGB image, got {image_rgb.shape}")

    resized = cv2.resize(image_rgb, (size, size), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(resized, cv2.COLOR_RGB2HSV)

    # 1. Normalized HSV histograms
    h_hist = cv2.calcHist([hsv], [0], None, [hist_bins], [0, 180]).flatten()
    s_hist = cv2.calcHist([hsv], [1], None, [hist_bins], [0, 256]).flatten()
    v_hist = cv2.calcHist([hsv], [2], None, [hist_bins], [0, 256]).flatten()
    total_px = float(size * size)
    hsv_hist = np.concatenate([h_hist, s_hist, v_hist]) / max(total_px, 1.0)

    # 2. RGB & HSV channel statistics
    rgb_f = resized.astype(np.float32) / 255.0
    hsv_f = hsv.astype(np.float32)
    hsv_f[:, :, 0] /= 180.0
    hsv_f[:, :, 1:] /= 255.0
    rgb_stats = np.concatenate([rgb_f.mean(axis=(0, 1)), rgb_f.std(axis=(0, 1))])
    hsv_stats = np.concatenate([hsv_f.mean(axis=(0, 1)), hsv_f.std(axis=(0, 1))])

    # 3. Plant pathology color ratios (OpenCV H range: 0..179)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    green_mask = (h >= 32) & (h <= 92) & (s >= 35) & (v >= 35)
    yellow_mask = (h >= 20) & (h < 35) & (s >= 50) & (v >= 70)
    orange_rust_mask = (h >= 10) & (h < 24) & (s >= 90) & (v >= 80)
    brown_dark_mask = ((h <= 25) | (h >= 160)) & (s >= 25) & (v >= 15) & (v <= 140)
    pale_white_mask = (s <= 40) & (v >= 175)

    ratios = np.array(
        [
            green_mask.mean(),
            yellow_mask.mean(),
            brown_dark_mask.mean(),
            orange_rust_mask.mean(),
            pale_white_mask.mean(),
        ],
        dtype=np.float32,
    )

    # 4. Texture & GLCM-inspired neighbor statistics
    gray = cv2.cvtColor(resized, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    lap_var = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = np.sqrt(gx * gx + gy * gy)

    dx = np.abs(gray[:, 1:] - gray[:, :-1])
    dy = np.abs(gray[1:, :] - gray[:-1, :])
    glcm_contrast = float(0.5 * ((dx * dx).mean() + (dy * dy).mean()))
    glcm_homogeneity = float(0.5 * ((1.0 / (1.0 + dx)).mean() + (1.0 / (1.0 + dy)).mean()))
    gray_entropy_proxy = float(gray.std())

    texture = np.array(
        [
            lap_var,
            float(grad_mag.mean()),
            float(grad_mag.std()),
            glcm_contrast,
            glcm_homogeneity,
            gray_entropy_proxy,
        ],
        dtype=np.float32,
    )

    return np.concatenate([hsv_hist, rgb_stats, hsv_stats, ratios, texture]).astype(np.float32)


class BaselineModel:
    """Classical ML baseline comparing Random Forest and Gradient Boosting / XGBoost."""

    def __init__(
        self,
        n_estimators: int = 120,
        max_depth: int = 12,
        random_state: int = 42,
    ) -> None:
        self.random_state = random_state
        self.rf = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        )
        if HAS_XGBOOST:
            self.boost_name = "xgboost"
            self.booster: Any = xgb.XGBClassifier(
                n_estimators=n_estimators,
                max_depth=min(max_depth, 6),
                learning_rate=0.08,
                random_state=random_state,
                eval_metric="mlogloss",
            )
        else:
            self.boost_name = "hist_gradient_boosting"
            self.booster = HistGradientBoostingClassifier(
                max_iter=n_estimators,
                max_depth=min(max_depth, 8),
                learning_rate=0.08,
                random_state=random_state,
            )
        self.class_names: Optional[List[str]] = None
        self.is_fitted = False

    def extract_features(self, image_rgb: np.ndarray) -> np.ndarray:
        """Extract handcrafted visual feature vector from a single RGB image."""
        return extract_handcrafted_features(image_rgb)

    def extract_batch(self, images: List[np.ndarray]) -> np.ndarray:
        """Extract features for a list of RGB images."""
        return np.vstack([self.extract_features(img) for img in images])

    def train(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        class_names: Optional[List[str]] = None,
    ) -> "BaselineModel":
        """Fit both Random Forest and Gradient Boosting / XGBoost classifiers."""
        self.class_names = class_names
        self.rf.fit(X_train, y_train)
        self.booster.fit(X_train, y_train)
        self.is_fitted = True
        return self

    def predict(self, X: np.ndarray, model: str = "rf") -> np.ndarray:
        """Predict class labels using `'rf'` or `'booster'`."""
        if not self.is_fitted:
            raise RuntimeError("BaselineModel has not been trained yet.")
        clf = self.rf if model == "rf" else self.booster
        return clf.predict(X)

    def predict_proba(self, X: np.ndarray, model: str = "rf") -> np.ndarray:
        """Predict class probabilities."""
        if not self.is_fitted:
            raise RuntimeError("BaselineModel has not been trained yet.")
        clf = self.rf if model == "rf" else self.booster
        return clf.predict_proba(X)

    def evaluate(self, X_test: np.ndarray, y_test: np.ndarray) -> Dict[str, Any]:
        """Compute accuracy, macro/weighted precision, recall, F1, and confusion matrices."""
        if not self.is_fitted:
            raise RuntimeError("BaselineModel has not been trained yet.")

        results: Dict[str, Any] = {}
        for name, clf in [("random_forest", self.rf), (self.boost_name, self.booster)]:
            y_pred = clf.predict(X_test)
            precision, recall, f1, _ = precision_recall_fscore_support(
                y_test, y_pred, average="macro", zero_division=0
            )
            w_precision, w_recall, w_f1, _ = precision_recall_fscore_support(
                y_test, y_pred, average="weighted", zero_division=0
            )
            results[name] = {
                "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
                "macro_precision": round(float(precision), 4),
                "macro_recall": round(float(recall), 4),
                "macro_f1": round(float(f1), 4),
                "weighted_precision": round(float(w_precision), 4),
                "weighted_recall": round(float(w_recall), 4),
                "weighted_f1": round(float(w_f1), 4),
                "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
                "classification_report": classification_report(
                    y_test,
                    y_pred,
                    target_names=self.class_names if self.class_names and len(self.class_names) == len(np.unique(y_test)) else None,
                    zero_division=0,
                ),
            }
        return results

    def save(self, path: str | Path) -> Path:
        """Persist trained baseline artifact with joblib."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "rf": self.rf,
                "booster": self.booster,
                "boost_name": self.boost_name,
                "class_names": self.class_names,
                "is_fitted": self.is_fitted,
            },
            target,
        )
        return target

    @classmethod
    def load(cls, path: str | Path) -> "BaselineModel":
        """Load persisted baseline artifact."""
        payload = joblib.load(path)
        instance = cls()
        instance.rf = payload["rf"]
        instance.booster = payload["booster"]
        instance.boost_name = payload["boost_name"]
        instance.class_names = payload["class_names"]
        instance.is_fitted = payload["is_fitted"]
        return instance

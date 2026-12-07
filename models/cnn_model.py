"""
models/cnn_model.py — Computer Vision Models, Trainer & Inference Engine.

Implements:
1. PyTorch architectures (when `torch` and `torchvision` are installed):
   - `CropDiseaseCNN(backbone="resnet50")` — Transfer learning with ResNet50
   - `CropDiseaseCNN(backbone="mobilenet_v3_large" | "mobilenet_v3_small")` — Lightweight mobile model
   - `CustomCropCNN` — 4-block Conv2D (32->64->128->256) + BatchNorm + MaxPool + GAP baseline CNN
   - `Trainer` — Training/validation loops, AdamW + CosineAnnealingLR, early stopping, checkpoint saving,
     and full test evaluation (confusion matrix, precision, recall, F1-score) without test leakage.
2. OpenCV Leaf Pathology Visual Analyzer (`analyze_leaf_visuals`) — Real foreground leaf segmentation
   measuring green health coverage, chlorosis (yellowing), rust pustule orange-yellow ratio, brown/dark
   necrotic lesions, gray-white blast centers, sharpness (Laplacian variance), and brightness.
3. `CropDiseasePredictor` — Production inference wrapper with:
   - Automatic PyTorch checkpoint loading when a trained `.pth` checkpoint exists
   - Clearly labelled **Demo Mode** (`model_mode="demo"`) when no trained checkpoint is available
   - **Unknown / Non-leaf / Low-confidence Rejection** via confidence threshold, Shannon entropy,
     and vegetation coverage sanity checks.
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter

try:
    import cv2

    HAS_CV2 = True
except ImportError:
    cv2 = None  # type: ignore[assignment]
    HAS_CV2 = False

try:
    from sklearn.metrics import (
        accuracy_score,
        classification_report,
        confusion_matrix,
        precision_recall_fscore_support,
    )
except ImportError:
    accuracy_score = None  # type: ignore[assignment]
    classification_report = None  # type: ignore[assignment]
    confusion_matrix = None  # type: ignore[assignment]
    precision_recall_fscore_support = None  # type: ignore[assignment]

from models.disease_catalog import (
    DEMO_MODE_NOTICE_EN,
    DEMO_MODE_NOTICE_HI,
    DISCLAIMER_EN,
    DISCLAIMER_HI,
    get_disease_info,
)

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torchvision import models as tv_models
    from torchvision import transforms as tv_transforms

    HAS_TORCH = True
except ImportError:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    optim = None  # type: ignore[assignment]
    tv_models = None  # type: ignore[assignment]
    tv_transforms = None  # type: ignore[assignment]
    HAS_TORCH = False

logger = logging.getLogger(__name__)


def _shannon_entropy(probs: np.ndarray) -> float:
    """Compute Shannon entropy in nats for uncertainty / OOD estimation."""
    clipped = np.clip(probs.astype(np.float64), 1e-12, 1.0)
    return float(-np.sum(clipped * np.log(clipped)))


def _softmax(scores: Dict[str, float], temperature: float = 1.0) -> Dict[str, float]:
    keys = list(scores.keys())
    vals = np.array([scores[k] / max(temperature, 1e-6) for k in keys], dtype=np.float64)
    vals -= vals.max()
    exps = np.exp(vals)
    probs = exps / exps.sum()
    return {k: float(p) for k, p in zip(keys, probs)}


def _fill_mask_holes_numpy(mask_u8: np.ndarray) -> np.ndarray:
    """Fill internal holes in a 2D binary mask using border flood-fill (pure Python/NumPy)."""
    from collections import deque

    h_dim, w_dim = mask_u8.shape
    background = np.zeros((h_dim, w_dim), dtype=bool)
    queue: deque[Tuple[int, int]] = deque()
    for x in range(w_dim):
        if mask_u8[0, x] == 0:
            background[0, x] = True
            queue.append((0, x))
        if mask_u8[h_dim - 1, x] == 0 and not background[h_dim - 1, x]:
            background[h_dim - 1, x] = True
            queue.append((h_dim - 1, x))
    for y in range(1, h_dim - 1):
        if mask_u8[y, 0] == 0:
            background[y, 0] = True
            queue.append((y, 0))
        if mask_u8[y, w_dim - 1] == 0 and not background[y, w_dim - 1]:
            background[y, w_dim - 1] = True
            queue.append((y, w_dim - 1))

    while queue:
        cy, cx = queue.popleft()
        if cy > 0 and not background[cy - 1, cx] and mask_u8[cy - 1, cx] == 0:
            background[cy - 1, cx] = True
            queue.append((cy - 1, cx))
        if cy + 1 < h_dim and not background[cy + 1, cx] and mask_u8[cy + 1, cx] == 0:
            background[cy + 1, cx] = True
            queue.append((cy + 1, cx))
        if cx > 0 and not background[cy, cx - 1] and mask_u8[cy, cx - 1] == 0:
            background[cy, cx - 1] = True
            queue.append((cy, cx - 1))
        if cx + 1 < w_dim and not background[cy, cx + 1] and mask_u8[cy, cx + 1] == 0:
            background[cy, cx + 1] = True
            queue.append((cy, cx + 1))

    return (~background).astype(np.uint8)


def _count_components_numpy(binary_mask: np.ndarray) -> Tuple[int, int]:
    """Count distinct lesion spots (12..4500 px) and large blotches (>650 px) via BFS."""
    from collections import deque

    ys, xs = np.nonzero(binary_mask)
    if len(ys) == 0:
        return 0, 0
    h_dim, w_dim = binary_mask.shape
    visited = np.zeros((h_dim, w_dim), dtype=bool)
    spots = 0
    blotches = 0
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        visited[sy, sx] = True
        queue: deque[Tuple[int, int]] = deque([(sy, sx)])
        area = 0
        while queue:
            cy, cx = queue.popleft()
            area += 1
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h_dim and 0 <= nx < w_dim and not visited[ny, nx] and binary_mask[ny, nx]:
                    visited[ny, nx] = True
                    queue.append((ny, nx))
        if 12 <= area <= 4500:
            spots += 1
        if area > 650:
            blotches += 1
    return spots, blotches


def _analyze_leaf_visuals_pillow(image_rgb: np.ndarray) -> Dict[str, Any]:
    """Pure Pillow + NumPy fallback used on lightweight serverless runtimes without OpenCV."""
    orig_h, orig_w = image_rgb.shape[:2]
    pil_work = Image.fromarray(image_rgb.astype(np.uint8), mode="RGB").resize(
        (256, 256), Image.Resampling.BILINEAR
    )
    hsv_pil = np.asarray(pil_work.convert("HSV"), dtype=np.uint8)
    # Match OpenCV HSV ranges: H in [0, 179], S in [0, 255], V in [0, 255]
    h = ((hsv_pil[:, :, 0].astype(np.uint16) * 179) // 255).astype(np.uint8)
    s = hsv_pil[:, :, 1]
    v = hsv_pil[:, :, 2]

    work_f = np.asarray(pil_work, dtype=np.float64)
    gray = 0.299 * work_f[:, :, 0] + 0.587 * work_f[:, :, 1] + 0.114 * work_f[:, :, 2]

    # 4-neighbor discrete Laplacian matching cv2.Laplacian(..., ksize=1)
    lap = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - 4.0 * gray[1:-1, 1:-1]
    )
    sharpness_laplacian = float(lap.var())
    brightness_mean = float(gray.mean())
    contrast_std = float(gray.std())
    is_blurry = sharpness_laplacian < 35.0
    is_too_dark = brightness_mean < 28.0
    is_too_bright = brightness_mean > 240.0

    veg_mask = ((h >= 24) & (h <= 96) & (s >= 28) & (v >= 28)).astype(np.uint8)
    raw_veg_ratio = float(veg_mask.mean())

    # Morphological opening (5x5) + closing (11x11) via Pillow rank filters
    veg_img = Image.fromarray(veg_mask * 255, mode="L")
    opened = veg_img.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    closed = opened.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.MinFilter(11))
    closed_arr = (np.asarray(closed) > 127).astype(np.uint8)

    # Fill internal necrotic/gray holes at 128x128 for fast serverless execution
    small_closed = (
        np.asarray(
            Image.fromarray(closed_arr * 255, mode="L").resize((128, 128), Image.Resampling.NEAREST)
        )
        > 127
    ).astype(np.uint8)
    filled_small = _fill_mask_holes_numpy(small_closed)
    leaf_img = Image.fromarray(filled_small * 255, mode="L").resize((256, 256), Image.Resampling.NEAREST)
    leaf_mask = (np.asarray(leaf_img) > 127).astype(np.uint8)

    eroded_img = leaf_img.filter(ImageFilter.MinFilter(7))
    interior_mask = (np.asarray(eroded_img) > 127).astype(np.uint8)
    if interior_mask.sum() < 500:
        interior_mask = leaf_mask

    leaf_px = int(interior_mask.sum())
    total_px = float(256 * 256)
    leaf_coverage = float(leaf_mask.sum() / total_px)

    if leaf_px > 200:
        lm = interior_mask.astype(bool)
        lh, ls, lv = h[lm], s[lm], v[lm]
        healthy_green = float(((lh >= 33) & (lh <= 92) & (ls >= 35) & (lv >= 38)).mean())
        chlorosis_yellow = float(((lh >= 19) & (lh < 33) & (ls >= 50) & (lv >= 85)).mean())
        rust_orange_yellow = float(((lh >= 12) & (lh < 29) & (ls >= 95) & (lv >= 105)).mean())
        necrosis_brown_dark = float(
            ((((lh <= 22) | (lh >= 152)) & (ls >= 24) & (lv <= 135)) | ((lv <= 52) & (ls <= 95))).mean()
        )
        gray_white_lesion = float(((ls <= 46) & (lv >= 125) & (lv <= 235)).mean())

        # 3x3 Sobel gradient anisotropy
        g_pad = np.pad(gray, 1, mode="edge")
        gx_arr = np.abs(
            (g_pad[:-2, 2:] + 2.0 * g_pad[1:-1, 2:] + g_pad[2:, 2:])
            - (g_pad[:-2, :-2] + 2.0 * g_pad[1:-1, :-2] + g_pad[2:, :-2])
        )
        gy_arr = np.abs(
            (g_pad[2:, :-2] + 2.0 * g_pad[2:, 1:-1] + g_pad[2:, 2:])
            - (g_pad[:-2, :-2] + 2.0 * g_pad[:-2, 1:-1] + g_pad[:-2, 2:])
        )
        gx = float(gx_arr[lm].mean())
        gy = float(gy_arr[lm].mean())
        stripe_anisotropy = float(abs(gx - gy) / max(gx + gy, 1e-5))

        lesion_binary = (
            ((h <= 28) & (s >= 30) & (v <= 170)) | ((v <= 60) & (s <= 95)) | ((s <= 46) & (v >= 130))
        ) & lm
        distinct_lesion_spots, large_blotches = _count_components_numpy(lesion_binary)
    else:
        healthy_green = 0.0
        chlorosis_yellow = 0.0
        rust_orange_yellow = 0.0
        necrosis_brown_dark = 0.0
        gray_white_lesion = 0.0
        stripe_anisotropy = 0.0
        distinct_lesion_spots = 0
        large_blotches = 0

    is_likely_plant = raw_veg_ratio >= 0.09 and leaf_coverage >= 0.06
    damaged_ratio = min(1.0, chlorosis_yellow + necrosis_brown_dark + gray_white_lesion * 0.85)

    quality_issues: List[str] = []
    if is_blurry:
        quality_issues.append("blurry_image")
    if is_too_dark:
        quality_issues.append("low_brightness")
    if is_too_bright:
        quality_issues.append("overexposed")
    if not is_likely_plant:
        quality_issues.append("insufficient_foliage_detected")

    return {
        "width": orig_w,
        "height": orig_h,
        "sharpness_score": round(min(100.0, sharpness_laplacian / 25.0), 1),
        "laplacian_variance": round(sharpness_laplacian, 1),
        "brightness": round(brightness_mean, 1),
        "contrast": round(contrast_std, 1),
        "vegetation_coverage_pct": round(raw_veg_ratio * 100.0, 1),
        "leaf_mask_coverage_pct": round(leaf_coverage * 100.0, 1),
        "healthy_green_pct": round(healthy_green * 100.0, 1),
        "chlorosis_yellow_pct": round(chlorosis_yellow * 100.0, 1),
        "rust_pustule_pct": round(rust_orange_yellow * 100.0, 1),
        "necrosis_lesion_pct": round(necrosis_brown_dark * 100.0, 1),
        "gray_white_patch_pct": round(gray_white_lesion * 100.0, 1),
        "estimated_damaged_pct": round(damaged_ratio * 100.0, 1),
        "stripe_anisotropy": round(stripe_anisotropy, 3),
        "distinct_lesion_spots": int(distinct_lesion_spots),
        "large_blotches": int(large_blotches),
        "is_likely_plant": bool(is_likely_plant),
        "is_blurry": bool(is_blurry),
        "quality_issues": quality_issues,
    }


def analyze_leaf_visuals(image_rgb: np.ndarray) -> Dict[str, Any]:
    """
    Perform leaf segmentation and pathology color/texture analysis.

    Uses OpenCV morphological closing + largest-contour hole filling when `cv2`
    is installed, or falls back transparently to a pure Pillow + NumPy implementation
    on lightweight serverless deployments.
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError(f"Expected HxWx3 RGB image, got shape {image_rgb.shape}")
    if not HAS_CV2:
        return _analyze_leaf_visuals_pillow(image_rgb)

    orig_h, orig_w = image_rgb.shape[:2]
    work = cv2.resize(image_rgb, (256, 256), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(work, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(work, cv2.COLOR_RGB2GRAY)

    # Image quality checks
    sharpness_laplacian = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness_mean = float(gray.mean())
    contrast_std = float(gray.std())
    is_blurry = sharpness_laplacian < 35.0
    is_too_dark = brightness_mean < 28.0
    is_too_bright = brightness_mean > 240.0

    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Vegetation mask (green + yellowish-green foliage)
    veg_mask = ((h >= 24) & (h <= 96) & (s >= 28) & (v >= 28)).astype(np.uint8)
    raw_veg_ratio = float(veg_mask.mean())

    # Morphological closing + contour fill to capture necrotic/gray holes INSIDE the leaf blade
    # Use moderate kernel (11x11) so brown soil between separate leaflets is NOT bridged into leaf_mask
    kernel_lg = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    kernel_sm = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    cleaned_veg = cv2.morphologyEx(veg_mask, cv2.MORPH_OPEN, kernel_sm)
    closed_leaf = cv2.morphologyEx(cleaned_veg, cv2.MORPH_CLOSE, kernel_lg)

    contours, _ = cv2.findContours(closed_leaf, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    leaf_mask = np.zeros_like(closed_leaf)
    for cnt in contours:
        if cv2.contourArea(cnt) >= 400:
            cv2.drawContours(leaf_mask, [cnt], -1, 1, thickness=cv2.FILLED)

    # Slightly erode leaf interior to avoid warm soil background rim bleeding into leaf stats
    erode_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    interior_mask = cv2.erode(leaf_mask, erode_k, iterations=1)
    if interior_mask.sum() < 500:
        interior_mask = leaf_mask

    leaf_px = int(interior_mask.sum())
    total_px = float(256 * 256)
    leaf_coverage = float(leaf_mask.sum() / total_px)

    if leaf_px > 200:
        lm = interior_mask.astype(bool)
        lh, ls, lv = h[lm], s[lm], v[lm]
        healthy_green = float(((lh >= 33) & (lh <= 92) & (ls >= 35) & (lv >= 38)).mean())
        chlorosis_yellow = float(((lh >= 19) & (lh < 33) & (ls >= 50) & (lv >= 85)).mean())
        rust_orange_yellow = float(((lh >= 12) & (lh < 29) & (ls >= 95) & (lv >= 105)).mean())
        necrosis_brown_dark = float(
            ((((lh <= 22) | (lh >= 152)) & (ls >= 24) & (lv <= 135)) | ((lv <= 52) & (ls <= 95))).mean()
        )
        gray_white_lesion = float(((ls <= 46) & (lv >= 125) & (lv <= 235)).mean())

        # Linear stripe score (horizontal/vertical gradient anisotropy for rust stripes vs spots)
        gx = np.abs(cv2.Sobel(gray.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3))[lm].mean()
        gy = np.abs(cv2.Sobel(gray.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3))[lm].mean()
        stripe_anisotropy = float(abs(gx - gy) / max(gx + gy, 1e-5))

        # Check concentric/spot edge density inside yellow+brown lesions
        lesion_binary = (
            ((h <= 28) & (s >= 30) & (v <= 170)) | ((v <= 60) & (s <= 95)) | ((s <= 46) & (v >= 130))
        ) & lm
        lesion_contours, _ = cv2.findContours(lesion_binary.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        distinct_lesion_spots = sum(1 for c in lesion_contours if 12 <= cv2.contourArea(c) <= 4500)
        large_blotches = sum(1 for c in lesion_contours if cv2.contourArea(c) > 650)
    else:
        healthy_green = 0.0
        chlorosis_yellow = 0.0
        rust_orange_yellow = 0.0
        necrosis_brown_dark = 0.0
        gray_white_lesion = 0.0
        stripe_anisotropy = 0.0
        distinct_lesion_spots = 0
        large_blotches = 0

    is_likely_plant = raw_veg_ratio >= 0.09 and leaf_coverage >= 0.06
    damaged_ratio = min(1.0, chlorosis_yellow + necrosis_brown_dark + gray_white_lesion * 0.85)

    quality_issues: List[str] = []
    if is_blurry:
        quality_issues.append("blurry_image")
    if is_too_dark:
        quality_issues.append("low_brightness")
    if is_too_bright:
        quality_issues.append("overexposed")
    if not is_likely_plant:
        quality_issues.append("insufficient_foliage_detected")

    return {
        "width": orig_w,
        "height": orig_h,
        "sharpness_score": round(min(100.0, sharpness_laplacian / 25.0), 1),
        "laplacian_variance": round(sharpness_laplacian, 1),
        "brightness": round(brightness_mean, 1),
        "contrast": round(contrast_std, 1),
        "vegetation_coverage_pct": round(raw_veg_ratio * 100.0, 1),
        "leaf_mask_coverage_pct": round(leaf_coverage * 100.0, 1),
        "healthy_green_pct": round(healthy_green * 100.0, 1),
        "chlorosis_yellow_pct": round(chlorosis_yellow * 100.0, 1),
        "rust_pustule_pct": round(rust_orange_yellow * 100.0, 1),
        "necrosis_lesion_pct": round(necrosis_brown_dark * 100.0, 1),
        "gray_white_patch_pct": round(gray_white_lesion * 100.0, 1),
        "estimated_damaged_pct": round(damaged_ratio * 100.0, 1),
        "stripe_anisotropy": round(stripe_anisotropy, 3),
        "distinct_lesion_spots": int(distinct_lesion_spots),
        "large_blotches": int(large_blotches),
        "is_likely_plant": bool(is_likely_plant),
        "is_blurry": bool(is_blurry),
        "quality_issues": quality_issues,
    }


# ---------------------------------------------------------------------------
# PyTorch Model Definitions & Trainer (ResNet50, MobileNetV3, CustomCropCNN)
# ---------------------------------------------------------------------------
if HAS_TORCH:

    class CustomCropCNN(nn.Module):
        """
        Lightweight 4-block CNN matching the specification:
        Conv(32)->Conv(64)->Conv(128)->Conv(256) + BatchNorm + MaxPool + GAP + MLP.
        """

        def __init__(self, num_classes: int = 38, dropout: float = 0.5) -> None:
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(3, 32, kernel_size=3, padding=1),
                nn.BatchNorm2d(32),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2, 2),
                nn.Conv2d(32, 64, kernel_size=3, padding=1),
                nn.BatchNorm2d(64),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2, 2),
                nn.Conv2d(64, 128, kernel_size=3, padding=1),
                nn.BatchNorm2d(128),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2, 2),
                nn.Conv2d(128, 256, kernel_size=3, padding=1),
                nn.BatchNorm2d(256),
                nn.ReLU(inplace=True),
                nn.AdaptiveAvgPool2d((1, 1)),
            )
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Dropout(dropout),
                nn.Linear(256, 128),
                nn.ReLU(inplace=True),
                nn.Dropout(max(0.1, dropout - 0.2)),
                nn.Linear(128, num_classes),
            )

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            return self.classifier(self.features(x))

    class CropDiseaseCNN(nn.Module):
        """
        Transfer-learning classifier supporting:
        - `resnet50` (high accuracy server model)
        - `mobilenet_v3_large` (fast edge/mobile alternative)
        - `mobilenet_v3_small` (ultra-lightweight offline model)
        - `custom` (4-block CustomCropCNN trained from scratch)
        """

        def __init__(
            self,
            num_classes: int = 38,
            backbone: str = "resnet50",
            pretrained: bool = True,
            dropout: float = 0.5,
            freeze_backbone: bool = False,
        ) -> None:
            super().__init__()
            self.num_classes = num_classes
            self.backbone_name = backbone

            if backbone == "resnet50":
                weights = tv_models.ResNet50_Weights.IMAGENET1K_V2 if pretrained else None
                net = tv_models.resnet50(weights=weights)
                if freeze_backbone:
                    for param in net.parameters():
                        param.requires_grad = False
                in_features = net.fc.in_features
                net.fc = nn.Sequential(
                    nn.Dropout(dropout),
                    nn.Linear(in_features, 256),
                    nn.ReLU(inplace=True),
                    nn.Dropout(max(0.1, dropout - 0.2)),
                    nn.Linear(256, num_classes),
                )
                self.model = net
            elif backbone == "mobilenet_v3_large":
                weights = tv_models.MobileNet_V3_Large_Weights.IMAGENET1K_V2 if pretrained else None
                net = tv_models.mobilenet_v3_large(weights=weights)
                if freeze_backbone:
                    for param in net.features.parameters():
                        param.requires_grad = False
                in_features = net.classifier[-1].in_features
                net.classifier[-1] = nn.Linear(in_features, num_classes)
                self.model = net
            elif backbone == "mobilenet_v3_small":
                weights = tv_models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
                net = tv_models.mobilenet_v3_small(weights=weights)
                if freeze_backbone:
                    for param in net.features.parameters():
                        param.requires_grad = False
                in_features = net.classifier[-1].in_features
                net.classifier[-1] = nn.Linear(in_features, num_classes)
                self.model = net
            elif backbone == "custom":
                self.model = CustomCropCNN(num_classes=num_classes, dropout=dropout)
            else:
                raise ValueError(
                    f"Unsupported backbone '{backbone}'. Choose from: resnet50, mobilenet_v3_large, mobilenet_v3_small, custom."
                )

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            return self.model(x)

    class Trainer:
        """PyTorch trainer with AdamW, cosine LR schedule, checkpointing, and holdout test evaluation."""

        def __init__(
            self,
            model: nn.Module,
            train_loader: Any,
            val_loader: Any,
            lr: float = 1e-4,
            weight_decay: float = 1e-4,
            max_epochs: int = 30,
            device: Optional[str] = None,
            checkpoint_dir: str | Path = "models/checkpoints",
            class_names: Optional[List[str]] = None,
        ) -> None:
            resolved_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
            self.device = torch.device(resolved_device)
            self.model = model.to(self.device)
            self.train_loader = train_loader
            self.val_loader = val_loader
            self.criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
            self.optimizer = optim.AdamW(
                filter(lambda p: p.requires_grad, self.model.parameters()),
                lr=lr,
                weight_decay=weight_decay,
            )
            self.scheduler = optim.lr_scheduler.CosineAnnealingLR(self.optimizer, T_max=max(max_epochs, 1))
            self.checkpoint_dir = Path(checkpoint_dir)
            self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
            self.class_names = class_names or []
            self.best_val_f1 = -1.0

        def train_epoch(self) -> float:
            self.model.train()
            total_loss = 0.0
            batches = 0
            for images, labels in self.train_loader:
                images, labels = images.to(self.device), labels.to(self.device)
                self.optimizer.zero_grad(set_to_none=True)
                outputs = self.model(images)
                loss = self.criterion(outputs, labels)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=2.0)
                self.optimizer.step()
                total_loss += float(loss.item())
                batches += 1
            self.scheduler.step()
            return total_loss / max(batches, 1)

        @torch.no_grad()
        def evaluate(self, loader: Optional[Any] = None) -> Dict[str, Any]:
            """Evaluate strictly on validation or held-out test loader (never called to update weights)."""
            target_loader = loader if loader is not None else self.val_loader
            self.model.eval()
            all_preds: List[int] = []
            all_labels: List[int] = []
            total_loss = 0.0
            batches = 0

            for images, labels in target_loader:
                images, labels = images.to(self.device), labels.to(self.device)
                logits = self.model(images)
                loss = self.criterion(logits, labels)
                preds = torch.argmax(logits, dim=1)
                all_preds.extend(preds.cpu().tolist())
                all_labels.extend(labels.cpu().tolist())
                total_loss += float(loss.item())
                batches += 1

            y_true = np.array(all_labels)
            y_pred = np.array(all_preds)
            precision, recall, f1, _ = precision_recall_fscore_support(
                y_true, y_pred, average="macro", zero_division=0
            )
            w_prec, w_rec, w_f1, _ = precision_recall_fscore_support(
                y_true, y_pred, average="weighted", zero_division=0
            )
            return {
                "loss": round(total_loss / max(batches, 1), 4),
                "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
                "macro_precision": round(float(precision), 4),
                "macro_recall": round(float(recall), 4),
                "macro_f1": round(float(f1), 4),
                "weighted_precision": round(float(w_prec), 4),
                "weighted_recall": round(float(w_rec), 4),
                "weighted_f1": round(float(w_f1), 4),
                "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
                "classification_report": classification_report(
                    y_true,
                    y_pred,
                    target_names=self.class_names if len(self.class_names) == len(np.unique(y_true)) else None,
                    zero_division=0,
                ),
            }

        def save_checkpoint(self, filename: str, epoch: int, metrics: Dict[str, Any]) -> Path:
            path = self.checkpoint_dir / filename
            backbone = getattr(self.model, "backbone_name", "custom")
            num_classes = getattr(self.model, "num_classes", len(self.class_names))
            torch.save(
                {
                    "epoch": epoch,
                    "backbone": backbone,
                    "num_classes": num_classes,
                    "class_names": self.class_names,
                    "model_state_dict": self.model.state_dict(),
                    "optimizer_state_dict": self.optimizer.state_dict(),
                    "metrics": {k: v for k, v in metrics.items() if k != "classification_report"},
                },
                path,
            )
            return path

        def fit(self, epochs: int = 20, patience: int = 6) -> Dict[str, Any]:
            history: List[Dict[str, Any]] = []
            epochs_without_improvement = 0
            best_ckpt: Optional[Path] = None

            for epoch in range(1, epochs + 1):
                train_loss = self.train_epoch()
                val_metrics = self.evaluate(self.val_loader)
                row = {
                    "epoch": epoch,
                    "train_loss": round(train_loss, 4),
                    "val_loss": val_metrics["loss"],
                    "val_accuracy": val_metrics["accuracy"],
                    "val_macro_f1": val_metrics["macro_f1"],
                }
                history.append(row)
                logger.info(
                    "Epoch %d/%d — train_loss=%.4f val_loss=%.4f val_acc=%.4f val_f1=%.4f",
                    epoch,
                    epochs,
                    train_loss,
                    val_metrics["loss"],
                    val_metrics["accuracy"],
                    val_metrics["macro_f1"],
                )
                if val_metrics["macro_f1"] > self.best_val_f1:
                    self.best_val_f1 = val_metrics["macro_f1"]
                    best_ckpt = self.save_checkpoint("best_model.pth", epoch, val_metrics)
                    epochs_without_improvement = 0
                else:
                    epochs_without_improvement += 1
                    if epochs_without_improvement >= patience:
                        logger.info("Early stopping triggered at epoch %d.", epoch)
                        break

            return {
                "best_val_macro_f1": round(self.best_val_f1, 4),
                "best_checkpoint": str(best_ckpt) if best_ckpt else None,
                "history": history,
            }

else:

    class CustomCropCNN:  # type: ignore[no-redef]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise RuntimeError(
                "PyTorch is not installed in this runtime. Install `torch` and `torchvision` "
                "to construct or train CustomCropCNN."
            )

    class CropDiseaseCNN:  # type: ignore[no-redef]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise RuntimeError(
                "PyTorch is not installed in this runtime. Install `torch` and `torchvision` "
                "to construct or train CropDiseaseCNN (see README.md training instructions)."
            )

    class Trainer:  # type: ignore[no-redef]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise RuntimeError(
                "PyTorch is not installed in this runtime. Install `torch` and `torchvision` to run Trainer."
            )


# ---------------------------------------------------------------------------
# Unified Inference Predictor (Trained PyTorch Checkpoint OR Honest Demo Mode)
# ---------------------------------------------------------------------------
class CropDiseasePredictor:
    """
    Production-ready predictor with unknown-disease rejection and explicit Demo Mode.

    - If `torch` is installed AND `checkpoint_path` points to a valid `.pth` checkpoint,
      loads the trained ResNet50 / MobileNetV3 / CustomCropCNN weights.
    - Otherwise runs in clearly labelled `demo` mode driven by OpenCV leaf segmentation
      and plant-pathology color/lesion heuristics (never fabricating trained-model accuracy).
    """

    def __init__(
        self,
        checkpoint_path: Optional[str | Path] = None,
        class_mapping_path: str | Path = "data/metadata/class_mapping.json",
        backbone: str = "resnet50",
        confidence_threshold: float = 0.55,
        entropy_threshold: float = 2.1,
    ) -> None:
        self.checkpoint_path = Path(checkpoint_path) if checkpoint_path else None
        self.backbone = backbone
        self.confidence_threshold = confidence_threshold
        self.entropy_threshold = entropy_threshold
        self.class_names = self._load_class_mapping(class_mapping_path)
        self.model: Optional[Any] = None
        self.model_mode = "demo"
        self.model_version = "v1.0-demo-visual"
        self.eval_transform = None

        if HAS_TORCH and self.checkpoint_path and self.checkpoint_path.exists():
            try:
                self._load_torch_checkpoint(self.checkpoint_path)
            except Exception as exc:  # pragma: no cover - defensive load fallback
                logger.warning("Failed to load checkpoint %s (%s); falling back to demo mode.", checkpoint_path, exc)
                self.model = None
                self.model_mode = "demo"

    @staticmethod
    def _load_class_mapping(path: str | Path) -> List[str]:
        p = Path(path)
        if not p.exists():
            return [
                "Potato___Late_blight",
                "Potato___Early_blight",
                "Tomato___Early_blight",
                "Tomato___Late_blight",
                "Tomato___Bacterial_spot",
                "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
                "Tomato___healthy",
                "Rice___Leaf_Blast",
                "Rice___Bacterial_Leaf_Blight",
                "Rice___Brown_Spot",
                "Wheat___Yellow_Rust",
                "Corn_(maize)___Northern_Leaf_Blight",
            ]
        data = json.loads(p.read_text(encoding="utf-8"))
        classes = data.get("classes", {})
        return [classes[str(i)] for i in range(len(classes))]

    def _load_torch_checkpoint(self, path: Path) -> None:
        ckpt = torch.load(path, map_location="cpu")
        backbone = ckpt.get("backbone", self.backbone)
        class_names = ckpt.get("class_names") or self.class_names
        num_classes = ckpt.get("num_classes", len(class_names))

        net = CropDiseaseCNN(num_classes=num_classes, backbone=backbone, pretrained=False)
        state = ckpt.get("model_state_dict", ckpt)
        net.load_state_dict(state)
        net.eval()

        self.model = net
        self.class_names = class_names
        self.backbone = backbone
        mode_map = {
            "resnet50": "trained_resnet50",
            "mobilenet_v3_large": "trained_mobilenetv3",
            "mobilenet_v3_small": "trained_mobilenetv3",
            "custom": "trained_custom",
        }
        self.model_mode = mode_map.get(backbone, "trained_custom")
        self.model_version = f"v1.0-{backbone}-epoch{ckpt.get('epoch', '?')}"
        self.eval_transform = tv_transforms.Compose(
            [
                tv_transforms.Resize((224, 224)),
                tv_transforms.ToTensor(),
                tv_transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ]
        )
        logger.info("Loaded trained PyTorch model %s from %s", self.model_mode, path)

    def get_status(self) -> Dict[str, Any]:
        return {
            "model_mode": self.model_mode,
            "model_version": self.model_version,
            "backbone": self.backbone,
            "torch_available": HAS_TORCH,
            "trained_checkpoint_loaded": self.model is not None,
            "checkpoint_path": str(self.checkpoint_path) if self.checkpoint_path else None,
            "num_catalog_classes": len(self.class_names),
            "confidence_threshold": self.confidence_threshold,
            "entropy_threshold": self.entropy_threshold,
        }

    def predict(
        self,
        image_input: str | Path | Image.Image | np.ndarray,
        crop_hint: Optional[str] = None,
        visual_metrics: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Run crop disease screening with unknown/uncertain sample rejection."""
        image_rgb = self._to_rgb_array(image_input)
        metrics = visual_metrics if visual_metrics is not None else analyze_leaf_visuals(image_rgb)

        # Reject severely non-plant images regardless of mode
        if not metrics["is_likely_plant"]:
            return self._build_uncertain_result(
                reason_en="Insufficient green plant foliage detected in the photo. Please upload a close-up of a single crop leaf.",
                reason_hi="फ़ोटो में पर्याप्त हरी पत्ती नहीं मिली। कृपया किसी एक फसल की पत्ती की करीब से साफ फ़ोटो अपलोड करें।",
                confidence=0.18,
                entropy=2.4,
                metrics=metrics,
                top_predictions=[],
                crop_hint=crop_hint,
            )

        if self.model is not None and HAS_TORCH and self.eval_transform is not None:
            probs_dict = self._predict_torch(image_rgb)
        else:
            probs_dict = self._predict_demo_visual(metrics, crop_hint=crop_hint)

        sorted_preds = sorted(probs_dict.items(), key=lambda kv: kv[1], reverse=True)
        probs_arr = np.array([p for _, p in sorted_preds], dtype=np.float64)
        entropy = _shannon_entropy(probs_arr)

        top_key, top_conf = sorted_preds[0]
        # Slightly penalize confidence on blurry images; reject flat featureless frames
        if metrics["laplacian_variance"] < 8.0:
            return self._build_uncertain_result(
                reason_en="Image is too blurry or lacks visible leaf texture/veins. Please focus clearly on the crop leaf.",
                reason_hi="फ़ोटो बहुत धुंधली है या पत्ती की नसें/बनावट स्पष्ट नहीं हैं। कृपया साफ फोकस के साथ दोबारा फ़ोटो लें।",
                confidence=0.22,
                entropy=2.3,
                metrics=metrics,
                top_predictions=[],
                crop_hint=crop_hint,
            )
        if metrics["is_blurry"]:
            top_conf = max(0.25, top_conf * 0.72)

        top_3 = []
        for k, p in sorted_preds[:3]:
            info_k = get_disease_info(k, crop_hint=crop_hint)
            top_3.append(
                {
                    "disease_key": k,
                    "disease_name": info_k["name_en"],
                    "disease_name_hi": info_k["name_hi"],
                    "crop": info_k["crop_en"],
                    "confidence": round(float(p), 4),
                }
            )

        # Unknown disease / uncertain prediction rejection
        is_uncertain = (top_conf < self.confidence_threshold) or (entropy > self.entropy_threshold)
        if is_uncertain:
            reason_en = (
                "Low visual confidence or high ambiguity between candidate conditions. "
                "Human agronomist verification or a clearer photo is recommended."
            )
            reason_hi = (
                "संभावित रोगों के बीच स्पष्टता कम है। कृपया अधिक साफ फ़ोटो अपलोड करें "
                "या स्थानीय कृषि विज्ञान केंद्र (KVK) विशेषज्ञ से पुष्टि कराएं।"
            )
            return self._build_uncertain_result(
                reason_en=reason_en,
                reason_hi=reason_hi,
                confidence=round(float(top_conf), 4),
                entropy=round(float(entropy), 3),
                metrics=metrics,
                top_predictions=top_3,
                crop_hint=crop_hint,
            )

        info = get_disease_info(top_key, crop_hint=crop_hint)
        severity = self._estimate_severity(top_key, info["default_severity"], metrics)
        requires_human = bool(
            info.get("high_impact", False)
            or severity in {"high", "critical", "unknown"}
            or top_conf < 0.70
        )

        return {
            "disease_key": top_key,
            "disease_name": info["name_en"],
            "disease_name_hi": info["name_hi"],
            "crop_name": info["crop_en"],
            "crop_name_hi": info["crop_hi"],
            "pathogen": info["pathogen"],
            "confidence": round(float(top_conf), 4),
            "uncertainty_entropy": round(float(entropy), 3),
            "severity": severity,
            "is_uncertain": False,
            "rejection_reason_en": None,
            "rejection_reason_hi": None,
            "requires_human_verification": requires_human,
            "model_mode": self.model_mode,
            "model_version": self.model_version,
            "is_demo_mode": self.model_mode == "demo",
            "symptoms_en": info["symptoms_en"],
            "symptoms_hi": info["symptoms_hi"],
            "treatment_en": info["treatment_en"],
            "treatment_hi": info["treatment_hi"],
            "prevention_en": info["prevention_en"],
            "prevention_hi": info["prevention_hi"],
            "source": info["source"],
            "source_url": info["source_url"],
            "top_predictions": top_3,
            "visual_metrics": metrics,
            "disclaimer_en": DISCLAIMER_EN,
            "disclaimer_hi": DISCLAIMER_HI,
            "demo_notice_en": DEMO_MODE_NOTICE_EN if self.model_mode == "demo" else None,
            "demo_notice_hi": DEMO_MODE_NOTICE_HI if self.model_mode == "demo" else None,
        }

    def _predict_torch(self, image_rgb: np.ndarray) -> Dict[str, float]:
        pil_img = Image.fromarray(image_rgb)
        tensor = self.eval_transform(pil_img).unsqueeze(0)
        with torch.no_grad():
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1)[0].cpu().numpy()
        return {self.class_names[i]: float(probs[i]) for i in range(len(self.class_names))}

    def _predict_demo_visual(
        self,
        m: Dict[str, Any],
        crop_hint: Optional[str] = None,
    ) -> Dict[str, float]:
        """
        Interpretable visual heuristic scorer for clearly labelled Demo Mode.
        Combines segmented interior leaf pathology features with optional farmer crop hint.
        """
        green = m["healthy_green_pct"] / 100.0
        yellow = m["chlorosis_yellow_pct"] / 100.0
        rust = m["rust_pustule_pct"] / 100.0
        brown = m["necrosis_lesion_pct"] / 100.0
        gray_white = m["gray_white_patch_pct"] / 100.0
        damaged = m["estimated_damaged_pct"] / 100.0
        aniso = m["stripe_anisotropy"]
        spots = min(m["distinct_lesion_spots"], 40) / 40.0
        blotches = min(m["large_blotches"], 6) / 6.0

        # High-green, low-necrosis, low-gray-spot leaves strongly indicate healthy foliage
        healthy_bonus = 2.4 if (green >= 0.78 and brown <= 0.04 and gray_white <= 0.03 and yellow <= 0.14) else 0.0

        scores: Dict[str, float] = {
            "Tomato___healthy": 0.4 + healthy_bonus + 4.2 * green - 10.0 * brown - 9.0 * gray_white - 4.8 * yellow,
            "Potato___Late_blight": 0.35 + 8.5 * brown + 1.4 * blotches + 5.0 * gray_white - 4.5 * rust - 1.2 * yellow,
            "Tomato___Early_blight": 0.35 + 9.2 * brown + 4.8 * yellow + 1.8 * spots - 5.5 * gray_white,
            "Potato___Early_blight": 0.15 + 5.5 * brown + 4.0 * yellow + 1.2 * spots - 5.0 * gray_white,
            "Tomato___Late_blight": 0.10 + 5.8 * brown + 1.0 * blotches + 3.0 * gray_white - 4.0 * rust,
            "Rice___Leaf_Blast": 0.30 + 13.5 * gray_white + 2.5 * brown + 1.2 * spots + 1.5 * yellow - 4.5 * rust,
            "Wheat___Yellow_Rust": 0.30 + 8.8 * yellow + 6.5 * rust + 1.8 * aniso - 9.0 * brown - 4.5 * gray_white,
            "Rice___Bacterial_Leaf_Blight": 0.05 + 3.2 * yellow + 2.5 * gray_white + 0.6 * aniso - 3.5 * brown,
            "Rice___Brown_Spot": 0.05 + 4.5 * brown + 1.6 * spots + 1.2 * yellow - 3.0 * gray_white,
            "Tomato___Tomato_Yellow_Leaf_Curl_Virus": 0.05 + 5.0 * yellow - 6.0 * brown - 3.5 * rust - 3.0 * gray_white,
            "Tomato___Bacterial_spot": 0.0 + 3.8 * brown + 1.8 * spots - 3.0 * gray_white,
            "Corn_(maize)___Northern_Leaf_Blight": 0.05 + 4.2 * gray_white + 3.5 * brown + 0.8 * blotches,
            "Litchi___Leaf_Mite_Blight": 0.0 + 3.6 * brown + 1.4 * rust - 2.5 * gray_white,
        }

        hint = (crop_hint or "").strip().lower()
        if hint and hint not in {"auto", "unknown", "all"}:
            boost_map = {
                "potato": ["Potato___"],
                "tomato": ["Tomato___"],
                "rice": ["Rice___"],
                "paddy": ["Rice___"],
                "wheat": ["Wheat___"],
                "maize": ["Corn_(maize)___"],
                "corn": ["Corn_(maize)___"],
                "litchi": ["Litchi___"],
            }
            prefixes = boost_map.get(hint, [])
            if prefixes:
                is_clean_leaf = green >= 0.78 and brown <= 0.04 and gray_white <= 0.03 and yellow <= 0.14
                for key in list(scores.keys()):
                    if key == "Tomato___healthy":
                        scores[key] += 2.2 if is_clean_leaf else -0.6
                    elif any(key.startswith(pref) for pref in prefixes):
                        scores[key] += 2.1
                    else:
                        scores[key] -= 1.0

        probs = _softmax(scores, temperature=0.72)
        # Cap demo confidence honestly (never claim 99% certainty without a trained model!)
        max_key = max(probs, key=lambda k: probs[k])
        if probs[max_key] > 0.86:
            excess = probs[max_key] - 0.85
            probs[max_key] = 0.85
            others = [k for k in probs if k != max_key]
            share = excess / len(others)
            for k in others:
                probs[k] += share
        return probs

    @staticmethod
    def _estimate_severity(disease_key: str, default_severity: str, metrics: Dict[str, Any]) -> str:
        if "healthy" in disease_key.lower():
            return "healthy"
        damaged = metrics["estimated_damaged_pct"]
        if damaged >= 42.0:
            return "critical" if default_severity == "high" else "high"
        if damaged >= 20.0:
            return "high" if default_severity == "high" else "moderate"
        if damaged >= 8.0:
            return default_severity if default_severity in {"moderate", "high"} else "moderate"
        return "low"

    def _build_uncertain_result(
        self,
        reason_en: str,
        reason_hi: str,
        confidence: float,
        entropy: float,
        metrics: Dict[str, Any],
        top_predictions: List[Dict[str, Any]],
        crop_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        info = get_disease_info("Unknown___Uncertain")
        crop_en = crop_hint if crop_hint and crop_hint.lower() not in {"auto", ""} else info["crop_en"]
        return {
            "disease_key": "Unknown___Uncertain",
            "disease_name": info["name_en"],
            "disease_name_hi": info["name_hi"],
            "crop_name": crop_en,
            "crop_name_hi": info["crop_hi"],
            "pathogen": info["pathogen"],
            "confidence": confidence,
            "uncertainty_entropy": entropy,
            "severity": "unknown",
            "is_uncertain": True,
            "rejection_reason_en": reason_en,
            "rejection_reason_hi": reason_hi,
            "requires_human_verification": True,
            "model_mode": self.model_mode,
            "model_version": self.model_version,
            "is_demo_mode": self.model_mode == "demo",
            "symptoms_en": info["symptoms_en"],
            "symptoms_hi": info["symptoms_hi"],
            "treatment_en": info["treatment_en"],
            "treatment_hi": info["treatment_hi"],
            "prevention_en": info["prevention_en"],
            "prevention_hi": info["prevention_hi"],
            "source": info["source"],
            "source_url": info["source_url"],
            "top_predictions": top_predictions,
            "visual_metrics": metrics,
            "disclaimer_en": DISCLAIMER_EN,
            "disclaimer_hi": DISCLAIMER_HI,
            "demo_notice_en": DEMO_MODE_NOTICE_EN if self.model_mode == "demo" else None,
            "demo_notice_hi": DEMO_MODE_NOTICE_HI if self.model_mode == "demo" else None,
        }

    @staticmethod
    def _to_rgb_array(image_input: str | Path | Image.Image | np.ndarray) -> np.ndarray:
        if isinstance(image_input, np.ndarray):
            return image_input.astype(np.uint8)
        if isinstance(image_input, Image.Image):
            return np.asarray(image_input.convert("RGB"), dtype=np.uint8)
        with Image.open(image_input) as im:
            return np.asarray(im.convert("RGB"), dtype=np.uint8)

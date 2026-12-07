"""
data_preprocessing.py — PlantVillage & Indian Crop Disease ETL & Preprocessing Pipeline.

Implements:
- Directory-based dataset scanning (PlantVillage / ICAR / custom class folders)
- Corrupted/unreadable image filtering and SHA-256 duplicate removal
- OpenCV / Pillow resizing & ImageNet normalization
- Data augmentation via Albumentations (with seamless OpenCV/NumPy fallback)
- Strictly leak-free stratified train / validation / test splitting
- Metadata export (`labels.csv`, `class_mapping.json`)
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd
from PIL import Image, UnidentifiedImageError
from sklearn.model_selection import train_test_split

try:
    from albumentations import (
        ColorJitter,
        Compose,
        HorizontalFlip,
        Normalize,
        RandomRotate90,
        Resize,
        VerticalFlip,
    )

    HAS_ALBUMENTATIONS = True
except ImportError:
    HAS_ALBUMENTATIONS = False

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass
class SplitSummary:
    """Summary counts produced after splitting and/or exporting a dataset."""

    total_raw: int
    total_valid: int
    duplicates_removed: int
    corrupted_removed: int
    num_classes: int
    train_count: int
    val_count: int
    test_count: int


def compute_file_sha256(path: Path, chunk_size: int = 65536) -> str:
    """Compute SHA-256 checksum for exact duplicate detection."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def parse_crop_and_disease(folder_name: str) -> Tuple[str, str]:
    """Parse PlantVillage-style `Crop___Disease_name` label into `(crop, disease)`."""
    if "___" in folder_name:
        crop_raw, disease_raw = folder_name.split("___", 1)
    elif "__" in folder_name:
        crop_raw, disease_raw = folder_name.split("__", 1)
    else:
        parts = folder_name.split("_", 1)
        crop_raw = parts[0]
        disease_raw = parts[1] if len(parts) > 1 else "unknown"
    crop = crop_raw.replace("_", " ").replace(",", "").strip()
    disease = disease_raw.replace("_", " ").strip()
    return crop, disease


class DataPreprocessor:
    """End-to-end preprocessing, cleaning, augmentation, and splitting pipeline."""

    def __init__(
        self,
        image_size: Tuple[int, int] = (224, 224),
        random_state: int = 42,
        min_dimension: int = 32,
    ) -> None:
        self.image_size = image_size
        self.random_state = random_state
        self.min_dimension = min_dimension
        self.rng = np.random.default_rng(random_state)

        if HAS_ALBUMENTATIONS:
            self.train_transform = Compose(
                [
                    Resize(height=image_size[0], width=image_size[1]),
                    HorizontalFlip(p=0.5),
                    VerticalFlip(p=0.2),
                    RandomRotate90(p=0.3),
                    ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15, hue=0.04, p=0.4),
                    Normalize(mean=IMAGENET_MEAN.tolist(), std=IMAGENET_STD.tolist()),
                ]
            )
            self.eval_transform = Compose(
                [
                    Resize(height=image_size[0], width=image_size[1]),
                    Normalize(mean=IMAGENET_MEAN.tolist(), std=IMAGENET_STD.tolist()),
                ]
            )
        else:
            self.train_transform = None
            self.eval_transform = None

    def load_data(self, data_path: str | Path) -> pd.DataFrame:
        """
        Scan a PlantVillage-style root directory where each subfolder is a class label.

        Returns a DataFrame with columns:
        `filepath`, `label`, `crop`, `disease`, `width`, `height`, `file_size`, `sha256`, `is_valid`, `error`.
        """
        root = Path(data_path)
        if not root.exists():
            raise FileNotFoundError(f"Dataset path does not exist: {root}")

        records: List[Dict[str, Any]] = []
        class_dirs = sorted(p for p in root.iterdir() if p.is_dir())
        if not class_dirs:
            raise ValueError(
                f"No class subdirectories found under {root}. Expected PlantVillage structure: root/<class_name>/*.jpg"
            )

        for class_dir in class_dirs:
            label = class_dir.name
            crop, disease = parse_crop_and_disease(label)
            for img_path in sorted(class_dir.rglob("*")):
                if not img_path.is_file():
                    continue
                if img_path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
                    continue

                record: Dict[str, Any] = {
                    "filepath": str(img_path.resolve()),
                    "label": label,
                    "crop": crop,
                    "disease": disease,
                    "width": 0,
                    "height": 0,
                    "file_size": img_path.stat().st_size,
                    "sha256": None,
                    "is_valid": False,
                    "error": None,
                }
                try:
                    with Image.open(img_path) as im:
                        im.verify()
                    with Image.open(img_path) as im:
                        width, height = im.size
                    if width < self.min_dimension or height < self.min_dimension:
                        record["error"] = f"Image too small ({width}x{height})"
                    else:
                        record["width"] = width
                        record["height"] = height
                        record["sha256"] = compute_file_sha256(img_path)
                        record["is_valid"] = True
                except (UnidentifiedImageError, OSError, ValueError) as exc:
                    record["error"] = str(exc)

                records.append(record)

        df = pd.DataFrame(records)
        logger.info("Scanned %d files across %d classes in %s", len(df), len(class_dirs), root)
        return df

    def clean_data(self, df: pd.DataFrame, min_samples_per_class: int = 1) -> Tuple[pd.DataFrame, Dict[str, int]]:
        """
        Remove corrupted files, missing labels, exact SHA-256 duplicates, and tiny classes.
        """
        if df.empty:
            return df.copy(), {"corrupted_removed": 0, "duplicates_removed": 0, "rare_removed": 0}

        total_before = len(df)
        valid_df = df[df["is_valid"].astype(bool)].dropna(subset=["filepath", "label"]).copy()
        corrupted_removed = total_before - len(valid_df)

        before_dedup = len(valid_df)
        if "sha256" in valid_df.columns:
            valid_df = valid_df.drop_duplicates(subset=["sha256"], keep="first").copy()
        else:
            valid_df = valid_df.drop_duplicates(subset=["filepath"], keep="first").copy()
        duplicates_removed = before_dedup - len(valid_df)

        rare_removed = 0
        if min_samples_per_class > 1:
            counts = valid_df["label"].value_counts()
            keep_labels = counts[counts >= min_samples_per_class].index
            before_rare = len(valid_df)
            valid_df = valid_df[valid_df["label"].isin(keep_labels)].copy()
            rare_removed = before_rare - len(valid_df)

        valid_df = valid_df.reset_index(drop=True)
        classes = sorted(valid_df["label"].unique())
        label_to_idx = {label: idx for idx, label in enumerate(classes)}
        valid_df["label_idx"] = valid_df["label"].map(label_to_idx)

        stats = {
            "corrupted_removed": int(corrupted_removed),
            "duplicates_removed": int(duplicates_removed),
            "rare_removed": int(rare_removed),
        }
        return valid_df, stats

    def load_rgb_image(self, image_path: str | Path) -> np.ndarray:
        """Read an image file safely as an RGB uint8 NumPy array."""
        bgr = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
        if bgr is not None:
            return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        with Image.open(image_path) as im:
            return np.asarray(im.convert("RGB"), dtype=np.uint8)

    def preprocess_image(self, image: np.ndarray, normalize: bool = True) -> np.ndarray:
        """Deterministic resize + optional ImageNet normalization for inference/validation."""
        if image.ndim != 3 or image.shape[2] != 3:
            raise ValueError(f"Expected HxWx3 RGB image, got shape {image.shape}")

        if HAS_ALBUMENTATIONS and self.eval_transform is not None and normalize:
            return self.eval_transform(image=image)["image"].astype(np.float32)

        resized = cv2.resize(
            image,
            (self.image_size[1], self.image_size[0]),
            interpolation=cv2.INTER_AREA,
        )
        if not normalize:
            return resized
        arr = resized.astype(np.float32) / 255.0
        return (arr - IMAGENET_MEAN) / IMAGENET_STD

    def augment_data(self, image: np.ndarray, normalize: bool = True) -> np.ndarray:
        """Apply randomized training augmentation (flip, rotation, brightness/contrast jitter)."""
        if image.ndim != 3 or image.shape[2] != 3:
            raise ValueError(f"Expected HxWx3 RGB image, got shape {image.shape}")

        if HAS_ALBUMENTATIONS and self.train_transform is not None and normalize:
            return self.train_transform(image=image)["image"].astype(np.float32)

        aug = cv2.resize(
            image,
            (self.image_size[1], self.image_size[0]),
            interpolation=cv2.INTER_LINEAR,
        )
        if self.rng.random() < 0.5:
            aug = np.ascontiguousarray(aug[:, ::-1, :])
        if self.rng.random() < 0.2:
            aug = np.ascontiguousarray(aug[::-1, :, :])
        if self.rng.random() < 0.3:
            k = int(self.rng.integers(1, 4))
            aug = np.ascontiguousarray(np.rot90(aug, k=k))
        if self.rng.random() < 0.4:
            alpha = float(self.rng.uniform(0.85, 1.15))  # contrast
            beta = float(self.rng.uniform(-18.0, 18.0))  # brightness
            aug = np.clip(aug.astype(np.float32) * alpha + beta, 0, 255).astype(np.uint8)

        if not normalize:
            return aug
        arr = aug.astype(np.float32) / 255.0
        return (arr - IMAGENET_MEAN) / IMAGENET_STD

    def split_data(
        self,
        df: pd.DataFrame,
        val_size: float = 0.15,
        test_size: float = 0.15,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Stratified train / validation / test split ensuring zero data leakage across splits.
        Falls back gracefully to unstratified split only when class counts are too small.
        """
        if not (0.0 < val_size < 0.5 and 0.0 < test_size < 0.5 and val_size + test_size < 0.9):
            raise ValueError("val_size and test_size must be positive and sum to < 0.9")

        if len(df) < 6:
            raise ValueError(f"Need at least 6 valid samples for 3-way split, got {len(df)}")

        holdout_size = val_size + test_size
        min_count = int(df["label"].value_counts().min())
        can_stratify_first = min_count >= 2 and int(len(df) * holdout_size) >= df["label"].nunique()

        train_df, temp_df = train_test_split(
            df,
            test_size=holdout_size,
            stratify=df["label"] if can_stratify_first else None,
            random_state=self.random_state,
        )

        relative_test = test_size / holdout_size
        temp_min = int(temp_df["label"].value_counts().min())
        can_stratify_second = (
            temp_min >= 2
            and int(round(len(temp_df) * relative_test)) >= temp_df["label"].nunique()
            and int(round(len(temp_df) * (1.0 - relative_test))) >= temp_df["label"].nunique()
        )

        val_df, test_df = train_test_split(
            temp_df,
            test_size=relative_test,
            stratify=temp_df["label"] if can_stratify_second else None,
            random_state=self.random_state,
        )

        train_df = train_df.assign(split="train").reset_index(drop=True)
        val_df = val_df.assign(split="val").reset_index(drop=True)
        test_df = test_df.assign(split="test").reset_index(drop=True)

        # Verify strictly zero path overlap (no leakage)
        assert set(train_df["filepath"]).isdisjoint(set(test_df["filepath"])), "Train/Test leakage detected!"
        assert set(val_df["filepath"]).isdisjoint(set(test_df["filepath"])), "Val/Test leakage detected!"
        return train_df, val_df, test_df

    def export_splits(
        self,
        raw_dir: str | Path,
        output_dir: str | Path,
        metadata_dir: str | Path,
        val_size: float = 0.15,
        test_size: float = 0.15,
        copy_files: bool = True,
    ) -> SplitSummary:
        """Run full ETL: scan -> clean -> split -> write metadata & optionally materialize folders."""
        raw_df = self.load_data(raw_dir)
        clean_df, stats = self.clean_data(raw_df)
        train_df, val_df, test_df = self.split_data(clean_df, val_size=val_size, test_size=test_size)

        out_root = Path(output_dir)
        meta_root = Path(metadata_dir)
        meta_root.mkdir(parents=True, exist_ok=True)

        combined = pd.concat([train_df, val_df, test_df], ignore_index=True)

        if copy_files:
            for split_name, part_df in [("train", train_df), ("val", val_df), ("test", test_df)]:
                for row in part_df.itertuples(index=False):
                    src = Path(row.filepath)
                    dst_dir = out_root / split_name / row.label
                    dst_dir.mkdir(parents=True, exist_ok=True)
                    dst = dst_dir / src.name
                    if not dst.exists():
                        shutil.copy2(src, dst)

        classes = sorted(clean_df["label"].unique())
        mapping = {
            "num_classes": len(classes),
            "classes": {str(i): cls for i, cls in enumerate(classes)},
        }
        (meta_root / "class_mapping.json").write_text(json.dumps(mapping, indent=2), encoding="utf-8")
        combined.to_csv(meta_root / "labels.csv", index=False)

        return SplitSummary(
            total_raw=len(raw_df),
            total_valid=len(clean_df),
            duplicates_removed=stats["duplicates_removed"],
            corrupted_removed=stats["corrupted_removed"],
            num_classes=len(classes),
            train_count=len(train_df),
            val_count=len(val_df),
            test_count=len(test_df),
        )


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    parser = argparse.ArgumentParser(description="Preprocess and split PlantVillage crop disease dataset.")
    parser.add_argument("--raw-dir", type=str, default="data/raw/plantvillage")
    parser.add_argument("--out-dir", type=str, default="data/processed")
    parser.add_argument("--meta-dir", type=str, default="data/metadata")
    parser.add_argument("--val-size", type=float, default=0.15)
    parser.add_argument("--test-size", type=float, default=0.15)
    parser.add_argument("--no-copy", action="store_true", help="Write CSV metadata without copying image files.")
    args = parser.parse_args()

    preprocessor = DataPreprocessor()
    summary = preprocessor.export_splits(
        raw_dir=args.raw_dir,
        output_dir=args.out_dir,
        metadata_dir=args.meta_dir,
        val_size=args.val_size,
        test_size=args.test_size,
        copy_files=not args.no_copy,
    )
    print(json.dumps(summary.__dict__, indent=2))

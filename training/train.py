"""
training/train.py — End-to-End Training, Hyperparameter Tuning & Evaluation Pipeline.

Supports:
- Deep Learning (PyTorch): ResNet50, MobileNetV3-Large, MobileNetV3-Small, CustomCropCNN
- Classical ML Baseline (scikit-learn): `--mode baseline` (runs on CPU even without PyTorch!)
- Strictly leak-free stratified train/val/test split (test split evaluated ONLY ONCE at the end)
- Confusion matrix PNG & JSON export, precision/recall/F1 report saving
- Optional Optuna hyperparameter tuning (`--optuna-trials N`)
- Optional Weights & Biases tracking (`--wandb`)
- `--smoke-test` synthetic dataset mode for fast CI/sanity verification

Example commands:
  # Train ResNet50 on PlantVillage (requires PyTorch + downloaded dataset):
  python training/train.py --data-dir data/raw/plantvillage --backbone resnet50 --epochs 30 --batch-size 32

  # Train lightweight MobileNetV3 for rural/edge deployment:
  python training/train.py --data-dir data/raw/plantvillage --backbone mobilenet_v3_small --epochs 25

  # Run classical ML baseline smoke test (no GPU/PyTorch required):
  python training/train.py --mode baseline --smoke-test --output-dir artifacts/baseline_smoke
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

# Ensure repo root is importable when invoked as `python training/train.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from baseline_ml import BaselineModel
from data_preprocessing import DataPreprocessor
from models.cnn_model import HAS_TORCH, CropDiseaseCNN, Trainer

try:
    import wandb

    HAS_WANDB = True
except ImportError:
    wandb = None
    HAS_WANDB = False

try:
    import optuna

    HAS_OPTUNA = True
except ImportError:
    optuna = None
    HAS_OPTUNA = False

logger = logging.getLogger(__name__)


def save_confusion_matrix_plot(
    cm: List[List[int]],
    class_names: List[str],
    output_path: Path,
    title: str = "Test Confusion Matrix",
) -> Path:
    """Save a readable confusion matrix PNG image."""
    arr = np.array(cm, dtype=np.int64)
    fig_size = max(5.5, min(14.0, len(class_names) * 0.7))
    fig, ax = plt.subplots(figsize=(fig_size, fig_size))
    im = ax.imshow(arr, cmap="Greens")
    ax.figure.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    short_labels = [c.replace("___", "\n")[:24] for c in class_names]
    ax.set_xticks(range(len(short_labels)))
    ax.set_yticks(range(len(short_labels)))
    ax.set_xticklabels(short_labels, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(short_labels, fontsize=8)
    ax.set_xlabel("Predicted Label")
    ax.set_ylabel("True Label")
    ax.set_title(title)

    thresh = arr.max() / 2.0 if arr.size else 0.0
    for i in range(arr.shape[0]):
        for j in range(arr.shape[1]):
            ax.text(
                j,
                i,
                str(arr[i, j]),
                ha="center",
                va="center",
                color="white" if arr[i, j] > thresh else "black",
                fontsize=8,
            )

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def create_synthetic_smoke_dataset(root: Path, samples_per_class: int = 12, seed: int = 42) -> Path:
    """
    Generate a small synthetic RGB leaf-color dataset solely for pipeline smoke testing.
    Never report metrics from synthetic data as real-world crop accuracy.
    """
    rng = np.random.default_rng(seed)
    palette = {
        "Potato___Late_blight": (45, 72, 34, (36, 26, 18)),
        "Tomato___Early_blight": (55, 118, 42, (168, 142, 32)),
        "Wheat___Yellow_Rust": (62, 130, 48, (224, 178, 28)),
        "Tomato___healthy": (38, 138, 48, (46, 152, 54)),
    }
    for cls_name, (r, g, b, spot_rgb) in palette.items():
        cls_dir = root / cls_name
        cls_dir.mkdir(parents=True, exist_ok=True)
        for i in range(samples_per_class):
            arr = np.zeros((96, 96, 3), dtype=np.uint8)
            arr[:, :, 0] = np.clip(r + rng.integers(-15, 16, (96, 96)), 0, 255)
            arr[:, :, 1] = np.clip(g + rng.integers(-15, 16, (96, 96)), 0, 255)
            arr[:, :, 2] = np.clip(b + rng.integers(-12, 13, (96, 96)), 0, 255)
            for _ in range(int(rng.integers(3, 8))):
                cy, cx = int(rng.integers(18, 78)), int(rng.integers(18, 78))
                rad = int(rng.integers(5, 14))
                yy, xx = np.ogrid[:96, :96]
                mask = (yy - cy) ** 2 + (xx - cx) ** 2 <= rad**2
                arr[mask] = np.clip(
                    np.array(spot_rgb) + rng.integers(-10, 11, 3), 0, 255
                ).astype(np.uint8)
            Image.fromarray(arr).save(cls_dir / f"sample_{i:03d}.png")
    return root


def run_baseline_training(data_dir: Path, output_dir: Path, is_synthetic: bool = False) -> Dict[str, Any]:
    """Train & evaluate the handcrafted-feature Random Forest + Gradient Boosting/XGBoost baseline."""
    prep = DataPreprocessor(image_size=(128, 128))
    raw_df = prep.load_data(data_dir)
    clean_df, clean_stats = prep.clean_data(raw_df, min_samples_per_class=3)
    train_df, val_df, test_df = prep.split_data(clean_df, val_size=0.15, test_size=0.2)

    class_names = sorted(clean_df["label"].unique())
    baseline = BaselineModel(n_estimators=100, max_depth=10)

    def _featurize(frame: Any) -> tuple[np.ndarray, np.ndarray]:
        imgs = [prep.load_rgb_image(fp) for fp in frame["filepath"].tolist()]
        X = baseline.extract_batch(imgs)
        y = frame["label_idx"].to_numpy(dtype=np.int64)
        return X, y

    X_train, y_train = _featurize(train_df)
    X_val, y_val = _featurize(val_df)
    X_test, y_test = _featurize(test_df)

    # Train strictly on train split only (never on val/test!)
    baseline.train(X_train, y_train, class_names=class_names)
    val_eval = baseline.evaluate(X_val, y_val)
    test_eval = baseline.evaluate(X_test, y_test)

    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = baseline.save(output_dir / "baseline_model.pkl")
    cm_path = save_confusion_matrix_plot(
        test_eval["random_forest"]["confusion_matrix"],
        class_names,
        output_dir / "confusion_matrix_rf.png",
        title="Random Forest Held-Out Test Confusion Matrix" + (" (Synthetic Smoke Test)" if is_synthetic else ""),
    )

    report = {
        "mode": "baseline",
        "is_synthetic_smoke_test": is_synthetic,
        "warning": "Synthetic smoke test metrics verify code paths only — NOT real crop accuracy." if is_synthetic else None,
        "cleaning_stats": clean_stats,
        "splits": {"train": len(train_df), "val": len(val_df), "test": len(test_df)},
        "classes": class_names,
        "model_artifact": str(model_path),
        "confusion_matrix_image": str(cm_path),
        "val_metrics": {k: {mk: mv for mk, mv in v.items() if mk != "classification_report"} for k, v in val_eval.items()},
        "test_metrics": {k: {mk: mv for mk, mv in v.items() if mk != "classification_report"} for k, v in test_eval.items()},
    }
    (output_dir / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def run_cnn_training(args: argparse.Namespace, data_dir: Path, output_dir: Path, is_synthetic: bool = False) -> Dict[str, Any]:
    """Train & evaluate a PyTorch ResNet50 / MobileNetV3 / CustomCropCNN model."""
    if not HAS_TORCH:
        raise RuntimeError(
            "PyTorch & torchvision are required for `--mode cnn`. Install them first "
            "(e.g. `pip install torch torchvision`), or run `--mode baseline` for scikit-learn."
        )

    import torch
    from torch.utils.data import DataLoader, Dataset
    from torchvision import transforms

    prep = DataPreprocessor(image_size=(224, 224))
    raw_df = prep.load_data(data_dir)
    clean_df, clean_stats = prep.clean_data(raw_df, min_samples_per_class=3)
    train_df, val_df, test_df = prep.split_data(clean_df, val_size=args.val_size, test_size=args.test_size)
    class_names = sorted(clean_df["label"].unique())

    train_tf = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.RandomHorizontalFlip(0.5),
            transforms.RandomVerticalFlip(0.2),
            transforms.RandomRotation(15),
            transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15, hue=0.04),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    eval_tf = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )

    class CropDataset(Dataset):
        def __init__(self, frame: Any, tf: Any) -> None:
            self.paths = frame["filepath"].tolist()
            self.labels = frame["label_idx"].tolist()
            self.tf = tf

        def __len__(self) -> int:
            return len(self.paths)

        def __getitem__(self, idx: int) -> tuple[Any, int]:
            with Image.open(self.paths[idx]) as im:
                img = im.convert("RGB")
            return self.tf(img), int(self.labels[idx])

    train_loader = DataLoader(CropDataset(train_df, train_tf), batch_size=args.batch_size, shuffle=True, num_workers=args.num_workers)
    val_loader = DataLoader(CropDataset(val_df, eval_tf), batch_size=args.batch_size, shuffle=False, num_workers=args.num_workers)
    test_loader = DataLoader(CropDataset(test_df, eval_tf), batch_size=args.batch_size, shuffle=False, num_workers=args.num_workers)

    best_hp = {"lr": args.lr, "weight_decay": args.weight_decay, "dropout": args.dropout}

    if args.optuna_trials > 0:
        if not HAS_OPTUNA:
            raise RuntimeError("Optuna not installed. Run `pip install optuna` to enable --optuna-trials.")

        def objective(trial: Any) -> float:
            lr = trial.suggest_float("lr", 1e-5, 1e-3, log=True)
            wd = trial.suggest_float("weight_decay", 1e-5, 1e-3, log=True)
            dropout = trial.suggest_float("dropout", 0.2, 0.6)
            m = CropDiseaseCNN(
                num_classes=len(class_names),
                backbone=args.backbone,
                pretrained=not args.no_pretrained,
                dropout=dropout,
            )
            tr = Trainer(
                m,
                train_loader,
                val_loader,
                lr=lr,
                weight_decay=wd,
                max_epochs=max(2, min(args.epochs, 5)),
                checkpoint_dir=output_dir / "optuna_tmp",
                class_names=class_names,
            )
            summary = tr.fit(epochs=max(2, min(args.epochs, 5)), patience=3)
            return float(summary["best_val_macro_f1"])

        study = optuna.create_study(direction="maximize")
        study.optimize(objective, n_trials=args.optuna_trials)
        best_hp.update(study.best_params)
        logger.info("Optuna best hyperparameters: %s", best_hp)

    wb_run = None
    if args.wandb:
        if not HAS_WANDB:
            logger.warning("wandb not installed; continuing without Weights & Biases logging.")
        else:
            wb_run = wandb.init(
                project="ai-crop-doctor",
                config={**vars(args), **best_hp, "num_classes": len(class_names)},
            )

    model = CropDiseaseCNN(
        num_classes=len(class_names),
        backbone=args.backbone,
        pretrained=not args.no_pretrained,
        dropout=best_hp["dropout"],
        freeze_backbone=args.freeze_backbone,
    )
    trainer = Trainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        lr=best_hp["lr"],
        weight_decay=best_hp["weight_decay"],
        max_epochs=args.epochs,
        checkpoint_dir=output_dir,
        class_names=class_names,
    )
    train_summary = trainer.fit(epochs=args.epochs, patience=args.patience)

    # Reload best checkpoint and run final evaluation strictly ONCE on held-out test set
    best_ckpt_path = output_dir / "best_model.pth"
    if best_ckpt_path.exists():
        ckpt = torch.load(best_ckpt_path, map_location=trainer.device)
        trainer.model.load_state_dict(ckpt["model_state_dict"])
    test_metrics = trainer.evaluate(test_loader)

    cm_path = save_confusion_matrix_plot(
        test_metrics["confusion_matrix"],
        class_names,
        output_dir / f"confusion_matrix_{args.backbone}.png",
        title=f"{args.backbone} Held-Out Test Confusion Matrix",
    )

    if wb_run is not None:
        wandb.log(
            {
                "test_accuracy": test_metrics["accuracy"],
                "test_macro_f1": test_metrics["macro_f1"],
                "test_macro_precision": test_metrics["macro_precision"],
                "test_macro_recall": test_metrics["macro_recall"],
            }
        )
        wb_run.finish()

    report = {
        "mode": "cnn",
        "backbone": args.backbone,
        "is_synthetic_smoke_test": is_synthetic,
        "hyperparameters": best_hp,
        "cleaning_stats": clean_stats,
        "splits": {"train": len(train_df), "val": len(val_df), "test": len(test_df)},
        "classes": class_names,
        "train_summary": train_summary,
        "test_metrics": {k: v for k, v in test_metrics.items() if k != "classification_report"},
        "confusion_matrix_image": str(cm_path),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output_dir / "classification_report.txt").write_text(test_metrics["classification_report"], encoding="utf-8")
    return report


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train & evaluate AI Crop Doctor disease classifiers.")
    parser.add_argument("--mode", choices=["cnn", "baseline"], default="cnn")
    parser.add_argument("--data-dir", type=str, default="data/raw/plantvillage")
    parser.add_argument("--output-dir", type=str, default="models/checkpoints")
    parser.add_argument(
        "--backbone",
        choices=["resnet50", "mobilenet_v3_large", "mobilenet_v3_small", "custom"],
        default="resnet50",
    )
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--dropout", type=float, default=0.5)
    parser.add_argument("--patience", type=int, default=6)
    parser.add_argument("--val-size", type=float, default=0.15)
    parser.add_argument("--test-size", type=float, default=0.15)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--freeze-backbone", action="store_true")
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument("--optuna-trials", type=int, default=0)
    parser.add_argument("--wandb", action="store_true")
    parser.add_argument("--smoke-test", action="store_true", help="Run on a tiny synthetic dataset to test the pipeline.")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    args = parse_args(argv)
    out_dir = Path(args.output_dir)

    if args.smoke_test:
        with tempfile.TemporaryDirectory(prefix="crop_doctor_smoke_") as tmp:
            syn_dir = create_synthetic_smoke_dataset(Path(tmp) / "plantvillage")
            if args.mode == "baseline":
                report = run_baseline_training(syn_dir, out_dir, is_synthetic=True)
            else:
                report = run_cnn_training(args, syn_dir, out_dir, is_synthetic=True)
    else:
        data_dir = Path(args.data_dir)
        if args.mode == "baseline":
            report = run_baseline_training(data_dir, out_dir, is_synthetic=False)
        else:
            report = run_cnn_training(args, data_dir, out_dir, is_synthetic=False)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

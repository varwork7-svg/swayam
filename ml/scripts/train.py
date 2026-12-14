"""MobileNetV3-Small Transfer Learning Pipeline for SWAYAM Incident Classification.

Trains a 4-class incident classifier (fire, road_accident, flood, other) using:
- Pre-trained MobileNetV3-Small backbone (ImageNet weights).
- Two-stage transfer learning:
  * Stage 1: Frozen backbone (train classifier head only for warmup epochs).
  * Stage 2: Fine-tuning full model with reduced learning rate.
- Deterministic canonical class ordering: ["fire", "road_accident", "flood", "other"].
- Conservative image augmentations (flip, rotation, color jitter) for training.
- Deterministic preprocessing (resize, normalize) for validation and test.
- Validation checkpointing based on validation loss.
- Early stopping with configurable patience.
- Final evaluation on held-out test set only after model selection.
- Generates JSON evaluation summaries, loss/accuracy curves, and confusion matrix plot.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from PIL import Image
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from torch.utils.data import DataLoader, Dataset
import torchvision.models as models
import torchvision.transforms as transforms
import matplotlib
matplotlib.use("Agg")  # Non-interactive headless backend for server/CLI environments
import matplotlib.pyplot as plt

# Ensure project root is available in sys.path
_project_root = Path(__file__).resolve().parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("train_classifier")

# Canonical class definitions and order
CANONICAL_CLASSES = ["fire", "road_accident", "flood", "other"]
CLASS_TO_IDX = {cls: idx for idx, cls in enumerate(CANONICAL_CLASSES)}
IDX_TO_CLASS = {idx: cls for idx, cls in enumerate(CANONICAL_CLASSES)}
DISPLAY_NAMES = {
    "fire": "Fire",
    "road_accident": "Road Accident",
    "flood": "Flood",
    "other": "Other",
}

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def set_seed(seed: int = 42) -> None:
    """Set random seed across python, numpy, and pytorch for reproducibility."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    # Note: On CPU, full determinism is subject to PyTorch thread scheduling


class IncidentDataset(Dataset):
    """Custom Dataset enforcing deterministic canonical class ordering."""

    def __init__(self, split_dir: Path, transform: Optional[transforms.Compose] = None) -> None:
        self.split_dir = split_dir.resolve()
        self.transform = transform
        self.samples: List[Tuple[Path, int]] = []

        if not self.split_dir.exists():
            raise FileNotFoundError(f"Split directory does not exist: {self.split_dir}")

        for cls_name in CANONICAL_CLASSES:
            cls_dir = self.split_dir / cls_name
            if not cls_dir.is_dir():
                continue
            cls_idx = CLASS_TO_IDX[cls_name]
            for file_path in sorted(cls_dir.iterdir(), key=lambda p: p.name):
                if file_path.is_file() and file_path.name != ".gitkeep":
                    self.samples.append((file_path, cls_idx))

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        file_path, target = self.samples[idx]
        try:
            image = Image.open(file_path).convert("RGB")
        except Exception as exc:
            raise RuntimeError(f"Failed to load image '{file_path}': {exc}") from exc

        if self.transform is not None:
            image = self.transform(image)

        return image, target


def build_transforms() -> Tuple[transforms.Compose, transforms.Compose]:
    """Build training and evaluation image transform pipelines."""
    train_transform = transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.RandomCrop(224),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=10),
        transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1, hue=0.02),
        transforms.ToTensor(),
        transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
    ])

    eval_transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
    ])

    return train_transform, eval_transform


def build_model(num_classes: int = len(CANONICAL_CLASSES), pretrained: bool = True) -> nn.Module:
    """Build MobileNetV3-Small model with customized 4-class classification head."""
    weights = models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
    model = models.mobilenet_v3_small(weights=weights)

    # In MobileNetV3-Small, model.classifier is:
    # (0): Linear(576, 1024), (1): Hardswish(), (2): Dropout(0.2), (3): Linear(1024, 1000)
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, num_classes)
    return model


def freeze_backbone(model: nn.Module) -> None:
    """Freeze feature extractor backbone parameters for Stage 1 warmup."""
    for param in model.features.parameters():
        param.requires_grad = False
    for param in model.classifier.parameters():
        param.requires_grad = True


def unfreeze_backbone(model: nn.Module) -> None:
    """Unfreeze all model parameters for Stage 2 fine-tuning."""
    for param in model.parameters():
        param.requires_grad = True


def train_one_epoch(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    optimizer: optim.Optimizer,
    device: torch.device,
) -> Tuple[float, float]:
    """Train model for a single epoch. Returns (avg_loss, accuracy)."""
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    for inputs, targets in dataloader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        optimizer.zero_grad()
        outputs = model(inputs)
        loss = criterion(outputs, targets)
        loss.backward()
        optimizer.step()

        running_loss += loss.item() * inputs.size(0)
        _, preds = torch.max(outputs, 1)
        correct += (preds == targets).sum().item()
        total += targets.size(0)

    avg_loss = running_loss / total if total > 0 else 0.0
    accuracy = correct / total if total > 0 else 0.0
    return avg_loss, accuracy


@torch.no_grad()
def evaluate_metrics(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
) -> Tuple[float, Dict[str, float], np.ndarray, np.ndarray]:
    """Evaluate model on a dataloader.

    Returns:
        (avg_loss, metrics_dict, y_true_arr, y_pred_arr)
    """
    model.eval()
    running_loss = 0.0
    total = 0
    all_preds: List[int] = []
    all_targets: List[int] = []

    for inputs, targets in dataloader:
        inputs = inputs.to(device)
        targets = targets.to(device)

        outputs = model(inputs)
        loss = criterion(outputs, targets)

        running_loss += loss.item() * inputs.size(0)
        _, preds = torch.max(outputs, 1)

        all_preds.extend(preds.cpu().tolist())
        all_targets.extend(targets.cpu().tolist())
        total += targets.size(0)

    avg_loss = running_loss / total if total > 0 else 0.0
    y_true = np.array(all_targets)
    y_pred = np.array(all_preds)

    acc = float(accuracy_score(y_true, y_pred))
    p_macro = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    r_macro = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    f1_macro = float(f1_score(y_true, y_pred, average="macro", zero_division=0))

    metrics = {
        "accuracy": acc,
        "macro_precision": p_macro,
        "macro_recall": r_macro,
        "macro_f1": f1_macro,
    }
    return avg_loss, metrics, y_true, y_pred


def plot_confusion_matrix(cm: np.ndarray, output_path: Path) -> None:
    """Render and save a publication-quality confusion matrix image."""
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    ax.figure.colorbar(im, ax=ax)

    labels = [DISPLAY_NAMES[cls] for cls in CANONICAL_CLASSES]
    ax.set(
        xticks=np.arange(len(labels)),
        yticks=np.arange(len(labels)),
        xticklabels=labels,
        yticklabels=labels,
        title="Incident Classification Confusion Matrix (Test Set)",
        ylabel="True Category",
        xlabel="Predicted Category",
    )

    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", rotation_mode="anchor")

    # Annotate counts inside cells
    thresh = cm.max() / 2.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=12,
                fontweight="bold",
            )

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=200)
    plt.close(fig)
    logger.info(f"Saved confusion matrix plot: {output_path}")


def plot_training_history(history: List[Dict[str, Any]], output_path: Path) -> None:
    """Render and save training loss and accuracy curves."""
    epochs = [h["epoch"] for h in history]
    train_losses = [h["train_loss"] for h in history]
    val_losses = [h["val_loss"] for h in history]
    train_accs = [h["train_accuracy"] for h in history]
    val_accs = [h["val_accuracy"] for h in history]
    val_f1s = [h["val_macro_f1"] for h in history]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # Loss Plot
    ax1.plot(epochs, train_losses, "b-o", label="Train Loss")
    ax1.plot(epochs, val_losses, "r-s", label="Validation Loss")
    ax1.set_title("Training & Validation Loss")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Cross Entropy Loss")
    ax1.grid(True, linestyle="--", alpha=0.6)
    ax1.legend()

    # Accuracy / F1 Plot
    ax2.plot(epochs, train_accs, "b-o", label="Train Accuracy")
    ax2.plot(epochs, val_accs, "r-s", label="Validation Accuracy")
    ax2.plot(epochs, val_f1s, "g-^", label="Validation Macro F1")
    ax2.set_title("Training & Validation Performance")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("Score [0.0 - 1.0]")
    ax2.grid(True, linestyle="--", alpha=0.6)
    ax2.legend()

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=200)
    plt.close(fig)
    logger.info(f"Saved training history curves: {output_path}")


def run_training_pipeline(
    dataset_dir: Path,
    output_dir: Path,
    evaluation_dir: Path,
    epochs: int = 15,
    warmup_epochs: int = 3,
    batch_size: int = 16,
    warmup_lr: float = 1e-3,
    finetune_lr: float = 1e-4,
    weight_decay: float = 1e-4,
    patience: int = 5,
    num_workers: int = 0,
    seed: int = 42,
    device_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute end-to-end two-stage transfer learning training and test evaluation."""
    set_seed(seed)

    dataset_dir = dataset_dir.resolve()
    output_dir = output_dir.resolve()
    evaluation_dir = evaluation_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    evaluation_dir.mkdir(parents=True, exist_ok=True)

    # Device selection
    if device_name:
        device = torch.device(device_name)
    else:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    print("\n" + "=" * 72)
    print("           SWAYAM MOBILENETV3-SMALL TRAINING INITIALIZATION            ")
    print("=" * 72)
    print(f"Python Version:        {sys.version.split()[0]}")
    print(f"PyTorch Version:       {torch.__version__}")
    print(f"Selected Compute Device: {device}")
    print(f"Random Seed:           {seed}")
    print(f"Dataset Directory:     {dataset_dir}")
    print(f"Checkpoint Directory:  {output_dir}")
    print(f"Evaluation Directory:  {evaluation_dir}")
    print(f"Total Epochs:          {epochs} (Warmup: {warmup_epochs}, Fine-tune: {epochs - warmup_epochs})")
    print(f"Batch Size:            {batch_size}")
    print(f"Warmup LR:             {warmup_lr}")
    print(f"Fine-tune LR:          {finetune_lr}")
    print(f"Canonical Class Order: {CANONICAL_CLASSES}")
    print("=" * 72 + "\n")

    # 1. Dataset & DataLoaders
    train_transform, eval_transform = build_transforms()
    train_dataset = IncidentDataset(dataset_dir / "train", transform=train_transform)
    val_dataset = IncidentDataset(dataset_dir / "val", transform=eval_transform)
    test_dataset = IncidentDataset(dataset_dir / "test", transform=eval_transform)

    logger.info(
        f"Datasets loaded -> Train: {len(train_dataset)}, Validation: {len(val_dataset)}, Test: {len(test_dataset)}"
    )

    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=(device.type == "cuda"),
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=(device.type == "cuda"),
    )
    test_loader = DataLoader(
        test_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=(device.type == "cuda"),
    )

    # 2. Build Model & Criterion
    model = build_model(num_classes=len(CANONICAL_CLASSES), pretrained=True)
    model = model.to(device)
    criterion = nn.CrossEntropyLoss()

    best_checkpoint_path = output_dir / "mobilenetv3_small_best.pt"
    best_val_loss = float("inf")
    best_val_metrics: Dict[str, float] = {}
    best_epoch = 0
    patience_counter = 0

    history: List[Dict[str, Any]] = []
    training_start_time = time.time()

    # Save initial training config
    config = {
        "architecture": "mobilenet_v3_small",
        "pretrained_weights": "ImageNet (DEFAULT)",
        "canonical_classes": CANONICAL_CLASSES,
        "class_to_idx": CLASS_TO_IDX,
        "input_size": [224, 224],
        "normalization": {"mean": IMAGENET_MEAN, "std": IMAGENET_STD},
        "epochs": epochs,
        "warmup_epochs": warmup_epochs,
        "batch_size": batch_size,
        "warmup_lr": warmup_lr,
        "finetune_lr": finetune_lr,
        "weight_decay": weight_decay,
        "patience": patience,
        "seed": seed,
        "device": str(device),
        "train_samples": len(train_dataset),
        "val_samples": len(val_dataset),
        "test_samples": len(test_dataset),
    }
    with open(evaluation_dir / "training_config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

    # 3. Two-Stage Training Loop
    optimizer: Optional[optim.Optimizer] = None
    scheduler: Optional[Any] = None

    for epoch in range(1, epochs + 1):
        epoch_start = time.time()

        # Handle Transition between Stage 1 (Warmup) and Stage 2 (Fine-Tuning)
        if epoch <= warmup_epochs:
            if epoch == 1:
                logger.info(f"--- STAGE 1: WARMUP (Epochs 1-{warmup_epochs}) --- Freezing backbone features.")
                freeze_backbone(model)
                optimizer = optim.AdamW(
                    filter(lambda p: p.requires_grad, model.parameters()),
                    lr=warmup_lr,
                    weight_decay=weight_decay,
                )
            stage_name = "Stage 1 (Warmup)"
            current_lr = warmup_lr
        else:
            if epoch == warmup_epochs + 1:
                logger.info(f"--- STAGE 2: FINE-TUNING (Epochs {warmup_epochs + 1}-{epochs}) --- Unfreezing full network.")
                unfreeze_backbone(model)
                optimizer = optim.AdamW(
                    model.parameters(),
                    lr=finetune_lr,
                    weight_decay=weight_decay,
                )
                scheduler = optim.lr_scheduler.CosineAnnealingLR(
                    optimizer, T_max=(epochs - warmup_epochs), eta_min=1e-6
                )
            stage_name = "Stage 2 (Fine-tune)"
            current_lr = optimizer.param_groups[0]["lr"] if optimizer else finetune_lr

        # Training Step
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer, device)

        if scheduler is not None and epoch > warmup_epochs:
            scheduler.step()

        # Validation Step
        val_loss, val_metrics, _, _ = evaluate_metrics(model, val_loader, criterion, device)
        elapsed_sec = round(time.time() - epoch_start, 1)

        epoch_record = {
            "epoch": epoch,
            "stage": stage_name,
            "learning_rate": current_lr,
            "train_loss": round(train_loss, 4),
            "train_accuracy": round(train_acc, 4),
            "val_loss": round(val_loss, 4),
            "val_accuracy": round(val_metrics["accuracy"], 4),
            "val_macro_precision": round(val_metrics["macro_precision"], 4),
            "val_macro_recall": round(val_metrics["macro_recall"], 4),
            "val_macro_f1": round(val_metrics["macro_f1"], 4),
            "elapsed_seconds": elapsed_sec,
        }
        history.append(epoch_record)

        print(
            f"Epoch [{epoch:02d}/{epochs:02d}] ({stage_name:<19}) | "
            f"Train Loss: {train_loss:.4f} Acc: {train_acc*100:.1f}% | "
            f"Val Loss: {val_loss:.4f} Acc: {val_metrics['accuracy']*100:.1f}% F1: {val_metrics['macro_f1']:.4f} | "
            f"Time: {elapsed_sec:.1f}s"
        )

        # Checkpointing and Early Stopping
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_val_metrics = val_metrics
            best_epoch = epoch
            patience_counter = 0

            checkpoint = {
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "architecture": "mobilenet_v3_small",
                "class_names": CANONICAL_CLASSES,
                "class_to_idx": CLASS_TO_IDX,
                "idx_to_class": IDX_TO_CLASS,
                "display_names": DISPLAY_NAMES,
                "input_size": [224, 224],
                "normalization": {"mean": IMAGENET_MEAN, "std": IMAGENET_STD},
                "best_val_loss": best_val_loss,
                "best_val_metrics": best_val_metrics,
                "training_config": config,
            }
            torch.save(checkpoint, best_checkpoint_path)
            logger.info(f"--> Saved new best model checkpoint (Val Loss: {val_loss:.4f}, Epoch {epoch})")
        else:
            patience_counter += 1
            if patience_counter >= patience:
                logger.info(f"Early stopping triggered after {epoch} epochs (Patience {patience} reached).")
                break

    total_training_time = round(time.time() - training_start_time, 1)
    logger.info(f"Training completed in {total_training_time:.1f}s. Best Epoch: {best_epoch} (Val Loss: {best_val_loss:.4f})")

    # 4. Final Evaluation on Held-Out Test Set using Best Checkpoint
    logger.info(f"Loading best checkpoint from {best_checkpoint_path} for final test set evaluation...")
    best_checkpoint = torch.load(best_checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(best_checkpoint["model_state_dict"])

    test_loss, test_metrics, y_true_test, y_pred_test = evaluate_metrics(
        model, test_loader, criterion, device
    )

    # Compute Detailed Per-Class Metrics and Confusion Matrix
    target_names = [DISPLAY_NAMES[cls] for cls in CANONICAL_CLASSES]
    cls_report = classification_report(
        y_true_test,
        y_pred_test,
        target_names=target_names,
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(y_true_test, y_pred_test)

    # 5. Save Artifacts and Plots
    with open(evaluation_dir / "training_history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

    final_test_summary = {
        "test_loss": round(test_loss, 4),
        "test_accuracy": round(test_metrics["accuracy"], 4),
        "test_macro_precision": round(test_metrics["macro_precision"], 4),
        "test_macro_recall": round(test_metrics["macro_recall"], 4),
        "test_macro_f1": round(test_metrics["macro_f1"], 4),
        "best_epoch": best_epoch,
        "best_val_loss": round(best_val_loss, 4),
        "best_val_accuracy": round(best_val_metrics["accuracy"], 4),
        "best_val_macro_f1": round(best_val_metrics["macro_f1"], 4),
        "total_training_time_seconds": total_training_time,
        "confusion_matrix": cm.tolist(),
        "per_class_metrics": {
            cls: {
                "precision": round(cls_report[DISPLAY_NAMES[cls]]["precision"], 4),
                "recall": round(cls_report[DISPLAY_NAMES[cls]]["recall"], 4),
                "f1_score": round(cls_report[DISPLAY_NAMES[cls]]["f1-score"], 4),
                "support": cls_report[DISPLAY_NAMES[cls]]["support"],
            }
            for cls in CANONICAL_CLASSES
        },
    }
    with open(evaluation_dir / "test_metrics.json", "w", encoding="utf-8") as f:
        json.dump(final_test_summary, f, indent=2)

    with open(evaluation_dir / "classification_report.json", "w", encoding="utf-8") as f:
        json.dump(cls_report, f, indent=2)

    plot_confusion_matrix(cm, evaluation_dir / "confusion_matrix.png")
    plot_training_history(history, evaluation_dir / "training_history.png")

    # 6. Print Final Evaluation Report
    print("\n" + "=" * 72)
    print("                    FINAL TEST EVALUATION REPORT                        ")
    print("=" * 72)
    print(f"Best Checkpoint Epoch:     {best_epoch}")
    print(f"Best Validation Loss:      {best_val_loss:.4f}")
    print(f"Best Validation Accuracy:  {best_val_metrics['accuracy']*100:.2f}%")
    print(f"Best Validation Macro F1:  {best_val_metrics['macro_f1']:.4f}")
    print("-" * 72)
    print(f"Test Set Loss:             {test_loss:.4f}")
    print(f"Test Set Overall Accuracy: {test_metrics['accuracy']*100:.2f}%")
    print(f"Test Set Macro Precision:  {test_metrics['macro_precision']:.4f}")
    print(f"Test Set Macro Recall:     {test_metrics['macro_recall']:.4f}")
    print(f"Test Set Macro F1:         {test_metrics['macro_f1']:.4f}")
    print("-" * 72)
    print("Per-Class Test Performance:")
    print(f"  {'Class':<16} | {'Precision':>10} | {'Recall':>10} | {'F1-Score':>10} | {'Support':>8}")
    print(f"  {'-'*16}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*8}")
    for cls in CANONICAL_CLASSES:
        metrics_c = final_test_summary["per_class_metrics"][cls]
        print(
            f"  {DISPLAY_NAMES[cls]:<16} | {metrics_c['precision']:>10.4f} | "
            f"{metrics_c['recall']:>10.4f} | {metrics_c['f1_score']:>10.4f} | {metrics_c['support']:>8}"
        )
    print("-" * 72)
    print("Test Confusion Matrix (Rows: True, Cols: Predicted):")
    header_str = "  " + " " * 16 + " | " + " | ".join(f"{DISPLAY_NAMES[c][:8]:>8}" for c in CANONICAL_CLASSES)
    print(header_str)
    for i, cls in enumerate(CANONICAL_CLASSES):
        row_str = " | ".join(f"{cm[i, j]:>8}" for j in range(len(CANONICAL_CLASSES)))
        print(f"  {DISPLAY_NAMES[cls]:<16} | {row_str}")
    print("=" * 72 + "\n")

    return final_test_summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train MobileNetV3-Small classifier for SWAYAM incident classification."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path("ml/data/dataset"),
        help="Root path containing train, val, and test partitions (default: ml/data/dataset)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("ml/checkpoints"),
        help="Directory to save model checkpoints (default: ml/checkpoints)",
    )
    parser.add_argument(
        "--evaluation-dir",
        type=Path,
        default=Path("ml/evaluation"),
        help="Directory to save evaluation metrics and plots (default: ml/evaluation)",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=15,
        help="Total training epochs (default: 15)",
    )
    parser.add_argument(
        "--warmup-epochs",
        type=int,
        default=3,
        help="Number of epochs to train only the classifier head (default: 3)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        choices=[8, 16, 32],
        default=16,
        help="Batch size for training and evaluation (default: 16)",
    )
    parser.add_argument(
        "--warmup-lr",
        type=float,
        default=1e-3,
        help="Learning rate for Stage 1 warmup (default: 1e-3)",
    )
    parser.add_argument(
        "--finetune-lr",
        type=float,
        default=1e-4,
        help="Learning rate for Stage 2 fine-tuning (default: 1e-4)",
    )
    parser.add_argument(
        "--weight-decay",
        type=float,
        default=1e-4,
        help="AdamW weight decay (default: 1e-4)",
    )
    parser.add_argument(
        "--patience",
        type=int,
        default=5,
        help="Early stopping patience in epochs based on validation loss (default: 5)",
    )
    parser.add_argument(
        "--num-workers",
        type=int,
        default=0,
        help="DataLoader worker subprocesses (default: 0 for reliable Windows execution)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic random seed (default: 42)",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Override compute device ('cpu', 'cuda') (default: auto-detect)",
    )

    args = parser.parse_args()

    try:
        run_training_pipeline(
            dataset_dir=args.dataset_dir,
            output_dir=args.output_dir,
            evaluation_dir=args.evaluation_dir,
            epochs=args.epochs,
            warmup_epochs=args.warmup_epochs,
            batch_size=args.batch_size,
            warmup_lr=args.warmup_lr,
            finetune_lr=args.finetune_lr,
            weight_decay=args.weight_decay,
            patience=args.patience,
            num_workers=args.num_workers,
            seed=args.seed,
            device_name=args.device,
        )
    except Exception as err:
        logger.error(f"Training pipeline failed: {err}")
        sys.exit(1)


if __name__ == "__main__":
    main()

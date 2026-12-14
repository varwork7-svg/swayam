"""Unit and Integration Tests for ml/scripts/train.py.

Verifies:
1. Canonical class definitions and deterministic class-to-index mapping.
2. MobileNetV3-Small architecture configuration and 4-class output logits.
3. Transform construction and verification that evaluation transforms lack random augmentation.
4. Checkpoint metadata completeness and class preservation.
5. Lightweight end-to-end execution on a synthetic mini-dataset (1 epoch).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import torch
import torchvision.transforms as transforms
from PIL import Image

from ml.scripts.train import (
    CANONICAL_CLASSES,
    CLASS_TO_IDX,
    DISPLAY_NAMES,
    IDX_TO_CLASS,
    IncidentDataset,
    build_model,
    build_transforms,
    freeze_backbone,
    run_training_pipeline,
    unfreeze_backbone,
)


def create_mini_image(path: Path) -> None:
    """Create a minimal 224x224 RGB test image."""
    img = Image.new("RGB", (224, 224), color=(120, 80, 40))
    img.save(path, format="JPEG")


def test_canonical_class_mapping() -> None:
    """Verify deterministic canonical class order and indices."""
    assert CANONICAL_CLASSES == ["fire", "road_accident", "flood", "other"]
    assert CLASS_TO_IDX["fire"] == 0
    assert CLASS_TO_IDX["road_accident"] == 1
    assert CLASS_TO_IDX["flood"] == 2
    assert CLASS_TO_IDX["other"] == 3
    for idx, name in IDX_TO_CLASS.items():
        assert CLASS_TO_IDX[name] == idx


def test_model_logits_output() -> None:
    """Verify MobileNetV3-Small outputs exactly 4 logits."""
    model = build_model(num_classes=4, pretrained=False)
    dummy_input = torch.randn(2, 3, 224, 224)
    output = model(dummy_input)

    assert output.shape == (2, 4), f"Expected shape (2, 4), got {output.shape}"

    # Verify freeze and unfreeze functionality
    freeze_backbone(model)
    for p in model.features.parameters():
        assert not p.requires_grad
    for p in model.classifier.parameters():
        assert p.requires_grad

    unfreeze_backbone(model)
    for p in model.parameters():
        assert p.requires_grad


def test_transform_pipelines() -> None:
    """Verify training transforms have augmentation and evaluation transforms do not."""
    train_tf, eval_tf = build_transforms()

    # Eval transform must contain NO random augmentation operations
    random_transform_types = (
        transforms.RandomHorizontalFlip,
        transforms.RandomVerticalFlip,
        transforms.RandomRotation,
        transforms.RandomCrop,
        transforms.ColorJitter,
        transforms.RandomResizedCrop,
    )

    eval_types = tuple(type(t) for t in eval_tf.transforms)
    for r_type in random_transform_types:
        assert r_type not in eval_types, f"Evaluation transform must not contain random augmentation: {r_type}"

    # Eval transform must contain Resize and Normalize
    assert any(isinstance(t, transforms.Resize) for t in eval_tf.transforms)
    assert any(isinstance(t, transforms.Normalize) for t in eval_tf.transforms)

    # Train transform must contain RandomHorizontalFlip and ColorJitter
    train_types = tuple(type(t) for t in train_tf.transforms)
    assert transforms.RandomHorizontalFlip in train_types
    assert transforms.ColorJitter in train_types


def test_lightweight_pipeline_execution() -> None:
    """Run a 1-epoch lightweight training and evaluation run on a tiny mock dataset."""
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        dataset_dir = tmp_dir / "dataset"
        output_dir = tmp_dir / "checkpoints"
        eval_dir = tmp_dir / "evaluation"

        # Create train, val, and test splits with 2 images per class
        for split in ["train", "val", "test"]:
            for cls in CANONICAL_CLASSES:
                cls_dir = dataset_dir / split / cls
                cls_dir.mkdir(parents=True, exist_ok=True)
                create_mini_image(cls_dir / "img1.jpg")
                create_mini_image(cls_dir / "img2.jpg")

        # Test IncidentDataset indexing
        _, eval_tf = build_transforms()
        ds = IncidentDataset(dataset_dir / "train", transform=eval_tf)
        assert len(ds) == 8  # 4 classes * 2 images
        item_tensor, target = ds[0]
        assert item_tensor.shape == (3, 224, 224)
        assert target in (0, 1, 2, 3)

        # Run 1-epoch pipeline (pretrained=False or True works; we use 1 epoch)
        results = run_training_pipeline(
            dataset_dir=dataset_dir,
            output_dir=output_dir,
            evaluation_dir=eval_dir,
            epochs=1,
            warmup_epochs=1,
            batch_size=4,
            warmup_lr=1e-3,
            finetune_lr=1e-4,
            patience=2,
            num_workers=0,
            seed=42,
            device_name="cpu",
        )

        assert "test_accuracy" in results
        assert "per_class_metrics" in results

        # Verify checkpoint file exists and contains metadata
        checkpoint_path = output_dir / "mobilenetv3_small_best.pt"
        assert checkpoint_path.exists()

        checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
        assert checkpoint["architecture"] == "mobilenet_v3_small"
        assert checkpoint["class_names"] == CANONICAL_CLASSES
        assert checkpoint["class_to_idx"] == CLASS_TO_IDX
        assert checkpoint["input_size"] == [224, 224]
        assert "mean" in checkpoint["normalization"]
        assert "model_state_dict" in checkpoint

        # Verify output evaluation artifacts
        assert (eval_dir / "training_history.json").exists()
        assert (eval_dir / "test_metrics.json").exists()
        assert (eval_dir / "classification_report.json").exists()
        assert (eval_dir / "training_config.json").exists()
        assert (eval_dir / "confusion_matrix.png").exists()
        assert (eval_dir / "training_history.png").exists()


def run_all_train_tests() -> None:
    print("\n[TEST] Running train.py test suite...")
    test_canonical_class_mapping()
    print("  [PASS] Canonical class definitions and indexing verified.")
    test_model_logits_output()
    print("  [PASS] MobileNetV3-Small architecture and 4 logits verified.")
    test_transform_pipelines()
    print("  [PASS] Transforms and deterministic evaluation preprocessing verified.")
    test_lightweight_pipeline_execution()
    print("  [PASS] Lightweight training loop, checkpointing, and evaluation verified.")
    print("\n[SUCCESS] ALL train.py TESTS PASSED SUCCESSFULLY!\n")


if __name__ == "__main__":
    run_all_train_tests()

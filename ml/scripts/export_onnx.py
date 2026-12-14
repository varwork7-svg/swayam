"""SWAYAM ONNX Model Exporter.

Loads the best trained PyTorch MobileNetV3-Small checkpoint and exports it
to a validated, high-performance ONNX format with exact canonical class ordering
and fixed shape [1, 3, 224, 224] for CPU inference.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn as nn
import torchvision
from torchvision import models

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("export_onnx")

CANONICAL_CLASSES: List[str] = ["fire", "road_accident", "flood", "other"]
CLASS_TO_IDX: Dict[str, int] = {cls: idx for idx, cls in enumerate(CANONICAL_CLASSES)}
IDX_TO_CLASS: Dict[int, str] = {idx: cls for idx, cls in enumerate(CANONICAL_CLASSES)}
DISPLAY_NAMES: Dict[str, str] = {
    "fire": "Fire",
    "road_accident": "Road Accident",
    "flood": "Flood",
    "other": "Other",
}
IMAGENET_MEAN: List[float] = [0.485, 0.456, 0.406]
IMAGENET_STD: List[float] = [0.229, 0.224, 0.225]
DEFAULT_OPSET: int = 17


def build_architecture(num_classes: int = len(CANONICAL_CLASSES)) -> nn.Module:
    """Reconstruct exact MobileNetV3-Small architecture used during training."""
    model = models.mobilenet_v3_small(weights=None)
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, num_classes)
    return model


def load_trained_model(
    checkpoint_path: Path,
    device: torch.device = torch.device("cpu"),
) -> Tuple[nn.Module, Dict[str, Any]]:
    """Load model state_dict and metadata from the training checkpoint."""
    checkpoint_path = Path(checkpoint_path).resolve()
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Checkpoint file not found: {checkpoint_path}")

    logger.info(f"Loading checkpoint: {checkpoint_path}")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)

    model = build_architecture(len(CANONICAL_CLASSES))
    state_dict = checkpoint.get("model_state_dict", checkpoint)
    model.load_state_dict(state_dict)
    model.to(device)
    model.eval()

    logger.info(f"Loaded model architecture: MobileNetV3-Small with 4 output logits.")
    return model, checkpoint


def export_to_onnx(
    model: nn.Module,
    output_path: Path,
    opset_version: int = DEFAULT_OPSET,
    input_shape: Tuple[int, int, int, int] = (1, 3, 224, 224),
) -> Path:
    """Export PyTorch model to an ONNX file."""
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    dummy_input = torch.randn(*input_shape, dtype=torch.float32)

    logger.info(
        f"Exporting to ONNX at {output_path} (opset={opset_version}, input_shape={input_shape})..."
    )
    torch.onnx.export(
        model,
        dummy_input,
        str(output_path),
        export_params=True,
        opset_version=opset_version,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes=None,  # Fixed shape [1, 3, 224, 224] for initial backend integration
    )
    logger.info(f"ONNX export completed. File size: {output_path.stat().st_size / (1024 * 1024):.2f} MB")
    return output_path


def validate_onnx_model(
    onnx_path: Path,
    expected_input_shape: Tuple[int, int, int, int] = (1, 3, 224, 224),
    expected_num_classes: int = 4,
) -> Dict[str, Any]:
    """Perform structural validation using onnx.checker and test ONNX Runtime session."""
    onnx_path = Path(onnx_path).resolve()
    if not onnx_path.is_file():
        raise FileNotFoundError(f"ONNX model file not found: {onnx_path}")

    # 1. Structural check via ONNX
    onnx_model = onnx.load(str(onnx_path))
    onnx.checker.check_model(onnx_model)
    logger.info("ONNX structural validation: PASSED (onnx.checker.check_model)")

    # 2. Inspect graph inputs and outputs
    graph = onnx_model.graph
    input_tensor = graph.input[0]
    output_tensor = graph.output[0]

    input_shape = [dim.dim_value for dim in input_tensor.type.tensor_type.shape.dim]
    output_shape = [dim.dim_value for dim in output_tensor.type.tensor_type.shape.dim]

    logger.info(f"Graph Input: name='{input_tensor.name}', shape={input_shape}")
    logger.info(f"Graph Output: name='{output_tensor.name}', shape={output_shape}")

    if tuple(input_shape) != expected_input_shape:
        raise ValueError(
            f"Input shape mismatch: expected {expected_input_shape}, got {tuple(input_shape)}"
        )
    if output_shape != [1, expected_num_classes]:
        raise ValueError(
            f"Output shape mismatch: expected [1, {expected_num_classes}], got {output_shape}"
        )

    # 3. ONNX Runtime execution verification
    ort_session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    dummy_np = np.random.randn(*expected_input_shape).astype(np.float32)
    ort_outputs = ort_session.run(None, {"input": dummy_np})
    raw_logits = ort_outputs[0]

    if raw_logits.shape != (1, expected_num_classes):
        raise ValueError(
            f"ONNX Runtime returned output shape {raw_logits.shape}, expected (1, {expected_num_classes})"
        )

    logger.info("ONNX Runtime CPU execution test: PASSED")
    return {
        "is_valid": True,
        "input_name": input_tensor.name,
        "input_shape": input_shape,
        "output_name": output_tensor.name,
        "output_shape": output_shape,
        "ir_version": onnx_model.ir_version,
        "opset_version": onnx_model.opset_import[0].version,
    }


def save_metadata(
    metadata_path: Path,
    onnx_path: Path,
    checkpoint: Dict[str, Any],
    val_info: Dict[str, Any],
    test_metrics_path: Optional[Path] = None,
) -> Path:
    """Save comprehensive metadata JSON alongside the exported ONNX model."""
    metadata_path = Path(metadata_path).resolve()
    metadata_path.parent.mkdir(parents=True, exist_ok=True)

    test_metrics = {}
    if test_metrics_path and Path(test_metrics_path).is_file():
        try:
            with open(test_metrics_path, "r", encoding="utf-8") as f:
                test_metrics = json.load(f)
        except Exception as exc:
            logger.warning(f"Could not load test metrics from {test_metrics_path}: {exc}")

    metadata = {
        "model_name": onnx_path.name,
        "model_format": "ONNX",
        "architecture": "mobilenet_v3_small",
        "file_size_bytes": onnx_path.stat().st_size,
        "file_size_mb": round(onnx_path.stat().st_size / (1024 * 1024), 2),
        "onnx_opset": val_info["opset_version"],
        "ir_version": val_info["ir_version"],
        "input": {
            "name": val_info["input_name"],
            "shape": val_info["input_shape"],
            "data_type": "float32",
            "channels_order": "NCHW",
            "color_space": "RGB",
        },
        "output": {
            "name": val_info["output_name"],
            "shape": val_info["output_shape"],
            "data_type": "float32",
            "num_classes": len(CANONICAL_CLASSES),
            "representation": "raw_logits",
        },
        "canonical_classes": CANONICAL_CLASSES,
        "class_to_idx": CLASS_TO_IDX,
        "idx_to_class": IDX_TO_CLASS,
        "display_names": DISPLAY_NAMES,
        "preprocessing": {
            "resize_dimensions": [224, 224],
            "interpolation": "BILINEAR",
            "scale": "1/255.0 to [0.0, 1.0]",
            "normalization": {
                "mean": IMAGENET_MEAN,
                "std": IMAGENET_STD,
            },
        },
        "source_checkpoint": {
            "path": str(checkpoint.get("training_config", {}).get("checkpoint_path", "ml/checkpoints/mobilenetv3_small_best.pt")),
            "best_epoch": checkpoint.get("epoch"),
            "best_val_loss": checkpoint.get("best_val_loss"),
            "best_val_accuracy": checkpoint.get("best_val_metrics", {}).get("accuracy"),
            "best_val_macro_f1": checkpoint.get("best_val_metrics", {}).get("macro_f1"),
        },
        "evaluation_summary": {
            "test_accuracy": test_metrics.get("test_accuracy"),
            "test_macro_f1": test_metrics.get("test_macro_f1"),
            "test_loss": test_metrics.get("test_loss"),
        },
        "export_metadata": {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "python_version": sys.version.split()[0],
            "pytorch_version": torch.__version__,
            "torchvision_version": torchvision.__version__,
            "onnx_version": onnx.__version__,
            "onnxruntime_version": ort.__version__,
        },
    }

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    logger.info(f"Saved metadata: {metadata_path}")
    return metadata_path


def parse_args() -> argparse.Namespace:
    """Parse command line arguments for ONNX export."""
    parser = argparse.ArgumentParser(
        description="Export PyTorch MobileNetV3-Small checkpoint to ONNX format.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=Path("ml/checkpoints/mobilenetv3_small_best.pt"),
        help="Path to PyTorch trained model checkpoint (.pt).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("ml/models"),
        help="Destination directory for exported ONNX model and metadata.",
    )
    parser.add_argument(
        "--model-name",
        type=str,
        default="swayam_mobilenetv3_small.onnx",
        help="Output filename for ONNX model.",
    )
    parser.add_argument(
        "--metadata-name",
        type=str,
        default="swayam_mobilenetv3_small.json",
        help="Output filename for model metadata JSON.",
    )
    parser.add_argument(
        "--test-metrics",
        type=Path,
        default=Path("ml/evaluation/test_metrics.json"),
        help="Path to evaluation test_metrics.json for metadata embedding.",
    )
    parser.add_argument(
        "--opset",
        type=int,
        default=DEFAULT_OPSET,
        help="Target ONNX opset version.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    model, checkpoint = load_trained_model(args.checkpoint)

    onnx_path = args.output_dir / args.model_name
    export_to_onnx(model, onnx_path, opset_version=args.opset)

    val_info = validate_onnx_model(onnx_path)

    metadata_path = args.output_dir / args.metadata_name
    save_metadata(
        metadata_path=metadata_path,
        onnx_path=onnx_path,
        checkpoint=checkpoint,
        val_info=val_info,
        test_metrics_path=args.test_metrics,
    )

    print("\n" + "=" * 70)
    print("               ONNX EXPORT AND STRUCTURAL SUMMARY               ")
    print("=" * 70)
    print(f"ONNX Model Path:       {onnx_path}")
    print(f"Model File Size:       {onnx_path.stat().st_size / (1024 * 1024):.2f} MB")
    print(f"ONNX Opset Version:    {val_info['opset_version']}")
    print(f"Input Tensor:          '{val_info['input_name']}' -> {val_info['input_shape']}")
    print(f"Output Tensor:         '{val_info['output_name']}' -> {val_info['output_shape']}")
    print(f"Metadata File:         {metadata_path}")
    print("Structural Integrity:  PASSED (onnx.checker + ORT CPU Session)")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()

"""SWAYAM ONNX Runtime Inference Utility.

Provides standalone, fast CPU inference for emergency incident classification
using the exported MobileNetV3-Small ONNX model.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import onnxruntime as ort
from PIL import Image

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("onnx_inference")

CANONICAL_CLASSES: List[str] = ["fire", "road_accident", "flood", "other"]
CLASS_TO_IDX: Dict[str, int] = {cls: idx for idx, cls in enumerate(CANONICAL_CLASSES)}
IDX_TO_CLASS: Dict[int, str] = {idx: cls for idx, cls in enumerate(CANONICAL_CLASSES)}
DISPLAY_NAMES: Dict[str, str] = {
    "fire": "Fire",
    "road_accident": "Road Accident",
    "flood": "Flood",
    "other": "Other",
}
IMAGENET_MEAN: np.ndarray = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD: np.ndarray = np.array([0.229, 0.224, 0.225], dtype=np.float32)
INPUT_SIZE: Tuple[int, int] = (224, 224)


def softmax(x: np.ndarray) -> np.ndarray:
    """Compute numerically stable softmax over axis -1."""
    e_x = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return e_x / np.sum(e_x, axis=-1, keepdims=True)


class ONNXIncidentClassifier:
    """Production-grade ONNX Runtime CPU classifier for incident images."""

    def __init__(
        self,
        model_path: Union[str, Path] = Path("ml/models/swayam_mobilenetv3_small.onnx"),
        metadata_path: Optional[Union[str, Path]] = None,
    ) -> None:
        self.model_path = Path(model_path).resolve()
        if not self.model_path.is_file():
            raise FileNotFoundError(f"ONNX model file not found: {self.model_path}")

        # Configure ONNX Runtime session for optimal CPU inference
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.intra_op_num_threads = 2
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

        self.session = ort.InferenceSession(
            str(self.model_path),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )

        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

        # Load metadata if present
        self.metadata: Dict[str, Any] = {}
        if metadata_path is None:
            candidate_meta = self.model_path.with_suffix(".json")
            if candidate_meta.is_file():
                metadata_path = candidate_meta

        if metadata_path and Path(metadata_path).is_file():
            try:
                with open(metadata_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
            except Exception as exc:
                logger.warning(f"Could not load metadata: {exc}")

        self.canonical_classes = self.metadata.get("canonical_classes", CANONICAL_CLASSES)
        self.display_names = self.metadata.get("display_names", DISPLAY_NAMES)

    def preprocess_image(
        self,
        image_input: Union[Image.Image, Path, str, bytes],
    ) -> np.ndarray:
        """Preprocess input into a normalized NCHW numpy array.

        Reproduces the deterministic torchvision evaluation transform:
        1. Open/convert to RGB
        2. Bilinear resize to 224x224
        3. Convert uint8 [0, 255] to float32 [0.0, 1.0]
        4. Normalize using ImageNet mean & std: (x - mean) / std
        5. Transpose HWC -> CHW
        6. Add batch dimension -> [1, 3, 224, 224]
        """
        if isinstance(image_input, Image.Image):
            pil_image = image_input.convert("RGB")
        elif isinstance(image_input, bytes):
            pil_image = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, (str, Path)):
            pil_image = Image.open(str(image_input)).convert("RGB")
        else:
            raise TypeError(f"Unsupported image input type: {type(image_input)}")

        # 1. Resize to (224, 224) using BILINEAR
        resized = pil_image.resize(INPUT_SIZE, resample=Image.Resampling.BILINEAR)

        # 2. To float32 array in [0.0, 1.0]
        arr = np.array(resized, dtype=np.float32) / 255.0

        # 3. ImageNet normalization
        normalized = (arr - IMAGENET_MEAN) / IMAGENET_STD

        # 4. Transpose HWC (224, 224, 3) -> CHW (3, 224, 224)
        chw = np.transpose(normalized, (2, 0, 1))

        # 5. Add batch dimension -> (1, 3, 224, 224)
        nchw = np.expand_dims(chw, axis=0).astype(np.float32)
        return nchw

    def predict_logits(
        self,
        image_input: Union[Image.Image, Path, str, bytes],
    ) -> np.ndarray:
        """Run ONNX model and return raw logits array of shape (1, 4)."""
        tensor = self.preprocess_image(image_input)
        ort_outputs = self.session.run([self.output_name], {self.input_name: tensor})
        return ort_outputs[0]

    def predict(
        self,
        image_input: Union[Image.Image, Path, str, bytes],
    ) -> Dict[str, Any]:
        """Run classification on image input.

        Returns:
            dict containing:
            - predicted_class: str ("fire", "road_accident", "flood", "other")
            - predicted_display_name: str ("Fire", "Road Accident", "Flood", "Other")
            - confidence: float (between 0.0 and 1.0)
            - probabilities: dict of class_name -> probability
            - raw_logits: list of float values
        """
        logits = self.predict_logits(image_input)[0]  # shape (4,)
        probs = softmax(logits)

        best_idx = int(np.argmax(probs))
        predicted_class = self.canonical_classes[best_idx]
        display_name = self.display_names.get(predicted_class, predicted_class.title())
        confidence = float(probs[best_idx])

        class_probabilities = {
            cls_name: round(float(probs[idx]), 6)
            for idx, cls_name in enumerate(self.canonical_classes)
        }

        return {
            "predicted_class": predicted_class,
            "predicted_display_name": display_name,
            "confidence": round(confidence, 4),
            "class_probabilities": class_probabilities,
            "raw_logits": [round(float(val), 6) for val in logits],
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run ONNX inference on an incident image file.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "image_path",
        type=Path,
        help="Path to the image file to classify.",
    )
    parser.add_argument(
        "--model-path",
        type=Path,
        default=Path("ml/models/swayam_mobilenetv3_small.onnx"),
        help="Path to the ONNX model file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    classifier = ONNXIncidentClassifier(model_path=args.model_path)
    result = classifier.predict(args.image_path)
    print("\n" + "=" * 60)
    print("           SWAYAM ONNX INFERENCE RESULT           ")
    print("=" * 60)
    print(f"Target Image:      {args.image_path}")
    print(f"Predicted Class:   {result['predicted_class']} ({result['predicted_display_name']})")
    print(f"Confidence:        {result['confidence'] * 100:.2f}%")
    print("Class Probabilities:")
    for cls_name, prob in result["class_probabilities"].items():
        print(f"  - {cls_name:15s}: {prob * 100:6.2f}%")
    print(f"Raw Logits:        {result['raw_logits']}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()

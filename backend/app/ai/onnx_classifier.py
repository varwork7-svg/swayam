"""Production ONNX Runtime CPU Classifier for SWAYAM Emergency Incidents.

Loads the exported MobileNetV3-Small ONNX model once, reuses the inference session,
performs deterministic ImageNet preprocessing matching the ML pipeline, and outputs
one of the four canonical categories: Fire, Road Accident, Flood, or Other.
"""

from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import onnxruntime as ort
from PIL import Image

from app.ai.base import BaseImageClassifier
from app.ai.schemas import AIStatus, ClassificationResult, ClassifierCategory
from app.services.media_service import _validate_magic_bytes

logger = logging.getLogger("app.ai.onnx_classifier")

# ImageNet normalization parameters (strictly identical to ML training pipeline)
IMAGENET_MEAN: np.ndarray = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD: np.ndarray = np.array([0.229, 0.224, 0.225], dtype=np.float32)
TARGET_IMAGE_SIZE: tuple[int, int] = (224, 224)

# Canonical class ordering from Phase 5A ML training & export:
# Index 0: fire           -> ClassifierCategory.FIRE ("Fire")
# Index 1: road_accident  -> ClassifierCategory.ROAD_ACCIDENT ("Road Accident")
# Index 2: flood          -> ClassifierCategory.FLOOD ("Flood")
# Index 3: other          -> ClassifierCategory.OTHER ("Other")
CANONICAL_INDEX_TO_CATEGORY: List[ClassifierCategory] = [
    ClassifierCategory.FIRE,
    ClassifierCategory.ROAD_ACCIDENT,
    ClassifierCategory.FLOOD,
    ClassifierCategory.OTHER,
]


def resolve_model_path(model_path: Union[str, Path, None]) -> Optional[Path]:
    """Resolve an ONNX model path robustly across different working directories.

    Supports:
    - Absolute paths
    - Relative to current working directory (e.g. repo root or backend/)
    - Relative to backend package root
    - Relative to workspace repository root
    - Direct filename lookup in ml/models/
    """
    if not model_path:
        return None

    path = Path(model_path)
    if path.is_absolute() and path.is_file():
        return path.resolve()

    # Determine reference anchors
    backend_dir = Path(__file__).resolve().parent.parent.parent  # .../backend
    repo_root = backend_dir.parent  # .../SWAYAM

    candidate_locations = [
        Path.cwd() / path,
        backend_dir / path,
        repo_root / path,
        repo_root / "ml" / "models" / path.name,
    ]

    for candidate in candidate_locations:
        try:
            resolved = candidate.resolve()
            if resolved.is_file():
                return resolved
        except Exception:
            continue

    return path.resolve()


def softmax(x: np.ndarray) -> np.ndarray:
    """Compute numerically stable softmax probabilities along the last axis."""
    e_x = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return e_x / np.sum(e_x, axis=-1, keepdims=True)


class ONNXImageClassifier(BaseImageClassifier):
    """Production ONNX Runtime CPU Image Classifier."""

    def __init__(
        self,
        model_path: Union[str, Path, None] = None,
    ) -> None:
        self.raw_model_path = model_path
        self.model_path: Optional[Path] = resolve_model_path(model_path) if model_path else None
        self._session: Optional[ort.InferenceSession] = None
        self._input_name: Optional[str] = None
        self._output_name: Optional[str] = None
        self._init_error: Optional[str] = None

        if self.model_path and self.model_path.is_file():
            self._load_session()
        elif self.model_path:
            self._init_error = f"Model file not found at: {self.model_path}"
            logger.warning(self._init_error)

    def _load_session(self) -> None:
        """Create and configure the ONNX Runtime CPU inference session once."""
        if self._session is not None:
            return

        try:
            opts = ort.SessionOptions()
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            opts.intra_op_num_threads = 2
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

            self._session = ort.InferenceSession(
                str(self.model_path),
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )

            inputs = self._session.get_inputs()
            outputs = self._session.get_outputs()
            if not inputs or not outputs:
                raise ValueError("ONNX graph lacks valid input or output tensor descriptors.")

            self._input_name = inputs[0].name
            self._output_name = outputs[0].name
            self._init_error = None
            logger.info(
                f"Successfully loaded ONNX model: {self.model_path} "
                f"(input: '{self._input_name}', output: '{self._output_name}')"
            )
        except Exception as exc:
            self._session = None
            self._input_name = None
            self._output_name = None
            self._init_error = f"Failed to initialize ONNX Runtime session: {str(exc)}"
            logger.error(self._init_error)

    def is_model_available(self) -> bool:
        """Check whether the ONNX Runtime session is initialized and ready."""
        return self._session is not None

    def preprocess_image(self, image_input: Union[bytes, Path, str]) -> np.ndarray:
        """Preprocess image input to exact ImageNet tensor specification.

        Matches ml/scripts/onnx_inference.py and torchvision evaluation transforms:
        1. Open with Pillow, convert to RGB
        2. Bilinear resize to 224x224
        3. Convert uint8 [0, 255] to float32 [0.0, 1.0]
        4. Normalize: (x - mean) / std with ImageNet constants
        5. Transpose HWC -> CHW
        6. Expand dimensions -> [1, 3, 224, 224]
        """
        if isinstance(image_input, bytes):
            pil_image = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, (str, Path)):
            pil_image = Image.open(str(image_input)).convert("RGB")
        else:
            raise TypeError(f"Unsupported image input type: {type(image_input)}")

        # 1. Resize to (224, 224) using BILINEAR
        resized = pil_image.resize(TARGET_IMAGE_SIZE, resample=Image.Resampling.BILINEAR)

        # 2. To float32 array in [0.0, 1.0]
        arr = np.array(resized, dtype=np.float32) / 255.0

        # 3. ImageNet normalization
        normalized = (arr - IMAGENET_MEAN) / IMAGENET_STD

        # 4. Transpose HWC (224, 224, 3) -> CHW (3, 224, 224)
        chw = np.transpose(normalized, (2, 0, 1))

        # 5. Add batch dimension -> (1, 3, 224, 224)
        nchw = np.expand_dims(chw, axis=0).astype(np.float32)
        return nchw

    def classify_image(self, image_path: Union[str, Path]) -> ClassificationResult:
        """Classify a stored image file safely.

        Guarantees:
        - Never crashes or raises unhandled exceptions.
        - Checks file existence and binary integrity.
        - If model is available, executes ONNX Runtime CPU inference.
        - If model is unavailable or missing, returns UNAVAILABLE without failing.
        - If file is corrupted or inference fails, returns FAILED with clean error.
        """
        try:
            path = Path(image_path)
            if not path.is_file():
                return ClassificationResult(
                    status=AIStatus.FAILED,
                    error=f"Image file does not exist: {path}",
                )

            # Read image content and verify binary integrity
            content = path.read_bytes()
            if len(content) == 0:
                return ClassificationResult(
                    status=AIStatus.FAILED,
                    error="Uploaded image file is empty",
                )

            # Verify magic bytes (JPEG, PNG, WEBP)
            try:
                _validate_magic_bytes(content)
            except Exception as val_err:
                return ClassificationResult(
                    status=AIStatus.FAILED,
                    error=f"Invalid or corrupted image: {str(val_err)}",
                )

            # Check model availability
            if not self.is_model_available():
                return ClassificationResult(
                    predicted_category=None,
                    confidence=None,
                    status=AIStatus.UNAVAILABLE,
                    details=(
                        self._init_error
                        or "AI inference is currently unavailable: No trained model weights configured. "
                        "Classifier architecture is ready for trained model weights integration."
                    ),
                )

            # Preprocess image
            tensor = self.preprocess_image(content)

            # Execute ONNX Runtime CPU inference
            ort_outputs = self._session.run([self._output_name], {self._input_name: tensor})
            logits = ort_outputs[0][0]  # shape (4,)

            # Convert logits to probabilities
            probs = softmax(logits)
            best_idx = int(np.argmax(probs))
            predicted_enum = CANONICAL_INDEX_TO_CATEGORY[best_idx]
            confidence = round(float(probs[best_idx]), 4)

            # Format class probability distribution
            probabilities_dict = {
                cat.value: round(float(probs[idx]), 4)
                for idx, cat in enumerate(CANONICAL_INDEX_TO_CATEGORY)
            }

            details = json.dumps({
                "probabilities": probabilities_dict,
                "raw_logits": [round(float(val), 4) for val in logits],
            })

            return ClassificationResult(
                predicted_category=predicted_enum.value,
                confidence=confidence,
                status=AIStatus.SUCCESS,
                details=details,
            )

        except Exception as exc:
            logger.exception(f"Unexpected error during ONNX image classification: {exc}")
            return ClassificationResult(
                status=AIStatus.FAILED,
                error=f"ONNX classifier error: {str(exc)}",
            )

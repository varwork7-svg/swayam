from __future__ import annotations

from app.ai.base import BaseImageClassifier
from app.ai.classifier import (
    PrototypeImageClassifier,
    get_classifier,
    set_classifier,
)
from app.ai.onnx_classifier import ONNXImageClassifier, resolve_model_path
from app.ai.schemas import (
    AIStatus,
    ClassificationResult,
    ClassifierCategory,
)

__all__ = [
    "BaseImageClassifier",
    "PrototypeImageClassifier",
    "ONNXImageClassifier",
    "resolve_model_path",
    "get_classifier",
    "set_classifier",
    "ClassifierCategory",
    "AIStatus",
    "ClassificationResult",
]

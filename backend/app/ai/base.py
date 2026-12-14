from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from app.ai.schemas import ClassificationResult


class BaseImageClassifier(ABC):
    """Abstract base class establishing the contract for image classification models.

    Any production model (e.g. PyTorch, ONNX, TFLite) or prototype implementation
    must inherit from this base class and implement `classify_image`.
    """

    @abstractmethod
    def is_model_available(self) -> bool:
        """Check whether a trained model is loaded and ready for real inference."""
        pass

    @abstractmethod
    def classify_image(self, image_path: str | Path) -> ClassificationResult:
        """Classify a stored image file and return a standardized ClassificationResult.

        This method must be safe: it must never crash or raise unhandled exceptions
        when given missing files, non-images, or corrupted files.
        """
        pass

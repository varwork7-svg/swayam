from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path

from app.ai.base import BaseImageClassifier
from app.ai.schemas import AIStatus, ClassificationResult, ClassifierCategory
from app.core.config import settings
from app.services.media_service import _validate_magic_bytes


class PrototypeImageClassifier(BaseImageClassifier):
    """Prototype image classifier implementation.

    Decouples model loading from request handling. When no trained model file
    is available, it explicitly marks classification as UNAVAILABLE (or performs
    deterministic prototype inference if `allow_prototype_mock` is explicitly enabled)
    rather than fabricating genuine AI accuracy.
    """

    def __init__(
        self,
        model_path: str | Path | None = None,
        allow_prototype_mock: bool = False,
    ) -> None:
        self.model_path = Path(model_path) if model_path else None
        self.allow_prototype_mock = allow_prototype_mock

    def is_model_available(self) -> bool:
        """Check if a trained model weight file is configured and exists."""
        return self.model_path is not None and self.model_path.is_file()

    def classify_image(self, image_path: str | Path) -> ClassificationResult:
        """Classify a stored image file safely.

        Guarantees:
        - Never crashes or raises unhandled exceptions.
        - Checks file existence and binary integrity.
        - If real weights exist in the future, loads and runs real inference.
        - If no real weights exist, reports UNAVAILABLE (or prototype mock if enabled).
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

            # Inspect magic bytes (ensures file is actually JPEG, PNG, or WEBP)
            try:
                _validate_magic_bytes(content)
            except Exception as val_err:
                return ClassificationResult(
                    status=AIStatus.FAILED,
                    error=f"Invalid or corrupted image: {str(val_err)}",
                )

            # 1. Real trained model evaluation (future plug-and-play hook)
            if self.is_model_available():
                # Placeholder for loading actual weights (.pt, .onnx, etc.)
                return self._run_trained_model(content)

            # 2. Prototype / Mock mode (for testing integration flows)
            if self.allow_prototype_mock:
                return self._run_prototype_mock(content)

            # 3. Default state when no trained model exists
            return ClassificationResult(
                predicted_category=None,
                confidence=None,
                status=AIStatus.UNAVAILABLE,
                details=(
                    "AI inference is currently unavailable: No trained model weights configured. "
                    "Classifier architecture is ready for trained model weights integration."
                ),
            )

        except Exception as exc:
            return ClassificationResult(
                status=AIStatus.FAILED,
                error=f"Unexpected classifier error: {str(exc)}",
            )

    def _run_prototype_mock(self, content: bytes) -> ClassificationResult:
        """Deterministic prototype mock evaluation for testing integration pipelines."""
        digest = hashlib.sha256(content).hexdigest()
        hash_val = int(digest[:8], 16)

        categories = [
            ClassifierCategory.FIRE.value,
            ClassifierCategory.ROAD_ACCIDENT.value,
            ClassifierCategory.FLOOD.value,
            ClassifierCategory.OTHER.value,
        ]
        category_index = hash_val % len(categories)
        predicted_category = categories[category_index]

        # Deterministic confidence between 0.70 and 0.95
        confidence = round(0.70 + ((hash_val % 26) / 100.0), 2)

        return ClassificationResult(
            predicted_category=predicted_category,
            confidence=confidence,
            status=AIStatus.SUCCESS,
            details="Prototype mock prediction: Generated for test verification without a trained model.",
        )

    def _run_trained_model(self, content: bytes) -> ClassificationResult:
        """Hook for executing real trained model inference via ONNXImageClassifier."""
        if not hasattr(self, "_onnx_delegate") or self._onnx_delegate is None:
            from app.ai.onnx_classifier import ONNXImageClassifier
            self._onnx_delegate = ONNXImageClassifier(model_path=self.model_path)
        
        # Write to temporary file or run directly
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)
        try:
            return self._onnx_delegate.classify_image(tmp_path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink()


_classifier_instance: BaseImageClassifier | None = None


def get_classifier() -> BaseImageClassifier:
    """Get the cached singleton image classifier instance.

    Priority:
    1. If `AI_MOCK_MODE` is True, returns PrototypeImageClassifier(allow_prototype_mock=True).
    2. If `AI_MODEL_PATH` is configured, returns cached ONNXImageClassifier(model_path=settings.AI_MODEL_PATH).
    3. Otherwise, returns PrototypeImageClassifier(model_path=None) which safely reports UNAVAILABLE.
    """
    global _classifier_instance
    if _classifier_instance is None:
        if getattr(settings, "AI_MOCK_MODE", False):
            _classifier_instance = PrototypeImageClassifier(allow_prototype_mock=True)
        elif settings.AI_MODEL_PATH:
            from app.ai.onnx_classifier import ONNXImageClassifier
            _classifier_instance = ONNXImageClassifier(model_path=settings.AI_MODEL_PATH)
        else:
            _classifier_instance = PrototypeImageClassifier(
                model_path=None,
                allow_prototype_mock=False,
            )
    return _classifier_instance


def set_classifier(classifier: BaseImageClassifier | None) -> None:
    """Override or reset the singleton classifier instance (useful for testing)."""
    global _classifier_instance
    _classifier_instance = classifier

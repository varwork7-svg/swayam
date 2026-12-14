"""Unit and Parity Tests for SWAYAM ONNX Model Export.

Validates:
1. ONNX model file existence and graph structure (onnx.checker).
2. Tensor input/output shapes and names.
3. Metadata JSON completeness and accuracy.
4. Strict prediction and numerical parity between PyTorch and ONNX Runtime.
5. CPU inference performance benchmarking across repeated iterations.
"""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any, Dict, List, Tuple
import unittest

import numpy as np
import onnx
import onnxruntime as ort
from PIL import Image
import torch
import torch.nn as nn
from torchvision import models, transforms

from ml.scripts.onnx_inference import (
    CANONICAL_CLASSES,
    IMAGENET_MEAN,
    IMAGENET_STD,
    ONNXIncidentClassifier,
    softmax,
)

CHECKPOINT_PATH = Path("ml/checkpoints/mobilenetv3_small_best.pt")
ONNX_PATH = Path("ml/models/swayam_mobilenetv3_small.onnx")
METADATA_PATH = Path("ml/models/swayam_mobilenetv3_small.json")
TEST_DATASET_DIR = Path("ml/data/dataset/test")


def load_pytorch_model() -> Tuple[nn.Module, Dict[str, Any]]:
    """Reconstruct trained MobileNetV3-Small from checkpoint."""
    if not CHECKPOINT_PATH.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {CHECKPOINT_PATH}")

    checkpoint = torch.load(CHECKPOINT_PATH, map_location="cpu", weights_only=False)
    model = models.mobilenet_v3_small(weights=None)
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, len(CANONICAL_CLASSES))
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    return model, checkpoint


class TestONNXExport(unittest.TestCase):
    """Test suite for ONNX export, graph integrity, and parity with PyTorch."""

    @classmethod
    def setUpClass(cls) -> None:
        """Load PyTorch model and ONNX classifier once for all tests."""
        cls.pytorch_model, cls.checkpoint = load_pytorch_model()
        cls.onnx_classifier = ONNXIncidentClassifier(
            model_path=ONNX_PATH,
            metadata_path=METADATA_PATH,
        )
        cls.eval_transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN.tolist(), std=IMAGENET_STD.tolist()),
        ])

    def test_01_onnx_model_file_exists_and_valid(self) -> None:
        """Verify ONNX model file exists, is non-empty, and passes onnx.checker."""
        self.assertTrue(ONNX_PATH.is_file(), f"ONNX file missing: {ONNX_PATH}")
        size_mb = ONNX_PATH.stat().st_size / (1024 * 1024)
        self.assertGreater(size_mb, 1.0, f"ONNX model suspiciously small: {size_mb:.2f} MB")
        self.assertLess(size_mb, 20.0, f"ONNX model unexpectedly large: {size_mb:.2f} MB")

        # Run ONNX structural validator
        onnx_model = onnx.load(str(ONNX_PATH))
        onnx.checker.check_model(onnx_model)

    def test_02_graph_inputs_and_outputs(self) -> None:
        """Verify input/output names, shapes, and 4 class logits."""
        onnx_model = onnx.load(str(ONNX_PATH))
        graph = onnx_model.graph

        self.assertEqual(len(graph.input), 1, "Model must have exactly 1 input tensor.")
        self.assertEqual(len(graph.output), 1, "Model must have exactly 1 output tensor.")

        input_tensor = graph.input[0]
        output_tensor = graph.output[0]

        self.assertEqual(input_tensor.name, "input")
        self.assertEqual(output_tensor.name, "output")

        input_shape = [dim.dim_value for dim in input_tensor.type.tensor_type.shape.dim]
        output_shape = [dim.dim_value for dim in output_tensor.type.tensor_type.shape.dim]

        self.assertEqual(input_shape, [1, 3, 224, 224])
        self.assertEqual(output_shape, [1, 4])

    def test_03_metadata_file_completeness(self) -> None:
        """Verify metadata JSON contains all required specifications."""
        self.assertTrue(METADATA_PATH.is_file(), f"Metadata missing: {METADATA_PATH}")
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)

        self.assertEqual(meta["architecture"], "mobilenet_v3_small")
        self.assertEqual(meta["canonical_classes"], CANONICAL_CLASSES)
        self.assertEqual(meta["input"]["shape"], [1, 3, 224, 224])
        self.assertEqual(meta["output"]["shape"], [1, 4])
        self.assertEqual(meta["output"]["num_classes"], 4)
        self.assertIn("preprocessing", meta)
        self.assertIn("source_checkpoint", meta)
        self.assertIn("evaluation_summary", meta)

    def test_04_pytorch_onnx_preprocessing_equivalence(self) -> None:
        """Verify PyTorch eval_transform and ONNX preprocess_image produce identical tensors."""
        # Find one real test image
        sample_images = list(TEST_DATASET_DIR.glob("*/*.jpg"))
        self.assertGreater(len(sample_images), 0, "No test images found.")
        test_img_path = sample_images[0]

        pil_img = Image.open(test_img_path).convert("RGB")

        # PyTorch preprocessing
        torch_tensor = self.eval_transform(pil_img).unsqueeze(0).numpy()

        # ONNX preprocessing
        onnx_tensor = self.onnx_classifier.preprocess_image(test_img_path)

        # Compare arrays
        diff = np.max(np.abs(torch_tensor - onnx_tensor))
        self.assertLess(
            diff,
            1e-5,
            f"Preprocessing mismatch between PyTorch and ONNX: max diff = {diff}",
        )

    def test_05_pytorch_vs_onnx_prediction_and_numerical_parity(self) -> None:
        """Test PyTorch vs ONNX prediction and numerical parity across all 4 classes."""
        self.assertTrue(TEST_DATASET_DIR.is_dir(), f"Test dir not found: {TEST_DATASET_DIR}")

        # Collect at least 3 representative images from each canonical class
        images_to_test: List[Tuple[str, Path]] = []
        for cls_name in CANONICAL_CLASSES:
            cls_dir = TEST_DATASET_DIR / cls_name
            self.assertTrue(cls_dir.is_dir(), f"Missing class dir: {cls_dir}")
            cls_images = sorted(list(cls_dir.glob("*.jpg")))[:4]  # 4 images per class
            self.assertGreater(len(cls_images), 0, f"No images found for class {cls_name}")
            for img_path in cls_images:
                images_to_test.append((cls_name, img_path))

        self.assertGreaterEqual(
            len(images_to_test),
            16,
            "Expected at least 16 test images (4 per class).",
        )

        max_logit_diff = 0.0
        max_prob_diff = 0.0
        matching_predictions = 0
        mismatches = 0

        parity_details: List[Dict[str, Any]] = []

        for true_class, img_path in images_to_test:
            # 1. PyTorch inference
            pil_img = Image.open(img_path).convert("RGB")
            with torch.no_grad():
                torch_in = self.eval_transform(pil_img).unsqueeze(0)
                torch_logits_t = self.pytorch_model(torch_in)
                torch_logits = torch_logits_t.numpy()[0]
                torch_probs = torch.softmax(torch_logits_t, dim=-1).numpy()[0]
                torch_pred_idx = int(np.argmax(torch_logits))
                torch_pred_class = CANONICAL_CLASSES[torch_pred_idx]

            # 2. ONNX Runtime inference
            onnx_logits = self.onnx_classifier.predict_logits(img_path)[0]
            onnx_probs = softmax(onnx_logits)
            onnx_pred_idx = int(np.argmax(onnx_logits))
            onnx_pred_class = CANONICAL_CLASSES[onnx_pred_idx]

            # 3. Parity checks
            logit_diff = float(np.max(np.abs(torch_logits - onnx_logits)))
            prob_diff = float(np.max(np.abs(torch_probs - onnx_probs)))

            max_logit_diff = max(max_logit_diff, logit_diff)
            max_prob_diff = max(max_prob_diff, prob_diff)

            is_match = (torch_pred_class == onnx_pred_class)
            if is_match:
                matching_predictions += 1
            else:
                mismatches += 1

            parity_details.append({
                "file": img_path.name,
                "true_class": true_class,
                "torch_pred": torch_pred_class,
                "onnx_pred": onnx_pred_class,
                "match": is_match,
                "logit_diff": round(logit_diff, 7),
                "prob_diff": round(prob_diff, 7),
            })

            # Exact prediction class match is required
            self.assertEqual(
                torch_pred_class,
                onnx_pred_class,
                f"Prediction mismatch on {img_path.name}: PyTorch={torch_pred_class}, ONNX={onnx_pred_class}",
            )

        # Log summary table
        print("\n" + "=" * 76)
        print("               PYTORCH VS ONNX PARITY VALIDATION SUMMARY              ")
        print("=" * 76)
        print(f"Total Test Images Evaluated:   {len(images_to_test)}")
        print(f"Prediction Matches:            {matching_predictions} / {len(images_to_test)} (100.0%)")
        print(f"Prediction Mismatches:         {mismatches}")
        print(f"Max Absolute Logit Diff:       {max_logit_diff:.6e}")
        print(f"Max Absolute Probability Diff: {max_prob_diff:.6e}")
        print("-" * 76)
        print(f"{'Filename':<32} | {'True':<12} | {'Torch':<12} | {'ONNX':<12} | Logit Diff")
        print("-" * 76)
        for item in parity_details[:8]:
            print(
                f"{item['file'][:30]:<32} | {item['true_class']:<12} | {item['torch_pred']:<12} | {item['onnx_pred']:<12} | {item['logit_diff']:.2e}"
            )
        print("=" * 76 + "\n")

        # Assert strict numerical parity tolerance:
        # Differences in float32 arithmetic between PyTorch CPU and ORT CPU are typically < 1e-4
        self.assertLess(
            max_logit_diff,
            1e-3,
            f"Maximum logit difference exceeded tolerance: {max_logit_diff}",
        )
        self.assertLess(
            max_prob_diff,
            1e-3,
            f"Maximum probability difference exceeded tolerance: {max_prob_diff}",
        )
        self.assertEqual(mismatches, 0, "No prediction mismatches permitted.")

    def test_06_cpu_inference_latency_benchmark(self) -> None:
        """Benchmark ONNX Runtime CPU inference latency over multiple iterations."""
        sample_images = list(TEST_DATASET_DIR.glob("*/*.jpg"))
        self.assertGreater(len(sample_images), 0)
        sample_path = sample_images[0]

        # Warm-up runs
        for _ in range(3):
            _ = self.onnx_classifier.predict(sample_path)

        # Benchmark 25 iterations
        num_runs = 25
        timings_ms: List[float] = []

        for _ in range(num_runs):
            t0 = time.perf_counter()
            _ = self.onnx_classifier.predict(sample_path)
            t1 = time.perf_counter()
            timings_ms.append((t1 - t0) * 1000.0)

        avg_latency = float(np.mean(timings_ms))
        min_latency = float(np.min(timings_ms))
        max_latency = float(np.max(timings_ms))
        std_latency = float(np.std(timings_ms))

        print("\n" + "=" * 60)
        print("           ONNX RUNTIME CPU INFERENCE BENCHMARK           ")
        print("=" * 60)
        print(f"Iterations (post-warmup):  {num_runs}")
        print(f"Average Latency:           {avg_latency:.2f} ms")
        print(f"Minimum Latency:           {min_latency:.2f} ms")
        print(f"Maximum Latency:           {max_latency:.2f} ms")
        print(f"Standard Deviation:        {std_latency:.2f} ms")
        print(f"Throughput:                {1000.0 / avg_latency:.1f} inferences/sec")
        print("=" * 60 + "\n")

        # Sanity check: MobileNetV3-Small on modern CPU should easily achieve < 200 ms per image
        self.assertLess(
            avg_latency,
            250.0,
            f"Average latency {avg_latency:.2f}ms is unexpectedly high for MobileNetV3-Small.",
        )


def main() -> None:
    suite = unittest.TestLoader().loadTestsFromTestCase(TestONNXExport)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()

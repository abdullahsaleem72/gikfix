"""
GIKFix Unit Tests — Vision Pipeline (YOLO -> Gemini 3.8 Flash VisionTriageSubAgent)
Uses a generated minimal valid PNG image (zero external deps required).
"""

import base64
import os
import struct
import tempfile
import unittest
import zlib

from ai.llm_config import get_gemini_model
from ai.subagents import VisionTriageSubAgent
from backend.db import init_db
from backend.routes import APIHandler
from vision.yolo_detector import YOLODetector, save_uploaded_image


def make_dummy_png_bytes(width: int = 32, height: int = 32) -> bytes:
    """Builds a minimal valid RGB PNG in pure Python."""
    def chunk(ctype: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + ctype
            + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw_scanlines = b"".join(b"\x00" + (b"\x46\x5d\x43" * width) for _ in range(height))
    idat = zlib.compress(raw_scanlines)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class TestVisionPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.png_bytes = make_dummy_png_bytes(64, 48)
        cls.data_url = "data:image/png;base64," + base64.b64encode(cls.png_bytes).decode("ascii")

    def test_01_graceful_fallback_when_yolo_unavailable(self):
        """Missing ultralytics/onnxruntime/weights must not crash startup or detect()."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(self.png_bytes)
            tmp_path = tf.name
        try:
            detector = YOLODetector(backend="onnx", model_path="nonexistent_model.onnx")
            res = detector.detect(tmp_path)
            self.assertEqual(res["status"], "unavailable")
            self.assertEqual(res["detections"], [])
            self.assertIn("install_hint", res)
            self.assertEqual(res["image_size"], [64, 48])
        finally:
            os.remove(tmp_path)

    def test_02_save_uploaded_image_and_mock_yolo_to_subagent(self):
        """Verifies structured YOLO detections flow automatically into VisionTriageSubAgent."""
        with tempfile.TemporaryDirectory() as tmpdir:
            saved = save_uploaded_image(self.data_url, filename="socket_damage.png", upload_dir=tmpdir)
            self.assertTrue(os.path.exists(saved["path"]))
            self.assertEqual(saved["image_size"], [64, 48])

            mock_dets = [
                {"label": "sink", "confidence": 0.91, "bbox": [10.0, 12.0, 50.0, 44.0], "bbox_norm": [0.156, 0.25, 0.781, 0.917]},
                {"label": "bottle", "confidence": 0.62, "bbox": [2.0, 5.0, 14.0, 28.0], "bbox_norm": [0.031, 0.104, 0.219, 0.583]},
            ]
            detector = YOLODetector(inference_fn=lambda _path: mock_dets)
            yolo_out = detector.detect(saved["path"])

            self.assertEqual(yolo_out["status"], "ok")
            self.assertEqual(yolo_out["detection_count"], 2)
            self.assertEqual(yolo_out["department_hint"], "Plumbing")

            subagent = VisionTriageSubAgent()
            triage = subagent.run(
                message="Water is leaking under this washroom fixture",
                yolo_result=yolo_out,
                image_base64=saved["base64_data"],
                image_mime_type=saved["mime_type"],
            )
            self.assertEqual(triage["type"], "VISION_TRIAGE_RESPONSE")
            self.assertEqual(triage["ticket_data"]["department"], "Plumbing")
            self.assertEqual(triage["trace"]["subagent"], "VisionTriageSubAgent")
            self.assertEqual(triage["trace"]["yolo_detections_count"], 2)
            self.assertIn("vision-inspection", triage["trace"]["skills_used"])

    def test_03_api_vision_analyze_and_chat_image_trigger(self):
        """Verifies POST /api/vision/analyze and chat image upload execute cleanly."""
        res = APIHandler.handle_vision_analyze({
            "image_data": self.data_url,
            "image_filename": "demo.png",
            "message": "Sparking electrical socket near desk",
        })
        self.assertEqual(res["status"], 200)
        body = res["body"]
        self.assertEqual(body["type"], "VISION_TRIAGE_RESPONSE")
        self.assertEqual(body["ticket_data"]["department"], "Electrical")
        self.assertEqual(body["ticket_data"]["priority"], "Critical")
        self.assertEqual(body["trace"]["subagent"], "VisionTriageSubAgent")
        self.assertIn(get_gemini_model(), body["trace"].get("target_model", body["trace"].get("model", "")))


if __name__ == "__main__":
    unittest.main(verbosity=2)

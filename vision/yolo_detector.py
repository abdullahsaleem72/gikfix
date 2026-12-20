"""
GIKFix Vision Pipeline — Lazy-Loaded CPU-Friendly YOLO Detector
Supports two optional open-source backends:
  1. `ultralytics` (default: yolo11n.pt / yolov8n.pt on CPU)
  2. `onnxruntime` (when YOLO_MODEL_PATH points to an .onnx model)

If neither dependency nor weights are installed (e.g. on Python 3.14 without
PyTorch/ONNX wheels), the detector degrades gracefully with clear diagnostics
and NEVER crashes application startup.
"""

import base64
import datetime
import os
import re
import struct
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from ai.llm_config import PROJECT_ROOT, get_yolo_config

UPLOADS_DIR = os.path.join(PROJECT_ROOT, "uploads")

# Standard COCO-80 labels for ONNX Runtime fallback decoding
COCO_LABELS = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog",
    "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella",
    "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle",
    "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich",
    "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book",
    "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
]

# Custom-trained GIKFix campus maintenance fault classes (vision/models/gikfix_maintenance_yolo.pt)
MAINTENANCE_FAULT_PROFILES: Dict[str, Dict[str, Any]] = {
    "burning_socket": {
        "department": "Electrical",
        "category": "Safety Hazard",
        "priority": "Critical",
        "sla_hours": 1,
        "title": "Urgent Electrical Hazard: Burning / Sparking Wall Socket Detected",
        "description": "Visual inspection detected scorch marks and electrical arcing/burning around a wall power socket. Immediate circuit isolation and replacement by an on-duty electrician is required to prevent fire or shock hazards.",
    },
    "water_leakage": {
        "department": "Plumbing",
        "category": "Plumbing",
        "priority": "Critical",
        "sla_hours": 1,
        "title": "Urgent Plumbing Fault: Active Water Leakage Detected",
        "description": "Visual inspection detected active water dripping/leakage from a pipe joint with floor water pooling. Immediate valve isolation and plumbing repair is requested to prevent water wastage and slip hazards.",
    },
    "exposed_wiring": {
        "department": "Electrical",
        "category": "Safety Hazard",
        "priority": "Critical",
        "sla_hours": 1,
        "title": "Electrical Safety Hazard: Exposed Live Wiring Detected",
        "description": "Visual inspection identified uninsulated/exposed electrical wires protruding from an open wall junction box. Immediate electrical insulation and safe enclosure are required.",
    },
    "broken_furniture": {
        "department": "Hostel",
        "category": "Hostel & Furniture",
        "priority": "Medium",
        "sla_hours": 24,
        "title": "Hostel Facility Repair: Damaged Wooden Furniture Frame",
        "description": "Visual inspection detected a fractured/broken wooden furniture frame (bed slat or chair/table structure). Carpentry inspection and repair or replacement are requested.",
    },
    "broken_light": {
        "department": "Electrical",
        "category": "Lighting",
        "priority": "Medium",
        "sla_hours": 24,
        "title": "Electrical Fixture Fault: Damaged / Burnt Lighting Tube",
        "description": "Visual inspection detected a dislodged or burnt-out overhead tube light fixture. Technician visit requested to replace the lighting tube/starter safely.",
    },
    "wifi_router_fault": {
        "department": "IT",
        "category": "IT & Network",
        "priority": "High",
        "sla_hours": 4,
        "title": "Network Outage: Wi-Fi Access Point Fault Indicator Active",
        "description": "Visual inspection detected red/amber fault LEDs on a campus wireless access point/router. IT network support is requested to diagnose uplink connectivity and restore campus Wi-Fi.",
    },
    "geyser_fault": {
        "department": "Plumbing",
        "category": "Hot Water / Geyser",
        "priority": "High",
        "sla_hours": 4,
        "title": "Hot Water System Fault: Gas Geyser / Boiler Issue Detected",
        "description": "Visual inspection detected soot/burner malfunction or abnormal gauge state on a hostel hot water geyser. Plumbing/boiler technician inspection is requested.",
    },
    "wall_seepage": {
        "department": "Hostel",
        "category": "Hostel & Furniture",
        "priority": "High",
        "sla_hours": 4,
        "title": "Building Maintenance: Wall Dampness & Plaster Seepage Detected",
        "description": "Visual inspection identified significant moisture staining, dampness, and peeling plaster on an interior wall. Maintenance inspection is requested to locate the seepage source and remediate the wall.",
    },
}

# Maps common detected objects (custom maintenance classes + COCO fallback) to GIKI departments
LABEL_DEPARTMENT_HINTS = {
    **{k: v["department"] for k, v in MAINTENANCE_FAULT_PROFILES.items()},
    "laptop": "IT",
    "tv": "IT",
    "mouse": "IT",
    "keyboard": "IT",
    "cell phone": "IT",
    "remote": "Electrical",
    "microwave": "Electrical",
    "oven": "Electrical",
    "toaster": "Electrical",
    "refrigerator": "Electrical",
    "hair drier": "Electrical",
    "toilet": "Plumbing",
    "sink": "Plumbing",
    "bottle": "Plumbing",
    "chair": "Hostel",
    "couch": "Hostel",
    "bed": "Hostel",
    "dining table": "Hostel",
    "bench": "Hostel",
}

INSTALL_HINT = (
    "Install optional vision dependencies in a compatible Python env (3.10-3.12 recommended): "
    "pip install -r requirements-vision.txt  (or: pip install ultralytics pillow / onnxruntime numpy pillow)"
)


def _check_module_available(module_name: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(module_name) is not None


def _parse_data_url(image_data: str) -> Tuple[bytes, str]:
    """Decodes a base64 data URL or raw base64 string into (bytes, mime_type)."""
    mime_type = "image/png"
    b64_payload = image_data.strip()

    match = re.match(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.*)$", b64_payload, re.DOTALL)
    if match:
        mime_type = match.group(1).lower()
        b64_payload = match.group(2).strip()

    raw_bytes = base64.b64decode(b64_payload)
    return raw_bytes, mime_type


def _extension_from_mime(mime_type: str, filename: str = "") -> str:
    if filename:
        _, ext = os.path.splitext(filename)
        if ext.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            return ext.lower()
    mapping = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/bmp": ".bmp",
    }
    return mapping.get(mime_type.lower(), ".png")


def _probe_image_size(image_bytes: bytes) -> Optional[List[int]]:
    """Lightweight pure-Python width/height inspection for PNG & JPEG headers."""
    try:
        # PNG signature + IHDR chunk
        if image_bytes[:8] == b"\x89PNG\r\n\x1a\n" and len(image_bytes) >= 24:
            width, height = struct.unpack(">II", image_bytes[16:24])
            return [int(width), int(height)]
        # JPEG SOF marker scan
        if image_bytes[:2] == b"\xff\xd8":
            i = 2
            while i < len(image_bytes) - 9:
                if image_bytes[i] != 0xFF:
                    break
                marker = image_bytes[i + 1]
                length = struct.unpack(">H", image_bytes[i + 2:i + 4])[0]
                if marker in (0xC0, 0xC1, 0xC2):
                    height, width = struct.unpack(">HH", image_bytes[i + 5:i + 9])
                    return [int(width), int(height)]
                i += 2 + length
    except Exception:
        pass
    return None


def save_uploaded_image(
    image_data: str,
    filename: str = "",
    upload_dir: str = UPLOADS_DIR,
) -> Dict[str, Any]:
    """
    Safely decodes and saves a base64 image under `uploads/`.
    Returns dict with `path`, `filename`, `mime_type`, `base64_data`, `size_bytes`, `image_size`.
    """
    os.makedirs(upload_dir, exist_ok=True)
    raw_bytes, mime_type = _parse_data_url(image_data)
    ext = _extension_from_mime(mime_type, filename)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = f"gikfix_{timestamp}_{uuid.uuid4().hex[:8]}{ext}"
    full_path = os.path.join(upload_dir, safe_name)

    with open(full_path, "wb") as f:
        f.write(raw_bytes)

    return {
        "path": full_path,
        "filename": safe_name,
        "mime_type": mime_type,
        "base64_data": base64.b64encode(raw_bytes).decode("utf-8"),
        "size_bytes": len(raw_bytes),
        "image_size": _probe_image_size(raw_bytes),
    }


def _summarize_detections(detections: List[Dict[str, Any]]) -> str:
    if not detections:
        return "No objects detected above confidence threshold."
    counts: Dict[str, int] = {}
    for det in detections:
        label = det["label"]
        counts[label] = counts.get(label, 0) + 1
    parts = [f"{cnt}x {lbl}" if cnt > 1 else lbl for lbl, cnt in counts.items()]
    top_conf = max(d["confidence"] for d in detections)
    return f"Detected {', '.join(parts)} (peak confidence {int(round(top_conf * 100))}%)."


def _infer_department_hint(detections: List[Dict[str, Any]]) -> Optional[str]:
    scores: Dict[str, float] = {}
    for det in detections:
        hint = LABEL_DEPARTMENT_HINTS.get(str(det.get("label", "")).lower())
        if hint:
            scores[hint] = scores.get(hint, 0.0) + float(det.get("confidence", 0.5))
    if not scores:
        return None
    return max(scores, key=scores.get)


def _infer_fault_profile(detections: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Returns the highest-confidence custom maintenance fault profile matched by YOLO."""
    best_det = None
    for det in detections:
        lbl = str(det.get("label", "")).lower()
        if lbl in MAINTENANCE_FAULT_PROFILES:
            if best_det is None or float(det.get("confidence", 0)) > float(best_det.get("confidence", 0)):
                best_det = det
    if not best_det:
        return None
    lbl = str(best_det["label"]).lower()
    return {
        "fault_class": lbl,
        "confidence": best_det.get("confidence", 0.0),
        **MAINTENANCE_FAULT_PROFILES[lbl],
    }


def _load_training_metrics() -> Optional[Dict[str, Any]]:
    metrics_path = os.path.join(PROJECT_ROOT, "vision", "models", "training_metrics.json")
    if not os.path.exists(metrics_path):
        return None
    try:
        import json
        with open(metrics_path, "r", encoding="utf-8") as mf:
            return json.load(mf)
    except Exception:
        return None


class YOLODetector:
    """
    Lazy-loaded CPU-friendly YOLO detector supporting `ultralytics` and `onnxruntime`.
    Accepts an optional `inference_fn` hook for unit testing without model weights.
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        backend: Optional[str] = None,
        conf_threshold: Optional[float] = None,
        img_size: Optional[int] = None,
        inference_fn: Optional[Callable[[str], List[Dict[str, Any]]]] = None,
    ):
        cfg = get_yolo_config()
        self.model_path = model_path or cfg["model_path"]
        self.preferred_backend = (backend or cfg["backend"]).lower()
        self.conf_threshold = cfg["conf_threshold"] if conf_threshold is None else conf_threshold
        self.img_size = cfg["img_size"] if img_size is None else img_size
        self._inference_fn = inference_fn

        self._loaded = False
        self._active_backend: Optional[str] = None
        self._model = None
        self._load_error: Optional[str] = None

    def get_status(self) -> Dict[str, Any]:
        cfg = get_yolo_config()
        # Dynamically adopt custom-trained weights if trained after startup
        if not self._loaded and cfg.get("custom_model_trained") and not os.environ.get("YOLO_MODEL_PATH"):
            self.model_path = cfg["model_path"]
            self.img_size = cfg["img_size"]

        has_ultralytics = _check_module_available("ultralytics")
        has_onnx = _check_module_available("onnxruntime")
        has_pillow = _check_module_available("PIL")
        has_numpy = _check_module_available("numpy")
        weights_exist = os.path.exists(self.model_path)
        training_metrics = _load_training_metrics()

        available = bool(
            self._inference_fn
            or (has_ultralytics and self.preferred_backend in ("auto", "ultralytics"))
            or (has_onnx and has_numpy and has_pillow and weights_exist and self.model_path.lower().endswith(".onnx"))
        )

        return {
            "available": available,
            "loaded": self._loaded,
            "active_backend": self._active_backend or ("custom_hook" if self._inference_fn else None),
            "preferred_backend": self.preferred_backend,
            "model_path": self.model_path,
            "custom_model_trained": bool(cfg.get("custom_model_trained")),
            "custom_classes": list(MAINTENANCE_FAULT_PROFILES.keys()),
            "training_metrics": training_metrics,
            "weights_present_locally": weights_exist,
            "conf_threshold": self.conf_threshold,
            "dependencies": {
                "ultralytics": has_ultralytics,
                "onnxruntime": has_onnx,
                "pillow": has_pillow,
                "numpy": has_numpy,
            },
            "last_error": self._load_error,
            "install_hint": None if available else INSTALL_HINT,
        }

    def _lazy_load(self) -> bool:
        """Attempts to load the configured backend once; records errors cleanly."""
        if self._loaded:
            return self._active_backend is not None

        self._loaded = True
        if self._inference_fn is not None:
            self._active_backend = "custom_hook"
            return True

        # Strategy 1: ONNX Runtime if explicitly requested or .onnx path given
        wants_onnx = self.preferred_backend == "onnx" or self.model_path.lower().endswith(".onnx")
        if wants_onnx and self.preferred_backend != "ultralytics":
            try:
                if not os.path.exists(self.model_path):
                    raise FileNotFoundError(f"ONNX weights not found at '{self.model_path}'.")
                import onnxruntime as ort  # type: ignore
                self._model = ort.InferenceSession(self.model_path, providers=["CPUExecutionProvider"])
                self._active_backend = "onnxruntime"
                self._load_error = None
                return True
            except Exception as e:
                self._load_error = f"ONNX Runtime load failed: {e}"
                if self.preferred_backend == "onnx":
                    return False

        # Strategy 2: Ultralytics YOLO (CPU-friendly nano model)
        if self.preferred_backend in ("auto", "ultralytics"):
            try:
                from ultralytics import YOLO  # type: ignore
                self._model = YOLO(self.model_path)
                self._active_backend = "ultralytics"
                self._load_error = None
                return True
            except Exception as e:
                self._load_error = f"Ultralytics YOLO unavailable: {e}"

        return False

    def _run_ultralytics(self, image_path: str) -> Tuple[List[Dict[str, Any]], Optional[List[int]]]:
        results = self._model.predict(
            source=image_path,
            conf=self.conf_threshold,
            imgsz=self.img_size,
            device="cpu",
            verbose=False,
        )
        detections: List[Dict[str, Any]] = []
        img_size: Optional[List[int]] = None

        for res in results:
            if hasattr(res, "orig_shape") and res.orig_shape is not None:
                h, w = int(res.orig_shape[0]), int(res.orig_shape[1])
                img_size = [w, h]
            names = getattr(res, "names", {})
            boxes = getattr(res, "boxes", None)
            if boxes is None:
                continue
            for box in boxes:
                cls_id = int(box.cls[0].item()) if hasattr(box.cls[0], "item") else int(box.cls[0])
                conf = float(box.conf[0].item()) if hasattr(box.conf[0], "item") else float(box.conf[0])
                xyxy = box.xyxy[0].tolist() if hasattr(box.xyxy[0], "tolist") else list(box.xyxy[0])
                x1, y1, x2, y2 = [round(float(v), 1) for v in xyxy]
                bbox_norm = None
                if img_size and img_size[0] > 0 and img_size[1] > 0:
                    bbox_norm = [
                        round(x1 / img_size[0], 4),
                        round(y1 / img_size[1], 4),
                        round(x2 / img_size[0], 4),
                        round(y2 / img_size[1], 4),
                    ]
                detections.append({
                    "label": str(names.get(cls_id, f"class_{cls_id}")),
                    "confidence": round(conf, 4),
                    "bbox": [x1, y1, x2, y2],
                    "bbox_norm": bbox_norm,
                })
        return detections, img_size

    def _run_onnx(self, image_path: str) -> Tuple[List[Dict[str, Any]], Optional[List[int]]]:
        import numpy as np  # type: ignore
        from PIL import Image  # type: ignore

        img = Image.open(image_path).convert("RGB")
        orig_w, orig_h = img.size
        resized = img.resize((self.img_size, self.img_size))
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        arr = np.transpose(arr, (2, 0, 1))[np.newaxis, ...]

        input_name = self._model.get_inputs()[0].name
        outputs = self._model.run(None, {input_name: arr})
        preds = np.squeeze(outputs[0])

        # Standard YOLOv8/v11 ONNX shape: (4 + num_classes, num_anchors)
        if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
            preds = preds.T

        detections: List[Dict[str, Any]] = []
        scale_x = orig_w / float(self.img_size)
        scale_y = orig_h / float(self.img_size)

        for row in preds:
            if row.shape[0] <= 4:
                continue
            class_scores = row[4:]
            cls_id = int(np.argmax(class_scores))
            conf = float(class_scores[cls_id])
            if conf < self.conf_threshold:
                continue
            cx, cy, bw, bh = row[:4]
            x1 = max(0.0, (cx - bw / 2.0) * scale_x)
            y1 = max(0.0, (cy - bh / 2.0) * scale_y)
            x2 = min(float(orig_w), (cx + bw / 2.0) * scale_x)
            y2 = min(float(orig_h), (cy + bh / 2.0) * scale_y)
            label = COCO_LABELS[cls_id] if cls_id < len(COCO_LABELS) else f"class_{cls_id}"
            detections.append({
                "label": label,
                "confidence": round(conf, 4),
                "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                "bbox_norm": [
                    round(x1 / orig_w, 4),
                    round(y1 / orig_h, 4),
                    round(x2 / orig_w, 4),
                    round(y2 / orig_h, 4),
                ],
            })

        # Keep top detections sorted by confidence (lightweight NMS-free cap)
        detections.sort(key=lambda d: d["confidence"], reverse=True)
        return detections[:20], [orig_w, orig_h]

    def detect(self, image_path: str) -> Dict[str, Any]:
        """Runs YOLO detection on an image file path. Never raises on missing deps/weights."""
        if not image_path or not os.path.exists(image_path):
            return {
                "status": "error",
                "backend": None,
                "model": self.model_path,
                "image_path": image_path,
                "image_size": None,
                "detections": [],
                "department_hint": None,
                "summary": "Image file not found.",
                "error": f"Image file does not exist: {image_path}",
            }

        img_size: Optional[List[int]] = None
        try:
            with open(image_path, "rb") as f:
                img_size = _probe_image_size(f.read(65536))
        except OSError:
            pass

        if not self._lazy_load():
            return {
                "status": "unavailable",
                "backend": "none (graceful fallback)",
                "model": self.model_path,
                "image_path": image_path,
                "image_size": img_size,
                "detections": [],
                "department_hint": None,
                "summary": (
                    "YOLO detector backend is not installed in this environment. "
                    "Forwarding image & user context directly to Gemini 3.8 Flash triage sub-agent."
                ),
                "error": self._load_error or "No YOLO backend installed.",
                "install_hint": INSTALL_HINT,
            }

        try:
            if self._active_backend == "custom_hook":
                detections = self._inference_fn(image_path)
            elif self._active_backend == "ultralytics":
                detections, probed = self._run_ultralytics(image_path)
                img_size = probed or img_size
            elif self._active_backend == "onnxruntime":
                detections, probed = self._run_onnx(image_path)
                img_size = probed or img_size
            else:
                detections = []

            fault_profile = _infer_fault_profile(detections)
            return {
                "status": "ok",
                "backend": self._active_backend,
                "model": self.model_path,
                "image_path": image_path,
                "image_size": img_size,
                "detections": detections,
                "detection_count": len(detections),
                "department_hint": (fault_profile["department"] if fault_profile else _infer_department_hint(detections)),
                "fault_profile": fault_profile,
                "summary": _summarize_detections(detections),
                "error": None,
            }
        except Exception as e:
            return {
                "status": "error",
                "backend": self._active_backend,
                "model": self.model_path,
                "image_path": image_path,
                "image_size": img_size,
                "detections": [],
                "department_hint": None,
                "summary": f"YOLO inference error: {e}",
                "error": str(e),
            }


# Global lazy-initialized singleton (does NOT load weights at import time)
global_yolo_detector = YOLODetector()


def detect_objects(image_path: str) -> Dict[str, Any]:
    return global_yolo_detector.detect(image_path)


def get_vision_status() -> Dict[str, Any]:
    return global_yolo_detector.get_status()

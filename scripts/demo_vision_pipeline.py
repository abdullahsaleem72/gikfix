"""
Sample Verification Script: Image Upload -> YOLO Detector -> Gemini 3.8 Flash Sub-Agent
Run from project root:
    python scripts/demo_vision_pipeline.py
Optional real image:
    python scripts/demo_vision_pipeline.py path/to/photo.jpg
"""

import base64
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.db import init_db
from backend.routes import APIHandler
from tests.test_vision import make_dummy_png_bytes
from vision.yolo_detector import get_vision_status


def main():
    init_db()
    print("=== GIKFix Vision Pipeline Verification ===")
    print("YOLO Status:", json.dumps(get_vision_status(), indent=2))

    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        img_path = sys.argv[1]
        filename = os.path.basename(img_path)
        ext = os.path.splitext(filename)[1].lower().lstrip(".") or "png"
        mime = f"image/{'jpeg' if ext == 'jpg' else ext}"
        with open(img_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        data_url = f"data:{mime};base64,{b64}"
        print(f"\nUsing real image: {img_path}")
    else:
        filename = "sample_sparking_socket.png"
        b64 = base64.b64encode(make_dummy_png_bytes(64, 48)).decode("ascii")
        data_url = f"data:image/png;base64,{b64}"
        print("\nNo image argument provided; using generated dummy PNG sample.")

    res = APIHandler.handle_vision_analyze({
        "image_data": data_url,
        "image_filename": filename,
        "message": "Electrical socket sparking with smoke smell in Hostel 8 Room 112",
    })
    print(f"\nHTTP Status: {res['status']}")
    print("Vision Output:", json.dumps(res["body"].get("vision"), indent=2))
    print("Agent Trace:", json.dumps(res["body"].get("trace"), indent=2))
    print("Ticket Draft:", json.dumps(res["body"].get("ticket_data"), indent=2))
    print("\nReply Preview:\n" + res["body"].get("reply", ""))


if __name__ == "__main__":
    main()

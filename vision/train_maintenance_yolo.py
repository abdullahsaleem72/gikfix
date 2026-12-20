"""
GIKFix Custom YOLO11 Maintenance Fault Trainer
Generates a structured multi-class campus maintenance fault dataset (8 classes)
covering real GIKI complaint scenarios, fine-tunes `yolo11n.pt` on CPU, evaluates
validation metrics, exports `vision/models/gikfix_maintenance_yolo.pt`, and
saves ready-to-demo test fault images under `vision/sample_fault_images/`.

Usage:
    python vision/train_maintenance_yolo.py
    python vision/train_maintenance_yolo.py --epochs 18 --samples-per-class 36 --imgsz 320
"""

import argparse
import datetime
import json
import math
import os
import random
import shutil
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFilter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_DIR = os.path.join(PROJECT_ROOT, "vision", "dataset")
MODELS_DIR = os.path.join(PROJECT_ROOT, "vision", "models")
SAMPLES_DIR = os.path.join(PROJECT_ROOT, "vision", "sample_fault_images")
DEFAULT_BASE_WEIGHTS = os.path.join(PROJECT_ROOT, "yolo11n.pt")
DEFAULT_OUTPUT_WEIGHTS = os.path.join(MODELS_DIR, "gikfix_maintenance_yolo.pt")
DEFAULT_METRICS_PATH = os.path.join(MODELS_DIR, "training_metrics.json")

MAINTENANCE_CLASSES: List[str] = [
    "burning_socket",
    "water_leakage",
    "exposed_wiring",
    "broken_furniture",
    "broken_light",
    "wifi_router_fault",
    "geyser_fault",
    "wall_seepage",
]


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _make_background(w: int, h: int, rng: random.Random, theme: str = "wall") -> Image.Image:
    """Renders realistic textured plaster/tile/corridor wall background with subtle lighting."""
    if theme == "tile":
        base = (rng.randint(195, 228), rng.randint(205, 232), rng.randint(212, 238))
    elif theme == "ceiling":
        base = (rng.randint(215, 242), rng.randint(215, 240), rng.randint(210, 236))
    elif theme == "room":
        base = (rng.randint(205, 238), rng.randint(198, 230), rng.randint(185, 218))
    else:
        base = (rng.randint(200, 238), rng.randint(202, 236), rng.randint(198, 232))

    img = Image.new("RGB", (w, h), base)
    draw = ImageDraw.Draw(img)

    # Subtle vertical ambient shading gradient
    shade_dir = rng.choice([-1, 1])
    for y in range(0, h, 4):
        delta = int(shade_dir * ((y / h) - 0.5) * rng.randint(14, 34))
        col = tuple(int(_clamp(c + delta, 30, 250)) for c in base)
        draw.rectangle([0, y, w, y + 4], fill=col)

    # Optional subtle tile grid or room baseboard for realism
    if theme == "tile":
        step = rng.randint(36, 56)
        grout = tuple(int(_clamp(c - 22, 20, 245)) for c in base)
        for x in range(0, w, step):
            draw.line([(x, 0), (x, h)], fill=grout, width=1)
        for y in range(0, h, step):
            draw.line([(0, y), (w, y)], fill=grout, width=1)
    elif rng.random() < 0.6:
        # Subtle wall seam or baseboard line
        by = int(h * rng.uniform(0.78, 0.90))
        trim = tuple(int(_clamp(c - 28, 20, 245)) for c in base)
        draw.rectangle([0, by, w, by + rng.randint(6, 14)], fill=trim)

    # Light speckle texture
    for _ in range(rng.randint(90, 180)):
        px = rng.randint(0, w - 1)
        py = rng.randint(0, h - 1)
        d = rng.randint(-12, 12)
        c = tuple(int(_clamp(base[i] + d, 10, 252)) for i in range(3))
        draw.point((px, py), fill=c)

    return img


def _draw_burning_socket(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Dark radial scorch / burn soot halo around socket
    for r_scale, col in [(0.62, (72, 62, 56)), (0.48, (42, 34, 30)), (0.35, (22, 18, 16))]:
        rx, ry = int(bw * r_scale), int(bh * r_scale)
        draw.ellipse([cx - rx, cy - ry - int(bh * 0.08), cx + rx, cy + ry], fill=col)

    # Wall socket faceplate
    px1, py1 = cx - int(bw * 0.28), cy - int(bh * 0.24)
    px2, py2 = cx + int(bw * 0.28), cy + int(bh * 0.24)
    draw.rounded_rectangle([px1, py1, px2, py2], radius=6, fill=(228, 224, 212), outline=(90, 82, 74), width=2)

    # Charred 3-pin holes
    hole_r = max(3, int(bw * 0.04))
    draw.rectangle([cx - hole_r, py1 + int(bh * 0.08), cx + hole_r, py1 + int(bh * 0.17)], fill=(18, 14, 12))
    draw.rectangle([cx - int(bw * 0.14), cy + int(bh * 0.02), cx - int(bw * 0.06), cy + int(bh * 0.10)], fill=(18, 14, 12))
    draw.rectangle([cx + int(bw * 0.06), cy + int(bh * 0.02), cx + int(bw * 0.14), cy + int(bh * 0.10)], fill=(18, 14, 12))

    # Bright orange/yellow spark rays & flame flicker
    for _ in range(rng.randint(7, 13)):
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(bw * 0.16, bw * 0.44)
        sx = cx + int(math.cos(ang) * dist)
        sy = cy + int(math.sin(ang) * dist)
        col = rng.choice([(255, 195, 25), (255, 120, 10), (255, 240, 120), (245, 75, 15)])
        draw.line([(cx, cy), (sx, sy)], fill=col, width=rng.randint(2, 4))
        draw.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(255, 245, 170))

    # Bright arc core
    core_r = max(5, int(bw * 0.09))
    draw.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=(255, 225, 95), outline=(255, 95, 0), width=2)


def _draw_water_leakage(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Horizontal ceiling/wall pipe & corroded joint
    py = y1 + int(bh * 0.18)
    pipe_h = max(10, int(bh * 0.14))
    draw.rectangle([x1, py, x2, py + pipe_h], fill=(132, 144, 156), outline=(72, 82, 92), width=2)
    draw.rectangle([cx - int(bw * 0.14), py - 4, cx + int(bw * 0.14), py + pipe_h + 4], fill=(108, 118, 128), outline=(58, 66, 74), width=2)

    # Cascading blue/cyan water stream & droplets
    for i in range(rng.randint(4, 7)):
        dx = cx + rng.randint(-int(bw * 0.14), int(bw * 0.14))
        stream_col = rng.choice([(35, 155, 235), (75, 195, 250), (20, 130, 215)])
        draw.line([(dx, py + pipe_h), (dx + rng.randint(-6, 6), y2 - int(bh * 0.16))], fill=stream_col, width=rng.randint(2, 4))
        for drop_y in range(py + pipe_h + 8, y2 - int(bh * 0.18), max(12, bh // 7)):
            dr = rng.randint(3, 6)
            draw.ellipse([dx - dr, drop_y - dr, dx + dr, drop_y + dr + 3], fill=(95, 205, 255), outline=(22, 118, 195), width=1)

    # Expanding glossy puddle at bottom
    pud_y1 = y2 - int(bh * 0.22)
    draw.ellipse([x1 + int(bw * 0.05), pud_y1, x2 - int(bw * 0.05), y2], fill=(42, 162, 232), outline=(18, 108, 182), width=2)
    draw.ellipse([cx - int(bw * 0.25), pud_y1 + 4, cx + int(bw * 0.12), pud_y1 + int(bh * 0.10)], fill=(155, 228, 255))


def _draw_exposed_wiring(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Open metal/plastic wall junction box
    bx1, by1 = cx - int(bw * 0.30), y1 + int(bh * 0.06)
    bx2, by2 = cx + int(bw * 0.30), y1 + int(bh * 0.44)
    draw.rectangle([bx1, by1, bx2, by2], fill=(46, 52, 62), outline=(140, 148, 160), width=3)
    draw.rectangle([bx1 + 6, by1 + 6, bx2 - 6, by2 - 6], fill=(24, 28, 34))

    # Tangled red, blue, yellow-green, and black insulated wires with bare copper ends
    wire_colors = [(220, 38, 38), (29, 78, 216), (22, 163, 74), (24, 24, 27), (234, 179, 8)]
    for idx in range(rng.randint(5, 8)):
        col = wire_colors[idx % len(wire_colors)]
        sx = cx + rng.randint(-int(bw * 0.18), int(bw * 0.18))
        sy = by2 - 6
        mx = cx + rng.randint(-int(bw * 0.42), int(bw * 0.42))
        my = cy + rng.randint(0, int(bh * 0.22))
        ex = cx + rng.randint(-int(bw * 0.44), int(bw * 0.44))
        ey = y2 - rng.randint(4, int(bh * 0.20))
        draw.line([(sx, sy), (mx, my), (ex, ey)], fill=col, width=rng.randint(3, 5))
        # Stripped bright copper filament tip
        draw.line([(ex, ey), (ex + rng.randint(-8, 8), ey + rng.randint(4, 10))], fill=(217, 132, 58), width=2)


def _draw_broken_furniture(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2
    wood_main = (rng.randint(135, 168), rng.randint(86, 112), rng.randint(44, 65))
    wood_dark = tuple(max(20, c - 36) for c in wood_main)
    wood_split = (218, 182, 128)

    # Frame posts & legs
    leg_w = max(8, int(bw * 0.09))
    draw.rectangle([x1 + 4, y1 + int(bh * 0.12), x1 + 4 + leg_w, y2], fill=wood_main, outline=wood_dark, width=2)
    draw.rectangle([x2 - 4 - leg_w, y1 + int(bh * 0.12), x2 - 4, y2], fill=wood_main, outline=wood_dark, width=2)

    # Broken/snapped wooden bed slat or chair seat dipping in the center
    mid_y = cy + int(bh * 0.08)
    plank_h = max(10, int(bh * 0.15))
    draw.polygon([
        (x1 + leg_w, cy - int(bh * 0.12)),
        (cx - 4, mid_y),
        (cx - 6, mid_y + plank_h),
        (x1 + leg_w, cy - int(bh * 0.12) + plank_h),
    ], fill=wood_main, outline=wood_dark)
    draw.polygon([
        (cx + 4, mid_y + 4),
        (x2 - leg_w, cy - int(bh * 0.10)),
        (x2 - leg_w, cy - int(bh * 0.10) + plank_h),
        (cx + 2, mid_y + plank_h + 4),
    ], fill=wood_main, outline=wood_dark)

    # Jagged light splinter crack at center break
    draw.line([(cx - 8, mid_y - 2), (cx + 2, mid_y + plank_h + 8)], fill=wood_split, width=4)
    draw.line([(cx + 6, mid_y), (cx - 4, mid_y + plank_h + 6)], fill=(68, 38, 18), width=2)


def _draw_broken_light(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Ceiling batten fixture
    draw.rectangle([x1 + int(bw * 0.06), y1 + int(bh * 0.12), x2 - int(bw * 0.06), y1 + int(bh * 0.34)],
                   fill=(206, 212, 220), outline=(92, 102, 114), width=2)

    # Hanging / crooked fluorescent tube with blackened burnt ends & crack
    tilt = rng.choice([-1, 1]) * int(bh * 0.24)
    ly1 = cy + (0 if tilt > 0 else -tilt)
    ly2 = cy + (tilt if tilt > 0 else 0)
    draw.line([(x1 + int(bw * 0.08), ly1), (x2 - int(bw * 0.08), ly2)], fill=(242, 248, 255), width=max(10, int(bh * 0.18)))
    draw.line([(x1 + int(bw * 0.08), ly1), (x2 - int(bw * 0.08), ly2)], fill=(160, 175, 192), width=2)

    # Burnt dark cathode tip + dim amber flicker halo on one side
    draw.ellipse([x2 - int(bw * 0.24), ly2 - 9, x2 - int(bw * 0.06), ly2 + 9], fill=(42, 38, 36))
    draw.ellipse([x1 + int(bw * 0.08), ly1 - 12, x1 + int(bw * 0.32), ly1 + 12], fill=(255, 232, 145))
    # Dangling wire from ceiling mount
    draw.line([(x2 - int(bw * 0.18), y1 + int(bh * 0.34)), (x2 - int(bw * 0.12), ly2)], fill=(60, 66, 74), width=2)


def _draw_wifi_router_fault(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Twin black router antennas
    ant_w = max(4, int(bw * 0.05))
    draw.rectangle([x1 + int(bw * 0.18), y1 + 2, x1 + int(bw * 0.18) + ant_w, cy], fill=(32, 38, 48))
    draw.rectangle([x2 - int(bw * 0.18) - ant_w, y1 + 2, x2 - int(bw * 0.18), cy], fill=(32, 38, 48))

    # White/slate Cisco AP / Wi-Fi router chassis
    by1 = cy - int(bh * 0.08)
    by2 = y2 - int(bh * 0.10)
    body_col = rng.choice([(240, 244, 248), (44, 52, 66)])
    outline_col = (95, 108, 124)
    draw.rounded_rectangle([x1 + 4, by1, x2 - 4, by2], radius=8, fill=body_col, outline=outline_col, width=2)

    # Glowing RED/AMBER fault LED indicators
    led_y = (by1 + by2) // 2
    for idx, off in enumerate([-0.24, -0.08, 0.08, 0.24]):
        lx = cx + int(bw * off)
        if idx in (0, 1):
            draw.ellipse([lx - 7, led_y - 7, lx + 7, led_y + 7], fill=(255, 90, 90))
            draw.ellipse([lx - 4, led_y - 4, lx + 4, led_y + 4], fill=(239, 24, 24))
        else:
            draw.ellipse([lx - 5, led_y - 5, lx + 5, led_y + 5], fill=(245, 158, 11))


def _draw_geyser_fault(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Cylindrical gas geyser / boiler tank
    tx1, ty1 = cx - int(bw * 0.34), y1 + int(bh * 0.06)
    tx2, ty2 = cx + int(bw * 0.34), y2 - int(bh * 0.20)
    tank_col = rng.choice([(226, 232, 238), (185, 202, 214), (218, 212, 198)])
    draw.rounded_rectangle([tx1, ty1, tx2, ty2], radius=14, fill=tank_col, outline=(88, 98, 110), width=3)

    # Red/blue top/bottom pipes
    draw.rectangle([cx - int(bw * 0.20), ty2, cx - int(bw * 0.12), y2], fill=(185, 58, 48))
    draw.rectangle([cx + int(bw * 0.12), ty2, cx + int(bw * 0.20), y2], fill=(42, 118, 185))

    # Temperature gauge with red warning zone
    gr = max(8, int(bw * 0.11))
    gy = ty1 + int((ty2 - ty1) * 0.34)
    draw.ellipse([cx - gr, gy - gr, cx + gr, gy + gr], fill=(250, 250, 250), outline=(55, 65, 81), width=2)
    draw.line([(cx, gy), (cx + int(gr * 0.7), gy - int(gr * 0.4))], fill=(220, 38, 38), width=2)

    # Soot-darkened burner access window at lower tank
    wy1 = ty2 - int((ty2 - ty1) * 0.28)
    draw.rounded_rectangle([cx - int(bw * 0.18), wy1, cx + int(bw * 0.18), ty2 - 6], radius=4, fill=(32, 28, 26), outline=(115, 76, 48), width=2)
    draw.ellipse([cx - 6, wy1 + 4, cx + 6, wy1 + 14], fill=(165, 82, 34))


def _draw_wall_seepage(draw: ImageDraw.ImageDraw, cx: int, cy: int, bw: int, bh: int, rng: random.Random):
    x1, y1 = cx - bw // 2, cy - bh // 2
    x2, y2 = cx + bw // 2, cy + bh // 2

    # Layered organic damp stain blotches (brownish-gray moisture rings)
    stain_layers = [
        (0.48, (148, 138, 120)),
        (0.38, (118, 108, 92)),
        (0.26, (86, 78, 66)),
    ]
    for scale, col in stain_layers:
        for _ in range(4):
            ox = rng.randint(-int(bw * 0.16), int(bw * 0.16))
            oy = rng.randint(-int(bh * 0.16), int(bh * 0.16))
            rx = int(bw * scale * rng.uniform(0.75, 1.1))
            ry = int(bh * scale * rng.uniform(0.75, 1.1))
            draw.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=col)

    # Peeling plaster flakes & jagged hairline cracks
    for _ in range(rng.randint(4, 7)):
        px = cx + rng.randint(-int(bw * 0.28), int(bw * 0.28))
        py = cy + rng.randint(-int(bh * 0.28), int(bh * 0.28))
        draw.polygon([
            (px, py),
            (px + rng.randint(8, 18), py + rng.randint(-4, 6)),
            (px + rng.randint(4, 14), py + rng.randint(8, 18)),
        ], fill=(224, 218, 206), outline=(74, 66, 56))
    draw.line([(cx - int(bw * 0.25), cy - int(bh * 0.15)), (cx, cy + 4), (cx + int(bw * 0.22), cy + int(bh * 0.20))],
              fill=(54, 48, 42), width=2)


DRAW_FUNCS = {
    0: (_draw_burning_socket, "wall"),
    1: (_draw_water_leakage, "tile"),
    2: (_draw_exposed_wiring, "wall"),
    3: (_draw_broken_furniture, "room"),
    4: (_draw_broken_light, "ceiling"),
    5: (_draw_wifi_router_fault, "wall"),
    6: (_draw_geyser_fault, "tile"),
    7: (_draw_wall_seepage, "wall"),
}


def render_fault_image(
    cls_id: int,
    rng: random.Random,
    img_w: int = 320,
    img_h: int = 320,
) -> Tuple[Image.Image, Tuple[float, float, float, float]]:
    """Renders one labeled image + normalized YOLO bbox (xc, yc, w, h)."""
    draw_fn, bg_theme = DRAW_FUNCS[cls_id]
    img = _make_background(img_w, img_h, rng, theme=bg_theme)
    draw = ImageDraw.Draw(img)

    bw = int(img_w * rng.uniform(0.38, 0.62))
    bh = int(img_h * rng.uniform(0.36, 0.62))
    if cls_id == 4:  # wide fluorescent light
        bw = int(img_w * rng.uniform(0.56, 0.78))
        bh = int(img_h * rng.uniform(0.24, 0.38))
    elif cls_id == 6:  # tall geyser tank
        bw = int(img_w * rng.uniform(0.34, 0.48))
        bh = int(img_h * rng.uniform(0.52, 0.72))

    margin_x = bw // 2 + 12
    margin_y = bh // 2 + 12
    cx = rng.randint(margin_x, max(margin_x, img_w - margin_x))
    cy = rng.randint(margin_y, max(margin_y, img_h - margin_y))

    draw_fn(draw, cx, cy, bw, bh, rng)

    if rng.random() < 0.35:
        img = img.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.3, 0.8)))

    xc = round(cx / img_w, 6)
    yc = round(cy / img_h, 6)
    wn = round(bw / img_w, 6)
    hn = round(bh / img_h, 6)
    return img, (xc, yc, wn, hn)


def generate_dataset(samples_per_class: int = 32, val_ratio: float = 0.2, imgsz: int = 320, seed: int = 42) -> str:
    """Generates YOLO-format train/val dataset + data.yaml + demo sample fault images."""
    rng = random.Random(seed)
    for sub in ("images/train", "images/val", "labels/train", "labels/val"):
        path = os.path.join(DATASET_DIR, sub)
        if os.path.exists(path):
            shutil.rmtree(path)
        os.makedirs(path, exist_ok=True)
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    os.makedirs(MODELS_DIR, exist_ok=True)

    val_count = max(4, int(round(samples_per_class * val_ratio)))
    train_count = max(10, samples_per_class - val_count)

    for cls_id, cls_name in enumerate(MAINTENANCE_CLASSES):
        # Save 1 clean high-res demo sample image per class for live presentation uploads
        demo_img, _ = render_fault_image(cls_id, random.Random(1000 + cls_id), img_w=480, img_h=360)
        demo_img.save(os.path.join(SAMPLES_DIR, f"{cls_name}_sample.png"))

        for split, count in (("train", train_count), ("val", val_count)):
            for idx in range(count):
                img, (xc, yc, wn, hn) = render_fault_image(cls_id, rng, img_w=imgsz, img_h=imgsz)
                stem = f"{cls_name}_{split}_{idx:03d}"
                img.save(os.path.join(DATASET_DIR, "images", split, f"{stem}.jpg"), quality=92)
                with open(os.path.join(DATASET_DIR, "labels", split, f"{stem}.txt"), "w", encoding="utf-8") as lf:
                    lf.write(f"{cls_id} {xc} {yc} {wn} {hn}\n")

    yaml_path = os.path.join(DATASET_DIR, "data.yaml")
    dataset_posix = DATASET_DIR.replace("\\", "/")
    names_lines = "\n".join(f"  {i}: {name}" for i, name in enumerate(MAINTENANCE_CLASSES))
    with open(yaml_path, "w", encoding="utf-8") as yf:
        yf.write(
            f"path: {dataset_posix}\n"
            f"train: images/train\n"
            f"val: images/val\n"
            f"names:\n{names_lines}\n"
        )
    print(f"[GIKFix YOLO] Dataset generated at {DATASET_DIR} ({len(MAINTENANCE_CLASSES)} classes x {samples_per_class} images)")
    print(f"[GIKFix YOLO] Demo sample fault images saved to {SAMPLES_DIR}")
    return yaml_path


def train_model(
    epochs: int = 15,
    samples_per_class: int = 32,
    imgsz: int = 320,
    batch: int = 16,
) -> Dict[str, object]:
    """Generates dataset, fine-tunes YOLO11n on CPU, exports best weights & metrics."""
    from ultralytics import YOLO  # type: ignore

    yaml_path = generate_dataset(samples_per_class=samples_per_class, imgsz=imgsz)
    base_weights = DEFAULT_BASE_WEIGHTS if os.path.exists(DEFAULT_BASE_WEIGHTS) else "yolo11n.pt"
    print(f"[GIKFix YOLO] Loading base weights: {base_weights}")
    model = YOLO(base_weights)

    runs_dir = os.path.join(PROJECT_ROOT, "vision", "runs")
    print(f"[GIKFix YOLO] Starting CPU training: epochs={epochs}, imgsz={imgsz}, batch={batch}")
    results = model.train(
        data=yaml_path,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device="cpu",
        workers=0,
        project=runs_dir,
        name="gikfix_maintenance",
        exist_ok=True,
        verbose=True,
        plots=False,
        cache=False,
    )

    best_pt = os.path.join(runs_dir, "gikfix_maintenance", "weights", "best.pt")
    last_pt = os.path.join(runs_dir, "gikfix_maintenance", "weights", "last.pt")
    src_pt = best_pt if os.path.exists(best_pt) else last_pt
    if not os.path.exists(src_pt):
        raise RuntimeError("YOLO training finished but no weights file was produced.")

    os.makedirs(MODELS_DIR, exist_ok=True)
    shutil.copy2(src_pt, DEFAULT_OUTPUT_WEIGHTS)

    # Extract metrics cleanly
    metrics_dict = getattr(results, "results_dict", {}) or {}
    summary = {
        "trained_at": datetime.datetime.now().isoformat(),
        "base_model": os.path.basename(base_weights),
        "output_model": DEFAULT_OUTPUT_WEIGHTS,
        "classes": MAINTENANCE_CLASSES,
        "num_classes": len(MAINTENANCE_CLASSES),
        "epochs": epochs,
        "imgsz": imgsz,
        "samples_per_class": samples_per_class,
        "metrics": {
            "precision": round(float(metrics_dict.get("metrics/precision(B)", 0.0)), 4),
            "recall": round(float(metrics_dict.get("metrics/recall(B)", 0.0)), 4),
            "mAP50": round(float(metrics_dict.get("metrics/mAP50(B)", 0.0)), 4),
            "mAP50_95": round(float(metrics_dict.get("metrics/mAP50-95(B)", 0.0)), 4),
        },
    }
    with open(DEFAULT_METRICS_PATH, "w", encoding="utf-8") as mf:
        json.dump(summary, mf, indent=2)

    print(f"[GIKFix YOLO] Exported trained model -> {DEFAULT_OUTPUT_WEIGHTS}")
    print(f"[GIKFix YOLO] Metrics -> {json.dumps(summary['metrics'])}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train custom YOLO11 campus maintenance fault detector")
    parser.add_argument("--epochs", type=int, default=15, help="Training epochs (default: 15)")
    parser.add_argument("--samples-per-class", type=int, default=32, help="Images per fault class (default: 32)")
    parser.add_argument("--imgsz", type=int, default=320, help="Training image size (default: 320)")
    parser.add_argument("--batch", type=int, default=16, help="Batch size (default: 16)")
    args = parser.parse_args()
    train_model(
        epochs=args.epochs,
        samples_per_class=args.samples_per_class,
        imgsz=args.imgsz,
        batch=args.batch,
    )

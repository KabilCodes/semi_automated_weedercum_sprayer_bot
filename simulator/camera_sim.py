from __future__ import annotations

import io
import math
import time

from PIL import Image, ImageDraw

from simulator.physics import AgriGuardianSimulator


def render_simulated_frame_jpeg(sim: AgriGuardianSimulator, width: int = 640, height: int = 360) -> bytes:
    """Generate a synthetic crop-row camera frame with SIMULATED watermark and detection boxes."""
    img = Image.new("RGB", (width, height), (36, 72, 46))
    draw = ImageDraw.Draw(img)

    # Soil bands & horizon
    draw.rectangle([0, 0, width, 86], fill=(178, 206, 198))
    draw.rectangle([0, 86, width, height], fill=(78, 59, 44))

    # Perspective green crop rows scrolling gently with robot speed
    phase = (time.monotonic() * (0.4 + abs(sim.speed_mps) * 2.2)) % 1.0
    for lane in (-2, -1, 0, 1, 2):
        top_x = width // 2 + lane * 42
        bot_x = width // 2 + lane * 185
        for seg in range(7):
            frac = ((seg + phase) / 7.0) ** 1.35
            cx = top_x + (bot_x - top_x) * frac
            cy = 90 + (height - 90) * frac
            r = max(4, int(5 + frac * 26))
            color = (42, 128, 68) if lane != 0 else (58, 158, 86)
            draw.ellipse([cx - r, cy - r * 0.65, cx + r, cy + r * 0.65], fill=color, outline=(25, 86, 44))

    # Simulated detection bounding boxes (respecting threshold)
    ai = sim.get_ai_status()
    if ai["online"]:
        for det in ai["detections"]:
            b = det["bbox"]
            x1 = int(b["x"] * width)
            y1 = int(b["y"] * height)
            x2 = int((b["x"] + b["w"]) * width)
            y2 = int((b["y"] + b["h"]) * height)
            cat = det["category"]
            color = (220, 38, 38) if cat == "person" else (245, 158, 11) if cat == "weed" else (63, 166, 107)
            draw.rectangle([x1, y1, x2, y2], outline=color, width=3)
            label = f"{det['class_label']} {int(det['confidence'] * 100)}%"
            draw.rectangle([x1, max(0, y1 - 18), x1 + len(label) * 7 + 8, y1], fill=color)
            draw.text((x1 + 4, max(0, y1 - 15)), label, fill=(255, 255, 255))
    else:
        draw.rectangle([width // 2 - 140, height // 2 - 26, width // 2 + 140, height // 2 + 26], fill=(120, 20, 20))
        draw.text((width // 2 - 115, height // 2 - 7), "AI FEED FAILED (SIMULATED)", fill=(255, 255, 255))

    # Obstacle overlay when injected
    if sim.faults.obstacle:
        draw.rectangle([width // 2 - 58, height // 2 - 10, width // 2 + 58, height // 2 + 65], fill=(180, 83, 9), outline=(255, 255, 255), width=2)
        draw.text((width // 2 - 44, height // 2 + 20), "OBSTACLE 32cm", fill=(255, 255, 255))

    # Spray mist visual when pump ON
    if sim.pump_commanded:
        for i in range(18):
            ang = math.sin(time.monotonic() * 8 + i) * 6
            px = width // 2 - 90 + i * 10 + ang
            draw.line([width // 2, height - 10, px, height - 58], fill=(186, 230, 253), width=1)

    # Prominent SIMULATED watermark bar (top-left & bottom-right)
    draw.rectangle([8, 8, 134, 34], fill=(180, 83, 9))
    draw.text((18, 15), "SIMULATED", fill=(255, 255, 255))

    hud = f"MODE:{sim.robot_mode}  SPD:{sim.speed_mps:.2f}m/s  CLR:{sim.clearance_mm:.0f}mm  BAT:{sim.battery_pct:.0f}%"
    draw.rectangle([8, height - 28, width - 8, height - 6], fill=(15, 61, 46))
    draw.text((16, height - 22), hud, fill=(255, 255, 255))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=78)
    return buf.getvalue()

"""Zodiac wheel and 12 Rasi illustration extractor from assets/zodiac_wheel.jpg."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


ASSETS_WHEEL = Path(__file__).resolve().parent.parent / "assets" / "zodiac_wheel.jpg"

# Sector center angles (in standard math degrees: 0=3 o'clock, 90=6 o'clock, 180=9 o'clock, 270=12 o'clock)
# Measured counter-clockwise on assets/zodiac_wheel.jpg:
# 1: Mesham (Aries) ~ 195 deg (8:30), going counter-clockwise (-30 deg per sign in screen coords -> wait:
# in image coords y goes down, so +angle is clockwise!
# 3 o'clock = 0, 6 o'clock = 90, 9 o'clock = 180, 12 o'clock = 270.
# Aries is at ~8:30 = 165 deg! Taurus ~7:30 = 135 deg, Gemini ~6:30 = 105 deg, Cancer ~5:30 = 75 deg,
# Leo ~4:30 = 45 deg, Virgo ~3:30 = 15 deg, Libra ~2:30 = 345 deg, Scorpio ~1:30 = 315 deg,
# Sagittarius ~12:30 = 285 deg, Capricorn ~11:30 = 255 deg, Aquarius ~10:30 = 225 deg, Pisces ~9:30 = 195 deg.
RASI_SECTOR_ANGLES_DEG = {
    1: 180.0,   # மேஷம் (Aries - 9 o'clock)
    2: 150.0,   # ரிஷபம் (Taurus)
    3: 120.0,   # மிதுனம் (Gemini)
    4: 90.0,    # கடகம் (Cancer - 6 o'clock)
    5: 60.0,    # சிம்மம் (Leo)
    6: 30.0,    # கன்னி (Virgo)
    7: 0.0,     # துலாம் (Libra - 3 o'clock)
    8: 330.0,   # விருச்சிகம் (Scorpio)
    9: 300.0,   # தனுசு (Sagittarius)
    10: 270.0,  # மகரம் (Capricorn - 12 o'clock)
    11: 240.0,  # கும்பம் (Aquarius)
    12: 210.0,  # மீனம் (Pisces)
}


def _angle_diff(a: float, b: float) -> float:
    d = (a - b + 180.0) % 360.0 - 180.0
    return abs(d)


def build_transparent_wheel(out_path: Path, size: int = 500) -> Path:
    """Create a circular, alpha-masked wheel with a dark center medallion for high contrast."""
    src = Image.open(ASSETS_WHEEL).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    draw_mask = ImageDraw.Draw(mask)
    margin = int(size * 0.03)
    draw_mask.ellipse((margin, margin, size - margin, size - margin), fill=215)
    src.putalpha(mask)

    # Darken the center Sun disc so the floating white Rasi sprite pops cleanly
    draw_src = ImageDraw.Draw(src, "RGBA")
    cx = cy = size // 2
    medallion_r = int(size * 0.215)
    draw_src.ellipse(
        (cx - medallion_r, cy - medallion_r, cx + medallion_r, cy + medallion_r),
        fill=(12, 16, 38, 250),
        outline=(255, 215, 130, 220),
        width=3,
    )

    src.save(out_path, "PNG")
    return out_path


def extract_rasi_sprite(rasi_index: int | None, size: int, accent_rgb: tuple[int, int, int]) -> Image.Image:
    """Extract the crisp white Rasi illustration from its sector on assets/zodiac_wheel.jpg."""
    if rasi_index is None or not ASSETS_WHEEL.exists():
        # Hook / Outro: use the glowing central Sun from the wheel
        src = Image.open(ASSETS_WHEEL).convert("RGBA")
        w, h = src.size
        crop_r = int(w * 0.21)
        cx, cy = w // 2, h // 2
        sun = src.crop((cx - crop_r, cy - crop_r, cx + crop_r, cy + crop_r))
        sun = sun.resize((size, size), Image.Resampling.LANCZOS)
        px = sun.load()
        for y in range(size):
            for x in range(size):
                r, g, b, _ = px[x, y]
                dist = math.hypot(x - size / 2, y - size / 2)
                if dist > size * 0.45:
                    px[x, y] = (0, 0, 0, 0)
                else:
                    lum = max(r, g, b)
                    alpha = max(0, min(255, int((lum - 105) * 2.2)))
                    px[x, y] = (255, 232, 165, alpha)
        return sun

    src = Image.open(ASSETS_WHEEL).convert("RGB")
    w, h = src.size
    cx, cy = w / 2.0, h / 2.0
    max_r = min(w, h) / 2.0
    r_inner = max_r * 0.59
    r_outer = max_r * 0.855
    target_ang = RASI_SECTOR_ANGLES_DEG[rasi_index]

    # Isolate the sector pixels into a temporary RGBA canvas
    sector_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    src_px = src.load()
    dst_px = sector_img.load()

    min_x, min_y, max_x, max_y = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            dx = x - cx
            dy = y - cy
            dist = math.hypot(dx, dy)
            if r_inner <= dist <= r_outer:
                ang = math.degrees(math.atan2(dy, dx)) % 360.0
                if _angle_diff(ang, target_ang) <= 11.2:
                    r, g, b = src_px[x, y]
                    # White illustration foreground extraction
                    lum = (0.299 * r + 0.587 * g + 0.114 * b)
                    if lum > 145:
                        alpha = min(255, int((lum - 140) * 2.6))
                        # Blend crisp white with subtle Rasi accent tint
                        cr = int(235 + (accent_rgb[0] - 235) * 0.20)
                        cg = int(240 + (accent_rgb[1] - 240) * 0.20)
                        cb = int(250 + (accent_rgb[2] - 250) * 0.20)
                        dst_px[x, y] = (cr, cg, cb, alpha)
                        if alpha > 40:
                            min_x = min(min_x, x)
                            min_y = min(min_y, y)
                            max_x = max(max_x, x)
                            max_y = max(max_y, y)

    if max_x <= min_x or max_y <= min_y:
        return Image.new("RGBA", (size, size), (0, 0, 0, 0))

    cropped = sector_img.crop((min_x, min_y, max_x + 1, max_y + 1))
    # Rotate sprite upright (12 o'clock = 270 deg is already upright)
    upright_rot = (target_ang - 270.0) % 360.0
    if upright_rot != 0:
        cropped = cropped.rotate(upright_rot, resample=Image.Resampling.BICUBIC, expand=True)
        bbox = cropped.getbbox()
        if bbox:
            cropped = cropped.crop(bbox)
    # Fit cleanly inside padded square
    pad = int(size * 0.12)
    fitted = ImageOps.contain(cropped, (size - 2 * pad, size - 2 * pad), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox = (size - fitted.width) // 2
    oy = (size - fitted.height) // 2
    out.paste(fitted, (ox, oy), fitted)
    return out

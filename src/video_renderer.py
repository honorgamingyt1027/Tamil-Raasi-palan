"""1080x1920 animated YouTube Short renderer with custom zodiac emblems & libass Tamil text."""

from __future__ import annotations

import datetime
import math
import platform
import random
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from rasi_data import RASIS, get_day_context
from tts_engine import TimedSegment
from zodiac_art import build_transparent_wheel, extract_rasi_sprite


WIDTH = 1080
HEIGHT = 1920
FPS = 30


def _pick_tamil_font_name() -> str:
    if platform.system() == "Windows":
        return "Nirmala UI"
    return "Noto Sans Tamil"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _render_rotating_mandala_png(out_path: Path) -> Path:
    """Create a transparent 640x640 zodiac mandala ring for smooth FFmpeg rotation."""
    size = 640
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    cx = cy = size // 2
    for r, alpha in [(295, 95), (245, 70), (185, 90)]:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 215, 130, alpha), width=2)
    for i in range(12):
        rad = math.radians(i * 30)
        x1 = cx + int(185 * math.cos(rad))
        y1 = cy + int(185 * math.sin(rad))
        x2 = cx + int(295 * math.cos(rad))
        y2 = cy + int(295 * math.sin(rad))
        draw.line((x1, y1, x2, y2), fill=(255, 215, 130, 75), width=2)
        dx = cx + int(270 * math.cos(rad + math.radians(15)))
        dy = cy + int(270 * math.sin(rad + math.radians(15)))
        draw.ellipse((dx - 4, dy - 4, dx + 4, dy + 4), fill=(255, 235, 180, 140))
    img.save(out_path, "PNG")
    return out_path


def _render_slide_png(
    out_path: Path,
    bg_top: tuple[int, int, int],
    bg_bot: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
    progress_ratio: float,
    step_idx: int,
    seed: int,
) -> Path:
    """Render a crisp 1080x1920 background + glass card + progress bar."""
    img = Image.new("RGB", (WIDTH, HEIGHT), bg_top)
    draw = ImageDraw.Draw(img, "RGBA")

    for y in range(0, HEIGHT, 4):
        t = y / HEIGHT
        r = int(bg_top[0] + (bg_bot[0] - bg_top[0]) * t)
        g = int(bg_top[1] + (bg_bot[1] - bg_top[1]) * t)
        b = int(bg_top[2] + (bg_bot[2] - bg_top[2]) * t)
        draw.rectangle((0, y, WIDTH, y + 4), fill=(r, g, b))

    rng = random.Random(seed + step_idx)
    for _ in range(85):
        sx = rng.randint(20, WIDTH - 20)
        sy = rng.randint(20, HEIGHT - 20)
        sr = rng.choice([1, 2, 2, 3])
        alpha = rng.randint(75, 200)
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(255, 248, 220, alpha))

    # Top header pill
    draw.rounded_rectangle(
        (110, 75, WIDTH - 110, 185),
        radius=36,
        fill=(10, 12, 24, 155),
        outline=(255, 215, 130, 135),
        width=2,
    )

    # Center glowing circle frame for animated zodiac emblem
    cx, cy = WIDTH // 2, 445
    draw.ellipse(
        (cx - 114, cy - 114, cx + 114, cy + 114),
        fill=(12, 16, 38, 235),
        outline=(*accent_rgb, 235),
        width=4,
    )

    # Main glassmorphic forecast card
    draw.rounded_rectangle(
        (80, 765, WIDTH - 80, 1445),
        radius=44,
        fill=(12, 16, 34, 195),
        outline=(*accent_rgb, 185),
        width=3,
    )

    # Lucky info pill
    draw.rounded_rectangle(
        (140, 1480, WIDTH - 140, 1605),
        radius=32,
        fill=(255, 255, 255, 22),
        outline=(255, 215, 130, 115),
        width=2,
    )

    # Bottom progress bar
    bar_x1, bar_x2, bar_y = 110, WIDTH - 110, 1735
    draw.rounded_rectangle((bar_x1, bar_y, bar_x2, bar_y + 14), radius=7, fill=(255, 255, 255, 45))
    fill_w = int((bar_x2 - bar_x1) * max(0.04, min(1.0, progress_ratio)))
    draw.rounded_rectangle((bar_x1, bar_y, bar_x1 + fill_w, bar_y + 14), radius=7, fill=(*accent_rgb, 240))

    img.save(out_path, "PNG")
    return out_path


def _ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _wrap_tamil(text: str, max_chars: int = 24) -> str:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        candidate = f"{cur} {w}".strip()
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return r"\N".join(lines)


def _write_ass_subtitles(
    ass_path: Path,
    script: dict,
    segments: list[TimedSegment],
    total_duration: float,
) -> Path:
    font = _pick_tamil_font_name()
    header = f"""[Script Info]
Title: Daily Tamil Rasi Palan
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Header,{font},40,&H00A8E6FF,&H000000FF,&H00101420,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,8,80,80,96,1
Style: Badge,{font},42,&H00FFE6A0,&H000000FF,&H000A0D18,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,8,80,80,702,1
Style: RasiTitle,{font},90,&H0066E0FF,&H000000FF,&H000A0D18,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,5,80,80,0,1
Style: Prediction,{font},66,&H00FFFFFF,&H000000FF,&H000A0D18,&H80000000,-1,0,0,0,100,100,0,0,1,2.5,1,5,110,110,0,1
Style: Lucky,{font},40,&H00B8F5D4,&H000000FF,&H000A0D18,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,100,100,348,1
Style: Footer,{font},30,&H00D8DCE8,&H000000FF,&H000A0D18,&H80000000,0,0,0,0,100,100,0,0,1,1.5,0,2,80,80,115,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    end_all = _ass_time(total_duration)
    top_banner = f"{script['date_tamil']} • {script['weekday_tamil']}"
    events.append(f"Dialogue: 0,0:00:00.00,{end_all},Header,,0,0,0,,{{\\fad(250,250)}}{top_banner}")
    events.append(f"Dialogue: 0,0:00:00.00,{end_all},Footer,,0,0,0,,இன்றைய ராசி பலன்கள் • Subscribe")

    for i, seg in enumerate(segments):
        seg_end = segments[i + 1].start_sec if i + 1 < len(segments) else total_duration
        t1 = _ass_time(seg.start_sec)
        t2 = _ass_time(seg_end)

        if seg.kind == "hook":
            p = script.get("panchangam", {})
            events.append(f"Dialogue: 1,{t1},{t2},Badge,,0,0,0,,12 ராசிகள்")
            events.append(f"Dialogue: 1,{t1},{t2},RasiTitle,,0,0,0,,{{\\pos(540,860)}}இன்றைய ராசி பலன்")
            wrapped = _wrap_tamil(seg.text, max_chars=19)
            events.append(f"Dialogue: 1,{t1},{t2},Prediction,,0,0,0,,{{\\pos(540,1150)}}{wrapped}")
            panch_line = (
                f"நட்சத்திரம்: {p['nakshatram']}  •  சந்திராஷ்டமம்: {p['chandrashtamam']}"
                if p
                else "உங்கள் ராசிக்கு கீழே பாருங்கள்"
            )
            events.append(f"Dialogue: 1,{t1},{t2},Lucky,,0,0,0,,{panch_line}")
        elif seg.kind == "rasi":
            idx_str = f"{seg.rasi_index:02d} / 12"
            events.append(f"Dialogue: 1,{t1},{t2},Badge,,0,0,0,,{idx_str}")
            events.append(f"Dialogue: 1,{t1},{t2},RasiTitle,,0,0,0,,{{\\pos(540,860)}}{seg.label}")
            wrapped = _wrap_tamil(seg.text, max_chars=18)
            events.append(f"Dialogue: 1,{t1},{t2},Prediction,,0,0,0,,{{\\pos(540,1155)}}{wrapped}")
            lucky_line = f"அதிர்ஷ்ட எண்: {seg.lucky_number}   •   நிறம்: {seg.lucky_color}"
            events.append(f"Dialogue: 1,{t1},{t2},Lucky,,0,0,0,,{lucky_line}")
        else:
            events.append(f"Dialogue: 1,{t1},{t2},Badge,,0,0,0,,நன்றி")
            events.append(f"Dialogue: 1,{t1},{t2},RasiTitle,,0,0,0,,{{\\pos(540,860)}}நல்லதே நடக்கும்!")
            wrapped = _wrap_tamil(seg.text, max_chars=18)
            events.append(f"Dialogue: 1,{t1},{t2},Prediction,,0,0,0,,{{\\pos(540,1150)}}{wrapped}")
            events.append(f"Dialogue: 1,{t1},{t2},Lucky,,0,0,0,,Comment your Rasi below!")

    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8-sig")
    return ass_path


def render_short_video(
    script: dict,
    segments: list[TimedSegment],
    voiceover_mp3: Path,
    ambient_wav: Path,
    total_duration: float,
    work_dir: Path,
    output_mp4: Path,
) -> Path:
    """Render 1080x1920 30fps animated Short MP4 with zodiac emblems, BGM & Tamil captions."""
    slides_dir = work_dir / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)

    ctx = get_day_context(datetime.date.fromisoformat(script["date"]))
    seed = abs(hash(script["date"])) % 100000

    mandala_png = build_transparent_wheel(slides_dir / "mandala.png", size=500)

    slide_lines: list[str] = []
    emblem_lines: list[str] = []

    for i, seg in enumerate(segments):
        seg_end = segments[i + 1].start_sec if i + 1 < len(segments) else total_duration
        dur = max(0.2, seg_end - seg.start_sec)

        if seg.rasi_index is not None:
            rasi_obj = RASIS[seg.rasi_index - 1]
            accent = _hex_to_rgb(rasi_obj.accent_hex)
            prog = seg.rasi_index / 12.0
        else:
            accent = (255, 209, 102)
            prog = 0.05 if seg.kind == "hook" else 1.0

        png_path = slides_dir / f"slide_{i:02d}.png"
        _render_slide_png(png_path, ctx["bg_top"], ctx["bg_bot"], accent, prog, i, seed)
        slide_lines.append(f"file '{png_path.resolve().as_posix()}'")
        slide_lines.append(f"duration {dur:.4f}")

        emblem_path = slides_dir / f"emblem_{i:02d}.png"
        extract_rasi_sprite(seg.rasi_index, 196, accent).save(emblem_path, "PNG")
        emblem_lines.append(f"file '{emblem_path.resolve().as_posix()}'")
        emblem_lines.append(f"duration {dur:.4f}")

    slide_lines.append(f"file '{(slides_dir / f'slide_{len(segments) - 1:02d}.png').resolve().as_posix()}'")
    emblem_lines.append(f"file '{(slides_dir / f'emblem_{len(segments) - 1:02d}.png').resolve().as_posix()}'")

    concat_vid_list = slides_dir / "slides.txt"
    concat_emb_list = slides_dir / "emblems.txt"
    concat_vid_list.write_text("\n".join(slide_lines), encoding="utf-8")
    concat_emb_list.write_text("\n".join(emblem_lines), encoding="utf-8")

    ass_path = _write_ass_subtitles(work_dir / "captions.ass", script, segments, total_duration)
    ass_escaped = ass_path.resolve().as_posix().replace(":", r"\:")

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-v", "warning",
        "-f", "concat", "-safe", "0", "-i", str(concat_vid_list),
        "-i", str(voiceover_mp3),
        "-i", str(ambient_wav),
        "-loop", "1", "-t", f"{total_duration:.3f}", "-i", str(mandala_png),
        "-f", "concat", "-safe", "0", "-i", str(concat_emb_list),
        "-filter_complex",
        (
            f"[0:v]fps={FPS},format=rgba[bg];"
            f"[3:v]fps={FPS},format=rgba,rotate=t*0.22:ow=500:oh=500:c=none[ring];"
            f"[4:v]fps={FPS},format=rgba[emb];"
            f"[bg][ring]overlay=x=(W-w)/2:y=445-h/2:shortest=1[v1];"
            f"[v1][emb]overlay=x=(W-w)/2:y=347+7*sin(t*2.4):shortest=1,"
            f"format=yuv420p,ass='{ass_escaped}'[v];"
            f"[1:a]volume=1.08[vo];"
            f"[2:a]volume=0.22[bgm];"
            f"[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]"
        ),
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(output_mp4),
    ]
    subprocess.run(cmd, check=True)
    return output_mp4

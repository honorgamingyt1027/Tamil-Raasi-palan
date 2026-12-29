"""Natural Tamil TTS synthesis: Gemini Native Audio TTS (primary) + edge-tts (fallback)."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import edge_tts
import requests


VOICE_BANK_DIR = Path(__file__).resolve().parent.parent / "voice_bank"
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".ogg", ".flac")


def _find_voice_clip(stem: str) -> Path | None:
    if not VOICE_BANK_DIR.exists():
        return None
    for ext in AUDIO_EXTS:
        candidate = VOICE_BANK_DIR / f"{stem}{ext}"
        if candidate.exists():
            return candidate
    return None


def _normalize_human_clip(src_path: Path, dst_mp3: Path) -> None:
    """Trim leading/trailing silence and normalize loudness so clips stitch seamlessly."""
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(src_path),
            "-af", "silenceremove=start_periods=1:start_threshold=-40dB:stop_periods=-1:stop_duration=0.25:stop_threshold=-40dB,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "24000", "-ac", "1",
            "-c:a", "libmp3lame", "-b:a", "128k",
            str(dst_mp3),
        ],
        check=True,
    )
DEFAULT_VOICE = "ta-IN-ValluvarNeural"  # Calm, natural male Tamil voice (fallback)
DEFAULT_RATE = "+2%"
DEFAULT_PITCH = "-2Hz"
GEMINI_TTS_MODEL = "gemini-2.5-flash-preview-tts"
GEMINI_TTS_VOICE = "Kore"


@dataclass
class TimedSegment:
    kind: str  # "hook" | "rasi" | "outro"
    label: str
    text: str
    rasi_index: int | None
    lucky_number: int | None
    lucky_color: str | None
    symbol: str | None
    audio_path: Path | None
    start_sec: float
    end_sec: float


def _probe_duration(media_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return float(json.loads(out)["format"]["duration"])


def _build_raw_segments(script: dict, tts_dir: Path) -> list[dict]:
    raw_segments: list[dict] = [
        {
            "kind": "hook",
            "label": script["date_tamil"],
            "spoken": script["hook"],
            "display": script["hook"],
            "rasi_index": None,
            "lucky_number": None,
            "lucky_color": None,
            "symbol": "✦",
            "clip_stems": ["hook"],
            "file": tts_dir / "00_hook.mp3",
        }
    ]
    for item in script["items"]:
        idx = item["index"]
        stems = [f"rasi_{idx:02d}"]
        if item.get("pred_clip_id"):
            stems.append(item["pred_clip_id"])
        raw_segments.append({
            "kind": "rasi",
            "label": item["rasi"],
            "spoken": f"{item['rasi']} ராசிக்கு, {item['prediction']}",
            "display": item["prediction"],
            "rasi_index": idx,
            "lucky_number": item["lucky_number"],
            "lucky_color": item["lucky_color"],
            "symbol": item["symbol"],
            "clip_stems": stems,
            "file": tts_dir / f"{idx:02d}_{item['english'].lower()}.mp3",
        })
    raw_segments.append({
        "kind": "outro",
        "label": "நன்றி • Subscribe",
        "spoken": script["outro"],
        "display": script["outro"],
        "rasi_index": None,
        "lucky_number": None,
        "lucky_color": None,
        "symbol": "🙏",
        "clip_stems": ["outro"],
        "file": tts_dir / "99_outro.mp3",
    })
    return raw_segments


def _detect_silence_midpoints(audio_path: Path, min_silence_dur: float = 0.35) -> list[float]:
    """Find silence midpoints in seconds using FFmpeg silencedetect."""
    cmd = [
        "ffmpeg", "-i", str(audio_path),
        "-af", f"silencedetect=noise=-32dB:d={min_silence_dur}",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", proc.stderr)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", proc.stderr)]
    return [(s + e) / 2.0 for s, e in zip(starts, ends)]


def _synthesize_with_gemini_tts(
    raw_segments: list[dict],
    work_dir: Path,
    api_key: str,
    voice_name: str = GEMINI_TTS_VOICE,
) -> tuple[Path, list[TimedSegment], float]:
    """Generate expressive human-like Tamil speech in 1 Gemini TTS API call."""
    full_narration = "\n\n".join(seg["spoken"] for seg in raw_segments)
    prompt = (
        "Read the following daily Tamil Rasi Palan naturally like a warm, calm Tamil "
        "astrology host. Pause briefly (about half a second) between each paragraph:\n\n"
        f"{full_narration}"
    )
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_TTS_MODEL}:generateContent"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name}
                }
            },
        },
    }
    resp = requests.post(endpoint, params={"key": api_key}, json=payload, timeout=60)
    resp.raise_for_status()
    part = resp.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
    mime = part.get("mimeType", "audio/L16;rate=24000")
    raw_bytes = base64.b64decode(part["data"])

    combined_mp3 = work_dir / "voiceover.mp3"
    if "wav" in mime.lower():
        raw_path = work_dir / "gemini_raw.wav"
        raw_path.write_bytes(raw_bytes)
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(raw_path), "-c:a", "libmp3lame", "-b:a", "128k", str(combined_mp3)],
            check=True,
        )
    else:
        raw_pcm = work_dir / "gemini_raw.pcm"
        raw_pcm.write_bytes(raw_bytes)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "s16le", "-ar", "24000", "-ac", "1",
                "-i", str(raw_pcm),
                "-c:a", "libmp3lame", "-b:a", "128k",
                str(combined_mp3),
            ],
            check=True,
        )

    total_duration = _probe_duration(combined_mp3)
    midpoints = _detect_silence_midpoints(combined_mp3)

    if len(midpoints) >= len(raw_segments) - 1:
        step = len(midpoints) / (len(raw_segments) - 1)
        boundaries = [0.0] + [midpoints[int(i * step)] for i in range(len(raw_segments) - 1)] + [total_duration]
    else:
        total_chars = sum(max(1, len(s["spoken"])) for s in raw_segments)
        boundaries = [0.0]
        acc = 0.0
        for s in raw_segments[:-1]:
            acc += (max(1, len(s["spoken"])) / total_chars) * total_duration
            boundaries.append(acc)
        boundaries.append(total_duration)

    timed: list[TimedSegment] = []
    for i, seg in enumerate(raw_segments):
        timed.append(
            TimedSegment(
                kind=seg["kind"],
                label=seg["label"],
                text=seg["display"],
                rasi_index=seg["rasi_index"],
                lucky_number=seg["lucky_number"],
                lucky_color=seg["lucky_color"],
                symbol=seg["symbol"],
                audio_path=None,
                start_sec=boundaries[i],
                end_sec=boundaries[i + 1],
            )
        )
    return combined_mp3, timed, total_duration


async def _synth_one(text: str, out_path: Path, voice: str, rate: str, pitch: str) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await communicate.save(str(out_path))


async def _synth_all(tasks: list[tuple[str, Path]], voice: str, rate: str, pitch: str) -> None:
    for text, out_path in tasks:
        await _synth_one(text, out_path, voice, rate, pitch)


def _synthesize_with_edge_tts(
    raw_segments: list[dict],
    tts_dir: Path,
    work_dir: Path,
    voice: str,
    rate: str,
    pitch: str,
    gap_sec: float,
) -> tuple[Path, list[TimedSegment], float]:
    pending_tts: list[tuple[str, Path]] = []
    human_used = 0
    for seg in raw_segments:
        stems = seg.get("clip_stems", [])
        clips = [_find_voice_clip(st) for st in stems]
        if stems and all(c is not None for c in clips):
            if len(clips) == 1:
                _normalize_human_clip(clips[0], seg["file"])  # type: ignore[arg-type]
            else:
                parts: list[Path] = []
                for j, c in enumerate(clips):
                    part_mp3 = tts_dir / f"{seg['file'].stem}_p{j}.mp3"
                    _normalize_human_clip(c, part_mp3)  # type: ignore[arg-type]
                    parts.append(part_mp3)
                sub_list = tts_dir / f"{seg['file'].stem}_parts.txt"
                sub_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in parts), encoding="utf-8")
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(sub_list), "-c:a", "libmp3lame", "-b:a", "128k", str(seg["file"])],
                    check=True,
                )
            human_used += 1
        else:
            pending_tts.append((seg["spoken"], seg["file"]))

    if human_used:
        print(f"[tts] Using your recorded voice_bank clips for {human_used}/{len(raw_segments)} segments.")
    if pending_tts:
        asyncio.run(_synth_all(pending_tts, voice, rate, pitch))

    gap_file = tts_dir / "gap.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
            "-t", f"{gap_sec:.3f}",
            "-c:a", "libmp3lame", "-b:a", "64k",
            str(gap_file),
        ],
        check=True,
    )

    concat_list = tts_dir / "concat.txt"
    lines: list[str] = []
    timed: list[TimedSegment] = []
    cursor = 0.0

    for i, seg in enumerate(raw_segments):
        dur = _probe_duration(seg["file"])
        start = cursor
        end = cursor + dur
        timed.append(
            TimedSegment(
                kind=seg["kind"],
                label=seg["label"],
                text=seg["display"],
                rasi_index=seg["rasi_index"],
                lucky_number=seg["lucky_number"],
                lucky_color=seg["lucky_color"],
                symbol=seg["symbol"],
                audio_path=seg["file"],
                start_sec=start,
                end_sec=end,
            )
        )
        lines.append(f"file '{seg['file'].resolve().as_posix()}'")
        cursor = end
        if i < len(raw_segments) - 1:
            lines.append(f"file '{gap_file.resolve().as_posix()}'")
            cursor += gap_sec

    concat_list.write_text("\n".join(lines), encoding="utf-8")

    combined_mp3 = work_dir / "voiceover.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c:a", "libmp3lame", "-b:a", "128k",
            str(combined_mp3),
        ],
        check=True,
    )

    total_duration = _probe_duration(combined_mp3)
    return combined_mp3, timed, total_duration


def synthesize_script_audio(
    script: dict,
    work_dir: Path,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = DEFAULT_PITCH,
    gap_sec: float = 0.14,
) -> tuple[Path, list[TimedSegment], float]:
    """Synthesize Tamil voiceover via Gemini Native Audio TTS (if key set) or edge-tts."""
    tts_dir = work_dir / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    raw_segments = _build_raw_segments(script, tts_dir)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key and os.environ.get("TTS_PROVIDER", "edge").lower() == "gemini":
        try:
            print(f"[tts] Using Gemini Native Audio TTS ({GEMINI_TTS_MODEL}, voice={GEMINI_TTS_VOICE})...")
            return _synthesize_with_gemini_tts(raw_segments, work_dir, api_key)
        except Exception as exc:
            print(f"[tts] Gemini TTS fallback triggered ({exc}); using edge-tts ({voice}, {rate}).")

    return _synthesize_with_edge_tts(raw_segments, tts_dir, work_dir, voice, rate, pitch, gap_sec)

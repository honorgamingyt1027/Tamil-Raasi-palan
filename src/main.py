"""Main entrypoint to generate a daily Tamil Rasi Palan YouTube Short."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

# Allow running from repo root or src/
SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from audio_bed import generate_ambient_bed
from script_generator import generate_daily_script
from tts_engine import DEFAULT_RATE, DEFAULT_VOICE, synthesize_script_audio
from video_renderer import render_short_video


def _ist_today() -> datetime.date:
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    return datetime.datetime.now(ist).date()


def build_metadata(script: dict) -> dict:
    rasi_lines = "\n".join(
        f"• {item['rasi']}: {item['prediction']} (அதிர்ஷ்ட எண்: {item['lucky_number']}, நிறம்: {item['lucky_color']})"
        for item in script["items"]
    )
    p = script.get("panchangam", {})
    panch_block = ""
    if p:
        panch_block = (
            f"📅 பஞ்சாங்கம்:\n"
            f"• நட்சத்திரம்: {p['nakshatram']}\n"
            f"• திதி: {p['thithi']}\n"
            f"• சந்திராஷ்டமம்: {p['chandrashtamam']}\n"
            f"• நல்ல நேரம்: {p['nalla_neram']}\n"
            f"• ராகு காலம்: {p['rahu_kalam']}\n\n"
        )
    description = (
        f"{script['date_tamil']} ({script['weekday_tamil']}) - இன்றைய 12 ராசிகளுக்கான ராசி பலன்கள்.\n\n"
        f"{panch_block}"
        f"{rasi_lines}\n\n"
        "உங்கள் ராசி என்ன என்பதை கமெண்டில் பதிவிடுங்கள்!\n"
        "தினசரி தமிழ் ராசி பலனுக்கு Subscribe செய்யுங்கள்.\n\n"
        "#RasiPalan #TamilRasiPalan #TodayRasiPalan #Panchangam #TamilShorts #Shorts #இன்றையராசிபலன்"
    )
    return {
        "title": script["title"][:100],
        "description": description,
        "tags": [
            "Rasi Palan",
            "Tamil Rasi Palan",
            "Today Rasi Palan",
            "இன்றைய ராசி பலன்",
            "ராசி பலன்",
            "Tamil Shorts",
            "Daily Horoscope Tamil",
            "Shorts",
        ],
        "categoryId": "22",  # People & Blogs
        "defaultLanguage": "ta",
        "defaultAudioLanguage": "ta",
        "date": script["date"],
        "source": script["source"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate daily Tamil Rasi Palan YouTube Short")
    parser.add_argument("--date", help="Target date YYYY-MM-DD (default: today IST)")
    parser.add_argument("--tomorrow", action="store_true", help="Generate for tomorrow IST")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="edge-tts Tamil voice")
    parser.add_argument("--rate", default=DEFAULT_RATE, help="Speech rate (e.g. +12%%)")
    parser.add_argument("--output-dir", default="output", help="Output directory")
    args = parser.parse_args()

    if args.date:
        target_date = datetime.date.fromisoformat(args.date)
    elif args.tomorrow:
        target_date = _ist_today() + datetime.timedelta(days=1)
    else:
        target_date = _ist_today()
    out_dir = Path(args.output_dir)
    work_dir = out_dir / f"work_{target_date.isoformat()}"
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Generating Tamil Rasi Palan script for {target_date.isoformat()}...")
    script = generate_daily_script(target_date)
    (out_dir / f"script_{target_date.isoformat()}.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"[2/4] Synthesizing natural Tamil voiceover ({args.voice}, {args.rate})...")
    voiceover_mp3, segments, total_dur = synthesize_script_audio(
        script, work_dir, voice=args.voice, rate=args.rate
    )
    print(f"      Voiceover duration: {total_dur:.2f}s")

    print("[3/4] Generating devotional Tanpura + Raga Hamsadhwani BGM...")
    transitions = [seg.start_sec for seg in segments]
    ambient_wav = generate_ambient_bed(
        work_dir / "ambient.wav", total_dur + 0.5, transition_times=transitions
    )

    output_mp4 = out_dir / f"rasi_palan_{target_date.isoformat()}.mp4"
    print(f"[4/4] Rendering 1080x1920 YouTube Short -> {output_mp4}...")
    render_short_video(
        script=script,
        segments=segments,
        voiceover_mp3=voiceover_mp3,
        ambient_wav=ambient_wav,
        total_duration=total_dur,
        work_dir=work_dir,
        output_mp4=output_mp4,
    )

    meta = build_metadata(script)
    meta_path = out_dir / f"metadata_{target_date.isoformat()}.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Done! Video: {output_mp4.resolve()}")
    print(f"Metadata: {meta_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

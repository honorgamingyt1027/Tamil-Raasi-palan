"""Standalone web studio for Nalla Neram — Daily Tamil Rasi Palan Shorts."""

from __future__ import annotations

import datetime
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
SCRIPTS_DIR = BASE_DIR / "scripts"
UI_DIR = BASE_DIR / "ui"
OUTPUT_DIR = BASE_DIR / "output"
VOICE_BANK_DIR = BASE_DIR / "voice_bank"
CONFIG_FILE = BASE_DIR / "studio_config.json"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audio_bed import generate_ambient_bed
from script_generator import generate_daily_script
from tts_engine import DEFAULT_RATE, DEFAULT_VOICE, _find_voice_clip, synthesize_script_audio
from video_renderer import render_short_video
from voice_prompts import VOICE_CLIPS
from main import build_metadata

PORT = int(os.environ.get("STUDIO_PORT", "8785"))

_STATE_LOCK = threading.Lock()
_JOB_STATE = {
    "running": False,
    "step": "Idle",
    "error": None,
    "last_date": None,
}


def _ist_today() -> datetime.date:
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    return datetime.datetime.now(ist).date()


def _load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "voice": DEFAULT_VOICE,
        "rate": DEFAULT_RATE,
        "gemini_api_key": "",
        "youtube_client_id": "",
        "youtube_client_secret": "",
        "youtube_refresh_token": "",
        "github_repo_url": "https://github.com/honorgamingyt1027/Tamil-Raasi-palan",
    }


def _save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _list_outputs() -> list[dict]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for mp4 in sorted(OUTPUT_DIR.glob("rasi_palan_*.mp4"), reverse=True):
        date_str = mp4.stem.replace("rasi_palan_", "")
        script_path = OUTPUT_DIR / f"script_{date_str}.json"
        meta_path = OUTPUT_DIR / f"metadata_{date_str}.json"
        script_data = json.loads(script_path.read_text(encoding="utf-8")) if script_path.exists() else None
        meta_data = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else None
        items.append({
            "date": date_str,
            "filename": mp4.name,
            "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
            "video_url": f"/output/{mp4.name}",
            "script": script_data,
            "metadata": meta_data,
        })
    return items


def _run_generate_job(target_date: datetime.date, voice: str, rate: str, gemini_key: str) -> None:
    try:
        with _STATE_LOCK:
            _JOB_STATE["running"] = True
            _JOB_STATE["step"] = f"Generating Tamil script for {target_date.isoformat()}..."
            _JOB_STATE["error"] = None

        if gemini_key:
            os.environ["GEMINI_API_KEY"] = gemini_key
        else:
            os.environ.pop("GEMINI_API_KEY", None)

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        work_dir = OUTPUT_DIR / f"work_{target_date.isoformat()}"
        work_dir.mkdir(parents=True, exist_ok=True)

        script = generate_daily_script(target_date)
        (OUTPUT_DIR / f"script_{target_date.isoformat()}.json").write_text(
            json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        with _STATE_LOCK:
            _JOB_STATE["step"] = f"Synthesizing Tamil voiceover ({voice})..."
        voiceover_mp3, segments, total_dur = synthesize_script_audio(
            script, work_dir, voice=voice, rate=rate
        )

        with _STATE_LOCK:
            _JOB_STATE["step"] = "Generating devotional Tanpura + Raga Hamsadhwani BGM..."
        transitions = [seg.start_sec for seg in segments]
        ambient_wav = generate_ambient_bed(
            work_dir / "ambient.wav", total_dur + 0.5, transition_times=transitions
        )

        with _STATE_LOCK:
            _JOB_STATE["step"] = "Rendering 1080x1920 Short MP4..."
        output_mp4 = OUTPUT_DIR / f"rasi_palan_{target_date.isoformat()}.mp4"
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
        (OUTPUT_DIR / f"metadata_{target_date.isoformat()}.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        with _STATE_LOCK:
            _JOB_STATE["step"] = "Done"
            _JOB_STATE["last_date"] = target_date.isoformat()
    except Exception as exc:
        with _STATE_LOCK:
            _JOB_STATE["error"] = str(exc)
            _JOB_STATE["step"] = "Failed"
    finally:
        with _STATE_LOCK:
            _JOB_STATE["running"] = False


class StudioHandler(http.server.BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            html = (UI_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/status":
            cfg = _load_config()
            safe_cfg = {
                "voice": cfg.get("voice", DEFAULT_VOICE),
                "rate": cfg.get("rate", DEFAULT_RATE),
                "has_gemini_key": bool(cfg.get("gemini_api_key")),
                "has_youtube_creds": bool(
                    cfg.get("youtube_client_id")
                    and cfg.get("youtube_client_secret")
                    and cfg.get("youtube_refresh_token")
                ),
                "github_repo_url": cfg.get("github_repo_url", ""),
            }
            with _STATE_LOCK:
                job = dict(_JOB_STATE)
            self._send_json(200, {
                "today_ist": _ist_today().isoformat(),
                "tomorrow_ist": (_ist_today() + datetime.timedelta(days=1)).isoformat(),
                "job": job,
                "config": safe_cfg,
                "outputs": _list_outputs(),
            })
            return

        if path == "/api/voice-bank":
            clips = []
            for c in VOICE_CLIPS:
                existing = _find_voice_clip(c["stem"])
                clips.append({
                    **c,
                    "recorded": existing is not None,
                    "audio_url": f"/voice-bank/{existing.name}" if existing else None,
                })
            self._send_json(200, {
                "clips": clips,
                "recorded_count": sum(1 for c in clips if c["recorded"]),
                "total_count": len(clips),
            })
            return

        if path.startswith("/voice-bank/"):
            name = Path(path).name
            file_path = VOICE_BANK_DIR / name
            if not file_path.exists():
                self.send_error(404)
                return
            data = file_path.read_bytes()
            ctype = "audio/mpeg" if name.endswith(".mp3") else "audio/wav"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path.startswith("/output/"):
            name = Path(path).name
            file_path = OUTPUT_DIR / name
            if not file_path.exists():
                self.send_error(404)
                return
            data = file_path.read_bytes()
            ctype = "video/mp4" if name.endswith(".mp4") else "application/json"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/voice-bank/save":
            qs = urllib.parse.parse_qs(parsed.query)
            stem = (qs.get("stem") or [""])[0].strip()
            valid_stems = {c["stem"] for c in VOICE_CLIPS}
            if stem not in valid_stems:
                self._send_json(400, {"error": f"Invalid clip stem: {stem}"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                self._send_json(400, {"error": "Empty audio payload"})
                return
            raw_audio = self.rfile.read(length)
            VOICE_BANK_DIR.mkdir(parents=True, exist_ok=True)
            tmp_in = VOICE_BANK_DIR / f"_tmp_{stem}.webm"
            out_mp3 = VOICE_BANK_DIR / f"{stem}.mp3"
            try:
                tmp_in.write_bytes(raw_audio)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-v", "error",
                        "-i", str(tmp_in),
                        "-ar", "24000", "-ac", "1",
                        "-c:a", "libmp3lame", "-b:a", "128k",
                        str(out_mp3),
                    ],
                    check=True,
                )
            finally:
                tmp_in.unlink(missing_ok=True)
            self._send_json(200, {"ok": True, "stem": stem, "audio_url": f"/voice-bank/{out_mp3.name}"})
            return

        body = self._read_json()

        if path == "/api/voice-bank/delete":
            stem = str(body.get("stem", "")).strip()
            clip = _find_voice_clip(stem)
            if clip and clip.exists():
                clip.unlink()
            self._send_json(200, {"ok": True})
            return

        if path == "/api/config":
            cfg = _load_config()
            for k in (
                "voice",
                "rate",
                "gemini_api_key",
                "youtube_client_id",
                "youtube_client_secret",
                "youtube_refresh_token",
                "github_repo_url",
            ):
                if k in body and body[k] is not None:
                    val = str(body[k]).strip()
                    if val or k in ("voice", "rate", "github_repo_url"):
                        cfg[k] = val
            _save_config(cfg)
            self._send_json(200, {"ok": True})
            return

        if path == "/api/generate":
            with _STATE_LOCK:
                if _JOB_STATE["running"]:
                    self._send_json(409, {"error": "A render job is already running."})
                    return
            cfg = _load_config()
            date_str = body.get("date") or _ist_today().isoformat()
            target_date = datetime.date.fromisoformat(date_str)
            voice = body.get("voice") or cfg.get("voice", DEFAULT_VOICE)
            rate = body.get("rate") or cfg.get("rate", DEFAULT_RATE)
            gemini_key = cfg.get("gemini_api_key", "")
            t = threading.Thread(
                target=_run_generate_job,
                args=(target_date, voice, rate, gemini_key),
                daemon=True,
            )
            t.start()
            self._send_json(202, {"ok": True, "date": target_date.isoformat()})
            return

        if path == "/api/upload":
            date_str = body.get("date")
            privacy = body.get("privacy", "private")
            cfg = _load_config()
            if not (cfg.get("youtube_client_id") and cfg.get("youtube_client_secret") and cfg.get("youtube_refresh_token")):
                self._send_json(400, {"error": "Save YouTube OAuth credentials in Settings first."})
                return
            video_path = OUTPUT_DIR / f"rasi_palan_{date_str}.mp4"
            meta_path = OUTPUT_DIR / f"metadata_{date_str}.json"
            if not video_path.exists() or not meta_path.exists():
                self._send_json(404, {"error": "Video or metadata not found for that date."})
                return
            try:
                os.environ["YOUTUBE_CLIENT_ID"] = cfg["youtube_client_id"]
                os.environ["YOUTUBE_CLIENT_SECRET"] = cfg["youtube_client_secret"]
                os.environ["YOUTUBE_REFRESH_TOKEN"] = cfg["youtube_refresh_token"]
                from upload_youtube import upload_video
                vid = upload_video(video_path, meta_path, privacy)
                self._send_json(200, {"ok": True, "video_id": vid, "url": f"https://youtube.com/shorts/{vid}", "privacy": privacy})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        self.send_error(404)

    def log_message(self, format: str, *args: object) -> None:
        return


class _ReusableTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        server = _ReusableTCPServer(("127.0.0.1", PORT), StudioHandler)
    except OSError:
        server = _ReusableTCPServer(("127.0.0.1", 0), StudioHandler)
    actual_port = server.server_address[1]
    hash_frag = "#recorder" if "--recorder" in sys.argv else ""
    url = f"http://127.0.0.1:{actual_port}/{hash_frag}"
    print(f"Nalla Neram — Tamil Rasi Palan Studio running at {url}")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

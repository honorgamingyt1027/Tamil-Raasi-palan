"""Daily Tamil Rasi Palan script generator using Gemini Free Tier with fallback."""

from __future__ import annotations

import datetime
import json
import os
import requests

from rasi_data import FALLBACK_PREDICTIONS, RASIS, build_varied_title, generate_fallback_palan, get_day_context
from tts_engine import VOICE_BANK_DIR, _find_voice_clip


GEMINI_CANDIDATE_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
]


def _pick_flash_model_candidates(api_key: str) -> list[str]:
    candidates = list(GEMINI_CANDIDATE_MODELS)
    try:
        r = requests.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": api_key},
            timeout=15,
        )
        if r.ok:
            for m in r.json().get("models", []):
                name = m.get("name", "").replace("models/", "")
                methods = m.get("supportedGenerationMethods", [])
                if "flash" in name and "tts" not in name and "generateContent" in methods:
                    if name not in candidates:
                        candidates.append(name)
    except Exception:
        pass
    return candidates


def _call_gemini(api_key: str, payload: dict) -> tuple[str, str]:
    last_err: Exception | None = None
    for model in _pick_flash_model_candidates(api_key):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        resp = requests.post(url, params={"key": api_key}, json=payload, timeout=60)
        if resp.status_code in (404, 429, 500, 502, 503, 504):
            last_err = requests.HTTPError(f"{resp.status_code} for {model}", response=resp)
            continue
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"], model
    raise last_err or RuntimeError("No working Gemini Flash model found")


def generate_daily_script(target_date: datetime.date) -> dict:
    """Generate fresh daily Tamil Rasi Palan via Gemini API or fallback engine."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[script] GEMINI_API_KEY not set; using built-in Tamil Panchangam fallback.")
        return generate_fallback_palan(target_date)

    ctx = get_day_context(target_date)
    p = ctx["panchangam"]
    rasi_list = ", ".join(f"{r.index}. {r.tamil_name}" for r in RASIS)

    recorded_preds = [
        i + 1 for i in range(len(FALLBACK_PREDICTIONS))
        if _find_voice_clip(f"pred_{i + 1:02d}") is not None
    ]
    use_voice_bank = len(recorded_preds) >= 12 and _find_voice_clip("rasi_01") is not None

    if use_voice_bank:
        bank_lines = "\n".join(f"{idx}: {FALLBACK_PREDICTIONS[idx - 1]}" for idx in recorded_preds)
        prompt = f"""You are an experienced Tamil astrologer curating a daily Rasi Palan YouTube Short using pre-recorded human voice clips.
Date: {ctx['date_tamil']} ({ctx['weekday_tamil']}), Planetary Ruler: {ctx['planet_lord']}.
Today's Panchangam: Nakshatram={p['nakshatram']}, Thithi={p['thithi']}, Chandrashtamam={p['chandrashtamam']}.

Available pre-recorded Tamil forecast clips (ID: Tamil text):
{bank_lines}

Return ONLY valid JSON with this exact schema:
{{
  "hook": "இன்றைய ராசி பலன்கள்!",
  "lucky_rasi": "Name of the luckiest Rasi today in Tamil",
  "outro": "நல்லதே நடக்கும்! தினசரி ராசி பலனுக்கு நமது சேனலை சப்ஸ்கிரைப் செய்யுங்கள்.",
  "items": [
    {{
      "index": 1,
      "rasi": "மேஷம்",
      "clip_id": 12,
      "lucky_number": 5,
      "lucky_color": "மஞ்சள்"
    }}
  ]
}}

Rules:
- Include all 12 Rasis in exact order: {rasi_list}.
- Choose 12 DIFFERENT clip_id values from the available IDs above (no duplicates).
- Give {p['chandrashtamam']} a cautious clip (like ID 5, 10, 20, 24, 27, or 30) since it has Chandrashtamam today.
"""
    else:
        prompt = f"""You are an experienced Tamil astrologer creating a crisp, natural, uplifting daily Rasi Palan YouTube Short.
Date: {ctx['date_tamil']} ({ctx['weekday_tamil']}), Planetary Ruler: {ctx['planet_lord']}.
Today's Panchangam: Nakshatram={p['nakshatram']}, Thithi={p['thithi']}, Chandrashtamam={p['chandrashtamam']}.

Return ONLY valid JSON with this exact schema:
{{
  "hook": "Very short 3-5 word Tamil opening hook (e.g. 'இன்றைய ராசி பலன்கள்!') so மேஷம் starts within 2 seconds",
  "lucky_rasi": "Name of the luckiest Rasi today in Tamil (e.g. 'சிம்மம்')",
  "outro": "1 short uplifting Tamil sign-off asking viewers to subscribe & comment their Rasi (max 12 words)",
  "items": [
    {{
      "index": 1,
      "rasi": "மேஷம்",
      "prediction": "Natural, specific 1-sentence Tamil forecast (6-9 words, no English words)",
      "lucky_number": 5,
      "lucky_color": "மஞ்சள்"
    }}
  ]
}}

Rules:
- Include all 12 Rasis in exact order: {rasi_list}.
- Reflect today's Panchangam naturally: give {p['chandrashtamam']} calm, practical caution advice since it has Chandrashtamam today.
- Use pure, natural, spoken-friendly Tamil (avoid robotic literal translations).
- Make each Rasi's prediction distinct and varied (career, finance, family, health, travel, peace).
- Keep each prediction concise so all 12 Rasis fit comfortably in a YouTube Short.
"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.85,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }

    try:
        raw_text, used_model = _call_gemini(api_key, payload)
        parsed = json.loads(raw_text)

        items_by_idx = {int(item["index"]): item for item in parsed["items"]}
        if len(items_by_idx) != 12:
            raise ValueError(f"Expected 12 Rasis, got {len(items_by_idx)}")

        normalized_items = []
        for r in RASIS:
            item = items_by_idx[r.index]
            entry: dict = {
                "index": r.index,
                "rasi": r.tamil_name,
                "english": r.english_name,
                "symbol": r.symbol,
                "lucky_number": int(item.get("lucky_number", (r.index % 9) + 1)),
                "lucky_color": str(item.get("lucky_color", ctx["day_lucky_color"])).strip(),
            }
            if use_voice_bank and "clip_id" in item:
                cid = int(item["clip_id"])
                if cid not in recorded_preds:
                    cid = recorded_preds[(r.index - 1) % len(recorded_preds)]
                entry["prediction"] = FALLBACK_PREDICTIONS[cid - 1]
                entry["pred_clip_id"] = f"pred_{cid:02d}"
            else:
                entry["prediction"] = str(item["prediction"]).strip()
            normalized_items.append(entry)

        lucky_rasi = str(parsed.get("lucky_rasi", normalized_items[0]["rasi"])).strip()
        return {
            "date": ctx["iso_date"],
            "date_tamil": ctx["date_tamil"],
            "weekday_tamil": ctx["weekday_tamil"],
            "panchangam": p,
            "hook": str(parsed["hook"]).strip(),
            "outro": str(parsed["outro"]).strip(),
            "title": build_varied_title(target_date, ctx, lucky_rasi),
            "items": normalized_items,
            "source": used_model,
        }
    except Exception as exc:
        print(f"[script] Gemini API fallback triggered ({exc}); using built-in Tamil engine.")
        return generate_fallback_palan(target_date)

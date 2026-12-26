"""Daily Tamil Rasi Palan script generator using Gemini Free Tier with fallback."""

from __future__ import annotations

import datetime
import json
import os
import requests

from rasi_data import RASIS, generate_fallback_palan, get_day_context


GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.5-flash:generateContent"
)


def generate_daily_script(target_date: datetime.date) -> dict:
    """Generate fresh daily Tamil Rasi Palan via Gemini API or fallback engine."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("[script] GEMINI_API_KEY not set; using built-in Tamil Panchangam fallback.")
        return generate_fallback_palan(target_date)

    ctx = get_day_context(target_date)
    rasi_list = ", ".join(f"{r.index}. {r.tamil_name}" for r in RASIS)

    prompt = f"""You are an experienced Tamil astrologer creating a crisp, natural, uplifting daily Rasi Palan YouTube Short.
Date: {ctx['date_tamil']} ({ctx['weekday_tamil']}), Planetary Ruler: {ctx['planet_lord']}.

Return ONLY valid JSON with this exact schema:
{{
  "hook": "1 short natural Tamil greeting mentioning the date & weekday (max 14 words)",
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
- Use pure, natural, spoken-friendly Tamil (avoid robotic literal translations).
- Make each Rasi's prediction distinct and varied (career, finance, family, health, travel, peace).
- Keep each prediction concise so all 12 Rasis fit comfortably in a 50-second YouTube Short.
"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.85,
            "responseMimeType": "application/json",
        },
    }

    try:
        resp = requests.post(
            GEMINI_ENDPOINT,
            params={"key": api_key},
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
        raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)

        items_by_idx = {int(item["index"]): item for item in parsed["items"]}
        if len(items_by_idx) != 12:
            raise ValueError(f"Expected 12 Rasis, got {len(items_by_idx)}")

        normalized_items = []
        for r in RASIS:
            item = items_by_idx[r.index]
            normalized_items.append({
                "index": r.index,
                "rasi": r.tamil_name,
                "english": r.english_name,
                "symbol": r.symbol,
                "prediction": str(item["prediction"]).strip(),
                "lucky_number": int(item.get("lucky_number", (r.index % 9) + 1)),
                "lucky_color": str(item.get("lucky_color", ctx["day_lucky_color"])).strip(),
            })

        return {
            "date": ctx["iso_date"],
            "date_tamil": ctx["date_tamil"],
            "weekday_tamil": ctx["weekday_tamil"],
            "hook": str(parsed["hook"]).strip(),
            "outro": str(parsed["outro"]).strip(),
            "title": f"{ctx['date_tamil']} இன்றைய ராசி பலன் | {ctx['weekday_tamil']} #Shorts",
            "items": normalized_items,
            "source": "gemini-2.5-flash",
        }
    except Exception as exc:
        print(f"[script] Gemini API fallback triggered ({exc}); using built-in Tamil engine.")
        return generate_fallback_palan(target_date)

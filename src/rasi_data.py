"""Tamil zodiac (Rasi) metadata, weekday themes, and fallback daily Rasi Palan engine."""

from __future__ import annotations

import datetime
import hashlib
from dataclasses import dataclass

from panchangam import compute_tamil_panchangam


@dataclass(frozen=True)
class RasiInfo:
    index: int
    tamil_name: str
    english_name: str
    symbol: str
    lord_tamil: str
    accent_hex: str


RASIS: list[RasiInfo] = [
    RasiInfo(1, "மேஷம்", "Mesham", "♈", "செவ்வாய்", "#FF6B6B"),
    RasiInfo(2, "ரிஷபம்", "Rishabam", "♉", "சுக்கிரன்", "#4ECDC4"),
    RasiInfo(3, "மிதுனம்", "Mithunam", "♊", "புதன்", "#FFE66D"),
    RasiInfo(4, "கடகம்", "Kadagam", "♋", "சந்திரன்", "#A8DADC"),
    RasiInfo(5, "சிம்மம்", "Simmam", "♌", "சூரியன்", "#FF9F1C"),
    RasiInfo(6, "கன்னி", "Kanni", "♍", "புதன்", "#7AE582"),
    RasiInfo(7, "துலாம்", "Thulam", "♎", "சுக்கிரன்", "#F78FB3"),
    RasiInfo(8, "விருச்சிகம்", "Viruchigam", "♏", "செவ்வாய்", "#E056FD"),
    RasiInfo(9, "தனுசு", "Dhanusu", "♐", "குரு", "#F8C291"),
    RasiInfo(10, "மகரம்", "Magaram", "♑", "சனி", "#778BEB"),
    RasiInfo(11, "கும்பம்", "Kumbam", "♒", "சனி", "#63CDDA"),
    RasiInfo(12, "மீனம்", "Meenam", "♓", "குரு", "#F3A683"),
]

WEEKDAYS_TAMIL = {
    0: ("திங்கட்கிழமை", "சந்திரன்", "வெள்ளை", (18, 28, 56), (34, 62, 112)),
    1: ("செவ்வாய்க்கிழமை", "செவ்வாய்", "சிவப்பு", (42, 16, 28), (94, 28, 44)),
    2: ("புதன்கிழமை", "புதன்", "பச்சை", (12, 38, 34), (22, 82, 66)),
    3: ("வியாழக்கிழமை", "குரு", "மஞ்சள்", (44, 30, 12), (96, 68, 22)),
    4: ("வெள்ளிக்கிழமை", "சுக்கிரன்", "இளஞ்சிவப்பு", (38, 16, 46), (86, 32, 92)),
    5: ("சனிக்கிழமை", "சனி", "நீலம்", (14, 18, 48), (30, 42, 102)),
    6: ("ஞாயிற்றுக்கிழமை", "சூரியன்", "தங்க நிறம்", (46, 22, 12), (104, 50, 20)),
}

MONTHS_TAMIL = {
    1: "ஜனவரி",
    2: "பிப்ரவரி",
    3: "மார்ச்",
    4: "ஏப்ரல்",
    5: "மே",
    6: "ஜூன்",
    7: "ஜூலை",
    8: "ஆகஸ்ட்",
    9: "செப்டம்பர்",
    10: "அக்டோபர்",
    11: "நவம்பர்",
    12: "டிசம்பர்",
}

TAMIL_COLORS = [
    "மஞ்சள்", "வெள்ளை", "நீலம்", "பச்சை", "தங்க நிறம்",
    "ஆரஞ்சு", "இளஞ்சிவப்பு", "ஊதா", "சிவப்பு", "வெள்ளி நிறம்",
]

# Diverse, natural Tamil daily prediction templates grouped by theme so each Rasi
# receives a distinct, idiomatic 1-line forecast when Gemini API is unavailable.
FALLBACK_PREDICTIONS = [
    "புதிய முயற்சிகளில் வெற்றி; பண வரவு சிறக்கும்.",
    "குடும்பத்தில் மகிழ்ச்சி; நண்பர்களின் உதவி கிடைக்கும்.",
    "வேலையில் புதிய பொறுப்புகள்; பொறுமையுடன் செயல்படுங்கள்.",
    "வியாபாரத்தில் லாபம் உண்டு; பேச்சில் இனிமை தேவை.",
    "உடல் நலத்தில் கவனம்; தேவையற்ற செலவைத் தவிர்க்கவும்.",
    "நற்செய்தி வந்து சேரும்; மனதில் உற்சாகம் பிறக்கும்.",
    "தொழிலில் முன்னேற்றம்; பெரியோர்களின் ஆசி கிடைக்கும்.",
    "பயணங்களால் அனுகூலம்; புதிய வாய்ப்புகள் தேடி வரும்.",
    "உழைப்புக்கு ஏற்ற பலன்; தன்னம்பிக்கை உயரும்.",
    "பண விஷயத்தில் எச்சரிக்கை; மாலையில் மன அமைதி.",
    "கலை, கல்வித் துறையில் பாராட்டு கிடைக்கும்.",
    "எடுத்த காரியங்கள் தடையின்றி இனிதே முடியும்.",
    "நண்பர்களுடன் இனிமையான நேரம்; ஆதாயம் உண்டு.",
    "முக்கிய முடிவுகளை சிந்தித்து எடுக்கவும்; வெற்றி நிச்சயம்.",
    "தடைபட்ட வேலைகள் வேகமெடுக்கும்; குடும்ப ஆதரவு.",
    "புதிய திட்டங்கள் வெற்றி; ஆன்மீக நாட்டம் அதிகரிக்கும்.",
    "வீட்டில் சுப நிகழ்ச்சி பேசப்படும்; மனதில் சந்தோஷம்.",
    "எதிர்பாராத பணம் கைக்கு வரும்; செலவைக் குறைக்கவும்.",
    "மேல் அதிகாரிகளின் ஆதரவு; வேலையில் உயர்வு.",
    "இன்று யாரிடமும் வாக்குவாதம் வேண்டாம்; அமைதி காக்கவும்.",
    "சொத்து, வண்டி வாகன யோகம் உண்டு; நல்ல நாள்.",
    "குடும்பத்தினரின் அன்பு பெருகும்; மனக்கவலை தீரும்.",
    "புதிய நட்பு கிடைக்கும்; தொழிலில் புது வாய்ப்பு வரும்.",
    "விலை உயர்ந்த பொருட்களில் கவனம் தேவை.",
    "தொழில் கூட்டாளிகளால் லாபம்; நம்பிக்கை வளரும்.",
    "மாணவர்களுக்கு கல்வியில் சிறந்த முன்னேற்றம்.",
    "இன்று புதிய கடன் வாங்குவதைத் தவிர்ப்பது நல்லது.",
    "பழைய பாக்கி வசூல் ஆகும்; மனதில் நிம்மதி.",
    "வெளியூர் பயணம் நல்ல பலன் தரும்; வெற்றி கிட்டும்.",
    "உணவு விஷயத்தில் கவனம்; நேரத்திற்கு சாப்பிடுங்கள்.",
    "கடவுள் வழிபாட்டால் மனதில் புத்துணர்ச்சி பிறக்கும்.",
    "உறவினர்கள் வரவால் வீடு கலகலப்பாக இருக்கும்.",
    "வேலைக்காக காத்திருப்பவர்களுக்கு நல்ல தகவல் வரும்.",
    "இன்று நிதானமும் பொறுமையும் பெரிய வெற்றியைத் தரும்.",
    "தொழிலில் புதிய மாறுதல் நல்ல லாபம் தரும்.",
    "எல்லா காரியங்களிலும் முன்னேற்றமும் சந்தோஷமும் உண்டு.",
]


def get_day_context(target_date: datetime.date) -> dict:
    """Return Tamil date formatting, weekday theme, and astronomical Panchangam."""
    wd_tamil, lord, lucky_day_color, bg_top, bg_bot = WEEKDAYS_TAMIL[target_date.weekday()]
    month_tamil = MONTHS_TAMIL[target_date.month]
    date_tamil = f"{month_tamil} {target_date.day}, {target_date.year}"
    panchangam = compute_tamil_panchangam(target_date)
    return {
        "iso_date": target_date.isoformat(),
        "date_tamil": date_tamil,
        "weekday_tamil": wd_tamil,
        "planet_lord": lord,
        "day_lucky_color": lucky_day_color,
        "bg_top": bg_top,
        "bg_bot": bg_bot,
        "panchangam": panchangam,
    }


def build_varied_title(target_date: datetime.date, ctx: dict, lucky_rasi: str) -> str:
    """Rotate non-repetitive, high-CTR Tamil Shorts titles grounded in today's Panchangam."""
    p = ctx["panchangam"]
    variant = target_date.toordinal() % 4
    if variant == 0:
        title = f"{lucky_rasi} அதிர்ஷ்டம்! ✨ | {ctx['date_tamil']} ராசி பலன் #Shorts"
    elif variant == 1:
        title = f"உஷார்! {p['chandrashtamam']} ராசிக்கு இன்று கவனம் ⚠️ | {ctx['weekday_tamil']} பலன் #Shorts"
    elif variant == 2:
        title = f"{p['nakshatram']} நட்சத்திரம் 🌟 | {ctx['date_tamil']} ராசி பலன் #Shorts"
    else:
        title = f"இன்று உங்கள் ராசிக்கு எப்படி? 🔮 | {ctx['date_tamil']} பலன் #Shorts"
    return title[:98]


def generate_fallback_palan(target_date: datetime.date) -> dict:
    """Deterministic, date-seeded Tamil Rasi Palan when no LLM key is provided."""
    ctx = get_day_context(target_date)
    seed_base = target_date.isoformat()

    # Rotate predictions deterministically without repeating across Rasis on the same day.
    day_offset = int(hashlib.sha256(seed_base.encode()).hexdigest()[:8], 16)
    items = []
    for idx, rasi in enumerate(RASIS):
        pred_idx = (day_offset + idx * 5) % len(FALLBACK_PREDICTIONS)
        num = ((day_offset + idx * 3) % 9) + 1
        color = TAMIL_COLORS[(day_offset + idx) % len(TAMIL_COLORS)]
        items.append({
            "index": rasi.index,
            "rasi": rasi.tamil_name,
            "english": rasi.english_name,
            "symbol": rasi.symbol,
            "prediction": FALLBACK_PREDICTIONS[pred_idx],
            "pred_clip_id": f"pred_{pred_idx + 1:02d}",
            "lucky_number": num,
            "lucky_color": color,
        })

    lucky_rasi = items[day_offset % 12]["rasi"]
    return {
        "date": ctx["iso_date"],
        "date_tamil": ctx["date_tamil"],
        "weekday_tamil": ctx["weekday_tamil"],
        "panchangam": ctx["panchangam"],
        "hook": f"{ctx['date_tamil']}, இன்றைய ராசி பலன்கள்!",
        "outro": "நல்லதே நடக்கும்! தினசரி ராசி பலனுக்கு நமது சேனலை சப்ஸ்கிரைப் செய்யுங்கள்.",
        "title": build_varied_title(target_date, ctx, lucky_rasi),
        "items": items,
        "source": "panchangam-fallback",
    }

"""Pure-Python astronomical Tamil Panchangam calculator (Nakshatram, Thithi, Chandrashtamam, Nalla Neram)."""

from __future__ import annotations

import datetime
import math

NAKSHATRAMS_TAMIL = [
    "அசுவினி", "பரணி", "கார்த்திகை", "ரோகிணி", "மிருகசீரிடம்", "திருவாதிரை",
    "புனர்பூசம்", "பூசம்", "ஆயில்யம்", "மகம்", "பூரம்", "உத்திரம்",
    "ஹஸ்தம்", "சித்திரை", "சுவாதி", "விசாகம்", "அனுஷம்", "கேட்டை",
    "மூலம்", "பூராடம்", "உத்திராடம்", "திருவோணம்", "அவிட்டம்", "சதயம்",
    "பூரட்டாதி", "உத்திரட்டாதி", "ரேவதி",
]

THITHIS_TAMIL = [
    "பிரதமை", "துவிதியை", "திருதியை", "சதுர்த்தி", "பஞ்சமி",
    "சஷ்டி", "சப்தமி", "அஷ்டமி", "நவமி", "தசமி",
    "ஏகாதசி", "துவாதசி", "திரயோதசி", "சதுர்தசி",
]

RASI_NAMES_TAMIL = [
    "மேஷம்", "ரிஷபம்", "மிதுனம்", "கடகம்", "சிம்மம்", "கன்னி",
    "துலாம்", "விருச்சிகம்", "தனுசு", "மகரம்", "கும்பம்", "மீனம்",
]

# Fixed Tamil Panchangam timings by Python weekday (0=Monday .. 6=Sunday)
WEEKDAY_TIMINGS = {
    0: {"nalla_neram": "06:30 - 07:30 AM", "rahu": "07:30 - 09:00 AM", "yamagandam": "10:30 - 12:00 PM"},
    1: {"nalla_neram": "07:45 - 08:45 AM", "rahu": "03:00 - 04:30 PM", "yamagandam": "09:00 - 10:30 AM"},
    2: {"nalla_neram": "09:15 - 10:15 AM", "rahu": "12:00 - 01:30 PM", "yamagandam": "07:30 - 09:00 AM"},
    3: {"nalla_neram": "10:45 - 11:45 AM", "rahu": "01:30 - 03:00 PM", "yamagandam": "06:00 - 07:30 AM"},
    4: {"nalla_neram": "09:30 - 10:30 AM", "rahu": "10:30 - 12:00 PM", "yamagandam": "03:00 - 04:30 PM"},
    5: {"nalla_neram": "07:45 - 08:45 AM", "rahu": "09:00 - 10:30 AM", "yamagandam": "01:30 - 03:00 PM"},
    6: {"nalla_neram": "07:45 - 08:45 AM", "rahu": "04:30 - 06:00 PM", "yamagandam": "12:00 - 01:30 PM"},
}


def _julian_day_utc(dt_utc: datetime.datetime) -> float:
    y, m = dt_utc.year, dt_utc.month
    d = dt_utc.day + (dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _sun_moon_sidereal_longitudes(jd: float) -> tuple[float, float]:
    """Compute Lahiri-ayanamsa sidereal longitudes (degrees 0..360) for Sun and Moon."""
    t = (jd - 2451545.0) / 36525.0

    # Mean Sun longitude & anomaly
    l0 = (280.46646 + 36000.76983 * t) % 360.0
    m_sun = math.radians((357.52911 + 35999.05029 * t) % 360.0)
    c_sun = (
        (1.914602 - 0.004817 * t) * math.sin(m_sun)
        + 0.019993 * math.sin(2 * m_sun)
        + 0.000289 * math.sin(3 * m_sun)
    )
    sun_trop = (l0 + c_sun) % 360.0

    # Mean Moon longitude, elongation, anomaly, argument of latitude
    l_moon = (218.3164477 + 481267.88123421 * t) % 360.0
    d_moon = math.radians((297.8501921 + 445267.1114034 * t) % 360.0)
    m_moon = math.radians((134.9633964 + 477198.8675055 * t) % 360.0)
    f_moon = math.radians((93.2720950 + 483202.0175233 * t) % 360.0)

    moon_trop = (
        l_moon
        + 6.288774 * math.sin(m_moon)
        + 1.274027 * math.sin(2 * d_moon - m_moon)
        + 0.658314 * math.sin(2 * d_moon)
        + 0.213618 * math.sin(2 * m_moon)
        - 0.185116 * math.sin(m_sun)
        - 0.114332 * math.sin(2 * f_moon)
    ) % 360.0

    # Lahiri Ayanamsa (~23.85° at J2000 + ~50.29"/year)
    ayanamsa = 23.853 + (jd - 2451545.0) * (50.29 / 3600.0 / 365.25)
    return (sun_trop - ayanamsa) % 360.0, (moon_trop - ayanamsa) % 360.0


def compute_tamil_panchangam(target_date: datetime.date) -> dict:
    """Compute Tamil Panchangam details for 06:00 AM IST on target_date."""
    # 06:00 AM IST == 00:30 UTC
    dt_utc = datetime.datetime(target_date.year, target_date.month, target_date.day, 0, 30, tzinfo=datetime.timezone.utc)
    jd = _julian_day_utc(dt_utc)
    sun_lon, moon_lon = _sun_moon_sidereal_longitudes(jd)

    # Nakshatram (27 stars of 13°20' = 13.3333° each)
    nak_idx = int(moon_lon / (360.0 / 27.0)) % 27
    nakshatram = NAKSHATRAMS_TAMIL[nak_idx]

    # Moon Rasi (0..11) -> Chandrashtamam is the 6th Rasi counting backward (i.e. Moon is 8th from it: (moon_rasi + 5) % 12)
    moon_rasi_idx = int(moon_lon / 30.0) % 12
    chandrashtama_idx = (moon_rasi_idx + 5) % 12
    chandrashtamam = RASI_NAMES_TAMIL[chandrashtama_idx]

    # Thithi (30 divisions of 12° elongation)
    elong = (moon_lon - sun_lon) % 360.0
    thithi_idx = int(elong / 12.0) % 30
    if thithi_idx < 15:
        paksham = "வளர்பிறை"
        thithi_name = "பௌர்ணமி" if thithi_idx == 14 else THITHIS_TAMIL[thithi_idx]
    else:
        paksham = "தேய்பிறை"
        sub = thithi_idx - 15
        thithi_name = "அமாவாசை" if sub == 14 else THITHIS_TAMIL[sub]

    timings = WEEKDAY_TIMINGS[target_date.weekday()]
    return {
        "nakshatram": nakshatram,
        "paksham": paksham,
        "thithi": f"{paksham} {thithi_name}",
        "moon_rasi": RASI_NAMES_TAMIL[moon_rasi_idx],
        "chandrashtamam": chandrashtamam,
        "nalla_neram": timings["nalla_neram"],
        "rahu_kalam": timings["rahu"],
        "yamagandam": timings["yamagandam"],
    }

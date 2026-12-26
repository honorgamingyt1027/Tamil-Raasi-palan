"""Rich stereo Indian devotional/astrology BGM synthesized in pure Python."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path


def generate_ambient_bed(
    out_wav: Path,
    duration_sec: float,
    transition_times: list[float] | None = None,
    sample_rate: int = 24000,
) -> Path:
    """Synthesize warm stereo Tanpura + soft Raga Hamsadhwani melody + temple bells."""
    total_samples = int(duration_sec * sample_rate)
    fade_samples = int(min(1.5, duration_sec * 0.12) * sample_rate)
    chimes = transition_times or [0.2]

    # Raga Hamsadhwani pentatonic (C4, D4, E4, G4, B4, C5) gentle arpeggio
    melody_notes = [261.63, 293.66, 329.63, 392.00, 493.88, 523.25, 392.00, 329.63]
    note_dur = 1.6  # seconds per soft flute-pad note

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        chunk_size = 4096
        buf = bytearray()
        for n in range(total_samples):
            t = n / sample_rate

            # 1. Warm Tanpura drone (Sa=130.81, Pa=196.00, Sa'=261.63) with gentle jawari shimmer
            lfo_l = 0.85 + 0.15 * math.sin(2.0 * math.pi * 0.16 * t)
            lfo_r = 0.85 + 0.15 * math.sin(2.0 * math.pi * 0.16 * t + 0.9)
            tanpura = (
                0.42 * math.sin(2.0 * math.pi * 130.81 * t)
                + 0.28 * math.sin(2.0 * math.pi * 196.00 * t)
                + 0.20 * math.sin(2.0 * math.pi * 261.63 * t)
                + 0.08 * math.sin(2.0 * math.pi * 392.00 * t)
            )

            # 2. Soft Bansuri-like pentatonic pad (smooth sine + 2nd harmonic)
            note_idx = int(t / note_dur) % len(melody_notes)
            note_pos = (t % note_dur) / note_dur
            note_env = math.sin(math.pi * note_pos) ** 1.6
            f_mel = melody_notes[note_idx]
            flute = note_env * (
                0.24 * math.sin(2.0 * math.pi * f_mel * t)
                + 0.05 * math.sin(2.0 * math.pi * f_mel * 2.0 * t)
            )

            # 3. Soft temple bell (Ghanta) shimmer on intro & Rasi transitions
            bell = 0.0
            for ct in chimes:
                dt = t - ct
                if 0.0 <= dt < 2.2:
                    decay = math.exp(-dt * 2.6)
                    bell += decay * (
                        0.16 * math.sin(2.0 * math.pi * 783.99 * dt)
                        + 0.08 * math.sin(2.0 * math.pi * 1567.98 * dt)
                    )

            env = 1.0
            if n < fade_samples:
                env = n / max(1, fade_samples)
            elif n > total_samples - fade_samples:
                env = (total_samples - n) / max(1, fade_samples)

            left = max(-1.0, min(1.0, (tanpura * lfo_l + flute * 0.9 + bell) * env * 0.30))
            right = max(-1.0, min(1.0, (tanpura * lfo_r + flute * 1.1 + bell * 0.85) * env * 0.30))
            buf += struct.pack("<hh", int(left * 32767), int(right * 32767))
            if len(buf) >= chunk_size * 4:
                wf.writeframes(buf)
                buf.clear()
        if buf:
            wf.writeframes(buf)

    return out_wav

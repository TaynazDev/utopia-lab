"""Vital presets for a track's parts, built from what its stems measure (vital.py writes them).

The 808 comes two ways:
- synth: a wave built from the 808's own overtones (so its distortion is in
  the wave), a pitch drop from an envelope where the hits drop, a fade matched
  to the stem's, and mono with glide, so overlapping notes slide;
- sampler: the cleanest real 808 hit from the bass stem in Vital's sample
  oscillator, tuned to the cent and played across the keyboard.
"""
from __future__ import annotations

import numpy as np

from . import vital

HARMONICS = 16
FADE = 42.0      # Vital's decay of D seconds fades about FADE / D dB a second (measured, D >= 5)
LONGEST = 2.0    # seconds of a hit the sampler keeps
STRONG = 3.0     # dB under the hardest hit that still counts as a strong one


def overtones(y: np.ndarray, sr: int, notes: list[dict], count: int = HARMONICS) -> np.ndarray:
    """Median level of each overtone against the fundamental, over the long notes."""
    rows = []
    for n in notes:
        if n["end"] - n["start"] < 0.3:
            continue
        a, b = int((n["start"] + 0.05) * sr), int(min(n["end"], n["start"] + 0.4) * sr)
        if b - a < int(0.1 * sr):
            continue
        f0 = 440 * 2 ** ((n["pitch"] + (n.get("cents") or 0) / 100 - 69) / 12)
        seg = y[a:b] * np.hanning(b - a)
        spec = np.abs(np.fft.rfft(seg, 1 << 16))
        freqs = np.fft.rfftfreq(1 << 16, 1 / sr)
        amps = []
        for k in range(1, count + 1):
            band = (freqs > k * f0 * 0.97) & (freqs < k * f0 * 1.03)
            amps.append(float(spec[band].max()) if band.any() and k * f0 < sr / 2 else 0.0)
        if amps[0] > 0:
            rows.append(np.array(amps) / amps[0])
    if not rows:
        return np.eye(1, count)[0]
    return np.median(rows, axis=0)


def clean_hit(y: np.ndarray, sr: int, notes: list[dict]) -> dict | None:
    """The 808 note to sample: the longest one without a slide among those that hit
    about as hard as the hardest (a quiet hit has more of everything else on top)."""
    plain = [n for n in notes if not n.get("slides") and n["end"] - n["start"] >= 0.4]
    if not plain:
        return None

    def attack(n):
        a = int(n["start"] * sr)
        return float(np.max(np.abs(y[a:a + int(0.1 * sr)]), initial=0.0))

    hardest = max(attack(n) for n in plain)
    strong = [n for n in plain if attack(n) >= hardest * 10 ** (-STRONG / 20)]
    return max(strong, key=lambda n: n["end"] - n["start"])


def eight08(y: np.ndarray, sr: int, notes: list[dict], clues: dict | None, name: str) -> tuple:
    """(synth preset, sampler preset or None) for the 808 in mono stem `y`."""
    clues = clues or {}
    about = "Rebuilt by utopia.lab from the 808 stem."
    synth = vital.Preset(f"{name} 808", about)
    synth.oscillator(1, vital.from_harmonics(overtones(y, sr, notes)), level=0.7, spread=0.0)
    fade = -(clues.get("fade_db_per_s") or 0)
    decay = float(np.clip(FADE / fade, 0.5, 30)) if fade > 0.5 else 8.0
    synth.envelope(0.002, decay, 0.0, 0.06)
    drop = clues.get("pitch_drop")
    if drop:
        synth.envelope(0.0, 1.5 * drop["ms"] / 1000, 0.0, 0.01, n=2)
        synth.modulate("env_2", "osc_1_transpose", max(1.0, float(drop["semitones"])))
    glide = clues.get("glide_ms")
    synth.mono(glide=(glide or 60) / 1000, legato=False)  # each note restarts its envelope, like a hit

    hit = clean_hit(y, sr, notes)
    if hit is None:
        return synth, None
    a = max(0, int((hit["start"] - 0.003) * sr))
    b = min(len(y), int(min(hit["end"], hit["start"] + LONGEST) * sr))
    cut = y[a:b].copy()
    fade_out = min(len(cut), int(0.03 * sr))
    cut[-fade_out:] *= np.linspace(1, 0, fade_out)
    sampler = sampled(cut, sr, f"{name} 808 (sampled)", hit["pitch"] + (hit.get("cents") or 0) / 100,
                      about=f"A real 808 hit from the stem ({hit.get('note', '')} at {hit['start']:.2f} s), "
                            "played across the keyboard. To pick another: utopia sample.",
                      glide=(glide or 60) / 1000)
    return synth, sampler


def sampled(piece: np.ndarray, sr: int, title: str, pitch: float | None, about: str = "",
            mono: bool = True, glide: float = 0.06) -> vital.Preset:
    """A sampler preset holding `piece`. With its `pitch` (a MIDI note, cents as the
    fraction) it's tuned to play in key on every note; without one (a drum) it plays
    as recorded on every key."""
    preset = vital.Preset(title, about)
    preset.set(osc_1_on=0.0)
    if pitch is None:
        preset.sample(piece, sr, title, keytrack=False, level=0.7)
    else:
        note = int(round(pitch))
        preset.sample(piece, sr, title, transpose=60 - note, cents=-(pitch - note) * 100, level=0.7)
    preset.envelope(0.001, 30, 1.0, 0.06)
    if mono:
        # Every note restarts the hit (legato off): in legato a run of touching notes
        # never restarts it, and the recording runs out after the first.
        preset.mono(glide=glide, legato=False)
    return preset

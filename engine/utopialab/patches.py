"""Vital presets for a track's parts, built from what its stems measure (vital.py writes them).

The chord part becomes a pad: a wave with the part's overtone tilt, unison and chorus
as wide as the stem, a filter at its brightness, and its attack and release.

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


PAD_HARMONICS = 64

# The brightness (spectral centroid, Hz) Vital gives a C#m chord around C#4 through this
# pad, for each overtone tilt (dB an octave) and filter cutoff (MIDI note): measured.
PAD_CUTOFFS = (52, 60, 68, 76, 84, 92, 100, 110, 120)
PAD_BRIGHTNESS = {
    -1.5: (755, 799, 954, 1245, 1675, 2282, 3103, 4437, 6183),
    -4.0: (539, 569, 667, 857, 1156, 1578, 2163, 3172, 4479),
    -8.0: (399, 424, 474, 574, 723, 923, 1196, 1631, 2154),
    -12.0: (357, 374, 404, 457, 534, 626, 726, 857, 988),
}


def pad_cutoff(brightness_hz: float, tilt: float) -> float:
    """The filter cutoff (Hz) that gives the pad the stem's brightness, from PAD_BRIGHTNESS."""
    tilts = sorted(PAD_BRIGHTNESS)
    t = float(np.clip(tilt, tilts[0], tilts[-1]))
    curve = np.array([np.interp(t, tilts, [np.log(PAD_BRIGHTNESS[k][i]) for k in tilts])
                      for i in range(len(PAD_CUTOFFS))])
    note = float(np.interp(np.log(max(brightness_hz, 1.0)), curve, PAD_CUTOFFS))
    return 440.0 * 2 ** ((note - 69) / 12)


def reverb_decay(rt60: float) -> float:
    """Vital's stored reverb_decay_time for a tail that fades 60 dB in rt60 seconds
    (measured: 0.38, 0.88, 1.46, 2.51, 4.96 and 10.2 s for -2 to 3)."""
    return float((np.log2(rt60) - 0.48) / 0.93)


def pad(shape: dict | None, clues: dict | None, name: str) -> vital.Preset:
    """A polyphonic Vital preset for the chord part, from how it moves (sound.pad: attack,
    sustain, release, tilt) and how it sounds (sound.synths: brightness, width)."""
    shape, clues = shape or {}, clues or {}
    tilt = shape.get("tilt_db_oct")
    tilt = -6.0 if tilt is None else tilt                       # a saw when it couldn't tell
    width = clues.get("width") or 0.0
    bright = clues.get("brightness_hz") or 2000
    attack = shape.get("attack_s") or 0.01
    sustain = shape.get("sustain")
    release = shape.get("release_s") or 0.3
    slow = attack >= 0.2 or release >= 1.0                      # a pad that swells and rings

    about = ("Rebuilt by utopia.lab from the chord part: "
             f"attack {attack:.2f} s, release {release:.2f} s, overtones {tilt:+.0f} dB an octave, "
             f"width {width:.2f}, brightness {bright / 1000:.1f} kHz.")
    preset = vital.Preset(f"{name} pad", about)
    levels = np.arange(1, PAD_HARMONICS + 1, dtype=float) ** (tilt / 6.02)
    voices = 1 if width < 0.04 else int(np.clip(round(3 + width * 16), 3, 9))
    preset.oscillator(1, vital.from_harmonics(levels), level=0.6, voices=voices,
                      detune=float(np.clip(10 + width * 80, 5, 60)), spread=float(np.clip(width * 3, 0, 1)))
    preset.filter(pad_cutoff(bright, tilt), resonance=0.1)
    # Vital reaches 90% at about 0.9 of its attack time, and a release of R seconds
    # fades about 42 / R dB a second, so 60 dB takes about 1.43 R (both measured).
    preset.envelope(attack / 0.9, max(0.3, attack * 2), 1.0 if sustain is None else sustain, release / 1.43)
    preset.set(polyphony=8.0, legato=0.0)
    if width >= 0.12:
        preset.set(chorus_on=1.0, chorus_dry_wet=float(np.clip(width, 0.1, 0.4)))
    room = float(np.clip(release * 1.5, 1.0, 6.0)) if slow else 1.2
    preset.set(reverb_on=1.0, reverb_dry_wet=0.3 if slow else 0.12, reverb_decay_time=reverb_decay(room))
    return preset

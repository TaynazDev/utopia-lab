"""A synthetic example track with known answers.

Everything in it is generated from scratch with numpy: drums, an 808 with slides,
pad chords and a bell melody. That makes it free to share, and every answer (the
tempo, the key, where bar 1 starts and every 808 note) is known exactly. utopia.lab
uses it as its demo track and to test itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import signal

from .music import PITCH_CLASSES

SR = 44100

# One chord per bar, as (root in semitones above the home note, chord type).
PROGRESSIONS = {
    "minor": [(0, "min"), (0, "min"), (8, "maj"), (10, "maj")],  # i  i  VI  VII
    "major": [(0, "maj"), (5, "maj"), (0, "maj"), (7, "maj")],  # I  IV  I  V
}
TRIADS = {"min": (0, 3, 7), "maj": (0, 4, 7)}

# Two bars of eighth notes for the bell, in semitones above the home note.
MELODIES = {
    "minor": [7, None, 3, None, 5, 3, 0, None, 7, None, 10, 7, 5, None, 3, 0],
    "major": [7, None, 4, None, 5, 4, 0, None, 7, None, 9, 7, 5, None, 4, 0],
}

GLIDE_TIME = 0.08  # seconds an 808 slide takes


@dataclass
class TrueNote:
    """An 808 note as it was written."""

    start: float
    end: float
    pitch: int
    glide_at: float | None = None  # when the slide starts
    glide_to: int | None = None


@dataclass
class ExampleTrack:
    sr: int
    bpm: float
    tonic: str
    mode: str
    bar_one: float  # where bar 1 starts, in seconds
    first_808_bar: int
    parts: dict[str, np.ndarray] = field(repr=False)  # drums, bass, other: (2, frames)
    bass_notes: list[TrueNote] = field(repr=False)

    @property
    def mix(self) -> np.ndarray:
        return self.parts["drums"] + self.parts["bass"] + self.parts["other"]

    @property
    def key(self) -> str:
        return f"{self.tonic} {self.mode}"


def make(
    bpm: float = 140.0,
    tonic: str = "F",
    mode: str = "minor",
    bars: int = 16,
    intro_bars: int = 2,
    lead_in: float = 0.12,
    seed: int = 7,
    sr: int = SR,
) -> ExampleTrack:
    """Build the track. The 808, kick and clap come in after `intro_bars` bars."""
    rng = np.random.default_rng(seed)
    beat = 60.0 / bpm
    bar = 4 * beat
    n = int((lead_in + bars * bar + 2.0) * sr)
    drums, bass, other = (np.zeros((2, n)) for _ in range(3))
    home = PITCH_CLASSES[tonic]
    progression = PROGRESSIONS[mode]
    melody = MELODIES[mode]
    kick, clap = _kick(sr), _clap(sr, rng)
    truth: list[TrueNote] = []

    def at(bar_index: int, beats: float) -> float:
        return lead_in + bar_index * bar + beats * beat

    def place(buffer: np.ndarray, sound: np.ndarray, t: float, pan: float = 0.0) -> None:
        i = int(round(t * sr))
        if i >= n:
            return
        j = min(n, i + sound.shape[-1])
        if sound.ndim == 2:
            buffer[:, i:j] += sound[:, : j - i]
            return
        angle = (pan + 1) * np.pi / 4  # equal-power pan
        buffer[0, i:j] += np.cos(angle) * sound[: j - i]
        buffer[1, i:j] += np.sin(angle) * sound[: j - i]

    for b in range(bars):
        root, quality = progression[b % len(progression)]
        full = b >= intro_bars
        m = b - intro_bars  # bars since the drop

        # Hi-hats on every eighth note, with rolls at the end of some bars.
        hats = [i * 0.5 for i in range(8)]
        if full and m % 4 == 1:
            hats = [i * 0.5 for i in range(6)] + [3 + i * 0.25 for i in range(4)]
        elif full and m % 4 == 3:
            hats = [i * 0.5 for i in range(7)] + [3.5 + i / 6 for i in range(3)]
        for h in hats:
            level = 1.0 if h % 1 == 0 else 0.7
            place(drums, _hat(sr, rng) * level, at(b, h), pan=0.3)

        if full:
            for k in (0.0, 1.5) + ((3.25,) if m % 2 else ()):
                place(drums, kick, at(b, k))
            place(drums, clap, at(b, 2.0))

            # The 808 follows the chord root, with a slide up or down every bar.
            low = 24 + (home + root) % 12
            if low < 26:
                low += 12
            third = TRIADS[quality][1]
            if m % 2 == 0:
                pattern = [(0.0, 1.5, 0, None), (1.75, 0.22, 0, None),
                           (2.0, 1.25, 0, (0.5, 7)), (3.5, 0.45, 12, None)]
            else:
                pattern = [(0.0, 0.75, 0, None), (1.0, 0.45, 0, None),
                           (1.5, 1.0, third, None), (3.0, 0.9, 7, (0.25, 0))]
            for start, length, step, slide in pattern:
                pitch = low + step
                t0 = at(b, start)
                glide_at = glide_to = None
                if slide is not None:
                    glide_at = t0 + slide[0] * beat
                    glide_to = low + slide[1]
                sound = _808(sr, length * beat, pitch,
                             None if slide is None else (slide[0] * beat, glide_to))
                place(bass, sound * 0.9, t0)
                truth.append(TrueNote(t0, t0 + length * beat, pitch, glide_at, glide_to))

        # A pad chord for the whole bar, and the bell melody.
        chord = [48 + (home + root) % 12 + i for i in TRIADS[quality]]
        place(other, _pad(sr, chord + [chord[0] + 12], bar + 0.25) * 0.16, at(b, 0))
        for i, step in enumerate(melody[(b % 2) * 8:(b % 2) * 8 + 8]):
            if step is not None:
                place(other, _bell(sr, 72 + home + step) * 0.22, at(b, i * 0.5), pan=-0.25)

    peak = np.abs(drums + bass + other).max()
    gain = 0.89 / peak
    parts = {name: (x * gain).astype(np.float32) for name, x in
             (("drums", drums), ("bass", bass), ("other", other))}
    return ExampleTrack(sr, bpm, tonic, mode, lead_in, intro_bars + 1, parts, truth)


def save(track: ExampleTrack, path) -> None:
    import soundfile as sf

    sf.write(str(path), track.mix.T, track.sr, subtype="PCM_24")


# --- sounds -----------------------------------------------------------------

def _time(sr: int, seconds: float) -> np.ndarray:
    return np.arange(int(seconds * sr)) / sr


def _kick(sr: int) -> np.ndarray:
    t = _time(sr, 0.4)
    freq = 46 + 120 * np.exp(-t / 0.03)
    tone = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t / 0.15)
    return 0.8 * tone * np.minimum(1, t / 0.001)


def _clap(sr: int, rng: np.random.Generator) -> np.ndarray:
    t = _time(sr, 0.35)
    band = signal.butter(2, [900, 3000], btype="bandpass", fs=sr, output="sos")
    noise = signal.sosfilt(band, rng.standard_normal(len(t)))
    env = np.zeros(len(t))
    for k, offset in enumerate((0.0, 0.011, 0.022)):
        later = t >= offset
        env[later] += np.exp(-(t[later] - offset) / (0.006 if k < 2 else 0.12))
    body = 0.3 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.04)
    return 0.55 * (noise * env / 3 + body)


def _hat(sr: int, rng: np.random.Generator) -> np.ndarray:
    t = _time(sr, 0.06)
    high = signal.butter(4, 7000, btype="highpass", fs=sr, output="sos")
    return 0.22 * signal.sosfilt(high, rng.standard_normal(len(t))) * np.exp(-t / 0.018)


def _808(sr: int, length: float, pitch: int, slide: tuple[float, int] | None) -> np.ndarray:
    """A distorted sine 808 with a quick pitch drop at the start and an optional slide."""
    t = _time(sr, length + 0.03)
    semis = np.full(len(t), float(pitch))
    if slide is not None:
        at, target = slide
        semis += np.clip((t - at) / GLIDE_TIME, 0, 1) * (target - pitch)
    semis += 4.0 * np.exp(-t / 0.012)
    freq = 440.0 * 2 ** ((semis - 69) / 12)
    tone = np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(freq) / sr)) / np.tanh(2.2)
    attack = np.minimum(1, t / 0.002)
    release = np.clip((length + 0.03 - t) / 0.03, 0, 1)
    return tone * attack * release * np.exp(-t / 1.6)


def _pad(sr: int, notes: list[int], length: float) -> np.ndarray:
    """Detuned saw chords, wider in stereo, through a soft low-pass filter."""
    t = _time(sr, length)
    out = np.zeros((2, len(t)))
    for note in notes:
        f = 440.0 * 2 ** ((note - 69) / 12)
        for ch, cents in enumerate((-7, 7)):
            phase = (t * f * 2 ** (cents / 1200) + 0.37 * note) % 1.0
            out[ch] += 2 * phase - 1
    low = signal.butter(2, 1600, btype="lowpass", fs=sr, output="sos")
    out = signal.sosfilt(low, out, axis=1)
    env = np.minimum(1, t / 0.15) * np.clip((length - t) / 0.25, 0, 1)
    return out * env / len(notes)


def _bell(sr: int, note: int) -> np.ndarray:
    t = _time(sr, 0.9)
    f = 440.0 * 2 ** ((note - 69) / 12)
    tone = (np.sin(2 * np.pi * f * t)
            + 0.5 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.15)
            + 0.25 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t / 0.08))
    return tone * np.minimum(1, t / 0.003) * np.exp(-t / 0.35)

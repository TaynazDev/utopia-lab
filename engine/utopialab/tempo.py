"""Tempo, beat grid and bar lines.

utopia.lab assumes the tempo stays the same through the song, as it does in most
music made in a DAW. It works in three steps:

1. librosa makes a first guess at the BPM from how often the hits repeat.
2. A comb search refines it. It lays a grid of beats over the hits and keeps the
   tempo and offset where the hits line up best. That gets the BPM to within about
   0.01 and puts the grid on the beats rather than between them.
3. A bar finder picks which beat is beat 1. It looks at where the kick lands,
   where bass notes start and where the chords change, since those mostly happen
   at the start of a bar.

Steps 2 and 3 are utopia.lab's own.
"""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np
from scipy.ndimage import gaussian_filter1d

SR = 22050
HOP = 256
FPS = SR / HOP

# The onset envelope peaks about 14 ms after a hit really starts (measured on
# the example track), so the grid is moved back by that much.
LAG = 0.014

# Tempos that are easy to mistake for each other. Half and double time are left
# to the user (both are shown), but these in-between mix-ups are caught.
RATIOS = (1.0, 2 / 3, 3 / 2, 3 / 4, 4 / 3)

TIGHT = 0.015  # a hit within 15 ms of a grid line counts as on the grid

# Tempos are read between 80 and 180 BPM, the way producers count trap, drill and
# most 808 music (140, not 70). The half- and double-time readings are kept too.
SLOWEST = 80.0


@dataclass
class Grid:
    """A steady beat grid. Bar 1, beat 1 sits `origin` seconds into the track."""

    bpm: float  # the tempo as shown: whole when it's within a hair of a whole number
    period: float  # seconds per beat, unrounded
    origin: float  # where bar 1 starts, in seconds
    alternatives: list[float]  # half and double time
    fit: float  # share of the strong hits that land on the 16th-note grid
    bar_confidence: float  # 0 to 1: how clearly one beat stood out as beat 1
    beats_per_bar: int = 4
    moved_from: float | None = None  # the tempo it read before the genre's range picked half or double

    @property
    def bar_length(self) -> float:
        return self.period * self.beats_per_bar

    def beats(self, t):
        """Beats since bar 1, beat 1 (fractional, 0-based)."""
        return (np.asarray(t, dtype=float) - self.origin) / self.period

    def time(self, beats):
        return self.origin + np.asarray(beats, dtype=float) * self.period

    def position(self, t: float) -> tuple[int, int, int]:
        """(bar, beat, sixteenth), each counted from 1, to the nearest 16th note."""
        sixteenths = int(round(float(self.beats(t)) * 4))
        bar, rest = divmod(sixteenths, 4 * self.beats_per_bar)
        beat, sixteenth = divmod(rest, 4)
        return bar + 1, beat + 1, sixteenth + 1

    def where(self, t: float) -> str:
        """Position as bar.beat.sixteenth, the way most DAWs show it."""
        return "{}.{}.{}".format(*self.position(t))


def estimate(
    rhythm: np.ndarray,
    *,
    bass_notes: list[tuple[float, float]] | None = None,
    harmony: np.ndarray | None = None,
    prefer: tuple[float, float] | None = None,
) -> Grid:
    """Find the tempo and the bars.

    `rhythm` is mono audio at SR to read the beat from: the drum stem, or the
    whole mix. Two optional hints help pick beat 1: `bass_notes`, the (start,
    length) of each bass note in seconds, and `harmony`, mono audio at SR of the
    chords (the "other" stem). `prefer` is the genre's usual (lowest, highest)
    BPM: when the reading is outside it and half or double time is inside, that
    one is shown instead.
    """
    rhythm = np.asarray(rhythm, dtype=np.float32)
    duration = len(rhythm) / SR
    full = librosa.onset.onset_strength(y=rhythm, sr=SR, hop_length=HOP, n_fft=1024)
    low = librosa.onset.onset_strength(
        y=rhythm, sr=SR, hop_length=HOP, n_fft=1024, fmax=2000.0, n_mels=40
    )
    period, phase = _best_grid(full, _standardise(full) + _standardise(low), _first_guess(full))
    fit = _grid_fit(full, period, phase)
    phase -= LAG
    if phase > period - 0.02:  # the first beat falls a hair before the track starts
        phase -= period
    kick = _low_flux(rhythm)
    origin, confidence = _bar_one(period, phase, duration, kick, bass_notes, harmony)
    moved_from = None
    factor = _octave(60.0 / period, prefer)
    if factor != 1.0:
        moved_from = _shown(60.0 / period)
        period /= factor
        # Bar 1 is a downbeat at either speed. Look for it again from there, since a
        # half-time bar holds two of the old ones.
        phase = origin % period
        if phase > period - 0.02:
            phase -= period
        origin, confidence = _bar_one(period, phase, duration, kick, bass_notes, harmony)
    shown = _shown(60.0 / period)
    alternatives = [round(a, 1) for a in (shown / 2, shown * 2) if 50 <= a <= 250]
    return Grid(
        bpm=shown,
        period=period,
        origin=origin,
        alternatives=alternatives,
        fit=fit,
        bar_confidence=confidence,
        moved_from=moved_from,
    )


def _shown(bpm: float) -> float:
    """The tempo as shown: whole when it's within a hair of a whole number."""
    bpm = float(bpm)
    return float(round(bpm)) if abs(bpm - round(bpm)) < 0.06 else round(bpm, 1)


def _octave(bpm: float, prefer: tuple[float, float] | None) -> float:
    """1, 2 or 0.5: what to multiply the tempo by to bring it into the preferred range."""
    if not prefer or prefer[0] <= bpm <= prefer[1]:
        return 1.0
    return next((f for f in (2.0, 0.5) if prefer[0] <= bpm * f <= prefer[1]), 1.0)


def _standardise(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    spread = x.std()
    return (x - x.mean()) / spread if spread > 0 else np.zeros_like(x)


def _first_guess(envelope: np.ndarray) -> float:
    bpm = float(np.atleast_1d(librosa.feature.tempo(onset_envelope=envelope, sr=SR, hop_length=HOP))[0])
    if not np.isfinite(bpm) or bpm <= 0:
        return 120.0
    while bpm < SLOWEST:
        bpm *= 2
    while bpm >= SLOWEST * 2.25:
        bpm /= 2
    return bpm


def _comb(envelope: np.ndarray, periods: np.ndarray, phases: np.ndarray) -> np.ndarray:
    """Average hit strength on a beat grid, for every (period, phase) pair.

    Periods are in seconds; phases are fractions of a beat. Returns [periods, phases].
    """
    n = len(envelope)
    frames = np.arange(n, dtype=np.float64)
    scores = np.empty((len(periods), len(phases)))
    for i, period in enumerate(periods):
        step = period * FPS
        teeth = np.arange(max(1, int((n - 1) / step) - 1))
        positions = (phases[:, None] + teeth[None, :]) * step
        scores[i] = np.interp(positions, frames, envelope).mean(axis=1)
    return scores


def _refine(envelope: np.ndarray, guess: float) -> tuple[float, float]:
    """Search near `guess` for the exact tempo and where the first beat falls.

    Returns (seconds per beat, time of the first beat).
    """
    envelope = gaussian_filter1d(envelope, 1.0)
    bpms = np.arange(guess * 0.96, guess * 1.04, 0.05)
    phases = np.arange(48) / 48
    coarse = _comb(envelope, 60.0 / bpms, phases)
    i, j = np.unravel_index(np.argmax(coarse), coarse.shape)
    fine_bpms = bpms[i] + np.arange(-0.1, 0.1001, 0.004)
    fine_phases = (phases[j] + np.arange(-12, 13) / (48 * 12)) % 1.0
    fine = _comb(envelope, 60.0 / fine_bpms, fine_phases)
    i, j = np.unravel_index(np.argmax(fine), fine.shape)
    period = 60.0 / fine_bpms[i]
    return period, fine_phases[j] * period


def _best_grid(full: np.ndarray, envelope: np.ndarray, guess: float) -> tuple[float, float]:
    """Refine the first guess and the tempos it's easily confused with, and keep
    the one whose 16th-note grid the hits fit best. The first guess wins ties."""
    options = []
    for ratio in RATIOS:
        bpm = guess * ratio
        if 55 <= bpm <= 220:
            period, phase = _refine(envelope, bpm)
            options.append((_grid_quality(full, period, phase), ratio == 1.0, period, phase))
    top = max(quality for quality, *_ in options)
    for quality, is_guess, period, phase in options:
        if is_guess and quality >= top - 0.05:
            return period, phase
    _, _, period, phase = max(options, key=lambda option: option[0])
    return period, phase


def _grid_quality(envelope: np.ndarray, period: float, phase: float) -> float:
    """How much better than chance the hits fit the 16th-note grid (0 to 1)."""
    chance = min(1.0, 2 * TIGHT / (period / 4))
    if chance >= 1.0:
        return 0.0
    return (_grid_fit(envelope, period, phase) - chance) / (1.0 - chance)


def _low_flux(y: np.ndarray) -> np.ndarray:
    """How much new energy arrives between 30 and 150 Hz in each frame.

    Kicks and 808 hits show up here. Measuring the rise in plain magnitude (not
    in dB) means a loud hit counts for more than a quiet sound after silence.
    """
    spectrum = np.abs(librosa.stft(np.asarray(y, dtype=np.float32), n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    band = spectrum[(freqs >= 30.0) & (freqs <= 150.0)]
    return np.maximum(0.0, np.diff(band, axis=1, prepend=band[:, :1])).sum(axis=0)


def _around(envelope: np.ndarray, times: np.ndarray, reach: int = 3) -> np.ndarray:
    """The strongest value of `envelope` within `reach` frames of each time."""
    out = np.zeros(len(times))
    for i, frame in enumerate(np.round(np.asarray(times) * FPS).astype(int)):
        lo, hi = max(0, frame - reach), min(len(envelope), frame + reach + 1)
        if hi > lo:
            out[i] = envelope[lo:hi].max()
    return out


def _chord_change(y: np.ndarray, beats: np.ndarray, period: float, span: int = 4) -> np.ndarray:
    """How much the harmony changes at each beat, comparing the `span` beats
    before it with the `span` beats from it (0 = the same chords)."""
    chroma = librosa.feature.chroma_cqt(y=np.asarray(y, dtype=np.float32), sr=SR, hop_length=512)
    fps = SR / 512
    per_beat = np.zeros((12, len(beats)))
    for k, t in enumerate(beats):
        lo, hi = int(max(t, 0) * fps), int((t + period) * fps)
        if hi > lo and lo < chroma.shape[1]:
            per_beat[:, k] = chroma[:, lo:hi].mean(axis=1)
    change = np.zeros(len(beats))
    for k in range(span, len(beats) - span + 1):
        before = per_beat[:, k - span:k].mean(axis=1)
        after = per_beat[:, k:k + span].mean(axis=1)
        norms = np.linalg.norm(before) * np.linalg.norm(after)
        if norms > 0:
            change[k] = 1.0 - float(before @ after) / norms
    return change


def _bar_one(period, phase, duration, kick, bass_notes, harmony) -> tuple[float, float]:
    """Pick which of the first four beats is beat 1. Returns (time, confidence).

    Each beat collects evidence: a kick or 808 hit on it, a bass note starting on
    it (long notes count for more, up to two beats' worth) and a chord change at
    it. Whichever of the four positions in the bar collects the most is beat 1.
    """
    beats = phase + period * np.arange(int((duration - phase) / period) + 1)
    if len(beats) < 8:
        return float(beats[0]), 0.0
    hints = [_around(kick, beats)]
    if bass_notes:
        starts = np.array([s for s, _ in bass_notes])
        weights = np.minimum(np.array([length for _, length in bass_notes]) / period, 2.0)
        hints.append(np.array([weights[np.abs(starts - t) < 0.04].sum() for t in beats]))
    if harmony is not None:
        hints.append(_chord_change(harmony, beats, period))
    evidence = np.zeros(len(beats))
    for values in hints:
        if values.mean() > 0:
            evidence += values / values.mean()
    scores = np.array([evidence[b::4].mean() for b in range(4)])
    best = int(np.argmax(scores))
    ranked = np.sort(scores)[::-1]
    confidence = float((ranked[0] - ranked[1]) / ranked[0]) if ranked[0] > 0 else 0.0
    return float(beats[best]), confidence


def _grid_fit(envelope: np.ndarray, period: float, phase: float) -> float:
    """Share of the stronger hits that sit within 15 ms of the 16th-note grid."""
    peaks = librosa.util.peak_pick(
        envelope, pre_max=3, post_max=3, pre_avg=10, post_avg=10,
        delta=0.5 * float(np.std(envelope)), wait=3,
    )
    if len(peaks) < 8:
        return 0.0
    strong = peaks[envelope[peaks] >= np.median(envelope[peaks])]
    sixteenth = period / 4
    offset = ((strong / FPS - phase) / sixteenth) % 1.0
    distance = np.minimum(offset, 1.0 - offset) * sixteenth
    return float(np.mean(distance <= TIGHT))

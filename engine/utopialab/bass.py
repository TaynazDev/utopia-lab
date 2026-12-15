"""The 808 and bass line.

Reads the notes from the bass stem and turns them into something you can play:
where each note starts, how long it's held, and where it slides to.

How it works:

1. pYIN (from librosa) follows the pitch frame by frame, and YIN sharpens it to
   a fraction of a semitone.
2. utopia.lab's own note finder turns that into notes. Silence or a sharp jump in
   loudness starts a new note. Inside a note, the pitch settles on "plateaus". The
   first plateau is the note. A later plateau at a new pitch is either a slide
   (the pitch moved there gradually) or a new note played straight after (it
   jumped there).
3. Jumps of exactly an octave that last a moment are pitch-tracking slips, not
   slides, so they're ignored.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import librosa
import numpy as np
from scipy.ndimage import maximum_filter1d

from . import music

SR = 11025
HOP = 128  # 11.6 ms per frame
FRAME = 1024  # long enough to hold two cycles of a 27.5 Hz note
FMIN = 27.5  # A0, the bottom of a piano
FMAX = 440.0  # A4: anything higher is a lead, not bass
QUIET_DB = -30.0  # quieter than this, compared with the loudest part, is silence
HOLD = int(0.040 * SR)  # loudness is the peak over 40 ms, longer than one cycle of the lowest note
ATTACK = 0.07  # the smallest spectral jump (vs the biggest in the track) that might be an attack
CLEAR_ATTACK = 0.3  # a jump this big is an attack whatever the pitch does
BREAK = 0.6  # on an unchanged pitch, a new strike restarts the wave: cycles either side match less than this
LOUDER_DB = 1.5  # ...as is any attack where the level jumps by this much
ATTACK_LAG = 0.011  # seconds the attack detector runs late (measured on the example track)
SETTLE = 0.06  # seconds after an attack before the pitch is measured exactly
ATTACK_DROP = 0.09  # seconds an 808's pitch can take to drop into place
ENVELOPE = 0.35  # seconds a slow 808 pitch envelope can take to fall into the note
FALLING = 3.0  # semitones per second: a step falling faster than this is still dropping
EARLY = 5  # frames (58 ms): attacks closer together than this are one attack
SKIP = 3  # frames ignored at the start of a note, where an 808's pitch drops into place
PLATEAU = 4  # frames (46 ms) the pitch must hold to count as a note
TOLERANCE = 0.35  # semitones of wobble allowed on a plateau
ABRUPT = 3  # frames: a pitch change quicker than this is a new note, not a slide
SLIP = 9  # frames (100 ms): an octave jump shorter than this that comes back is a tracking slip
MIN_NOTE = 0.06  # seconds

# The pitch tracker's window smears a slide: it seems to start early and finish
# late. These undo that (measured on the example track's 80 ms slides).
GLIDE_EARLY = 0.015
GLIDE_LATE = 0.005


@dataclass
class Glide:
    start: float  # when the pitch starts to move, in seconds
    end: float  # when it arrives
    pitch: int  # the MIDI note it slides to

    @property
    def time(self) -> float:
        return self.end - self.start


@dataclass
class BassNote:
    start: float
    end: float
    pitch: int  # MIDI note number
    cents: float | None  # how far the note sits from the exact pitch (None: too short to tell)
    velocity: int  # 1 to 127
    glides: list[Glide] = field(default_factory=list)
    # The 808's pitch envelope: how many semitones above the note the hit starts,
    # and how long it takes to fall into place. None when it starts on the note.
    drop: tuple[float, float] | None = None

    @property
    def length(self) -> float:
        return self.end - self.start

    def pieces(self, overlap: bool = False):
        """(start, end, pitch) for each pitch the note passes through.

        With `overlap`, each piece runs on until its slide arrives, so the pieces
        overlap the way slide notes do in a piano roll.
        """
        bounds = [self.start] + [g.start for g in self.glides] + [self.end]
        pitches = [self.pitch] + [g.pitch for g in self.glides]
        for i, pitch in enumerate(pitches):
            end = bounds[i + 1]
            if overlap and i < len(self.glides):
                end = max(self.glides[i].end, end + 0.01)
            yield bounds[i], end, pitch


def trace(y: np.ndarray, sr: int, fmax: float = FMAX, f0=None) -> list[BassNote]:
    """Find the notes in a mono bass signal, up to `fmax` Hz.

    `f0` is an optional (Hz per frame, seconds per frame) pitch track from another
    tracker (nets/rmvpe.py for vocals), used in place of pYIN and YIN; 0 is no pitch."""
    y = np.asarray(y, dtype=np.float32)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    if len(y) < FRAME:
        return []
    centred = _hold(y)
    loudest = float(np.percentile(centred, 99.5))
    if loudest < 1e-4:
        return []
    level = 20 * np.log10(np.maximum(centred, 1e-9) / loudest)

    if f0 is not None:
        f0, voiced, fine = _resampled(f0, len(level), fmax)
    else:
        with warnings.catch_warnings():
            # librosa's trackers cast NaN to an index on frames with nothing to
            # track, and warn. Those frames come back unvoiced, which is right.
            warnings.simplefilter("ignore", RuntimeWarning)
            f0, voiced, _ = librosa.pyin(
                y, fmin=FMIN, fmax=fmax, sr=SR, frame_length=FRAME, hop_length=HOP, resolution=0.1
            )
            fine = librosa.yin(y, fmin=FMIN, fmax=fmax, sr=SR, frame_length=FRAME, hop_length=HOP)
    n = min(len(f0), len(level))
    pitch = np.full(n, np.nan)
    ok = voiced[:n] & np.isfinite(f0[:n])
    coarse = librosa.hz_to_midi(f0[:n][ok])
    precise = librosa.hz_to_midi(fine[:n][ok])
    pitch[ok] = np.where(np.abs(precise - coarse) < 0.5, precise, coarse)

    flux = _flux(y)
    onsets = _onsets(y, flux, level[:n], pitch)
    notes: list[BassNote] = []
    for start, end, cut in _segments(level[:n] > QUIET_DB, onsets):
        begins = _start_time(start, onsets)
        ends = _frame_time(end - 0.5) if cut else _frame_time(end) - HOLD / 2 / SR
        notes += _notes_in(y, start, end, begins, ends, pitch, level)
    # A pitch pinned at the top of the tracking range is the tracker giving up
    # on something that isn't a bass note (a lead leaking into the stem).
    ceiling = librosa.hz_to_midi(fmax) - 0.5
    return _tidy([n for n in notes if n.pitch < ceiling])


def _resampled(track, frames: int, fmax: float):
    """Another tracker's (Hz, seconds per frame) pitch at our frames, as pYIN's (f0, voiced, fine)."""
    hz, step = track
    at = np.clip(np.round(np.arange(frames) * HOP / SR / step).astype(int), 0, len(hz) - 1)
    f = np.asarray(hz, dtype=float)[at]
    voiced = (f >= FMIN) & (f <= fmax)
    f = np.where(voiced, f, np.nan)
    return f, voiced, np.where(voiced, f, FMIN)


def _hold(y: np.ndarray, causal: bool = False) -> np.ndarray:
    """Peak level over HOLD samples, read at each frame. Holding the peak for
    longer than one cycle keeps low notes from flickering on and off. Causal
    looks only backwards, so it jumps the moment a note is struck."""
    peak = maximum_filter1d(np.abs(y), size=HOLD, origin=(HOLD - 1) // 2 if causal else 0)
    frames = np.minimum(np.arange(1 + len(y) // HOP) * HOP, len(y) - 1)
    return peak[frames]


def _frame_time(frame: float) -> float:
    return frame * HOP / SR


def _flux(y: np.ndarray) -> np.ndarray:
    """Short-window spectral flux, scaled so the biggest jump in the track is 1."""
    flux = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP, n_fft=256, n_mels=32, fmax=SR / 2)
    return flux / flux.max() if flux.max() > 0 else flux


def _onsets(y: np.ndarray, flux: np.ndarray, level: np.ndarray, pitch: np.ndarray) -> list[int]:
    """Frames where a new note is struck.

    A short-window spectral flux catches an 808's attack even when it follows
    the last note with no gap. It also twitches during slides and at bits of
    hi-hat that leak into the bass stem, so weaker jumps only count when the
    sound backs them up: the same pitch struck again (the waveform restarts),
    or a jump straight to a new pitch rather than a slide through the ones between.
    """
    if flux.max() <= 0:
        return []
    peaks = librosa.util.peak_pick(flux, pre_max=2, post_max=2, pre_avg=8, post_avg=2, delta=ATTACK, wait=EARLY)
    loud = 20 * np.log10(np.maximum(_hold(y, causal=True), 1e-9))
    kept = []
    for p in (int(p) for p in peaks):
        if p >= len(level) or level[p] <= QUIET_DB:
            continue
        rise = loud[min(p + 1, len(loud) - 1)] - loud[max(p - 3, 0)]
        if flux[p] >= CLEAR_ATTACK or rise >= LOUDER_DB or _struck(y, pitch, p):
            kept.append(p)
    return kept


def _struck(y: np.ndarray, pitch: np.ndarray, p: int) -> bool:
    """Does the sound around frame p back up a weak attack?"""
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        before = np.nanmedian(pitch[max(p - 8, 0):max(p - 3, 1)])
        after = np.nanmedian(pitch[p + 3:p + 8])
    if not np.isfinite(before):
        return True  # coming out of silence: trust it
    # Compare whole cycles of the lower note: a short window can't see a slow wave restart.
    lower = min(before, after) if np.isfinite(after) else before
    restarts = _continuity(y, _attack_time(p), music.hz(lower)) < BREAK
    if not np.isfinite(after) or abs(after - before) < 0.5:
        return restarts
    lo, hi = sorted((before, after))
    middle = pitch[max(p - 4, 0):p + 5]
    between = np.sum((middle > lo + 0.5) & (middle < hi - 0.5))
    return restarts and between < 3  # a jump to the new pitch, not a slide


def _continuity(y: np.ndarray, t: float, hz: float) -> float:
    """How smoothly the wave carries on through time t: the lowest similarity
    between one cycle and the next within 15 ms of t (1 = it carries straight on)."""
    period = max(2, int(round(SR / hz)))
    lowest = 1.0
    for s in range(int((t - 0.015) * SR), int((t + 0.015) * SR), max(1, period // 8)):
        if s - period < 0 or s + period > len(y):
            continue
        a, b = y[s - period:s], y[s:s + period]
        size = float(np.sqrt(np.dot(a, a) * np.dot(b, b)))
        if size > 0:
            lowest = min(lowest, float(np.dot(a, b)) / size)
    return lowest


def _similarity(a: np.ndarray, b: np.ndarray) -> float:
    size = float(np.sqrt(np.dot(a, a) * np.dot(b, b)))
    return float(np.dot(a, b)) / size if size > 0 else 0.0


def _change_time(y: np.ndarray, t0: float, t1: float, before: float, after: float) -> float:
    """Where between t0 and t1 the wave stops repeating at the old pitch and starts
    repeating at the new one (pitches in Hz)."""
    p1, p2 = max(2, int(round(SR / before))), max(2, int(round(SR / after)))
    best, when = -3.0, (t0 + t1) / 2
    for s in range(max(2 * p1, int(t0 * SR)), min(len(y) - 2 * p2, int(t1 * SR)), max(1, min(p1, p2) // 4)):
        score = (_similarity(y[s - 2 * p1:s - p1], y[s - p1:s])
                 + _similarity(y[s:s + p2], y[s + p2:s + 2 * p2]))
        if score > best:
            best, when = score, s / SR
    return when


def _segments(active: np.ndarray, onsets: list[int]):
    """Split the sounding frames into (start, end, cut) runs. A run ends at
    silence, or is cut short by the attack of the next note."""
    attacks = set(onsets)
    start = struck = None
    for t, sounding in enumerate(active):
        if not sounding:
            if start is not None:
                yield start, t, False
            start = struck = None
            continue
        if start is None:
            start = t
        if t in attacks:
            if t - (start if struck is None else struck) >= EARLY:
                yield start, t, True
                start = t
            struck = t
    if start is not None:
        yield start, len(active), False


def _attack_time(onset: int) -> float:
    return _frame_time(onset) - ATTACK_LAG


def _start_time(start: int, onsets: list[int]) -> float:
    """When a run's note begins: at its attack if it has one, else where it
    gets loud enough (allowing for the centred hold reaching 20 ms early)."""
    for onset in onsets:
        if start - 2 <= onset <= start + EARLY:
            return _attack_time(onset)
    return _frame_time(start) + HOLD / 2 / SR


def _slope(contour: np.ndarray) -> float:
    """How fast the pitch moves, in semitones per second (straight-line fit)."""
    ok = np.isfinite(contour)
    if ok.sum() < 3:
        return 0.0
    frames = np.arange(len(contour))[ok]
    return float(np.polyfit(frames * HOP / SR, contour[ok], 1)[0])


def _plateaus(contour: np.ndarray) -> list[list]:
    """Runs where the pitch holds steady: [first frame, end frame, pitch]."""
    found: list[list] = []
    n, i = len(contour), 0
    while i < n:
        if not np.isfinite(contour[i]):
            i += 1
            continue
        total, count, j = contour[i], 1, i + 1
        while j < n and np.isfinite(contour[j]) and abs(contour[j] - total / count) <= TOLERANCE:
            total += contour[j]
            count += 1
            j += 1
        if j - i >= PLATEAU:
            found.append([i, j, float(np.median(contour[i:j]))])
            i = j
        else:
            i += 1
    merged: list[list] = []
    for plateau in found:
        if merged and abs(plateau[2] - merged[-1][2]) < 0.5 and plateau[0] - merged[-1][1] <= 3:
            last = merged[-1]
            frames = (last[1] - last[0]) + (plateau[1] - plateau[0])
            last[2] = (last[2] * (last[1] - last[0]) + plateau[2] * (plateau[1] - plateau[0])) / frames
            last[1] = plateau[1]
        else:
            merged.append(plateau)
    return merged


def _exact_pitch(y: np.ndarray, start: float, end: float, guess: float, cycles: int = 3) -> float | None:
    """The pitch over [start, end) to about a cent, from the period of the
    waveform. None when there are fewer than `cycles` cycles to measure, or the
    result strays a semitone from `guess`.

    The period is the peak of the normalised square difference function (as in
    McLeod and Wyvill's pitch method): each lag's correlation is divided by the
    energy of the two stretches it compares. Plain autocorrelation drifts by up
    to ten cents when a short window holds a fractional number of cycles."""
    period = SR / music.hz(guess)
    lo, hi = int(start * SR), min(len(y), int(min(end, start + 0.4) * SR))
    if hi - lo < cycles * period:
        return None
    segment = y[lo:hi].astype(np.float64)
    n = len(segment)
    spectrum = np.fft.rfft(segment, 2 * n)
    shortest, longest = int(period * 0.92), int(period * 1.08) + 2
    corr = np.fft.irfft(spectrum * np.conj(spectrum))[: longest + 2]
    energy = np.concatenate([[0.0], np.cumsum(segment * segment)])
    lags = np.arange(len(corr))
    corr = 2 * corr / np.maximum(energy[n - lags] + energy[n] - energy[lags], 1e-12)
    k = shortest + int(np.argmax(corr[shortest:longest]))
    left, mid, right = corr[k - 1], corr[k], corr[k + 1]
    bend = left - 2 * mid + right
    exact = k + (0.5 * (left - right) / bend if bend < 0 else 0.0)
    value = float(librosa.hz_to_midi(SR / exact))
    return value if abs(value - guess) < 1.0 else None


def _notes_in(y, start, end, begins, ends, pitch, level) -> list[BassNote]:
    """Turn one sounding run into one or more notes, with their slides."""
    first = start + SKIP if end - start > SKIP + PLATEAU else start
    contour = pitch[first:end]
    plateaus = _plateaus(contour)
    if not plateaus:
        voiced = contour[np.isfinite(contour)]
        if len(voiced) < PLATEAU:
            return []
        plateaus = [[0, len(contour), float(np.median(voiced))]]
    # An 808's pitch drops into place after each hit. A quick drop leaves a short
    # plateau just above the note. A slow pitch envelope, common on distorted
    # 808s, leaves a staircase of steps that keep falling and never hold still.
    # Neither is a note. (A note that holds, then slides down, is kept.)
    while len(plateaus) > 1:
        top, below = plateaus[0], plateaus[1]
        step = top[2] - below[2]
        done_by = _frame_time(first + top[1]) - begins
        quick = done_by < ATTACK_DROP and 0.4 < step < 2.6
        # An envelope falls in small steps with no gap between them; a slide
        # leaves its note in one move of several semitones.
        falling = (done_by < ENVELOPE and 0.2 < step < 2.0 and below[0] - top[1] <= 2
                   and _slope(contour[top[0]:top[1]]) < -FALLING)
        if not (quick or falling):
            break
        plateaus = plateaus[1:]
    landing = _frame_time(first + plateaus[0][0])
    opening = pitch[start:first + plateaus[0][0]]
    opening = opening[np.isfinite(opening) & (opening < plateaus[0][2] + 12.5)]
    drop = None
    if len(opening) >= 2 and landing - begins < ENVELOPE:
        height = float(np.percentile(opening, 90)) - plateaus[0][2]
        if height >= 1.0:
            drop = (round(height, 1), round(landing - begins, 3))

    def velocity(a: int, b: int) -> int:
        peak = float(np.max(level[a:max(b, a + 1)]))
        return int(np.clip(round(40 + (peak - QUIET_DB) / -QUIET_DB * 87), 1, 127))

    def make(t0: float, plateau: list, frame: int) -> BassNote:
        # Measure where the pitch has settled: after the attack, and clear of
        # the analysis window that reaches into whatever comes next.
        settled = max(t0 + SETTLE, _frame_time(first + plateau[0]))
        until = _frame_time(first + plateau[1]) - 0.03
        exact = _exact_pitch(y, settled, until, plateau[2])
        if exact is not None:
            nearest = int(round(exact))
            return BassNote(t0, ends, nearest, round((exact - nearest) * 100, 1), velocity(frame, end))
        # A short note: measure what there is, and leave the cents blank.
        rough = _exact_pitch(y, t0 + 0.035, min(until + 0.025, ends - 0.005), plateau[2], cycles=2)
        if rough is None:
            # Too short to measure: what's left of the attack's pitch drop pulls
            # the middle of the curve sharp, so read the lower part instead.
            rough = float(np.nanpercentile(contour[plateau[0]:plateau[1]], 20))
        nearest = int(round(rough))
        cents = None
        return BassNote(t0, ends, nearest, cents, velocity(frame, end))

    notes = [make(begins, plateaus[0], start)]
    notes[0].drop = drop
    value, last_end = plateaus[0][2], plateaus[0][1]
    for i, plateau in enumerate(plateaus[1:], start=1):
        a, b, here = plateau
        if round(here) == round(value):
            last_end = b
            continue
        gap = a - last_end
        returns = i + 1 < len(plateaus) and abs(plateaus[i + 1][2] - value) < 0.5
        if abs(abs(here - value) - 12) < 0.5 and gap <= 2 and returns and b - a < SLIP:
            continue  # a moment an octave off that comes straight back: a tracking slip
        left, arrived = _frame_time(first + last_end), _frame_time(first + a)
        if gap <= ABRUPT or abs(here - value) > 12.5:  # quick, or wider than an 808 slides
            # A new note with no attack found: start it where the wave changes
            # from one pitch to the other (the tracker smears the change itself).
            split = _change_time(y, left - 0.05, arrived + 0.02, music.hz(value), music.hz(here))
            notes[-1].end = split
            notes.append(make(split, plateau, first + a))
        else:
            start_at = left + GLIDE_EARLY
            notes[-1].glides.append(Glide(start_at, max(start_at + 0.01, arrived - GLIDE_LATE), int(round(here))))
        value, last_end = here, b
    for note in notes:
        note.end = min(note.end, ends)
    return notes


def _tidy(notes: list[BassNote]) -> list[BassNote]:
    """Sort, stop each note where the next begins (one line at a time), and drop
    anything too short to be a note."""
    notes = sorted(notes, key=lambda n: n.start)
    for this, after in zip(notes, notes[1:]):
        if this.end > after.start:
            this.end = after.start
    kept = []
    for note in notes:
        note.glides = [g for g in note.glides if g.start < note.end]
        if note.length >= MIN_NOTE:
            kept.append(note)
    return kept


def pitch_class_weights(notes: list[BassNote]) -> np.ndarray:
    """How long the bass spends on each of the 12 pitch classes, in seconds."""
    weights = np.zeros(12)
    for note in notes:
        for start, end, pitch in note.pieces():
            weights[pitch % 12] += max(0.0, end - start)
    return weights


def how_to_play(notes: list[BassNote], period: float, key) -> list[str]:
    """Plain-language tips for playing the line back, from what was measured."""
    if not notes:
        return []
    tips = []
    flats = key.flats
    glides = [g for n in notes for g in n.glides]
    if glides:
        ms = int(round(float(np.median([g.time for g in glides])) * 1000 / 10) * 10)
        tips.append(
            f"It slides {len(glides)} time{'s' if len(glides) != 1 else ''}. Set your 808 to mono "
            f"with glide (portamento) on, at about {ms} ms. In 808.mid the slides are "
            "overlapping notes, which is what makes a mono synth or sampler glide."
        )
    held = float(np.median([n.length / period for n in notes]))
    if held >= 1.0:
        tips.append("The notes are long: let each one ring until the next note cuts it off.")
    elif held <= 0.5:
        tips.append("The notes are short and punchy: use a short decay, or trim the notes, "
                    "so each one stops before the next hit.")
    measured = [n.cents for n in notes if n.cents is not None]
    offset = float(np.median(measured)) if measured else 0.0
    if abs(offset) >= 20:
        tips.append(f"The 808 sits about {offset:+.0f} cents off standard tuning. Fine-tune your "
                    "sample by the same amount so it matches the track.")
    outside = sorted({p for n in notes for _, _, p in n.pieces() if not music.in_key(p, key.pc, key.mode)})
    if outside:
        names = ", ".join(music.note_name(p, flats) for p in outside)
        tips.append(f"Most notes are in {key.name}. These ones aren't: {names}.")
    else:
        tips.append(f"Every note is in {key.name}.")
    weights = pitch_class_weights(notes)
    home = int(np.argmax(weights))
    share = int(round(100 * weights[home] / weights.sum()))
    low = min(p for n in notes for _, _, p in n.pieces() if p % 12 == home)
    role = " (the home note of the key)" if home == key.pc else ""
    tips.append(f"It spends {share}% of the time on {music.note_name(low, flats)}{role}.")
    return tips

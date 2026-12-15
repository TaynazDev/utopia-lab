"""Chords and melody.

Notes come from Basic Pitch (Spotify's note transcriber, bundled in
vendor/basic_pitch) run on the melodic stem. Chords are read beat by beat from
those notes, with the 808 line as a strong hint for each chord's root, then
smoothed so a chord holds until the music really moves. The melody is the top
line of the notes.
"""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np

from . import music
from .vendor import basic_pitch

SR = basic_pitch.SR
QUALITIES = {"": (0, 4, 7), "m": (0, 3, 7)}  # major and minor triads
STAY = 0.88  # how strongly a chord tends to carry on to the next beat
BASS_WEIGHT = 1.5  # how much the 808's note counts towards the chord's root
MELODY_LOWEST = 60  # the melody is read from middle C up


@dataclass
class Note:
    start: float
    end: float
    pitch: int
    velocity: int


@dataclass
class Chord:
    start: float
    end: float
    root: int  # pitch class, 0 = C
    quality: str  # "" major, "m" minor

    def name(self, flats: bool) -> str:
        return music.note_name(self.root + 60, flats)[:-1] + self.quality

    def tones(self) -> list[int]:
        return [(self.root + step) % 12 for step in QUALITIES[self.quality]]


def transcribe(y: np.ndarray, sr: int) -> list[Note]:
    """Every note Basic Pitch hears in a mono signal."""
    y = np.asarray(y, dtype=np.float32)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    if len(y) < SR // 2 or float(np.max(np.abs(y))) < 1e-4:
        return []
    found = basic_pitch.notes(y, min_hz=40.0)
    return [Note(s, e, p, int(np.clip(round(30 + 97 * a), 1, 127))) for s, e, p, a in found if e > s]


def chords(notes: list[Note], bass_notes, grid, duration: float) -> list[Chord]:
    """The chord on each beat, smoothed, merged into chords that last."""
    beats = int(np.ceil(float(grid.beats(duration))))
    first = int(np.floor(float(grid.beats(0.0))))
    if beats - first < 1:
        return []
    edges = grid.time(np.arange(first, beats + 1))
    weights = np.zeros((len(edges) - 1, 12))
    for n in notes:
        _spread(weights, edges, n.start, n.end, n.pitch % 12, n.velocity / 127 * (1.3 if n.pitch < 60 else 1.0))
    total = weights.sum(axis=1)
    loud = total > 0.05 * (np.percentile(total, 90) if np.any(total) else 1)
    for b in bass_notes:
        for s, e, pitch in b.pieces():
            _spread(weights, edges, s, e, pitch % 12, BASS_WEIGHT * float(np.max(total) or 1) / 4)

    templates, labels = [], []
    for root in range(12):
        for quality, steps in QUALITIES.items():
            t = np.zeros(12)
            for k, step in enumerate(steps):
                t[(root + step) % 12] = 1.0 if k == 0 else 0.8
            templates.append(t / np.linalg.norm(t))
            labels.append((root, quality))
    templates = np.array(templates)
    norm = np.linalg.norm(weights, axis=1, keepdims=True)
    fit = (weights / np.maximum(norm, 1e-9)) @ templates.T  # cosine, 0 to 1
    states = _viterbi(np.log(np.clip(fit, 1e-3, None)) * 6, STAY)

    out: list[Chord] = []
    for i, state in enumerate(states):
        if not loud[i]:
            continue
        root, quality = labels[state]
        if out and out[-1].root == root and out[-1].quality == quality and abs(out[-1].end - edges[i]) < 1e-6:
            out[-1].end = float(edges[i + 1])
        else:
            out.append(Chord(float(edges[i]), float(edges[i + 1]), root, quality))
    return out


def _spread(weights, edges, start, end, pc, amount):
    lo = max(0, int(np.searchsorted(edges, start, side="right")) - 1)
    hi = min(len(edges) - 1, int(np.searchsorted(edges, end, side="left")))
    for i in range(lo, hi):
        overlap = min(end, edges[i + 1]) - max(start, edges[i])
        if overlap > 0:
            weights[i, pc] += amount * overlap / (edges[i + 1] - edges[i])


def _viterbi(log_fit: np.ndarray, stay: float) -> list[int]:
    n, k = log_fit.shape
    move = np.log((1 - stay) / (k - 1))
    keep = np.log(stay)
    score = log_fit[0].copy()
    back = np.zeros((n, k), dtype=int)
    for i in range(1, n):
        best_other = int(np.argmax(score))
        stay_score = score + keep
        move_score = score[best_other] + move
        back[i] = np.where(stay_score >= move_score, np.arange(k), best_other)
        score = np.maximum(stay_score, move_score) + log_fit[i]
    path = [int(np.argmax(score))]
    for i in range(n - 1, 0, -1):
        path.append(int(back[i, path[-1]]))
    return path[::-1]


def roman(chord: Chord, key_pc: int, key_mode: str) -> str:
    """The chord's numeral in the key: i, iv, VI, V, ♭II and so on."""
    degree = (chord.root - key_pc) % 12
    # Out-of-key roots are named from the key's own scale: in a minor key the 7th is
    # already flat, so the note a semitone below the home note is ♯VII, not VII.
    numeral = {"major": ("I", "♭II", "II", "♭III", "III", "IV", "♭V", "V", "♭VI", "VI", "♭VII", "VII"),
               "minor": ("I", "♭II", "II", "III", "♯III", "IV", "♭V", "V", "VI", "♯VI", "VII", "♯VII")
               }[key_mode][degree]
    return numeral.lower() if chord.quality == "m" else numeral


def by_bar(chord_list: list[Chord], grid, bars: int) -> list[tuple[int, list[Chord]]]:
    """The chords in each bar (a bar can hold more than one)."""
    out = []
    for bar in range(1, bars + 1):
        lo, hi = grid.time((bar - 1) * 4), grid.time(bar * 4)
        inside = [c for c in chord_list if c.end > lo + 0.05 and c.start < hi - 0.05]
        out.append((bar, inside))
    return out


def loop_length(bar_chords: list[tuple[int, list[Chord]]]) -> int | None:
    """How many bars the progression takes to repeat (1, 2, 4 or 8), if it does."""
    names = [tuple((c.root, c.quality) for c in chords) for _, chords in bar_chords if chords]
    if len(names) < 4:
        return None
    for size in (1, 2, 4, 8):
        if len(names) < 2 * size:
            break
        matches = sum(names[i] == names[i + size] for i in range(len(names) - size))
        if matches >= 0.8 * (len(names) - size):
            return size
    return None


def stacked(notes: list[Note], step: float = 0.05) -> float:
    """How much of the time three or more notes sound together (0 to 1), counting
    only the moments when something plays. Pads and chord parts sit above 0.8;
    tracks built from single-note lines well under 0.5, so their "chords" are
    only the harmony the lines outline."""
    if not notes:
        return 0.0
    times = np.arange(0.0, max(n.end for n in notes), step)
    count = np.zeros(len(times))
    for n in notes:
        count[(times >= n.start) & (times < n.end)] += 1
    sounding = count[count > 0]
    return float(np.mean(sounding >= 3)) if len(sounding) else 0.0


# Semitones above a note where its loudest overtones sit: the octave, octave
# and a fifth, two octaves, and so on. A note reader hears these as notes of their own.
OVERTONES = (12, 19, 24, 28, 31, 34, 36)
# Share of what Basic Pitch hears that a lead line must explain to be the part, counted
# strictly: an overtone sits inside one of the line's notes. Measured: leads 0.93-0.96,
# plucks 0.66-0.72, ETHANOL's distorted lead 0.56; supersaw chords 0.42-0.48 (the
# distorted one is the close call), pads and piano 0.18-0.32, chords under a melody
# 0.20 with the 808 counted (loosely, chord tones that happen to sit on overtones
# made that 0.83).
SINGLE_LINE = 0.52


def explained(played: list[Note], lines: list[Note], slack: float = 0.08) -> list[bool]:
    """For each note Basic Pitch heard, whether it's really one of `lines` (or one
    of its overtones) sounding at the same time."""
    out = []
    for n in played:
        out.append(any(m.start - slack <= n.start < m.end and (n.pitch - m.pitch == 0 or n.pitch - m.pitch in OVERTONES)
                       for m in lines))
    return out


def single_line_share(played: list[Note], line: list[Note], slack: float = 0.08) -> float:
    """How much of what Basic Pitch heard (weighted by length) the lead line explains:
    notes inside one of its notes, at its pitch or an overtone. (Distortion breaks a
    held note into pieces, so a piece may start late, but none outlasts its note.)"""
    if not played:
        return 1.0 if line else 0.0
    weights = np.array([n.end - n.start for n in played])
    owned = [any(m.start - slack <= n.start and n.end <= m.end + 2 * slack
                 and (n.pitch == m.pitch or n.pitch - m.pitch in OVERTONES) for m in line)
             for n in played]
    return float(np.sum(weights * np.array(owned)) / max(1e-9, weights.sum()))


def melody(notes: list[Note]) -> list[Note]:
    """The top line: at any moment, the highest note from middle C up."""
    high = sorted((n for n in notes if n.pitch >= MELODY_LOWEST), key=lambda n: (n.start, -n.pitch))
    starts = np.array([n.start for n in high])
    pitches = np.array([n.pitch for n in high])
    line: list[Note] = []
    for n in high:
        if np.any((np.abs(starts - n.start) <= 0.03) & (pitches > n.pitch)):
            continue  # a higher note starts with it: this one's part of a chord, not the tune
        if line and line[-1].end > n.start and line[-1].pitch - n.pitch > 9:
            continue  # far below the tune while it's still ringing: the accompaniment
        if line and line[-1].end > n.start:
            line[-1].end = n.start  # a new note cuts off the one still ringing
        line.append(Note(n.start, n.end, n.pitch, n.velocity))
    return [n for n in line if n.end - n.start > 0.05]


def chord_events(chord_list: list[Chord]) -> list[tuple[float, float, int, int]]:
    """Block chords for MIDI: the root around C3 with the rest of the triad above it."""
    events = []
    for c in chord_list:
        base = 48 + c.root
        for step in QUALITIES[c.quality]:
            events.append((c.start, c.end, base + step, 80))
    return events

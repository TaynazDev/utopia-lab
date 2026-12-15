"""The lead line: a synth (or any one-note-at-a-time part) read by its pitch.

Basic Pitch hears every overtone of a bright or distorted synth as a note of
its own, so a single saw lead comes out as stacks of octaves and fifths.
Distortion adds overtones, but it doesn't change how often the wave repeats.
So for a part that plays one note at a time, we follow that repeat rate
instead: the same pitch tracker and note finder as the 808 (bass.py), allowed
to go higher, with each slide counted as a note of its own.

On test songs built like ETHANOL (a saw lead, clean in the intro and driven
hard in the drop, over a distorted 808 and drums), notes right, of 1.00:

    song          intro: Basic Pitch -> this    drop: Basic Pitch -> this
    1 (120 BPM)   0.70 -> 0.94                  0.80 -> 0.81
    2 (140 BPM)   0.87 -> 0.96                  0.60 -> 0.65
    3 (120 BPM)   0.69 -> 0.96                  0.79 -> 0.81

One pitch played twice in a row with no gap sounds like one held note under
hard distortion, and the pitch alone can't tell them apart. Basic Pitch hears
the new start, so when it hears one inside a held note and the sound dips
there, the note is split (split_repeats). On the separated synth stems of the
three songs, notes right / right with their length too: 0.87 / 0.80 without
the split, 0.89 / 0.85 with it; repeated notes missed: 11 of 14 -> 3.

pipeline.py uses it only when the line explains most of what Basic Pitch
hears (harmony.single_line_share); chords and piano parts stay with Basic Pitch.
"""

from __future__ import annotations

import numpy as np

from . import bass
from .harmony import Note

FMAX = 1500.0  # about F♯6
# Two notes in a row on one pitch stay two notes only if the sound dips at least
# this much between them. Detuned oscillators beat, and the beating changes the
# wave's shape; the 808 note finder reads that as a new hit, but on a held synth
# it isn't one.
DIP_DB = 4.0
REPEAT_AFTER = 0.2  # seconds into a held note before Basic Pitch's start counts as a repeat (earlier: it's late)


def line(y: np.ndarray, sr: int, f0=None) -> list[Note]:
    """The notes of a part that plays one note at a time. `f0`: see bass.trace."""
    y = np.asarray(y, dtype=np.float32)
    if sr != bass.SR:
        import librosa

        y = librosa.resample(y, orig_sr=sr, target_sr=bass.SR)
    if len(y) < bass.SR // 2 or float(np.max(np.abs(y))) < 1e-4:
        return []
    notes: list[Note] = []
    for n in bass.trace(y, bass.SR, fmax=FMAX, f0=f0):
        for start, end, pitch in n.pieces():
            if end - start < bass.MIN_NOTE:
                continue
            last = notes[-1] if notes else None
            if last and last.pitch == pitch and start - last.end < 0.03 and _dip(y, last, start) < DIP_DB:
                last.end = end  # the same note, held
            else:
                notes.append(Note(start, end, int(pitch), n.velocity))
    return notes


def voice(y: np.ndarray, sr: int) -> list[Note]:
    """The tune of a vocal stem: RMVPE's pitch (nets/rmvpe.py; it's trained on
    singing) through the same note finder. Our own pitch tracker if RMVPE isn't
    downloaded. On test vocal stems: notes right 0.81 with RMVPE, 0.74 without."""
    from .nets import rmvpe

    if not rmvpe.downloaded():
        return line(y, sr)
    return line(y, sr, f0=(rmvpe.pitch(y, sr), rmvpe.HOP / rmvpe.SR))


def split_repeats(y: np.ndarray, sr: int, notes: list[Note], played: list[Note]) -> list[Note]:
    """Split held notes where Basic Pitch (`played`) hears the same pitch start again
    and the sound dips there by DIP_DB."""
    if not notes or not played:
        return notes
    y = np.asarray(y, dtype=np.float32)
    if sr != bass.SR:
        import librosa

        y = librosa.resample(y, orig_sr=sr, target_sr=bass.SR)
    out: list[Note] = []
    for n in notes:
        start = n.start
        for at in sorted(p.start for p in played
                         if p.pitch == n.pitch and n.start + REPEAT_AFTER <= p.start < n.end - bass.MIN_NOTE):
            if at - start >= REPEAT_AFTER and _dip(y, Note(start, at, n.pitch, n.velocity), at) >= DIP_DB:
                out.append(Note(start, at - 0.01, n.pitch, n.velocity))
                start = at
        out.append(Note(start, n.end, n.pitch, n.velocity))
    return out


def _dip(y: np.ndarray, before: Note, at: float) -> float:
    """How many dB the sound drops around `at` compared with the held note before it."""
    hop = int(0.005 * bass.SR)

    def level(a: float, b: float) -> np.ndarray:
        part = y[int(a * bass.SR):int(b * bass.SR)]
        n = len(part) // hop
        if n == 0:
            return np.array([0.0])
        return np.sqrt(np.mean(part[:n * hop].reshape(n, hop) ** 2, axis=1))

    held = float(np.median(level(max(before.start, at - 0.15), at - 0.02)))
    low = float(level(at - 0.03, at + 0.01).min())
    return 20 * np.log10((held + 1e-9) / (low + 1e-9))

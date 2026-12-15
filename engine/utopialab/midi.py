"""Writing MIDI files laid out on the song's grid."""

from __future__ import annotations

import math
from pathlib import Path

import mido

TICKS = 480  # per beat
SYNTH_BASS = 38  # General MIDI programs, so a plain MIDI player plays something close
PAD = 89
LEAD = 80
DRUMS = 9  # General MIDI drum channel (the 10th)
# Snapping to the grid: the steps (in beats) a note may snap to. Straight and
# triplet steps both, so swung and triplet parts snap to their own grid.
NOTE_STEPS = (1 / 4, 1 / 3)  # 16th notes, 8th-note triplets
DRUM_STEPS = (1 / 8, 1 / 6)  # 32nd notes (hi-hat rolls), 16th-note triplets
SNAP_FIT = 0.8  # snap only songs whose hits sit this well on the grid (made to a click)


def write(path: Path, grid, parts: list[tuple[str, int | None, list]], earliest: float | None = None,
          snap: bool = False) -> int:
    """Write one track per part: (name, General MIDI program or None for drums,
    [(start s, end s, pitch, velocity)]).

    The file's bar 1 is the song's bar 1, so the notes sit on your DAW's grid
    when the project is at the song's tempo. If anything starts before bar 1,
    the file starts one bar earlier (or more).

    With `snap`, every note starts and ends on the nearest grid step (see
    NOTE_STEPS and DRUM_STEPS), the way a song made in a DAW was written.

    Returns the song bar that the file's first bar matches (1, or less with a pickup).
    """
    start = grid.origin
    first_bar = 1
    starts = [s for _, _, notes in parts for s, *_ in notes] + ([earliest] if earliest is not None else [])
    if starts and min(starts) < grid.origin - 0.01:
        early = math.ceil((grid.origin - min(starts)) / grid.bar_length)
        start -= early * grid.bar_length
        first_bar -= early

    def tick(t: float) -> int:
        return max(0, int(round((t - start) / grid.period * TICKS)))

    song = mido.MidiFile(type=1, ticks_per_beat=TICKS)
    tempo = mido.MidiTrack()
    tempo.append(mido.MetaMessage("track_name", name="utopia.lab", time=0))
    tempo.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(grid.bpm), time=0))
    tempo.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    tempo.append(mido.MetaMessage("end_of_track", time=0))
    song.tracks.append(tempo)

    for name, program, notes in parts:
        channel = DRUMS if program is None else 0
        events = []  # (tick, 0 for note off / 1 for note on, message)
        steps = DRUM_STEPS if program is None else NOTE_STEPS
        placed = _snapped(notes, tick, steps) if snap else [(tick(s), tick(e)) for s, e, *_ in notes]
        for (s, e, pitch, velocity), (on, off) in zip(notes, placed):
            off = max(on + 1, off)
            events.append((on, 1, mido.Message("note_on", note=int(pitch), velocity=int(velocity),
                                               channel=channel)))
            events.append((off, 0, mido.Message("note_off", note=int(pitch), velocity=0, channel=channel)))
        events.sort(key=lambda e: (e[0], e[1]))
        track = mido.MidiTrack()
        track.append(mido.MetaMessage("track_name", name=name, time=0))
        if program is not None:
            track.append(mido.Message("program_change", program=program, channel=channel, time=0))
        now = 0
        for at, _, message in events:
            track.append(message.copy(time=at - now))
            now = at
        track.append(mido.MetaMessage("end_of_track", time=0))
        song.tracks.append(track)
    song.save(str(path))
    return first_bar


def _snapped(notes, tick, steps) -> list[tuple[int, int]]:
    """(on, off) ticks for each note, moved to the nearest grid step.

    A note keeps at least one step of length, and notes that overlapped before
    (an 808 slide) still overlap after, so the glide is kept."""
    def nearest(t: int) -> tuple[int, int]:
        best = None
        for step in steps:
            size = step * TICKS
            at = int(round(round(t / size) * size))
            if best is None or abs(at - t) < abs(best[0] - t):
                best = (at, int(round(size)))
        return best

    out = []
    for s, e, *_ in notes:
        on, size = nearest(tick(s))
        off = max(on + size, nearest(tick(e))[0])
        out.append((on, off))
    for i, (s, e, *_) in enumerate(notes):
        for j, (s2, e2, *_) in enumerate(notes):
            # This note was still sounding when note j began: keep it so (a slide).
            if j != i and s < s2 < e and out[j][0] >= out[i][1]:
                out[i] = (out[i][0], out[j][0] + TICKS // 16)
    return out


def write_bass(notes, grid, path: Path, name: str = "808", earliest: float | None = None) -> int:
    """The 808 line. Slides are written as overlapping notes, which is what makes
    a mono synth or sampler glide."""
    return write(path, grid, [(name, SYNTH_BASS, bass_events(notes))], earliest)


def bass_events(notes) -> list[tuple[float, float, int, int]]:
    return [(s, e, pitch, note.velocity) for note in notes for s, e, pitch in note.pieces(overlap=True)]

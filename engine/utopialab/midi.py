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


def write(path: Path, grid, parts: list[tuple[str, int | None, list]], earliest: float | None = None) -> int:
    """Write one track per part: (name, General MIDI program or None for drums,
    [(start s, end s, pitch, velocity)]).

    The file's bar 1 is the song's bar 1, so the notes sit on your DAW's grid
    when the project is at the song's tempo. If anything starts before bar 1,
    the file starts one bar earlier (or more).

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
        for s, e, pitch, velocity in notes:
            on = tick(s)
            off = max(on + 1, tick(e))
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


def write_bass(notes, grid, path: Path, name: str = "808", earliest: float | None = None) -> int:
    """The 808 line. Slides are written as overlapping notes, which is what makes
    a mono synth or sampler glide."""
    return write(path, grid, [(name, SYNTH_BASS, bass_events(notes))], earliest)


def bass_events(notes) -> list[tuple[float, float, int, int]]:
    return [(s, e, pitch, note.velocity) for note in notes for s, e, pitch in note.pieces(overlap=True)]

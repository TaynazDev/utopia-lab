"""Rebuilding an analyzed track as a REAPER project.

The project opens at the song's tempo with the original track (muted, for
reference), the stems, one MIDI track per part and a region for each section,
all lined up so the song's bar 1 sits on a bar line. The MIDI is written into
the project itself, so nothing goes missing if the MIDI files move.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import mido

from .stems import LEAK

TICKS = 960  # REAPER's own ticks per beat

# What each stem is called in the project, and its colour.
STEMS = {
    "drums": "drums (stem)",
    "bass": "808 / bass (stem)",
    "other": "music (stem)",
    "vocals": "vocals (stem)",
}
MIDI_PARTS = {  # file: (track name, muted at first)
    "808.mid": ("808", False),
    "drums.mid": ("drums", False),
    "chords.mid": ("chords", False),
    "melody.mid": ("melody", False),
    # Every note found in the music stem: chords and melody together. Muted, so it
    # doesn't double them, but there to copy from.
    "keys.mid": ("all notes (music stem)", True),
}
COLOURS = {  # the app's palette: graphite, with the purple accent for the parts you play
    "original": (92, 94, 102),
    "stem": (120, 124, 136),
    "midi": (155, 109, 255),
    "folder": (60, 62, 70),
}


def project_name(data: dict) -> str:
    stem = Path(data["source"]["file"]).stem
    return f"{stem} (utopia.lab).RPP"


def build(data: dict, folder: Path, track: Path | None = None) -> str:
    """The .RPP text for an analysis saved in `folder`. `track` is the original
    audio file, if it can still be found."""
    tempo = data["tempo"]
    bpm = float(tempo["bpm"])
    beat = 60.0 / bpm
    beats_per_bar = int(tempo.get("beats_per_bar") or 4)
    bar = beat * beats_per_bar
    origin = float(tempo.get("bar_one") or 0.0)  # song time of bar 1
    duration = float(data["source"]["duration"])

    midi_bar = (data.get("bass") or {}).get("midi_starts_at_bar") or 1
    midi_start = origin + (midi_bar - 1) * bar  # song time of each MIDI file's tick 0
    earliest = min(0.0, midi_start)
    # Whole bars of lead-in, so nothing starts before the project does and the
    # song's bar 1 lands on a bar line.
    lead = max(0, math.ceil((origin - earliest) / bar - 1e-6))
    shift = lead * bar - origin

    def at(song_time: float) -> float:
        return max(0.0, song_time + shift)

    out = [
        '<REAPER_PROJECT 0.1 "7.0" 0',
        "  RIPPLE 0",
        "  AUTOXFADE 0",
        f"  TEMPO {_num(bpm)} {beats_per_bar} 4",
        f"  SAMPLERATE {int(data['source'].get('sample_rate') or 44100)} 0 0",
        # Number the bars so the song's bar 1 is called bar 1, even after a lead-in.
        f"  PROJOFFS 0 {-lead} 0",
        "  MASTER_VOLUME 1 0 -1 -1 1",
    ]

    regions = []
    for index, section in enumerate(data.get("arrangement") or [], start=1):
        first, last = section["bars"]
        start = at(origin + (first - 1) * bar)
        end = at(origin + last * bar)
        regions.append(f'  MARKER {index} {_num(start)} "{_text(section["name"])}" 1')
        regions.append(f'  MARKER {index} {_num(end)} "" 1')
    out += regions

    if track is not None and track.is_file():
        out += _audio_track("original (reference)", _path(track, folder), at(0.0), duration,
                            COLOURS["original"], muted=True)

    stems = data.get("stems") or {}
    files = stems.get("files") or {}
    share = stems.get("share") or {}
    stem_names = [name for name in STEMS if name in files and share.get(name, 1.0) >= LEAK
                  and (folder / files[name]).is_file()]
    if stem_names:
        out += _folder_start("stems", COLOURS["folder"])
        for i, name in enumerate(stem_names):
            out += _audio_track(STEMS[name], files[name], at(0.0), duration, COLOURS["stem"],
                                last=i == len(stem_names) - 1)

    parts = [(name, *MIDI_PARTS[name]) for name in MIDI_PARTS
             if name in (data.get("midi_files") or []) and (folder / name).is_file()]
    if parts:
        out += _folder_start("MIDI (add your own instruments)", COLOURS["folder"])
        for i, (file, label, muted) in enumerate(parts):
            out += _midi_track(label, folder / file, at(midi_start), bpm, beats_per_bar,
                               COLOURS["midi"], muted, last=i == len(parts) - 1)
    out.append(">")
    return "\n".join(out) + "\n"


def write(data: dict, folder: Path, track: Path | None = None) -> Path:
    path = folder / project_name(data)
    path.write_text(build(data, folder, track))
    return path


def _audio_track(name, file, position, length, colour, muted=False, last=None) -> list[str]:
    return [
        *_track_head(name, colour, muted, last),
        "    <ITEM",
        f"      POSITION {_num(position)}",
        f"      LENGTH {_num(length)}",
        "      LOOP 0",
        f'      NAME "{_text(Path(file).name)}"',
        "      <SOURCE WAVE" if str(file).lower().endswith(".wav") else _source_kind(file),
        f'        FILE "{_text(str(file))}"',
        "      >",
        "    >",
        "  >",
    ]


def _midi_track(name, file: Path, position, bpm, beats_per_bar, colour, muted, last) -> list[str]:
    events, end = _events(file)
    bar_ticks = TICKS * beats_per_bar
    end = max(bar_ticks, math.ceil(end / bar_ticks) * bar_ticks)  # a whole number of bars
    lines = [
        *_track_head(name, colour, muted, last),
        "    <ITEM",
        f"      POSITION {_num(position)}",
        f"      LENGTH {_num(end / TICKS * 60.0 / bpm)}",
        "      LOOP 0",
        f'      NAME "{_text(name)}"',
        "      <SOURCE MIDI",
        f"        HASDATA 1 {TICKS} QN",
    ]
    now = 0
    for tick, status, a, b in events:
        lines.append(f"        E {tick - now} {status:02x} {a:02x} {b:02x}")
        now = tick
    lines.append(f"        E {end - now} b0 7b 00")  # all notes off where the item ends
    lines += ["      >", "    >", "  >"]
    return lines


def _events(file: Path) -> tuple[list[tuple[int, int, int, int]], int]:
    """The notes of a MIDI file as (tick at REAPER's resolution, status, data1, data2),
    and the tick of the last one."""
    song = mido.MidiFile(str(file))
    scale = TICKS / song.ticks_per_beat
    found = []
    for track in song.tracks:
        now = 0
        for message in track:
            now += message.time
            if message.type in ("note_on", "note_off"):
                on = message.type == "note_on" and message.velocity > 0
                status = (0x90 if on else 0x80) | message.channel
                found.append((round(now * scale), 0 if not on else 1, status, message.note,
                              message.velocity if on else 0))
            elif message.type == "program_change":
                found.append((round(now * scale), -1, 0xC0 | message.channel, message.program, 0))
    found.sort(key=lambda e: (e[0], e[1]))  # note offs before note ons on the same tick
    events = [(tick, status, a, b) for tick, _, status, a, b in found]
    return events, (events[-1][0] if events else 0)


def _folder_start(name, colour) -> list[str]:
    return [*_track_head(name, colour, False, None, bus="1 1"), "  >"]


def _track_head(name, colour, muted, last, bus=None) -> list[str]:
    if bus is None:
        bus = "2 -1" if last else "0 0"  # the last track in a folder closes it
    r, g, b = colour
    return [
        "  <TRACK",
        f'    NAME "{_text(name)}"',
        f"    PEAKCOL {0x1000000 | r | (g << 8) | (b << 16)}",
        f"    MUTESOLO {1 if muted else 0} 0 0",
        f"    ISBUS {bus}",
        "    VOLPAN 1 0 -1 -1 1",
    ]


def _source_kind(file) -> str:
    ext = Path(str(file)).suffix.lower()
    return {".mp3": "      <SOURCE MP3", ".flac": "      <SOURCE FLAC", ".ogg": "      <SOURCE VORBIS"}.get(
        ext, "      <SOURCE WAVE")


def _path(track: Path, folder: Path) -> str:
    """The original track, relative to the project if it's nearby, else absolute."""
    track = track.resolve()
    try:
        relative = os.path.relpath(track, folder.resolve())
    except ValueError:
        return str(track)
    return relative if not relative.startswith(".." + os.sep + "..") else str(track)


def _num(x: float) -> str:
    return f"{x:.6f}".rstrip("0").rstrip(".") or "0"


def _text(s: str) -> str:
    return s.replace('"', "'").replace("\n", " ")

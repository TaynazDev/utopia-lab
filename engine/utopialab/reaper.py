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

from . import daw
from .stems import LEAK

TICKS = 960  # REAPER's own ticks per beat

# What each stem is called in the project, and its colour.
STEMS = {
    "drums": "drums (stem)",
    "bass": "808 / bass (stem)",
    "other": "synths (stem)",
    "guitar": "guitar (stem)",
    "piano": "piano (stem)",
    "vocals": "vocals (stem)",
}
DRUM_FOLDER = "drum pieces (muted: solo one to hear it)"
MIDI_PARTS = {  # file: (track name, muted at first, instrument, track volume)
    "808.mid": ("808", False, "808", 1.0),
    "drums.mid": ("drums", False, "drums", 1.0),
    # Stacked notes on one synth add up, so the chords sit lower.
    "chords.mid": ("chords", False, "synth", 0.2),
    "melody.mid": ("synth lead (synth stem)", False, "synth", 0.35),
    # Every note in the synth stem: lead and chords together. Muted, so it
    # doesn't double them, but there to copy from.
    "keys.mid": ("all synth notes (synth stem)", True, "synth", 0.2),
    # Parts with stems of their own, each read from its own stem.
    "guitar.mid": ("guitar (guitar stem)", False, "synth", 0.25),
    "piano.mid": ("piano (piano stem)", False, "synth", 0.25),
    "vocals.mid": ("vocal melody (vocal stem)", True, "synth", 0.3),
}
MIDI_FOLDER = "MIDI (starter instruments: swap in your own)"
EFFECTS = "utopia.lab"  # our instruments' folder in REAPER's Effects folder
# REAPER's own ReaSynth with its default settings, as REAPER 7 saves it.
REASYNTH = [
    '<VST "VSTi: ReaSynth (Cockos)" reasynth.vst.dylib 0 "" 1919251321<5653547265737972656173796E746800> ""',
    "  eXNlcu9e7f4AAAAAAgAAAAEAAAAAAAAAAgAAAAAAAABEAAAAAAAAAAAAEAA=",
    "  776t3g3wrd6mm8Q7F7fROgAAAAAAAAAAAAAAAM5NAD/pZ4g9AAAAAAAAAD8AAIA/AACAPwAAAD8AAAAAAAAAAAAAAAA=",
    "  AAAQAAAA",
    ">",
]
# Vital (VST2), as REAPER names it; its saved state is the preset's own JSON, so each
# MIDI part opens playing the Vital preset the analysis built for it (see _vital).
VITAL_ID = 1449751649            # "Vita"
VITAL_LINE = '<VST "VSTi: Vital (Vital Audio)" Vital.vst 0 "" 1449751649<56535456697461766974616C00000000> ""'
VITAL_PRESETS = {  # MIDI file: the Vital presets that can play it, best first (pipeline._presets' kinds)
    "808.mid": ("808",),
    "melody.mid": ("super synth", "supersaw lead", "lead", "pluck"),
    "chords.mid": ("supersaw", "pad", "held"),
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


def build(data: dict, folder: Path, track: Path | None = None, instruments: bool = True,
          vital: bool = False) -> str:
    """The .RPP text for an analysis saved in `folder`. `track` is the original
    audio file, if it can still be found. `vital` (Vital installed) puts the analysis's
    Vital presets on the 808, melody and chord tracks. `instruments` puts utopia.lab's
    808 and drum instruments on the tracks still without one (they must be installed in
    REAPER); the rest get REAPER's ReaSynth, so every part plays."""
    lay = daw.layout(data)
    bpm, beats_per_bar, bar, origin = lay.bpm, lay.beats_per_bar, lay.bar, lay.origin
    lead, midi_start, at = lay.lead, lay.midi_start, lay.at
    duration = float(data["source"]["duration"])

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

    pieces = [(name, file) for name, file in ((stems.get("drum_pieces") or {}).get("files") or {}).items()
              if (folder / file).is_file()]
    if pieces:
        # Muted at first: together they're the drum stem again, so they'd play the drums twice.
        out += _folder_start(DRUM_FOLDER, COLOURS["folder"])
        for i, (name, file) in enumerate(pieces):
            out += _audio_track(f"{name} (drum piece)", file, at(0.0), duration, COLOURS["stem"],
                                muted=True, last=i == len(pieces) - 1)

    parts = [(name, *MIDI_PARTS[name]) for name in MIDI_PARTS
             if name in (data.get("midi_files") or []) and (folder / name).is_file()]
    if parts:
        out += _folder_start(MIDI_FOLDER, COLOURS["folder"])
        for i, (file, label, muted, kind, volume) in enumerate(parts):
            preset = vital_preset(file, data, folder) if vital else None
            fx = _chain(_vital(preset)) if preset else _instrument(kind, data, instruments)
            out += _midi_track(label, folder / file, at(midi_start), bpm, beats_per_bar,
                               COLOURS["midi"], muted, last=i == len(parts) - 1, fx=fx, volume=volume)
    out.append(">")
    return "\n".join(out) + "\n"


def write(data: dict, folder: Path, track: Path | None = None) -> Path:
    path = folder / project_name(data)
    path.write_text(build(data, folder, track, instruments=install_effects() is not None,
                          vital=vital_installed()), encoding="utf-8")
    return path


def effects_folder() -> Path | None:
    """REAPER's Effects folder, where JS instruments live, if REAPER is set up here."""
    import os
    import sys

    if sys.platform == "darwin":
        home = Path.home() / "Library" / "Application Support" / "REAPER"
    elif sys.platform == "win32":
        home = Path(os.environ.get("APPDATA", "")) / "REAPER"
    else:
        home = Path.home() / ".config" / "REAPER"
    return home / "Effects" if home.is_dir() else None


def install_effects() -> Path | None:
    """Copy utopia.lab's instruments into REAPER's Effects folder (kept up to date
    each time). Returns where they went, or None if REAPER isn't set up here."""
    from importlib import resources

    effects = effects_folder()
    if effects is None:
        return None
    target = effects / EFFECTS
    target.mkdir(parents=True, exist_ok=True)
    for name in ("808.jsfx", "drums.jsfx"):
        text = resources.files("utopialab.reaper_fx").joinpath(name).read_text(encoding="utf-8")
        (target / name).write_text(text, encoding="utf-8")
    return target


def eight08_settings(data: dict) -> list[float]:
    """The utopia.lab 808's sliders from what the analysis measured: glide (ms),
    pitch drop (semitones), its time (ms), drive (%), fade (dB/s), volume (dB)."""
    from .sound import distortion_word

    c = (data.get("sound") or {}).get("808") or {}
    glide = c.get("glide_ms") or 55
    drop = c.get("pitch_drop") or {}
    use_drop = (drop.get("share") or 0) >= 0.3
    drive = {"clean (almost a pure sine)": 0, "warm (light saturation)": 20, "distorted": 50,
             "heavily distorted (fuzz or hard clipping)": 85}.get(distortion_word(c.get("harmonics_db")), 0)
    fade = -(c.get("fade_db_per_s") or -3)
    return [glide, drop.get("semitones", 0) if use_drop else 0, drop.get("ms", 60) if use_drop else 60,
            drive, max(0.0, min(60.0, fade)), -11]


def vital_installed() -> bool:
    """Vital's VST2 is where REAPER looks for it (macOS)."""
    return any((d / "Vital.vst").exists() for d in (Path("/Library/Audio/Plug-Ins/VST"),
                                                     Path.home() / "Library" / "Audio" / "Plug-Ins" / "VST"))


def vital_preset(midi_file: str, data: dict, folder: Path) -> Path | None:
    """The Vital preset the analysis built for this MIDI part, if there is one."""
    made = data.get("vital") or {}
    for kind in VITAL_PRESETS.get(midi_file, ()):
        name = made.get(kind)
        if name and (folder / "Vital" / name).is_file():
            return folder / "Vital" / name
    return None


def _vital(preset: Path) -> list[str]:
    """Vital with this preset loaded, as REAPER 7 saves it (copied from REAPER's own save):
    a header (the plugin's ID, REAPER's marker for a plugin that keeps its state as one
    block, no inputs, two outputs, the state's size, 1 for "a whole state"), the state
    (Vital keeps its patch as the preset's JSON, ending in a 0 byte) in lines of 210
    bytes, and the program name."""
    import base64
    import struct

    state = preset.read_bytes() + b"\0"
    header = (struct.pack("<II", VITAL_ID, 0xFEED5EEE) + struct.pack("<I", 0)
              + struct.pack("<I", 2) + struct.pack("<QQ", 1, 2)
              + struct.pack("<III", len(state), 1, 0x100000))
    lines = [VITAL_LINE, "  " + base64.b64encode(header).decode()]
    lines += ["  " + base64.b64encode(state[i:i + 210]).decode() for i in range(0, len(state), 210)]
    return lines + ["  " + base64.b64encode(b"\0Program 1\0\x10\0\0\0").decode(), ">"]


def _chain(block: list[str]) -> list[str]:
    return ["    <FXCHAIN", "      SHOW 0", "      LASTSEL 0", "      DOCKED 0", "      BYPASS 0 0 0",
            *[f"      {line}" for line in block], "      FLOATPOS 0 0 0 0", "      WAK 0 0", "    >"]


def _instrument(kind: str, data: dict, ours: bool) -> list[str]:
    """The instrument for a MIDI track, as REAPER's FX chain lines."""
    if kind == "808" and ours:
        block = _js("808.jsfx", eight08_settings(data))
    elif kind == "drums" and ours:
        block = _js("drums.jsfx", [0, -3, -9, -6, -8])
    else:
        block = REASYNTH
    return _chain(block)



def _js(name: str, sliders: list[float]) -> list[str]:
    values = [_num(float(v)) for v in sliders] + ["-"] * (64 - len(sliders))
    return [f'<JS {EFFECTS}/{name} ""', "  " + " ".join(values), ">"]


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


def _midi_track(name, file: Path, position, bpm, beats_per_bar, colour, muted, last,
                fx: list[str] | None = None, volume: float = 1.0) -> list[str]:
    events, end = _events(file)
    bar_ticks = TICKS * beats_per_bar
    end = max(bar_ticks, math.ceil(end / bar_ticks) * bar_ticks)  # a whole number of bars
    lines = [
        *_track_head(name, colour, muted, last, volume=volume),
        *(fx or []),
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


def _track_head(name, colour, muted, last, bus=None, volume: float = 1.0) -> list[str]:
    if bus is None:
        bus = "2 -1" if last else "0 0"  # the last track in a folder closes it
    r, g, b = colour
    return [
        "  <TRACK",
        f'    NAME "{_text(name)}"',
        f"    PEAKCOL {0x1000000 | r | (g << 8) | (b << 16)}",
        f"    MUTESOLO {1 if muted else 0} 0 0",
        f"    ISBUS {bus}",
        f"    VOLPAN {_num(volume)} 0 -1 -1 1",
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

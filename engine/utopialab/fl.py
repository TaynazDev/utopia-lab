"""Rebuilding an analyzed track in FL Studio: a folder to drag in.

FL Studio's project files are a closed format, so instead of a project this
writes a folder where everything starts at the same moment: drop each file at
the very start of the Playlist and it lines up. The audio is padded so the
song's bar 1 lands on a bar line, the MIDI is moved to match, and the drums are
split into one MIDI file per drum, because FL plays each drum sample on its own
channel. The analysis's Vital presets come along, one per part. A guide in the
folder walks through it.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import mido
import numpy as np

from . import audio, daw, drums
from .stems import LEAK

FOLDER = "FL Studio"
TICKS = 480
ROOT = 60  # C5 in FL Studio: a sample plays at its own pitch
STEMS = {"drums": "drums", "bass": "808 and bass", "other": "synths", "vocals": "vocals"}
PARTS = {  # MIDI file in the results: (name in the folder, what it is)
    "808.mid": ("808", "the 808 line"),
    "chords.mid": ("chords", "the chords"),
    "melody.mid": ("synth lead", "the synth's top line, from the synth stem"),
    "keys.mid": ("all synth notes", "every note in the synth stem (lead and chords together), to copy from"),
    "guitar.mid": ("guitar", "the guitar, from the guitar stem"),
    "piano.mid": ("piano", "the piano, from the piano stem"),
    "vocals.mid": ("vocal melody", "the tune the vocals sing, from the vocal stem"),
}
DRUMS = drums.KINDS  # one MIDI file per drum the song has, toms and cymbals too


def note_name(pitch: int) -> str:
    """A MIDI note as FL Studio names it: 60 is C5."""
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    return f"{names[pitch % 12]}{pitch // 12}"


def write(data: dict, folder: Path, track: Path | None = None) -> Path:
    """Write the FL Studio folder for an analysis saved in `folder`, and return it."""
    lay = daw.layout(data)
    out = folder / FOLDER
    if out.exists():
        shutil.rmtree(out)  # made by us last time; written fresh
    (out / "Audio").mkdir(parents=True)
    (out / "MIDI" / "Drums").mkdir(parents=True)

    audio_files = []
    if track is not None and track.is_file():
        try:
            original = audio.load(track)
        except audio.AudioError:
            original = None
        if original is not None:
            name = "0 original (reference).wav"
            _padded(original, lay.shift, out / "Audio" / name)
            audio_files.append((name, "the original track, to compare with"))
    stems = data.get("stems") or {}
    files, share = stems.get("files") or {}, stems.get("share") or {}
    number = 1
    for stem, label in STEMS.items():
        source = folder / files.get(stem, "")
        if stem not in files or share.get(stem, 1.0) < LEAK or not source.is_file():
            continue
        name = f"{number} {label} (stem).wav"
        _padded(audio.load(source), lay.shift, out / "Audio" / name)
        audio_files.append((name, f"the {label} stem"))
        number += 1

    from .reaper import vital_preset

    midi_files, presets = [], []
    for file, (name, what) in PARTS.items():
        source = folder / file
        if file in (data.get("midi_files") or []) and source.is_file():
            _moved(source, lay.at(lay.midi_start) / lay.beat, out / "MIDI" / f"{name}.mid")
            midi_files.append((f"{name}.mid", what))
            preset = vital_preset(file, data, folder)
            if preset is not None:
                (out / "Vital").mkdir(exist_ok=True)
                shutil.copy2(preset, out / "Vital" / preset.name)
                presets.append((f"{name}.mid", preset.name))

    drum_files = []
    hits = (data.get("drums") or {}).get("hits") or []
    for kind in DRUMS:
        mine = [h for h in hits if h["kind"] == kind]
        if mine:
            _drum_file(mine, lay, kind, out / "MIDI" / "Drums" / f"{kind}.mid")
            drum_files.append(f"{kind}.mid")

    (out / "How to rebuild it in FL Studio.txt").write_text(
        guide(data, lay, audio_files, midi_files, drum_files, presets), encoding="utf-8")
    return out


def _padded(sound: audio.Audio, seconds: float, path: Path) -> None:
    """Save audio with `seconds` of silence in front, so it starts on the project's grid."""
    pad = int(round(seconds * sound.sr))
    samples = np.concatenate([np.zeros((sound.channels, pad), dtype=np.float32), sound.samples], axis=1)
    audio.save_wav(path, samples, sound.sr)


def _moved(source: Path, beats: float, path: Path) -> None:
    """Copy a MIDI file with every part moved later by `beats`."""
    song = mido.MidiFile(str(source))
    extra = int(round(beats * song.ticks_per_beat))
    for track in song.tracks[1:]:  # the first track holds the tempo, at the start
        for message in track:
            if not message.is_meta or message.type not in ("track_name",):
                message.time += extra
                break
    song.save(str(path))


def _drum_file(hits: list[dict], lay: daw.Layout, kind: str, path: Path) -> None:
    song = mido.MidiFile(type=1, ticks_per_beat=TICKS)
    tempo = mido.MidiTrack()
    tempo.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(lay.bpm), time=0))
    tempo.append(mido.MetaMessage("time_signature", numerator=lay.beats_per_bar, denominator=4, time=0))
    song.tracks.append(tempo)
    events = []
    for h in hits:
        on = int(round(lay.at(h["time"]) / lay.beat * TICKS))
        events.append((on, 1, int(h["velocity"])))
        events.append((on + TICKS // 4, 0, 0))  # a 16th note long
    events.sort(key=lambda e: (e[0], e[1]))
    part = mido.MidiTrack()
    part.append(mido.MetaMessage("track_name", name=kind, time=0))
    now = 0
    for at, is_on, velocity in events:
        kind_ = "note_on" if is_on else "note_off"
        part.append(mido.Message(kind_, note=ROOT, velocity=velocity, time=at - now))
        now = at
    song.tracks.append(part)
    song.save(str(path))


def guide(data: dict, lay: daw.Layout, audio_files, midi_files, drum_files, presets=()) -> str:
    name = Path(data["source"]["file"]).stem
    key = (data.get("key") or {}).get("name")
    bpm = f"{lay.bpm:g}"
    lead_in = "the first bar is lead-in" if lay.lead == 1 else f"the first {lay.lead} bars are lead-in"
    start = "bar 1" if lay.lead == 0 else f"bar {1 + lay.lead} ({lead_in})"
    lines = [
        f"Rebuilding {name} in FL Studio",
        "=" * (24 + len(name)),
        "",
        f"Tempo {bpm} BPM, {lay.beats_per_bar}/4" + (f", {key}" if key else "") + ".",
        f"Everything in this folder starts at the very start of bar 1. The song's bar 1 is FL's {start}.",
        "",
        "1. Set up the project",
        f"   Start a new project, set the tempo to {bpm}, and open this folder in FL's Browser",
        "   (or keep it open in Finder and drag from there).",
        "",
    ]
    step = 2
    if audio_files:
        lines += [f"{step}. The audio",
                  "   Drag each file from Audio into its own Playlist track, at the very start of bar 1.",
                  "   If FL offers to stretch them, don't: they're already at the right tempo."]
        lines += [f"     - {file}: {what}" for file, what in audio_files]
        lines += ["   Mute the original and the stems as you replace them with your own sounds.", ""]
        step += 1
    if drum_files:
        lines += [f"{step}. The drums",
                  "   Each drum has its own MIDI file, with every hit on C5, so a sample plays at its own pitch.",
                  "   In the Channel Rack, load a sample for each drum, then drag its MIDI file from MIDI/Drums",
                  "   onto that channel, all in the same pattern. Then put that pattern at bar 1 in the Playlist."]
        lines += [f"     - {file}" for file in drum_files]
        lines += [""]
        step += 1
    if midi_files:
        lines += [f"{step}. The 808, chords and melody",
                  "   Load an instrument on a channel, then drag the part's MIDI file from MIDI onto it",
                  "   (or open the channel's Piano roll and drag it in). Put the pattern at bar 1."]
        lines += [f"     - {file}: {what}" for file, what in midi_files]
        if presets:
            lines += ["   utopia.lab built a Vital preset for these parts from the song (in Vital). Vital is a",
                      "   free synth (vital.audio): load it on the part's channel, then drag the preset file",
                      "   onto Vital's window."]
            lines += [f"     - {file}: {preset}" for file, preset in presets]
        if not any(file == "808.mid" for file, _ in presets):
            lines += ["   For the 808: turn on Mono and Porta in the channel's settings, so notes that overlap",
                      "   glide into each other the way the original slides."]
        lines += [""]
        step += 1
    lines += [f"{step}. The sound",
              "   The recipe (recipe.md, one folder up) says how each part sounds and how the mix is set:",
              "   808 tone and distortion, drum processing, synth sounds, loudness.", ""]
    sections = data.get("arrangement") or []
    if sections:
        lines += ["Sections (song bars):"]
        lines += [f"   {s['name']:12} bars {s['bars'][0]}-{s['bars'][1]}" for s in sections]
        lines += ["   Mark them with Playlist markers (Add > Time marker) to find your way around.", ""]
    lines += ["Made by utopia.lab."]
    return "\n".join(lines) + "\n"


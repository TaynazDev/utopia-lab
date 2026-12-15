"""Rebuilding an analyzed track as a REAPER project."""

import json
import re

import mido
import numpy as np
import soundfile as sf

from utopialab import reaper
from utopialab.cli import main


def _tracks(text):
    """Each track's lines, in order."""
    return re.findall(r"\n  <TRACK\n(.*?)\n  >(?=\n)", text, re.S)


def _field(track, key):
    found = re.search(rf"^\s+{key} (.*)$", track, re.M)
    return found.group(1) if found else None


def _midi_notes(path):
    return sum(1 for t in mido.MidiFile(str(path)).tracks for m in t if m.type == "note_on" and m.velocity)


def test_reaper_project_from_the_example(tmp_path, capsys):
    track = tmp_path / "example_track.wav"
    out = tmp_path / "results"
    assert main(["example", str(track)]) == 0
    assert main(["analyze", str(track), "--no-stems", "--out", str(out)]) == 0
    capsys.readouterr()

    assert main(["reaper", str(track), "--out", str(out)]) == 0
    project = out / "example_track (utopia.lab).RPP"
    assert str(project) in capsys.readouterr().out
    text = project.read_text()
    report = json.loads((out / "report.json").read_text())

    assert text.startswith("<REAPER_PROJECT") and text.rstrip().endswith(">")
    lines = [line.strip() for line in text.splitlines()]
    assert sum(line.startswith("<") for line in lines) == lines.count(">")  # every block closes
    assert "TEMPO 140 4 4" in text
    # Bar 1 is at 0.12 s, so there's a bar of lead-in, numbered so bar 1 stays bar 1.
    assert "PROJOFFS 0 -1 0" in text
    bar = 4 * 60 / 140
    lead_in = bar  # the song's bar 1 is the project's bar 2

    tracks = _tracks(text)
    names = [_field(t, "NAME").strip('"') for t in tracks]
    assert names[0] == "original (reference)"
    assert "stems" not in names  # analyzed without stems
    assert names[1] == "MIDI (add your own instruments)"
    assert {"808", "drums", "chords", "melody", "all notes (music stem)"} <= set(names)

    original = tracks[0]
    assert _field(original, "MUTESOLO").startswith("1")  # muted: it's there to compare with
    assert abs(float(_field(original, "POSITION")) - (bar - report["tempo"]["bar_one"])) < 1e-3
    assert _field(original, "FILE") == '"../example_track.wav"'

    # Folders open and close: the depths add up to zero.
    depth = {"1 1": 1, "0 0": 0, "2 -1": -1}
    assert sum(depth[_field(t, "ISBUS")] for t in tracks) == 0

    for t, name in zip(tracks, names):
        if name not in ("808", "drums", "chords", "melody", "all notes (music stem)"):
            continue
        # Each MIDI file starts on the song bar the report gives (0 here: there's a pickup).
        midi_bar = report["bass"]["midi_starts_at_bar"]
        assert abs(float(_field(t, "POSITION")) - lead_in - (midi_bar - 1) * bar) < 1e-6
        file = {"808": "808.mid", "drums": "drums.mid", "chords": "chords.mid", "melody": "melody.mid",
                "all notes (music stem)": "keys.mid"}[name]
        ons = [line for line in t.splitlines() if re.match(r"\s+E \d+ 9", line)]
        assert len(ons) == _midi_notes(out / file), name
        assert _field(t, "MUTESOLO").startswith("1" if name.startswith("all notes") else "0")
    drums = tracks[names.index("drums")]
    assert re.search(r"E \d+ 99 ", drums)  # the General MIDI drum channel

    # Each section is a region, on its bar.
    regions = re.findall(r'MARKER (\d+) ([\d.]+) "(.*)" 1', text)
    starts = {name: float(at) for _, at, name in regions if name}
    for section in report["arrangement"]:
        assert abs(starts[section["name"]] - (bar + (section["bars"][0] - 1) * bar)) < 1e-3


def test_stems_and_leakage(tmp_path):
    """Stems that hold a real part are in; a stem of leakage is left out."""
    (tmp_path / "stems").mkdir()
    silence = np.zeros((44100, 2), dtype=np.float32)
    for name in ("drums", "bass", "other", "vocals"):
        sf.write(tmp_path / "stems" / f"{name}.wav", silence, 44100)
    data = {
        "source": {"file": "song.mp3", "duration": 1.0, "sample_rate": 44100},
        "tempo": {"bpm": 120.0, "beats_per_bar": 4, "bar_one": 0.0},
        "stems": {"files": {n: f"stems/{n}.wav" for n in ("drums", "bass", "other", "vocals")},
                  "share": {"drums": 0.3, "bass": 0.5, "other": 0.19, "vocals": 0.007}},
        "bass": {"midi_starts_at_bar": 1},
        "arrangement": [],
        "midi_files": [],
    }
    text = reaper.build(data, tmp_path)
    names = [_field(t, "NAME").strip('"') for t in _tracks(text)]
    assert names == ["stems", "drums (stem)", "808 / bass (stem)", "music (stem)"]
    assert "PROJOFFS 0 0 0" in text
    assert "original" not in text  # no original track given
    assert _field(_tracks(text)[-1], "ISBUS") == "2 -1"


def test_reaper_needs_an_analysis(tmp_path, capsys):
    assert main(["reaper", str(tmp_path / "missing.wav"), "--out", str(tmp_path / "nothing")]) == 1
    assert "utopia analyze" in capsys.readouterr().err

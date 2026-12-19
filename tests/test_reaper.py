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


def test_reaper_project_from_the_example(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(reaper, "effects_folder", lambda: tmp_path / "Effects")  # not the real REAPER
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
    assert names[1] == reaper.MIDI_FOLDER
    assert {"808", "drums", "chords", "synth lead (synth stem)", "all synth notes (synth stem)"} <= set(names)

    original = tracks[0]
    assert _field(original, "MUTESOLO").startswith("1")  # muted: it's there to compare with
    assert abs(float(_field(original, "POSITION")) - (bar - report["tempo"]["bar_one"])) < 1e-3
    assert _field(original, "FILE") == '"../example_track.wav"'

    # Folders open and close: the depths add up to zero.
    depth = {"1 1": 1, "0 0": 0, "2 -1": -1}
    assert sum(depth[_field(t, "ISBUS")] for t in tracks) == 0

    for t, name in zip(tracks, names):
        if name not in ("808", "drums", "chords", "synth lead (synth stem)", "all synth notes (synth stem)"):
            continue
        # Each MIDI file starts on the song bar the report gives (0 here: there's a pickup).
        midi_bar = report["bass"]["midi_starts_at_bar"]
        assert abs(float(_field(t, "POSITION")) - lead_in - (midi_bar - 1) * bar) < 1e-6
        file = {"808": "808.mid", "drums": "drums.mid", "chords": "chords.mid", "synth lead (synth stem)": "melody.mid",
                "all synth notes (synth stem)": "keys.mid"}[name]
        ons = [line for line in t.splitlines() if re.match(r"\s+E \d+ 9", line)]
        assert len(ons) == _midi_notes(out / file), name
        assert _field(t, "MUTESOLO").startswith("1" if name.startswith("all synth") else "0")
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
    assert names == ["stems", "drums (stem)", "808 / bass (stem)", "synths (stem)"]
    assert "PROJOFFS 0 0 0" in text
    assert "original" not in text  # no original track given
    assert _field(_tracks(text)[-1], "ISBUS") == "2 -1"


def test_reaper_needs_an_analysis(tmp_path, capsys):
    assert main(["reaper", str(tmp_path / "missing.wav"), "--out", str(tmp_path / "nothing")]) == 1
    assert "utopia analyze" in capsys.readouterr().err


def test_every_midi_part_has_an_instrument(tmp_path, monkeypatch):
    """MIDI tracks play straight away: our 808 and drums when they're installed,
    REAPER's ReaSynth for the rest (and for everything when they aren't)."""
    (tmp_path / "stems").mkdir()
    for name in ("808.mid", "drums.mid", "chords.mid"):
        import mido

        song = mido.MidiFile(type=1, ticks_per_beat=480)
        track = mido.MidiTrack([mido.Message("note_on", note=36, velocity=100, time=0),
                                mido.Message("note_off", note=36, velocity=0, time=480)])
        song.tracks.append(track)
        song.save(str(tmp_path / name))
    data = {
        "source": {"file": "song.mp3", "duration": 4.0, "sample_rate": 44100},
        "tempo": {"bpm": 120.0, "beats_per_bar": 4, "bar_one": 0.0},
        "bass": {"midi_starts_at_bar": 1},
        "midi_files": ["808.mid", "drums.mid", "chords.mid"],
        "sound": {"808": {"glide_ms": 40, "harmonics_db": -12.0, "fade_db_per_s": -5.0,
                          "pitch_drop": {"share": 0.5, "semitones": 4.0, "ms": 90}}},
    }
    text = reaper.build(data, tmp_path)
    tracks = dict(zip([_field(t, "NAME").strip('"') for t in _tracks(text)], _tracks(text)))
    assert '<JS utopia.lab/808.jsfx ""' in tracks["808"]
    assert "40 4 90 50 5 -11 -" in tracks["808"]  # glide, drop, drop time, drive (distorted), fade, volume
    assert '<JS utopia.lab/drums.jsfx ""' in tracks["drums"]
    assert "ReaSynth" in tracks["chords"] and float(_field(tracks["chords"], "VOLPAN").split()[0]) < 1

    plain = reaper.build(data, tmp_path, instruments=False)
    assert "<JS" not in plain and plain.count("ReaSynth") == 3

    # Installing copies the instruments into REAPER's Effects folder.
    monkeypatch.setattr(reaper, "effects_folder", lambda: tmp_path / "Effects")
    where = reaper.install_effects()
    assert sorted(p.name for p in where.iterdir()) == ["808.jsfx", "drums.jsfx"]
    assert (where / "808.jsfx").read_text().startswith("desc:utopia.lab 808")


def test_drum_pieces_and_extra_stems_get_tracks(tmp_path):
    """Guitar and piano stems join the stems folder; drum pieces get a folder of their own, muted."""
    (tmp_path / "stems" / "drums").mkdir(parents=True)
    silence = np.zeros((44100, 2), dtype=np.float32)
    names = ("drums", "bass", "other", "piano")
    for name in names:
        sf.write(tmp_path / "stems" / f"{name}.wav", silence, 44100)
    for name in ("kick", "hats"):
        sf.write(tmp_path / "stems" / "drums" / f"{name}.wav", silence, 44100)
    data = {
        "source": {"file": "song.mp3", "duration": 1.0, "sample_rate": 44100},
        "tempo": {"bpm": 120.0, "beats_per_bar": 4, "bar_one": 0.0},
        "stems": {"files": {n: f"stems/{n}.wav" for n in names},
                  "share": {"drums": 0.3, "bass": 0.5, "other": 0.1, "piano": 0.1},
                  "drum_pieces": {"files": {"kick": "stems/drums/kick.wav", "hats": "stems/drums/hats.wav",
                                            "snare": "stems/drums/snare.wav"}}},  # no snare file: no track
        "bass": {"midi_starts_at_bar": 1},
        "arrangement": [],
        "midi_files": [],
    }
    tracks = _tracks(reaper.build(data, tmp_path))
    names_found = [_field(t, "NAME").strip('"') for t in tracks]
    assert names_found == ["stems", "drums (stem)", "808 / bass (stem)", "synths (stem)", "piano (stem)",
                           reaper.DRUM_FOLDER, "kick (drum piece)", "hats (drum piece)"]
    assert all(_field(t, "MUTESOLO").startswith("1") for t in tracks[-2:])
    assert _field(tracks[-1], "ISBUS") == "2 -1"


def test_with_vital_the_parts_open_playing_their_presets(tmp_path):
    """Vital installed: the 808, melody and chord tracks get Vital with the analysis's
    presets inside, written the way REAPER saves Vital (checked by loading one in REAPER
    7.86, where Vital reported the preset's name, and rendering it: the same sound)."""
    import base64
    import struct

    for name in ("808.mid", "drums.mid", "chords.mid", "melody.mid"):
        song = mido.MidiFile(type=1, ticks_per_beat=480)
        song.tracks.append(mido.MidiTrack([mido.Message("note_on", note=48, velocity=100, time=0),
                                           mido.Message("note_off", note=48, velocity=0, time=480)]))
        song.save(str(tmp_path / name))
    (tmp_path / "Vital").mkdir()
    presets = {"808": "Song 808.vital", "super synth": "Song super synth.vital", "held": "Song held.vital"}
    for kind, file in presets.items():
        (tmp_path / "Vital" / file).write_text(json.dumps({"preset_name": f"Song {kind}", "settings": {}}))
    data = {
        "source": {"file": "song.mp3", "duration": 4.0, "sample_rate": 44100},
        "tempo": {"bpm": 120.0, "beats_per_bar": 4, "bar_one": 0.0},
        "bass": {"midi_starts_at_bar": 1},
        "midi_files": ["808.mid", "drums.mid", "chords.mid", "melody.mid"],
        "sound": {}, "vital": presets,
    }
    text = reaper.build(data, tmp_path, vital=True)
    tracks = dict(zip([_field(t, "NAME").strip('"') for t in _tracks(text)], _tracks(text)))

    def loaded(track):
        block = re.search(r"<VST \"VSTi: Vital \(Vital Audio\)\" Vital.vst [^\n]*\n(.*?)\n\s*>", track, re.S)
        lines = [line.strip() for line in block.group(1).split("\n")]
        head = base64.b64decode(lines[0])
        state = b"".join(base64.b64decode(line) for line in lines[1:-1])
        uid, marker, _, outs = struct.unpack("<IIII", head[:16])
        size, whole = struct.unpack("<II", head[32:40])
        assert (uid, marker, outs, size, whole) == (reaper.VITAL_ID, 0xFEED5EEE, 2, len(state), 1)
        assert state.endswith(b"\0")
        return json.loads(state[:-1])["preset_name"]

    assert loaded(tracks["808"]) == "Song 808"
    assert loaded(tracks["synth lead (synth stem)"]) == "Song super synth"
    assert loaded(tracks["chords"]) == "Song held"
    assert "Vital" not in tracks["drums"]

    without = reaper.build(data, tmp_path, vital=False)
    assert "Vital.vst" not in without

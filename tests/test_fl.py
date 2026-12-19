"""The FL Studio folder: everything starts at bar 1 and lines up."""

import json

import mido
import soundfile as sf

from utopialab import fl
from utopialab.cli import main


def _note_times(path):
    """Seconds of each note-on in a MIDI file, by its own tempo."""
    song = mido.MidiFile(str(path))
    found = []
    for track in song.tracks:
        now = 0
        for message in track:
            now += message.time
            if message.type == "note_on" and message.velocity:
                found.append(now / song.ticks_per_beat)
    tempo = next(m.tempo for t in song.tracks for m in t if m.type == "set_tempo")
    return sorted(b * tempo / 1e6 for b in found)


def test_fl_folder_from_the_example(tmp_path, capsys):
    track = tmp_path / "example_track.wav"
    out = tmp_path / "results"
    assert main(["example", str(track)]) == 0
    assert main(["analyze", str(track), "--no-stems", "--out", str(out)]) == 0
    capsys.readouterr()
    assert main(["fl", str(track), "--out", str(out)]) == 0
    folder = out / "FL Studio"
    assert str(folder) in capsys.readouterr().out
    report = json.loads((out / "report.json").read_text())

    bar = 4 * 60 / 140
    origin = report["tempo"]["bar_one"]  # 0.12 s, so there's a bar of lead-in
    shift = bar - origin

    # The original, padded so the song's bar 1 lands on FL's bar 2.
    original, sr = sf.read(folder / "Audio" / "0 original (reference).wav")
    source, _ = sf.read(track)
    assert abs(len(original) - len(source) - round(shift * sr)) <= 1
    assert abs(original[round(shift * sr):][:1000] - source[:1000]).max() < 1e-3  # 24-bit copy

    # One MIDI file per drum, every hit on C5, each at its moment in the song + the lead-in.
    hits = report["drums"]["hits"]
    for kind in ("kick", "snare", "hat"):
        path = folder / "MIDI" / "Drums" / f"{kind}.mid"
        song = mido.MidiFile(str(path))
        assert {m.note for t in song.tracks for m in t if m.type == "note_on"} == {60}
        want = sorted(h["time"] + shift for h in hits if h["kind"] == kind)
        got = _note_times(path)
        assert len(got) == len(want) and max(abs(a - b) for a, b in zip(got, want)) < 0.003

    # The 808, chords and melody move by the same amount as the audio.
    for name, part in (("808.mid", "808.mid"), ("chords.mid", "chords.mid"), ("synth lead.mid", "melody.mid")):
        moved, original_midi = _note_times(folder / "MIDI" / name), _note_times(out / part)
        # The results' MIDI starts on song bar `midi_bar` (0 here: a pickup); the song's
        # bar 1 is FL's bar 2, so it moves by a bar for each bar it starts after FL's bar 1.
        midi_bar = report["bass"]["midi_starts_at_bar"]
        assert abs(moved[0] - original_midi[0] - (midi_bar - 1 + 1) * bar) < 0.003
        assert len(moved) == len(original_midi)
    first_808 = report["bass"]["notes"][0]["start"]
    assert abs(_note_times(folder / "MIDI" / "808.mid")[0] - (first_808 + shift)) < 0.01

    guide = (folder / "How to rebuild it in FL Studio.txt").read_text()
    assert "140" in guide and "F minor" in guide
    assert "FL's bar 2 (the first bar is lead-in)" in guide
    assert "kick.mid" in guide and "808.mid" in guide and "Porta" in guide

    # Run again: written fresh, nothing left over.
    (folder / "MIDI" / "stray.mid").write_bytes(b"")
    assert main(["fl", str(track), "--out", str(out)]) == 0
    assert not (folder / "MIDI" / "stray.mid").exists()


def test_note_names_match_fl():
    assert fl.note_name(60) == "C5"
    assert fl.note_name(36) == "C3"


def test_each_part_brings_its_vital_preset(tmp_path):
    for name in ("808.mid", "melody.mid"):
        song = mido.MidiFile(type=1, ticks_per_beat=480)
        song.tracks.append(mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=500000),
                                           mido.Message("note_on", note=48, velocity=100, time=0),
                                           mido.Message("note_off", note=48, velocity=0, time=480)]))
        song.save(str(tmp_path / name))
    (tmp_path / "Vital").mkdir()
    for file in ("Song 808.vital", "Song lead.vital"):
        (tmp_path / "Vital" / file).write_text("{}")
    data = {"source": {"file": "Song.mp3", "duration": 4.0, "sample_rate": 44100},
            "tempo": {"bpm": 120.0, "beats_per_bar": 4, "bar_one": 0.0},
            "bass": {"midi_starts_at_bar": 1}, "midi_files": ["808.mid", "melody.mid"],
            "vital": {"808": "Song 808.vital", "lead": "Song lead.vital"}}
    folder = fl.write(data, tmp_path)
    assert sorted(p.name for p in (folder / "Vital").iterdir()) == ["Song 808.vital", "Song lead.vital"]
    guide = (folder / "How to rebuild it in FL Studio.txt").read_text()
    assert "- 808.mid: Song 808.vital" in guide and "- synth lead.mid: Song lead.vital" in guide
    assert "drag the preset file" in guide and "Porta" not in guide      # Vital's 808 already glides

"""The `utopia` command from start to finish, without stem splitting."""

import json

import mido

from utopialab.cli import main


def test_example_then_analyze(tmp_path, capsys):
    track = tmp_path / "example_track.wav"
    assert main(["example", str(track)]) == 0
    assert track.is_file()

    out = tmp_path / "results"
    assert main(["analyze", str(track), "--no-stems", "--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "140 BPM" in text and "F minor" in text and "4A" in text

    report = json.loads((out / "report.json").read_text())
    assert report["tempo"]["bpm"] == 140
    assert abs(report["tempo"]["bar_one"] - 0.12) < 0.02
    assert report["key"]["name"] == "F minor"
    assert report["stems"] is None
    assert report["bass"]["notes"], "expected an 808 line"
    assert report["bass"]["tips"][0].startswith("Stems were skipped")
    assert (out / "report.txt").read_text().startswith("utopia.lab")

    song = mido.MidiFile(str(out / "808.mid"))
    assert song.ticks_per_beat == 480
    tempo = next(m for m in song.tracks[0] if m.type == "set_tempo")
    assert round(mido.tempo2bpm(tempo.tempo)) == 140
    assert any(m.type == "note_on" for m in song.tracks[1])

    # The other parts: drums, chords and melody, each with its own MIDI file.
    assert report["drums"]["rough"] is True  # no stems, so the drums are a rough read
    assert [c["name"] for c in report["chords"]["progression"]] == ["Fm", "Fm", "D♭", "E♭"]
    assert len(report["melody"]["notes"]) > 60
    assert report["chords"]["outlined"] is False  # the pad plays real chords
    for name in ("drums.mid", "chords.mid", "melody.mid", "recipe.md"):
        assert (out / name).is_file(), name
    for name in ("drums.mid", "chords.mid", "melody.mid"):
        assert any(m.type == "note_on" for t in mido.MidiFile(str(out / name)).tracks for m in t), name

    # Reading the saved results back.
    assert main(["recipe", str(track), "--out", str(out)]) == 0
    assert capsys.readouterr().out.startswith("# How to make a beat like")
    assert main(["notes", str(track), "--part", "melody", "--out", str(out)]) == 0
    assert capsys.readouterr().out.startswith("Melody notes")


def test_recipe_before_analyze_says_what_to_do(tmp_path, capsys):
    assert main(["recipe", str(tmp_path / "song.wav"), "--out", str(tmp_path / "nothing")]) == 1
    assert "utopia analyze" in capsys.readouterr().err


def test_tutorials(tmp_path, monkeypatch, capsys):
    from utopialab import pipeline

    monkeypatch.setattr(pipeline, "RESULTS", tmp_path)
    assert main(["tutorials"]) == 0
    assert "No tutorials yet" in capsys.readouterr().out
    assert (tmp_path / "tutorials" / "_template.md").is_file()

    (tmp_path / "tutorials" / "dark-drill.md").write_text("# Dark drill type beat\n\n1. Hats first.\n")
    assert main(["tutorials"]) == 0
    listed = capsys.readouterr().out
    assert "Dark drill type beat" in listed and "_template" not in listed
    assert main(["tutorials", "drill"]) == 0
    assert "Hats first." in capsys.readouterr().out
    assert main(["tutorials", "jazz"]) == 1
    assert "no tutorial matches" in capsys.readouterr().err


def test_missing_file_is_a_clear_error(tmp_path, capsys):
    assert main(["analyze", str(tmp_path / "nope.wav"), "--no-stems"]) == 1
    assert "Can't find the file" in capsys.readouterr().err


def test_no_command_prints_help(capsys):
    assert main([]) == 0
    assert "analyze" in capsys.readouterr().out

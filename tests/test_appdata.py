# SPDX-License-Identifier: GPL-3.0-or-later
"""The data the Mac app reads from the engine (utopialab.appdata)."""
import json

from utopialab import appdata


def test_bass_pieces_cut_at_slides():
    notes = [{"start": 0.0, "end": 1.0, "pitch": 36, "slides": [{"start": 0.5, "pitch": 41}]}]
    assert appdata.bass_pieces(notes) == [(0.0, 0.5, 36, 41), (0.5, 1.0, 41, None)]


def test_recipe_steps(tmp_path):
    md = tmp_path / "recipe.md"
    md.write_text("# Song\n\n## 1. Set up\nSet the **tempo** to 120.\n\n## Glossary\n- *bar*: four beats\n")
    steps = appdata.recipe_steps(md)
    assert [s["title"] for s in steps] == ["Set up", "Glossary"]
    assert steps[0]["body"] == "Set the tempo to 120." and not steps[0]["ref"] and steps[1]["ref"]
    assert [s["n"] for s in steps] == ["1", None]


def test_home_music_is_copied_out(tmp_path):
    d = appdata.home(tmp_path / "home")
    names = [d["intro"], d["slowing"], *d["loops"], *d["screeches"], *d["cli"].values()]
    assert len(names) == len(set(names)) and all((tmp_path / "home" / n).stat().st_size > 44 for n in names)


def test_everything_is_read_as_utf8_whatever_the_computer_uses(tmp_path):
    # Windows reads files as cp1252 unless told otherwise, and prints that way too
    import os
    import subprocess
    import sys
    folder = tmp_path / "café ♯"
    folder.mkdir()
    (folder / "report.json").write_text(json.dumps({"tempo": {"bpm": 90}, "key": {"name": "C♯ minor"}}, ensure_ascii=False), encoding="utf-8")
    (folder / "recipe.md").write_text("# S\n\n## 1. Drums – loud\nC♯\n", encoding="utf-8")
    env = {**os.environ, "PYTHONUTF8": "0", "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "cp1252"}
    out = subprocess.run([sys.executable, "-m", "utopialab.appdata", "song", str(folder)], env=env, capture_output=True, check=True).stdout
    d = json.loads(out.decode("utf-8"))
    assert d["key"] == "C♯ minor" and d["steps"][0]["title"] == "Drums – loud"


def test_library_has_the_guide_and_genres():
    lib = appdata.library()
    assert len(lib["guide"]) > 5 and lib["skill"] and lib["genres"] and lib["styles"]
    json.dumps(lib)


def test_song_reads_a_results_folder(tmp_path):
    (tmp_path / "report.json").write_text(json.dumps({
        "tempo": {"bpm": 140, "bar_one": 0.1, "beats_per_bar": 4}, "key": {"name": "F minor"},
        "source": {"duration": 30.0}, "mix": {"lufs": -9.0},
        "bass": {"notes": [{"start": 0.1, "end": 0.6, "pitch": 29, "slides": []}]},
    }))
    d = appdata.song(tmp_path, with_hits=False)
    assert d["bpm"] == 140 and d["key"] == "F minor" and d["parts"]["808"]["notes"] == [[0.1, 0.6, 29, None]]
    assert d["stems"] == {} and d["steps"] == []


def test_midi_parts_start_at_the_bar_their_file_starts_on(tmp_path):
    # a song with a pickup: the engine starts its MIDI files a bar before bar 1, so the file's time 0 is bar 0
    from types import SimpleNamespace
    from utopialab import midi
    grid = SimpleNamespace(origin=0.1, bpm=140.0, period=60 / 140, bar_length=4 * 60 / 140)
    melody = [(1.0, 1.3, 72, 90), (0.0, 0.2, 71, 90)]   # the second note is the pickup, before bar 1
    first = midi.write(tmp_path / "melody.mid", grid, [("melody", 81, melody)])
    assert first == 0
    (tmp_path / "report.json").write_text(json.dumps({
        "tempo": {"bpm": 140, "bar_one": 0.1, "beats_per_bar": 4}, "source": {"duration": 30.0},
        "bass": {"notes": [], "midi_starts_at_bar": first},
    }))
    starts = sorted(n[0] for n in appdata.song(tmp_path, with_hits=False)["parts"]["melody"]["notes"])
    assert abs(starts[0] - 0.0) < 0.02 and abs(starts[1] - 1.0) < 0.02   # where they sound, not a bar later


def test_a_file_that_isnt_a_song_says_so_plainly(tmp_path):
    import pytest

    from utopialab.audio import AudioError, load
    bad = tmp_path / "broken.wav"
    bad.write_bytes(b"hello")
    with pytest.raises(AudioError) as err:
        load(bad)
    assert "damaged" in str(err.value).splitlines()[-1]   # the apps show the last line

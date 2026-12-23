"""Genres: picking one, what it changes in the analysis, and where it shows up."""

import json

import librosa
import numpy as np

from utopialab import example, genres, key, recipe, tempo
from utopialab.cli import main


def mono(samples, sr, target):
    return librosa.resample(samples.mean(axis=0), orig_sr=sr, target_sr=target)


def test_names_are_matched_loosely():
    choice = genres.parse("hiphop", "uk drill", "Distortion, dark")
    assert (choice.genre, choice.sub, choice.styles) == ("Hip-hop/Rap", "Drill", ["distorted", "dark"])
    assert choice.label() == "Hip-hop/Rap › Drill · distorted, dark"
    assert choice.tempo == (135, 150) and choice.minor_because == "Drill"
    assert choice.cautions() and "drum" in choice.cautions()[0]

    found = genres.parse(None, "dnb")  # the genre is found from the sub-genre
    assert (found.genre, found.sub) == ("Electronic", "Drum & bass")
    assert genres.parse("house", None, "dark").minor_because == "a dark style"
    assert genres.parse("house").minor_because is None

    custom = genres.parse("Pop", "Hyperpop", "glitchy")  # kept as typed, changes nothing
    assert (custom.genre, custom.sub, custom.styles) == ("Pop", "Hyperpop", ["glitchy"])
    assert custom.tempo is None and custom.tips() == [] and custom.minor_because is None
    assert not genres.parse("none")


def test_asking_in_the_terminal():
    def run(*answers):
        replies = iter(answers)
        shown = []
        choice = genres.ask(read=lambda: next(replies), write=lambda text, end="\n": shown.append(text))
        return choice, "\n".join(shown)

    choice, shown = run("1", "2", "1,2")
    assert (choice.genre, choice.sub, choice.styles) == ("Hip-hop/Rap", "Drill", ["distorted", "dark"])
    assert "Drill" in shown and "135–150 BPM" in shown
    assert not run("", "")[0]  # Enter skips
    choice, _ = run("Pop", "Hyperpop", "")
    assert (choice.genre, choice.sub, choice.styles) == ("Pop", "Hyperpop", [])


def test_tempo_range_picks_half_or_double_time():
    track = example.make(bpm=140)
    drums = mono(track.parts["drums"], track.sr, tempo.SR)
    assert tempo.estimate(drums, prefer=(135, 150)).moved_from is None
    slow = tempo.estimate(drums, prefer=(60, 95))
    assert slow.bpm == 70 and slow.moved_from == 140 and slow.alternatives == [140]
    # A half-time bar holds two of the old ones: bar 1 is one of their starts.
    bar = 4 * 60 / 140
    assert min(abs(slow.origin - track.bar_one), abs(slow.origin - track.bar_one - bar)) < 0.015

    track = example.make(bpm=92)
    fast = tempo.estimate(mono(track.parts["drums"], track.sr, tempo.SR), prefer=(160, 185))
    assert fast.bpm == 184 and fast.moved_from == 92
    # A double-time bar is half an old one, so bar 1 starts on an old beat 1 or 3.
    half = 2 * 60 / 92
    offset = (fast.origin - track.bar_one) / half
    assert abs(offset - round(offset)) * half < 0.015


def scale_of_c(a_weight):
    """The C major scale held as one sound, with A (and a little E) brought up."""
    t = np.arange(3 * key.SR) / key.SR
    weights = {60: 1, 62: 1, 64: (1 + a_weight) / 2, 65: 1, 67: 1, 69: a_weight, 71: 1}
    return sum(w * np.sin(2 * np.pi * librosa.midi_to_hz(p) * t) for p, w in weights.items()).astype(np.float32)


def test_minor_lean_settles_only_a_near_tie():
    close = scale_of_c(1.2)  # C major 0.80, A minor 0.77
    assert key.detect(close).name == "C major"
    leaned = key.detect(close, lean="minor")
    assert leaned.name == "A minor" and leaned.leaned_from == "C major"

    clear = scale_of_c(1.0)  # C major wins by 0.1: the genre doesn't overrule that
    assert key.detect(clear, lean="minor").name == "C major"

    bass_on_c = np.zeros(12)
    bass_on_c[0] = 10.0  # the 808 sits on C: that outweighs the genre
    assert key.detect(close, bass_weights=bass_on_c, lean="minor").name == "C major"


def test_recipe_has_the_style_and_matching_tutorials(tmp_path, monkeypatch):
    from utopialab import pipeline

    monkeypatch.setattr(pipeline, "RESULTS", tmp_path)
    report = {
        "source": {"file": "song.wav"}, "tempo": {"bpm": 144, "also_reads_as": [72]},
        "key": {"name": "F♯ minor", "camelot": "11A", "pitch_class": 6, "mode": "minor"},
        "genre": genres.parse("hiphop", "drill", "distorted").to_json() | {"tempo_range": [135, 150]},
    }
    text = recipe.write(report)
    assert "## 2. The style: Hip-hop/Rap › Drill · distorted" in text
    assert "Sliding 808s are the signature" in text and "Distort in stages" in text
    assert "Drill is usually 135–150 BPM." in text
    assert "None of your tutorials match" in text

    (tmp_path / "tutorials").mkdir()
    (tmp_path / "tutorials" / "dark-drill.md").write_text("# Dark drill type beat\n")
    (tmp_path / "tutorials" / "house-chords.md").write_text("# House chords\n")
    text = recipe.write(report)
    assert "dark-drill (Dark drill type beat)" in text and "house-chords" not in text


def test_analyze_with_a_genre_saves_it(tmp_path, capsys):
    track = tmp_path / "example_track.wav"
    main(["example", str(track)])
    out = tmp_path / "results"
    args = ["analyze", str(track), "--no-stems", "--out", str(out)]
    assert main(args + ["--genre", "hiphop", "--sub-genre", "drill", "--style", "distorted"]) == 0
    text = capsys.readouterr().out
    assert "GENRE   Hip-hop/Rap › Drill · distorted" in text
    assert "Check the drum pattern by ear" in text
    report = json.loads((out / "report.json").read_text())
    assert report["genre"]["sub"] == "Drill" and report["genre"]["tempo_range"] == [135, 150]
    assert report["tempo"]["bpm"] == 140 and report["genre"]["adjusted"] == []  # already in range
    assert "The style: Hip-hop/Rap › Drill · distorted" in (out / "recipe.md").read_text()

    # The next run remembers it, and --genre none clears it.
    assert main(args) == 0
    assert "GENRE   Hip-hop/Rap › Drill" in capsys.readouterr().out
    assert main(args + ["--genre", "none"]) == 0
    assert "GENRE" not in capsys.readouterr().out
    assert json.loads((out / "report.json").read_text())["genre"]["sub"] is None


def test_recipe_explains_itself_for_beginners(tmp_path, monkeypatch):
    from utopialab import pipeline

    monkeypatch.setattr(pipeline, "RESULTS", tmp_path)
    report = {"source": {"file": "song.wav"}, "tempo": {"bpm": 140, "also_reads_as": []},
              "key": {"name": "A minor", "camelot": "8A", "pitch_class": 9, "mode": "minor"},
              "midi_files": ["808.mid"], "stems": {"files": {"drums": "stems/drums.wav"},
                                                   "drum_pieces": {"files": {"kick": "stems/drums/kick.wav"}}}}
    text = recipe.write(report)
    assert text.index("## Before you start") < text.index("## 1. Set up the project")
    assert "**808.mid**: the 808 line" in text and "stems/drums/" in text
    assert "Type 140 into your DAW's tempo box" in text and "**Check:**" in text
    assert "## Glossary" in text and "- **BPM:** beats per minute" in text


def test_a_tutorial_matches_by_its_fits_line(tmp_path, monkeypatch):
    from utopialab import pipeline, tutorials
    monkeypatch.setattr(pipeline, "RESULTS", tmp_path)
    folder = tmp_path / "tutorials"
    folder.mkdir()
    (folder / "fakemink-type-beat.md").write_text("# fakemink type beat\n\nFits: Trap, lo-fi, atmospheric\n")
    (folder / "call-and-response.md").write_text("# Call and response\n\nFits: any\n")
    (folder / "house-chords.md").write_text("# House chords\n")
    names = lambda words: sorted(p.stem for p, _ in tutorials.matching(words))
    assert names(["Trap"]) == ["call-and-response", "fakemink-type-beat"]
    assert names(["Lofi"]) == ["call-and-response", "fakemink-type-beat"]
    assert names(["Techno"]) == ["call-and-response"]
    assert names(["House"]) == ["call-and-response", "house-chords"]


def test_the_built_in_tutorials_say_what_they_fit():
    from pathlib import Path
    import utopialab
    from utopialab import tutorials

    library = Path(utopialab.__file__).parent / "tutorial_library"
    found = sorted(library.glob("*.md"))
    assert len(found) >= 8
    for path in found:
        text = path.read_text()
        assert text.startswith("# "), path.name
        assert tutorials.fits(path), f"{path.name} has no Fits: line"
        assert "Where it's from" in text, path.name


def test_your_tutorial_replaces_a_built_in_one_with_the_same_name(tmp_path, monkeypatch):
    from utopialab import pipeline, tutorials
    monkeypatch.setattr(pipeline, "RESULTS", tmp_path / "home")
    shipped = tmp_path / "shipped"
    shipped.mkdir()
    (shipped / "drill.md").write_text("# Drill (shipped)\n\nFits: Drill\n")
    (shipped / "house.md").write_text("# House (shipped)\n\nFits: House\n")
    monkeypatch.setattr(tutorials, "BUILT_IN", shipped)
    (tutorials.folder() / "drill.md").write_text("# Drill (mine)\n\nFits: Drill\n")
    titles = [t for _, t in tutorials.listing()]
    assert titles == ["Drill (mine)", "House (shipped)"]
    assert [t for _, t in tutorials.matching(["House"])] == ["House (shipped)"]

"""The whole analysis, with stems, checked against every answer the example knows.

Four tempos and keys, a heavily distorted version, an MP3, a genre that changes
the tempo, a 5-minute song against the time budget, and repeat runs. Each setup
is analysed once (see conftest.py) and shared by the tests that check it.

The thresholds sit a little under what the engine scores today, so a change
that makes it worse fails here.
"""

import statistics

import mido
import numpy as np
import pytest

import truth

pytestmark = pytest.mark.slow

# (bpm, home note, mode, chords bar by bar, their numerals, least 808 notes right out of 56)
CASES = [
    (92, "A", "minor", ["Am", "Am", "F", "G"], ["i", "i", "VI", "VII"], 49),
    (140, "F", "minor", ["Fm", "Fm", "D♭", "E♭"], ["i", "i", "VI", "VII"], 50),
    (160, "D", "major", ["D", "G", "D", "A"], ["I", "IV", "I", "V"], 44),
    (174, "C#", "minor", ["C♯m", "C♯m", "A", "B"], ["i", "i", "VI", "VII"], 43),
]
IDS = [f"{bpm}-{home}-{mode}" for bpm, home, mode, *_ in CASES]


def drum_scores(track, report):
    out = {}
    for kind in ("kick", "snare", "hat"):
        want = [t for t, k in truth.drum_truth(track) if k == kind]
        got = [h["time"] for h in report["drums"]["hits"]
               if h["kind"] == kind or (kind == "hat" and h["kind"] == "open hat")]
        out[kind] = truth.score_hits(got, want)
    return out


def bass_scores(track, report):
    notes = report["bass"]["notes"]
    errors = [min((abs(n["start"] - t.start) for n in notes if n["pitch"] == t.pitch), default=1.0)
              for t in track.bass_notes]
    right = sum(e < 0.03 for e in errors)
    return right, len(notes) - right, [e for e in errors if e < 0.03]


@pytest.mark.parametrize("bpm,home,mode,chords,numerals,least", CASES, ids=IDS)
def test_tempo_key_and_bars(analysed, bpm, home, mode, chords, numerals, least):
    track, report, *_ = analysed(bpm, home, mode)
    assert report["tempo"]["bpm"] == bpm
    assert abs(report["tempo"]["bar_one"] - track.bar_one) < 0.015
    assert report["key"]["name"] == track.key.replace("#", "♯")
    assert report["key"]["strength"] == "strong"


@pytest.mark.parametrize("bpm,home,mode,chords,numerals,least", CASES, ids=IDS)
def test_808_line(analysed, bpm, home, mode, chords, numerals, least):
    track, report, *_ = analysed(bpm, home, mode)
    right, extra, timing = bass_scores(track, report)
    assert right >= least, f"{right} of 56 808 notes right"
    assert extra <= 10
    assert statistics.median(timing) < 0.01
    assert all(abs(n["cents"]) < 25 for n in report["bass"]["notes"] if n["cents"] is not None)
    slides = sum(len(n["slides"]) for n in report["bass"]["notes"])
    assert abs(slides - 14) <= 6, f"{slides} slides, 14 written"


@pytest.mark.parametrize("bpm,home,mode,chords,numerals,least", CASES, ids=IDS)
def test_drums(analysed, bpm, home, mode, chords, numerals, least):
    track, report, *_ = analysed(bpm, home, mode)
    scores = drum_scores(track, report)
    assert scores["kick"] == (35, 0)
    assert scores["snare"][0] == 14 and scores["snare"][1] <= 4
    assert scores["hat"][0] >= 135 and scores["hat"][1] <= 3
    assert report["drums"]["rough"] is False and len(report["drums"]["rolls"]) >= 2
    rows = report["drums"]["patterns"][0]["rows"]
    assert rows["snare"].replace("X", "x") == ". . . . . . . . x . . . . . . ."


@pytest.mark.parametrize("bpm,home,mode,chords,numerals,least", CASES, ids=IDS)
def test_chords_and_melody(analysed, bpm, home, mode, chords, numerals, least):
    track, report, *_ = analysed(bpm, home, mode)
    progression = report["chords"]["progression"]
    assert [c["name"] for c in progression] == chords
    assert [c["roman"] for c in progression] == numerals
    assert report["chords"]["loop_bars"] == 4 and report["chords"]["outlined"] is False
    found = report["chords"]["chords"]
    wanted = truth.chord_truth(track)
    assert len(found) <= len(wanted) + 2  # no flicker between chords

    tune = truth.melody_truth(track)
    notes = report["melody"]["notes"]
    right = sum(any(abs(n["start"] - t) < 0.03 and n["pitch"] == p for n in notes) for t, p in tune)
    assert right >= 78, f"{right} of {len(tune)} melody notes right"
    assert len(notes) - right <= 12


@pytest.mark.parametrize("bpm,home,mode,chords,numerals,least", CASES, ids=IDS)
def test_sections_files_and_recipe(analysed, bpm, home, mode, chords, numerals, least):
    track, report, text, folder, _ = analysed(bpm, home, mode)
    assert [(s["bars"][0], s["name"]) for s in report["arrangement"]] == [(1, "intro"), (3, "full beat")]
    assert report["arrangement"][1]["bars"][1] >= 16
    assert set(report["stems"]["share"]) == {"drums", "bass", "other", "vocals"}

    for heading in ("TEMPO", "KEY", "808 LINE", "DRUMS", "CHORDS", "MELODY", "SOUND", "MIX", "SECTIONS"):
        assert f"\n{heading}" in text, heading
    recipe = (folder / "recipe.md").read_text()
    for heading in ("Set up the project", "Drums", "The 808", "Chords and melody", "Arrangement", "Mix",
                    "Make it yours"):
        assert f". {heading}\n" in recipe, heading

    # Every MIDI file has the tempo and starts on the same bar, so they line up.
    start_bar = report["bass"]["midi_starts_at_bar"]
    beat = 60 / bpm
    for name, first_time in (("808.mid", report["bass"]["notes"][0]["start"]),
                             ("drums.mid", report["drums"]["hits"][0]["time"]),
                             ("melody.mid", report["melody"]["notes"][0]["start"])):
        song = mido.MidiFile(str(folder / name))
        tempo = next(m for m in song.tracks[0] if m.type == "set_tempo")
        assert round(mido.tempo2bpm(tempo.tempo)) == bpm, name
        ticks = 0
        for message in song.tracks[1]:
            ticks += message.time
            if message.type == "note_on" and message.velocity > 0:
                break
        expected = (first_time - track.bar_one) / beat - 4 * (start_bar - 1)
        assert abs(ticks / song.ticks_per_beat - expected) < 0.1, name
    assert (folder / "chords.mid").is_file() and (folder / "keys.mid").is_file()


def test_sound_and_mix(analysed):
    _, report, *_ = analysed(140, "F", "minor")
    eight08 = report["sound"]["808"]
    assert eight08["layered"] is False and eight08["sub_width"] < 0.05
    # The example's 808 starts 4 semitones high and falls back within ~30 ms. That's
    # quicker than one cycle of the note, so it reads smaller: "at least" in the report.
    drop = eight08["pitch_drop"]
    assert drop and drop["share"] >= 0.3 and 1 <= drop["semitones"] <= 4 and drop["ms"] <= 60
    assert any(c.startswith("Pitch drop:") and "at least" in c for c in eight08["notes"])
    assert -14 < report["mix"]["lufs"] < -11  # the example measures -12.6
    assert report["mix"]["balance"]["sub"] > 0.3  # an 808-heavy mix


def test_distorted(analysed):
    track, report, text, *_ = analysed(140, "F", "minor", distort=True, genre=(None, None, "distorted"))
    assert report["tempo"]["bpm"] == 140 and report["key"]["name"] == "F minor"
    right, extra, _ = bass_scores(track, report)
    assert right >= 44 and extra <= 10
    assert drum_scores(track, report)["kick"][0] == 35
    assert [c["name"] for c in report["chords"]["progression"]] == ["Fm", "Fm", "D♭", "E♭"]
    assert report["drums"]["check"] and "Check the drum pattern by ear" in text
    assert report["sound"]["808"]["harmonics_db"] > -12  # it hears the distortion


@pytest.mark.xfail(strict=True, reason="Known limit: distorted synths bleed into the drum stem and hide "
                                       "the snares. Needs a trained drum model (see the roadmap).")
def test_distorted_snares(analysed):
    track, report, *_ = analysed(140, "F", "minor", distort=True, genre=(None, None, "distorted"))
    assert drum_scores(track, report)["snare"][0] >= 10


def test_mp3_lines_up_like_the_wav(analysed):
    track, report, *_ = analysed(140, "F", "minor", fmt="mp3")
    assert report["tempo"]["bpm"] == 140 and report["key"]["name"] == "F minor"
    assert abs(report["tempo"]["bar_one"] - track.bar_one) < 0.01  # decoded gaplessly
    right, extra, _ = bass_scores(track, report)
    assert right >= 50 and extra <= 4
    scores = drum_scores(track, report)
    assert scores["kick"] == (35, 0) and scores["snare"][0] == 14 and scores["hat"][0] >= 135


def test_genre_picks_half_time(analysed):
    track, report, text, folder, _ = analysed(140, "F", "minor", genre=("hiphop", "lofi", None))
    assert report["tempo"]["bpm"] == 70 and report["genre"]["adjusted"]
    assert "Tempo: 70 BPM, not 140, since Lo-fi is usually 60–95 BPM." in text
    song = mido.MidiFile(str(folder / "808.mid"))
    assert round(mido.tempo2bpm(next(m for m in song.tracks[0] if m.type == "set_tempo").tempo)) == 70
    assert [c["name"] for c in report["chords"]["progression"]] == ["Fm", "D♭ / E♭"]
    assert "Lo-fi is usually 60–95 BPM." in (folder / "recipe.md").read_text()


def test_a_genre_out_of_range_changes_nothing(analysed):
    _, report, *_ = analysed(92, "A", "minor", genre=("hiphop", "drill", None))
    assert report["tempo"]["bpm"] == 92 and report["genre"]["adjusted"] == []  # 46 and 184 aren't drill


def test_five_minute_song_within_the_time_budget(analysed):
    track, report, _, _, seconds = analysed(140, "F", "minor", bars=172)
    assert track.mix.shape[1] / track.sr < 300
    assert seconds < 15 * 60, f"took {seconds / 60:.1f} minutes"
    assert report["tempo"]["bpm"] == 140 and report["key"]["name"] == "F minor"
    right, extra, _ = bass_scores(track, report)
    assert right >= 0.85 * len(track.bass_notes) and extra <= 0.1 * len(track.bass_notes)
    scores = drum_scores(track, report)
    assert scores["kick"][0] >= 0.98 * sum(k == "kick" for _, k in truth.drum_truth(track))


def test_same_answer_every_time(tmp_path):
    from utopialab import example
    from utopialab.pipeline import analyze

    path = tmp_path / "example_track.wav"
    example.save(example.make(bpm=160, tonic="D", mode="major"), path)
    first, *_ = analyze(path, tmp_path / "a", fresh=True, say=lambda _: None)
    second, *_ = analyze(path, tmp_path / "b", fresh=True, say=lambda _: None)
    for part in ("bass", "drums", "chords", "melody", "tempo", "key"):
        assert first[part] == second[part], part
    assert np.isclose(first["mix"]["lufs"], second["mix"]["lufs"])

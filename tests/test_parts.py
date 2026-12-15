"""Drums, chords, melody, mix and sound clues, checked against the example track."""

import librosa
import numpy as np
import pytest
from scipy import signal

from utopialab import bass, drums, example, harmony, mix, sound
from utopialab.vendor import basic_pitch

from truth import drum_truth, grid_for


@pytest.mark.parametrize("bpm", [92, 140, 174])
def test_drum_hits(bpm):
    track = example.make(bpm=bpm)
    hits = drums.find(track.parts["drums"].mean(axis=0), track.sr)
    truth = drum_truth(track)
    for kind, need in (("kick", 35), ("snare", 14), ("hat", 135)):
        want = [t for t, k in truth if k == kind]
        got = [h.time for h in hits if h.kind == kind or (kind == "hat" and h.kind == "open hat")]
        errors = [min(abs(g - t) for g in got) for t in want]
        assert sum(e < 0.025 for e in errors) >= need, kind
        assert np.median([e for e in errors if e < 0.025]) < 0.006, kind
        assert sum(not any(abs(g - t) < 0.025 for t in want) for g in got) == 0, f"extra {kind}s"


def test_drum_patterns_rolls_and_swing():
    track = example.make()
    placed = drums.placed(drums.find(track.parts["drums"].mean(axis=0), track.sr), grid_for(track))
    rolls = drums.rolls(placed)
    assert [r["bar"] for r in rolls] == [6, 10, 14] and {r["speed"] for r in rolls} == {"triplet"}
    swing = drums.swing(placed)
    assert swing is None or abs(swing - 50) < 3  # the example is straight
    rows = drums.grid_rows(placed, 4)  # m = 1: kick on the last 16th of beat 4, hats in 16ths at the end
    assert rows["kick"].replace("X", "x") == "x . . . . . x . . . . . . x . ."
    assert rows["snare"].replace("X", "x") == ". . . . . . . . x . . . . . . ."
    assert rows["hat"].replace("X", "x").endswith("x x x x")


def test_bundled_basic_pitch_is_complete():
    for name in ("nmp.onnx", "LICENSE", "NOTICE"):
        assert (basic_pitch.MODEL.parent / name).is_file()
    assert "Spotify" in (basic_pitch.MODEL.parent / "NOTICE").read_text()


@pytest.mark.parametrize("tonic,mode", [("F", "minor"), ("D", "major"), ("C#", "minor")])
def test_chords_and_melody(tonic, mode):
    track = example.make(tonic=tonic, mode=mode)
    grid = grid_for(track)
    played = harmony.transcribe(track.parts["other"].mean(axis=0), track.sr)
    bass_notes = bass.trace(track.parts["bass"].mean(axis=0), track.sr)
    chords = harmony.chords(played, bass_notes, grid, track.mix.shape[1] / track.sr)
    home = example.PITCH_CLASSES[tonic]
    by_bar = harmony.by_bar(chords, grid, 16)
    progression = example.PROGRESSIONS[mode]
    for bar, found in by_bar:
        root, quality = progression[(bar - 1) % 4]
        assert [(c.root, c.quality) for c in found] == [((home + root) % 12, "m" if quality == "min" else "")]
    assert harmony.loop_length(by_bar) == 4
    assert harmony.roman(found[0], home, mode) in ("VII", "V")  # bar 16: VII in minor, V in major

    tune = harmony.melody(played)
    beat = 60 / track.bpm
    steps = example.MELODIES[mode]
    truth = [(track.bar_one + b * 4 * beat + i * 0.5 * beat, 72 + home + s) for b in range(16)
             for i, s in enumerate(steps[(b % 2) * 8:(b % 2) * 8 + 8]) if s is not None]
    right = sum(any(abs(n.start - t) < 0.05 and n.pitch == p for n in tune) for t, p in truth)
    extra = sum(not any(abs(n.start - t) < 0.05 for t, _ in truth) for n in tune)
    assert right >= 78 and extra <= 8


def test_mix_measurements():
    sr = 44100
    t = np.arange(sr * 5) / sr
    tone = 0.1 * np.sin(2 * np.pi * 1000 * t)
    m = mix.measure(np.vstack([tone, tone]), sr)
    # BS.1770: a full-scale 1 kHz sine in both channels reads 0 LUFS, so this one reads -20.
    assert abs(m["lufs"] - 20 * np.log10(0.1)) < 0.2
    assert abs(m["true_peak_db"] + 20) < 0.2
    assert m["width"]["mids"] < 0.01  # identical channels are mono
    assert m["balance"]["mids"] > 0.95

    wide = mix.measure(np.vstack([tone, -tone]), sr)
    assert wide["width"]["mids"] > 0.99


def test_808_clues_spot_layers():
    track = example.make()
    stem = track.parts["bass"].astype(np.float64)
    notes = bass.trace(stem.mean(axis=0), track.sr)
    plain = sound.eight08(stem, track.sr, notes)
    assert not plain["layered"] and plain["sub_width"] < 0.01
    assert plain["harmonics_db"] > -20  # the example's 808 is a distorted sine

    # Add a distorted copy above 150 Hz, different in each ear: a wide top layer.
    highpass = signal.butter(4, 150, "high", fs=track.sr, output="sos")
    fuzz = signal.sosfilt(highpass, np.tanh(6 * stem.mean(axis=0)))
    layered = stem + 0.3 * np.vstack([fuzz, np.roll(fuzz, 40)])
    clues = sound.eight08(layered, track.sr, notes)
    assert clues["layered"] and clues["sub_width"] < 0.05
    assert any(line.startswith("Layers:") for line in clues["notes"])


def test_stacked_notes_tell_chords_from_lines():
    line = [harmony.Note(i * 0.5, i * 0.5 + 0.4, 60 + i % 5, 90) for i in range(16)]
    pad = line + [harmony.Note(0.0, 8.0, p, 80) for p in (48, 52, 55)]
    assert harmony.stacked(line) == 0.0
    assert harmony.stacked(pad) > 0.8
    assert harmony.stacked([]) == 0.0


def _burst(sr, seconds, make):
    t = np.arange(int(seconds * sr)) / sr
    return (make(t) * np.exp(-t * 40)).astype(np.float32)


def _on_beats(sound, sr, bpm=120, bars=4):
    beat = 60 / bpm
    y = np.zeros(int((bars * 4 * beat + 1) * sr), dtype=np.float32)
    for i in range(bars * 4):
        start = int((0.5 + i * beat) * sr)
        y[start:start + len(sound)] += sound
    return y


def test_metronome_clicks_are_percussion_not_snares():
    """A pitched click on every beat (a metronome, a rim) isn't a snare; a noise
    burst in the same place is."""
    sr = 22050
    rng = np.random.default_rng(0)
    click = _burst(sr, 0.08, lambda t: 0.6 * np.sin(2 * np.pi * 1400 * t) + 0.3 * np.sin(2 * np.pi * 2800 * t))
    noise = _burst(sr, 0.15, lambda t: 0.6 * rng.standard_normal(len(t)))
    clicks = drums.counts(drums.find(_on_beats(click, sr), sr))
    assert "snare" not in clicks and clicks.get("perc", 0) >= 14
    snares = drums.counts(drums.find(_on_beats(noise, sr), sr))
    assert snares.get("snare", 0) >= 14


def test_one_hat_gets_one_name():
    """The same hat on every eighth note is called the same thing every time."""
    sr = 22050
    rng = np.random.default_rng(1)
    hat = librosa.effects.preemphasis(rng.standard_normal(int(0.2 * sr)).astype(np.float32), coef=0.99)
    hat = (hat / np.max(np.abs(hat)) * np.exp(-np.arange(len(hat)) / sr * 30)).astype(np.float32)
    y = np.zeros(int(5 * sr), dtype=np.float32)
    for i in range(16):
        start = int((0.5 + i * 0.25) * sr)
        y[start:start + len(hat)] += hat * 0.5
    kinds = {h.kind for h in drums.find(y, sr) if h.kind in ("hat", "open hat")}
    assert len(kinds) == 1

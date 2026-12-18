"""Vital presets built from a stem's measurements (patches.py)."""
import numpy as np
import pytest

from utopialab import patches

SR = 22050


def _808(notes, drive=3.0):
    """A distorted 808 stem: each note a falling-pitch sine, driven."""
    y = np.zeros(int(SR * (max(n["end"] for n in notes) + 0.5)))
    for n in notes:
        t = np.arange(int((n["end"] - n["start"]) * SR)) / SR
        f = 440 * 2 ** ((n["pitch"] - 69) / 12)
        tone = np.sin(2 * np.pi * f * t) * np.exp(-t / 1.5)
        i = int(n["start"] * SR)
        y[i:i + len(t)] += np.tanh(drive * tone) * (n.get("gain", 1.0))
    return y


NOTES = [{"start": 0.0, "end": 0.5, "pitch": 36}, {"start": 0.5, "end": 1.9, "pitch": 33, "gain": 1.0},
         {"start": 1.9, "end": 2.6, "pitch": 31, "slides": [{"to": 36}]}, {"start": 2.6, "end": 3.2, "pitch": 36,
                                                                           "gain": 0.3}]


def test_the_overtones_of_a_driven_808_are_odd_ones():
    levels = patches.overtones(_808(NOTES), SR, NOTES)
    assert levels[0] == pytest.approx(1)
    assert levels[2] > 0.2 and levels[1] < 0.05      # tanh adds odd overtones (3rd), not even ones


def test_the_sampled_hit_is_a_long_loud_note_without_a_slide():
    hit = patches.clean_hit(_808(NOTES), SR, NOTES)
    assert hit["pitch"] == 33


def test_both_808_presets():
    clues = {"fade_db_per_s": -6.0, "pitch_drop": {"semitones": 3.0, "ms": 120, "share": 0.5}, "glide_ms": 50}
    synth, sampler = patches.eight08(_808(NOTES), SR, NOTES, clues, "Test")
    s = synth.s
    assert s["env_1_decay"] ** 4 == pytest.approx(7.0)                   # 42 / 6 dB a second
    assert s["modulations"][0] == {"source": "env_2", "destination": "osc_1_transpose"}
    assert s["modulation_1_amount"] * 96 == pytest.approx(3.0)
    assert s["polyphony"] == 1 and s["legato"] == 0
    t = sampler.s
    assert t["sample_on"] == 1 and t["osc_1_on"] == 0 and t["sample_transpose"] == 60 - 33
    assert t["sample"]["length"] == pytest.approx(1.4 * SR, rel=0.01)

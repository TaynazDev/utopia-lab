"""Vital presets written from code (vital.py), and, where Vital is installed, heard through it."""
import base64
import json

import numpy as np
import pytest

from utopialab import vital


def test_a_preset_is_vitals_json_with_our_settings_in_its_scales():
    p = vital.Preset("Test lead", "made by a test")
    p.oscillator(1, "saw", level=0.25, voices=7, detune=36).envelope(0.5, 1.0, 0.5, 0.0081).filter(440).mono(glide=0.25)
    d = json.loads(p.json())
    s = d["settings"]
    assert d["preset_name"] == "Test lead" and d["author"] == "utopia.lab"
    assert s["osc_1_level"] == pytest.approx(0.5)            # gain 0.25 -> its square root
    assert s["osc_1_unison_voices"] == 7 and s["osc_1_unison_detune"] == pytest.approx(6.0)
    assert s["env_1_attack"] ** 4 == pytest.approx(0.5)     # seconds -> fourth root
    assert s["env_1_release"] == pytest.approx(0.3)
    assert s["filter_1_on"] == 1 and s["filter_1_cutoff"] == pytest.approx(69)   # 440 Hz is MIDI note 69
    assert s["polyphony"] == 1 and s["portamento_time"] == pytest.approx(-2)      # 2 ** -2 s


def test_a_wavetable_is_one_cycle_of_2048_floats():
    p = vital.Preset("t").oscillator(2, "square")
    frame = p.s["wavetables"][1]["groups"][0]["components"][0]["keyframes"][0]["wave_data"]
    wave = np.frombuffer(base64.b64decode(frame), dtype="<f4")
    assert len(wave) == 2048 and wave[10] == 1 and wave[-10] == -1


def test_a_sample_is_stored_in_the_preset():
    sr = 22050
    hit = np.sin(2 * np.pi * 55 * np.arange(sr) / sr)
    p = vital.Preset("t").sample(hit, sr, "808 hit", transpose=27)
    smp = p.s["sample"]
    pcm = np.frombuffer(base64.b64decode(smp["samples"]), dtype="<i2")
    assert smp["length"] == sr and smp["sample_rate"] == sr and len(pcm) == sr
    assert p.s["sample_on"] == 1 and p.s["sample_keytrack"] == 1 and p.s["sample_transpose"] == 27


def test_an_unknown_setting_is_refused():
    with pytest.raises(KeyError):
        vital.Preset("t").set(not_a_setting=1)


@pytest.mark.slow
@pytest.mark.skipif(not vital.available(), reason="Vital's Audio Unit or pedalboard isn't installed")
def test_vital_plays_it_as_written():
    import librosa

    sr = 44100

    def pitch(a):
        return float(np.median(librosa.yin(a.mean(0)[int(0.2 * sr):int(0.7 * sr)], fmin=50, fmax=2000, sr=sr)))

    a = vital.render(vital.Preset("t").oscillator(1, "sine").envelope(0.5, 1, 1, 0.05), [(0, 1.5, 57)], 2.0)
    level = np.sqrt(np.convolve(a.mean(0) ** 2, np.ones(441) / 441, "same"))
    assert abs(np.argmax(level > 0.9 * level[sr]) / sr - 0.5) < 0.1       # the 0.5 s attack
    assert pitch(a) == pytest.approx(220, rel=0.01)                         # A3

    hit = np.sin(2 * np.pi * 110 * np.arange(sr) / sr)                      # a 110 Hz recording (note 45)
    p = vital.Preset("t").set(osc_1_on=0).sample(hit, sr, "110 Hz", transpose=60 - 45).envelope(0.001, 1, 1, 0.05)
    assert pitch(vital.render(p, [(0, 1, 45)], 1.0)) == pytest.approx(110, rel=0.01)

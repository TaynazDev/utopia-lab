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


def test_a_slow_wide_pad_swells_rings_and_spreads():
    from utopialab import patches

    p = patches.pad({"attack_s": 0.9, "sustain": 0.7, "release_s": 2.86, "tilt_db_oct": -12.0},
                    {"width": 0.3, "brightness_hz": 900}, "Song")
    s = p.s
    assert p.data["preset_name"] == "Song pad"
    assert abs(s["env_1_attack"] ** 4 - 1.0) < 1e-6           # 0.9 s to 90% is a 1 s attack in Vital
    assert abs(s["env_1_release"] ** 4 - 2.0) < 1e-6          # 60 dB in 2.86 s is a 2 s release
    assert abs(s["env_1_sustain"] - 0.7) < 1e-6
    assert s["osc_1_unison_voices"] == 8 and s["chorus_on"] == 1.0 and s["polyphony"] == 8.0
    assert s["reverb_on"] == 1.0 and s["reverb_dry_wet"] == 0.3
    assert 110 < s["filter_1_cutoff"] < 120                    # dull overtones need an open filter for 900 Hz


def test_pad_cutoff_and_reverb_follow_what_vital_measured():
    from utopialab import patches

    note = lambda hz: 69 + 12 * np.log2(hz / 440)
    assert abs(note(patches.pad_cutoff(1245, -1.5)) - 76) < 0.01
    assert abs(note(patches.pad_cutoff(1196, -8.0)) - 100) < 0.01
    assert 72 < note(patches.pad_cutoff(1183, -1.8)) < 80        # ETHANOL's synths: not 4.7 kHz
    assert abs(patches.reverb_decay(1.46) - 0.07) < 0.1         # stored 0 rings about 1.5 s
    assert abs(patches.reverb_decay(4.96) - 2.0) < 0.1


def test_a_narrow_quick_chord_part_stays_tight():
    from utopialab import patches

    s = patches.pad({"attack_s": 0.01, "sustain": None, "release_s": 0.2, "tilt_db_oct": None},
                    {"width": 0.02, "brightness_hz": 3000}, "Song").s
    assert s["osc_1_unison_voices"] == 1 and s["chorus_on"] == 0.0
    assert s["env_1_sustain"] == 1.0 and s["reverb_dry_wet"] == 0.12


def test_nothing_measured_still_gives_a_pad():
    from utopialab import patches

    s = patches.pad(None, None, "Song").s
    assert s["osc_1_on"] == 1.0 and s["polyphony"] == 8.0


def test_every_analysis_writes_starting_presets_and_spares_hand_cut_ones(tmp_path):
    import json
    from types import SimpleNamespace

    from test_pads import _pad
    from utopialab import pipeline

    bass = _808(NOTES)
    pad, chord_notes = _pad()
    parts = {"bass": SimpleNamespace(samples=bass[None, :], sr=SR, mono=lambda sr=None: bass),
             "other": SimpleNamespace(samples=pad, sr=SR)}
    data = {"source": {"file": "Song.mp3"}, "bass": {"notes": NOTES},
            "melody": {"notes": chord_notes},
            "sound": {"808": None, "synths": {"width": 0.2, "brightness_hz": 1200}}}
    mine = tmp_path / "Vital" / "Song 808 (sampled).vital"
    mine.parent.mkdir()
    mine.write_text("hand cut")

    made = pipeline._presets(tmp_path, parts, data, chord_notes)
    assert made == {"808": "Song 808.vital", "808 hit": "Song 808 hit.vital", "lead": "Song lead.vital",
                    "pad": "Song pad.vital"}
    for f in made.values():
        assert json.loads((tmp_path / "Vital" / f).read_text())["settings"]
    assert mine.read_text() == "hand cut"


def test_no_chords_no_pad_and_a_failure_never_stops_the_analysis(tmp_path):
    from types import SimpleNamespace

    from utopialab import pipeline

    bass = _808(NOTES)
    parts = {"bass": SimpleNamespace(samples=bass[None, :], sr=SR, mono=lambda sr=None: bass)}
    data = {"source": {"file": "Song.mp3"}, "bass": {"notes": NOTES}, "sound": {}}
    assert "pad" not in pipeline._presets(tmp_path, parts, data, [])
    broken = pipeline._presets(tmp_path, {}, data, [])
    assert "error" in broken


def _lead(notes, release=0.3, slope=-6.0):
    """A saw-like lead: each note's overtones fall `slope` dB an octave, and it fades
    60 dB in `release` seconds after the note ends."""
    end = max(n["end"] for n in notes) + release + 1.0
    y = np.zeros(int(SR * end))
    for n in notes:
        f = 440 * 2 ** ((n["pitch"] - 69) / 12)
        t = np.arange(int((n["end"] - n["start"] + release) * SR)) / SR
        tone = sum(k ** (slope / 6.02) * np.sin(2 * np.pi * k * f * t) for k in range(1, 30) if k * f < SR / 2)
        env = np.where(t < n["end"] - n["start"], 1.0, 10 ** (-3 * (t - (n["end"] - n["start"])) / release))
        i = int(n["start"] * SR)
        y[i:i + len(t)] += 0.3 * tone * env
    return np.stack([y, y])


def test_tilting_overtones_reaches_a_brightness():
    levels = 1 / np.arange(1, 33)
    for target in (500, 1200, 3000):
        got = patches._brightness(patches.tilt_to(levels, [60, 64, 67], target), [60, 64, 67])
        assert abs(np.log(got / target)) < 0.05


def test_a_lead_with_rests_gets_its_release_measured():
    notes = [{"start": 0.2 + i * 0.9, "end": 0.6 + i * 0.9, "pitch": 60 + (i % 3) * 2} for i in range(8)]
    p = patches.lead(_lead(notes, release=0.3), SR, notes, {"width": 0.0}, "Song")
    s = p.s
    assert p.data["preset_name"] == "Song lead"
    assert s["polyphony"] == 1.0 and s["legato"] == 1.0 and s["osc_1_unison_voices"] == 1
    assert 0.15 < s["env_1_release"] ** 4 * 1.43 < 0.5          # about 0.3 s to fade 60 dB
    assert s["env_1_attack"] ** 4 < 0.05


def test_a_line_that_never_rests_gets_a_quick_clean_envelope():
    notes = [{"start": i * 0.25, "end": (i + 1) * 0.25, "pitch": 60 + (i % 4)} for i in range(24)]
    p = patches.lead(_lead(notes, release=2.0), SR, notes, {"width": 0.3}, "Song")
    assert abs(p.s["env_1_release"] ** 4 - 0.12 / 1.43) < 1e-6
    assert abs(p.s["env_1_attack"] ** 4 - 0.005 / 0.9) < 1e-6
    assert p.s["osc_1_unison_voices"] == 5 and "can't be measured" in p.data["comments"]


def _plucks(notes, fade_db_s=30.0, darken=True):
    """Plucked notes: each fades `fade_db_s` dB a second while held, and its upper
    overtones fade faster than the fundamental when `darken`."""
    y = np.zeros(int(SR * (max(n["end"] for n in notes) + 0.5)))
    tau = 20 * np.log10(np.e) / fade_db_s
    for n in notes:
        f = 440 * 2 ** ((n["pitch"] - 69) / 12)
        t = np.arange(int((n["end"] - n["start"]) * SR)) / SR
        tone = sum(np.exp(-t * (k - 1) * 4.0 if darken else 0 * t) / k * np.sin(2 * np.pi * k * f * t)
                   for k in range(1, 20) if k * f < SR / 2)
        i = int(n["start"] * SR)
        y[i:i + len(t)] += 0.3 * tone * np.exp(-t / tau) * np.minimum(1, t / 0.002)
    return np.stack([y, y])


PLUCKED = [{"start": 0.1 + i * 0.5, "end": 0.55 + i * 0.5, "pitch": 60 + (i % 5) * 2} for i in range(10)]


def test_plucks_are_heard_fading_and_darkening():
    from utopialab import sound

    got = sound.pluck(_plucks(PLUCKED, fade_db_s=30.0), SR, PLUCKED)
    assert got["plucky"] and 22 < got["fade_db_s"] < 38
    assert got["darkens_oct"] > 0.2


def test_a_held_synth_is_not_a_pluck():
    from utopialab import sound

    got = sound.pluck(_plucks(PLUCKED, fade_db_s=0.5, darken=False), SR, PLUCKED)
    assert not got["plucky"] and abs(got["darkens_oct"]) < 0.1


def test_a_pluck_preset_fades_and_sweeps_from_bright_to_dark():
    from utopialab import sound

    stem = _plucks(PLUCKED, fade_db_s=30.0)
    p = patches.pluck(stem, SR, PLUCKED, sound.pluck(stem, SR, PLUCKED), {"width": 0.0}, "Song")
    s = p.s
    assert p.data["preset_name"] == "Song pluck"
    assert len(s["wavetables"][0]["groups"][0]["components"][0]["keyframes"]) == 2
    assert s["env_1_sustain"] == 0.0 and 0.8 < s["env_1_decay"] ** 4 < 1.6    # 34 / ~30 dB a second
    assert s["osc_1_wave_frame"] == 256.0 and s["polyphony"] == 8.0
    sweep = [m for m in s["modulations"] if m.get("destination") == "osc_1_wave_frame"]
    assert sweep and sweep[0]["source"] == "env_2"


def test_a_plucked_melody_gets_a_pluck_not_a_lead(tmp_path):
    from types import SimpleNamespace

    from utopialab import pipeline

    stem = _plucks(PLUCKED, fade_db_s=30.0)
    parts = {"other": SimpleNamespace(samples=stem, sr=SR)}
    data = {"source": {"file": "Song.mp3"}, "bass": {"notes": []}, "melody": {"notes": PLUCKED}, "sound": {}}
    made = pipeline._presets(tmp_path, parts, data, [])
    assert made == {"pluck": "Song pluck.vital"}

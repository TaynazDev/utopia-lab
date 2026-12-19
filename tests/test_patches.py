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


def test_the_sampled_hit_is_the_first_loud_held_note_without_a_slide():
    hit = patches.clean_hit(_808(NOTES), SR, NOTES)
    assert hit["pitch"] == 36
    later = [{**NOTES[0], "end": 0.3}] + NOTES[1:]          # too short to read: the next one
    assert patches.clean_hit(_808(later), SR, later)["pitch"] == 33


def test_both_808_presets():
    clues = {"fade_db_per_s": -6.0, "pitch_drop": {"semitones": 3.0, "ms": 120, "share": 0.5}, "glide_ms": 50}
    synth, sampler = patches.eight08(_808(NOTES), SR, NOTES, clues, "Test")
    s = synth.s
    assert s["env_1_decay"] ** 4 == pytest.approx(7.0)                   # 42 / 6 dB a second
    assert s["modulations"][0] == {"source": "env_2", "destination": "osc_1_transpose"}
    assert s["modulation_1_amount"] * 96 == pytest.approx(3.0)
    assert s["polyphony"] == 1 and s["legato"] == 0
    # The real hit's first moment layered over the body: the sampler plays it (180 ms here,
    # 1.5 times the drop) and fades, while envelope 3 brings the body in over it.
    assert s["sample_on"] == 1 and s["sample_loop"] == 0
    assert s["sample"]["length"] == pytest.approx((0.18 + patches.HANDOVER) * SR, rel=0.02) or \
        s["sample"]["length"] == pytest.approx((patches.ATTACK_LONGEST + patches.HANDOVER) * SR, rel=0.02)
    assert s["osc_1_level"] == 0 and {"source": "env_3", "destination": "osc_1_level"} in s["modulations"]
    assert "the real hit" in synth.data["comments"]
    t = sampler.s
    assert t["sample_on"] == 1 and t["osc_1_on"] == 0 and t["sample_transpose"] == 60 - 36
    assert t["sample"]["length"] == pytest.approx(0.5 * SR, rel=0.02)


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
    # A plain saw: its one voice is heard, whatever width the clues guessed.
    assert p.s["osc_1_unison_voices"] == 1 and "can't be measured" in p.data["comments"]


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


def _saws(chords, voices, cents, sr=44100, hiss=0.02):
    """Chords of band-limited saws, each note `voices` saws spread evenly over +-cents."""
    length = max(e for _, e, _ in chords) + 0.2
    t = np.arange(int(length * sr)) / sr
    y = np.random.default_rng(1).standard_normal(len(t)) * hiss
    for start, end, pitches in chords:
        on = (t >= start) & (t < end)
        for pitch in pitches:
            for i, c in enumerate(np.linspace(-cents, cents, voices) if voices > 1 else [0.0]):
                f = 440 * 2 ** ((pitch - 69) / 12) * 2 ** (c / 1200)
                for k in range(1, int(sr / 2 / f)):
                    y[on] += np.sin(2 * np.pi * k * f * t[on] + 0.7 * i * k) / k / voices / len(pitches)
    notes = [{"start": s, "end": e, "pitch": p} for s, e, ps in chords for p in ps]
    return y, notes


SAW_CHORDS = [(0.0, 1.2, (61, 64, 68)), (1.2, 2.4, (57, 61, 64)), (2.4, 3.6, (59, 63, 66, 71))]


@pytest.mark.parametrize("voices, cents", [(7, 25), (7, 50), (2, 7)])
def test_how_far_a_saws_voices_are_detuned_is_heard(voices, cents):
    from utopialab import sound

    y, notes = _saws(SAW_CHORDS, voices, cents)
    found = sound.detune(y, 44100, notes)
    true = cents * float(np.sqrt(np.mean(np.linspace(-1, 1, voices) ** 2)))   # the voices' spread
    assert found["cents"] == pytest.approx(true, abs=1.5)
    assert found["supersaw"] == (voices == 7)


def test_a_plain_saw_is_not_a_supersaw():
    from utopialab import sound

    y, notes = _saws(SAW_CHORDS, 1, 0)
    found = sound.detune(y, 44100, notes)
    assert found["cents"] < 3 and not found["supersaw"]


def test_a_wide_detune_makes_a_supersaw_with_vitals_matching_setting():
    narrow = patches.pad({"tilt_db_oct": -6}, {"width": 0.2}, "Song", {"cents": 7.0, "supersaw": False})
    wide = patches.pad({"tilt_db_oct": -6}, {"width": 0.2}, "Song", {"cents": 35.0, "supersaw": True})
    assert narrow.data["preset_name"] == "Song pad" and wide.data["preset_name"] == "Song supersaw"
    assert wide.s["osc_1_unison_voices"] == 7 and narrow.s["osc_1_unison_voices"] == 3
    # Vital at 7 voices: detune 30 reads 31.7 cents, 40 reads 41.6 (measured).
    assert wide.s["osc_1_unison_detune"] ** 2 == pytest.approx(33.3, abs=0.5)
    line = [{"start": i * 0.5, "end": (i + 1) * 0.5, "pitch": 60 + (i % 4)} for i in range(8)]
    lead = patches.lead(_lead(line), SR, line, None, "Song", {"cents": 35.0, "supersaw": True})
    assert lead.data["preset_name"] == "Song supersaw lead" and lead.s["osc_1_unison_voices"] == 7
    assert patches.pad({"tilt_db_oct": -6}, {"width": 0.0}, "Song", {"cents": 1.0, "supersaw": False}) \
        .s["osc_1_unison_voices"] == 1


def test_a_supersaw_chord_part_is_saved_as_a_supersaw_and_replaces_the_old_pad(tmp_path):
    from types import SimpleNamespace

    from utopialab import harmony, pipeline

    y, notes = _saws(SAW_CHORDS, 7, 40)
    played = [harmony.Note(n["start"], n["end"], n["pitch"], 100) for n in notes]
    parts = {"other": SimpleNamespace(samples=y[None, :], sr=44100)}
    data = {"source": {"file": "Song.mp3"}, "bass": {"notes": []}, "melody": {"notes": []},
            "sound": {"synths": {"width": 0.3, "brightness_hz": 2000}}}
    old = tmp_path / "Vital" / "Song pad.vital"
    old.parent.mkdir()
    old.write_text("from before")
    made = pipeline._presets(tmp_path, parts, data, played)
    assert made == {"supersaw": "Song supersaw.vital"}
    assert not old.exists()


def test_a_preset_is_built_from_the_first_clear_note_and_says_which():
    # The first notes are too short to read; the first long one is a held E4 after a rest.
    notes = [{"start": 0.3 + i * 0.1, "end": 0.4 + i * 0.1, "pitch": 60 + (i % 3)} for i in range(6)]
    notes += [{"start": 1.4, "end": 2.4, "pitch": 64}, {"start": 2.4, "end": 3.4, "pitch": 62}]
    picked = patches.cleanest(_lead(notes), SR, notes)
    assert [(n["start"], n["pitch"]) for n in picked] == [(1.4, 64)]
    p = patches.lead(_lead(notes), SR, notes, None, "Song")
    assert "E4 at 0:01.4" in p.data["comments"]


def _stack(sr=SR, seed=2):
    """A song like ETHANOL: a square-wave intro lead (0-6 s), then a saw melody doubled an
    octave down (6-20 s) over a note held the whole time (C3, 48). Stereo, a little wide."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(20 * sr)) / sr
    y = np.zeros((2, len(t)))

    def saw(f, tt, square=False):
        top = int(sr / 2 / f)
        ks = range(1, top, 2) if square else range(1, top)
        return sum(np.sin(2 * np.pi * k * f * tt) / k for k in ks)

    tune, under = [], []
    tunes = [64, 67, 65, 62, 60, 64, 67, 69]
    for i, start in enumerate(np.arange(0, 19.5, 0.5)):
        pitch = tunes[i % len(tunes)]
        on = (t >= start) & (t < start + 0.45)
        f = 440 * 2 ** ((pitch - 69) / 12)
        if start < 6:
            y[:, on] += 0.3 * saw(f, t[on], square=True)
        else:
            y[0, on] += 0.3 * saw(f, t[on]) + 0.25 * saw(f / 2, t[on])
            y[1, on] += 0.3 * saw(f * 1.003, t[on]) + 0.25 * saw(f / 2 * 0.997, t[on])
            under.append({"start": float(start), "end": float(start + 0.45), "pitch": pitch - 12})
        tune.append({"start": float(start), "end": float(start + 0.45), "pitch": pitch})
    held = (t >= 6)
    y[:, held] += 0.35 * saw(440 * 2 ** ((48 - 69) / 12), t[held])
    y += rng.standard_normal(y.shape) * 0.002
    return y, tune, under


def test_octaves_stacked_on_the_tune_are_layers_and_chords_are_not():
    y, tune, under = _stack()
    assert patches.stacked(tune, under)
    _, chords = _saws(SAW_CHORDS, 1, 0)
    melody = [{"start": 0.3, "end": 0.6, "pitch": 76}, {"start": 1.5, "end": 1.8, "pitch": 74}]
    assert not patches.stacked(melody, chords)


def test_the_sound_is_cut_where_it_changes():
    y, _, _ = _stack()
    parts = patches.sections(y.mean(axis=0), SR)
    assert len(parts) == 2 and parts[0][1] == pytest.approx(6.0, abs=patches.STEP)


def test_a_stack_becomes_one_wide_super_synth_from_its_main_sound():
    from utopialab import vital

    y, tune, under = _stack()
    split = patches.layers(y, SR)
    preset = patches.super_synth(y, SR, tune, {}, "Song", split=split)
    s = preset.data["settings"]
    assert preset.data["preset_name"] == "Song super synth"
    assert s["osc_1_on"] == 1.0 and s["osc_3_on"] == 1.0       # a solid middle and a wide top
    assert s["osc_3_stereo_spread"] > s["osc_1_stereo_spread"]
    assert s["osc_3_unison_voices"] == 7.0
    at = preset.data["comments"].split(" at 0:")[1]
    assert float(at[:4]) >= 6.0                                # the main sound, not the intro
    assert isinstance(preset, vital.Preset)


def test_a_note_held_under_the_stack_gets_its_own_gliding_preset():
    y, tune, under = _stack()
    preset = patches.held_part(y, SR, {}, "Song")
    assert preset.data["preset_name"] == "Song held"
    assert "C3" in preset.data["comments"]
    assert preset.data["settings"]["polyphony"] == 1.0
    assert preset.data["settings"]["portamento_time"] > -10


def test_a_stacked_song_gets_a_super_synth_in_place_of_its_lead_and_pad(tmp_path):
    from types import SimpleNamespace

    from utopialab import harmony, pipeline

    y, tune, under = _stack()
    played = [harmony.Note(n["start"], n["end"], n["pitch"], 100) for n in tune + under]
    parts = {"other": SimpleNamespace(samples=y, sr=SR)}
    data = {"source": {"file": "Song.mp3"}, "bass": {"notes": []}, "melody": {"notes": tune},
            "sound": {"synths": {"width": 0.1, "brightness_hz": 1500}}}
    (tmp_path / "Vital").mkdir()
    for old in ("lead", "pad"):
        (tmp_path / "Vital" / f"Song {old}.vital").write_text("from before")
    made = pipeline._presets(tmp_path, parts, data, played)
    assert made == {"super synth": "Song super synth.vital", "held": "Song held.vital",
                    "intro synth": "Song intro synth.vital"}            # it opens on a square-wave lead
    assert sorted(f.name for f in (tmp_path / "Vital").iterdir()) == [
        "Song held.vital", "Song intro synth.vital", "Song super synth.vital"]


def test_the_intro_played_on_another_synth_gets_its_own_preset():
    y, tune, _ = _stack()
    preset = patches.intro_synth(y, SR, tune, {}, "Song")
    assert preset.data["preset_name"] == "Song intro synth"
    assert "from the intro's first note (E4 at 0:00.0)" in preset.data["comments"]


def test_a_song_that_opens_on_its_main_sound_has_no_intro_synth():
    y, tune, _ = _stack()
    later = y[:, int(6 * SR):]
    shifted = [{**n, "start": n["start"] - 6, "end": n["end"] - 6} for n in tune if n["start"] >= 6]
    assert patches.intro_synth(later, SR, shifted, {}, "Song") is None


def test_in_a_shared_bass_stem_the_808_is_its_cleanest_dropping_hit_and_the_synth_its_held_note():
    """808 hits on C#1 (each drops into place), one with a synth note over it, and a held
    synth note (B1) with no drop: the 808 comes from the clean hit, the synth from B1."""
    t = np.arange(int(6 * SR)) / SR
    y = np.zeros(len(t))
    hits = []
    for start in (0.0, 1.0, 2.0):
        on = (t >= start) & (t < start + 0.8)
        tt = t[on] - start
        f = 440 * 2 ** ((25 - 69) / 12) * 2 ** (4 * np.exp(-tt / 0.04) / 12)
        y[on] += np.tanh(2 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-tt / 0.6)
        hits.append({"start": start, "end": start + 0.8, "pitch": 25, "drop": {"semitones": 4, "ms": 120}})
    over = (t >= 0.0) & (t < 0.8)
    y[over] += 0.8 * np.sin(2 * np.pi * 440 * 2 ** ((47 - 69) / 12) * t[over])   # a synth over the first hit
    held = (t >= 3.5) & (t < 5.0)
    f = 440 * 2 ** ((35 - 69) / 12)
    y[held] += sum(np.sin(2 * np.pi * k * f * t[held]) / k for k in range(1, 8)) * 0.5
    notes = hits + [{"start": 3.5, "end": 5.0, "pitch": 35}]
    assert patches.cleanest_hit(y, SR, notes)["start"] in (1.0, 2.0)
    assert patches.low_note(y, SR, notes, (0, 6))["pitch"] == 35


def test_notes_that_swoop_up_into_place_are_heard():
    sr = 22050
    t = np.arange(int(6 * sr)) / sr
    pitch = np.full(len(t), 60.0)
    for start in (0.5, 2.5, 4.5):
        on = (t >= start) & (t < start + 0.5)
        pitch[on] -= 10 * np.exp(-(t[on] - start) / 0.08)
    f = 440 * 2 ** ((pitch - 69) / 12)
    y = sum(np.sin(2 * np.pi * k * np.cumsum(f) / sr) / k for k in range(1, 6))
    depth, seconds = patches.swoop(y, sr, 60)
    assert 5 <= depth <= 12 and 0.1 <= seconds <= 0.6
    assert patches.swoop(np.sin(2 * np.pi * 261.63 * t), sr, 60) is None    # a plain held note

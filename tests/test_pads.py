"""Reading a pad: how it swells in, what it holds, how it fades, and its tone colour."""
import numpy as np
import pytest

from utopialab import sound

SR = 22050


def _pad(attack=0.4, release=0.8, sustain=0.6, slope=-6.0, chords=((0.5, 2.5), (4.0, 6.0), (7.5, 9.5)),
         seconds=11.0):
    """A stereo pad: three-note chords with a set envelope and overtone slope (dB an octave)."""
    t = np.arange(int(seconds * SR)) / SR
    left, right = np.zeros_like(t), np.zeros_like(t)
    notes = []
    for s, e in chords:
        env = np.clip((t - s) / attack, 0, 1)
        env = np.where(t < s + attack, env, sustain + (1 - sustain) * np.exp(-(t - s - attack) / 0.2))
        after = t > e
        level_at_end = sustain + (1 - sustain) * np.exp(-(e - s - attack) / 0.2)
        env = np.where(after, level_at_end * 10 ** (-60 / 20 * (t - e) / release), env)
        env[t < s] = 0
        for pitch in (57, 60, 64):
            f = 440 * 2 ** ((pitch - 69) / 12)
            wave = sum(k ** (slope / 6.02) * np.sin(2 * np.pi * k * f * t + k) for k in range(1, 30) if k * f < SR / 2)
            left += env * wave
            right += env * np.roll(wave, 37)                       # a little width
            notes.append({"start": s, "end": e, "pitch": pitch})
    x = np.stack([left, right]) / (np.abs(left).max() * 1.2)
    return x, notes


def test_chords_are_the_notes_that_start_together():
    notes = [{"start": 0.0, "end": 1.0}, {"start": 0.02, "end": 1.5}, {"start": 2.0, "end": 2.1},
             {"start": 3.0, "end": 4.0}]
    assert sound.chords_played(notes) == [(0.0, 1.5), (3.0, 4.0)]   # the 0.1 s blip is no chord


@pytest.mark.parametrize("attack,release", [(0.4, 0.8), (0.02, 0.3), (1.0, 2.0)])
def test_a_pad_s_attack_and_release_are_read(attack, release):
    x, notes = _pad(attack=attack, release=release)
    got = sound.pad(x, SR, notes)
    assert got["chords"] == 3
    assert abs(got["attack_s"] - 0.9 * attack) <= 0.05 + 0.15 * attack
    assert abs(got["release_s"] - release) <= 0.15 * release + 0.05


def test_its_sustain_and_tone_colour_are_read():
    x, notes = _pad(sustain=0.3, slope=-12.0)
    soft = sound.pad(x, SR, notes)
    x, notes = _pad(sustain=0.8, slope=-6.0)
    bright = sound.pad(x, SR, notes)
    assert abs(soft["sustain"] - 0.3) < 0.1 and abs(bright["sustain"] - 0.8) < 0.1
    assert abs(bright["tilt_db_oct"] - -6.0) <= 2.0
    assert abs(soft["tilt_db_oct"] - -12.0) <= 2.5


def test_silence_or_no_chords_reads_as_nothing():
    x, notes = _pad()
    assert sound.pad(np.zeros_like(x), SR, notes) is None
    assert sound.pad(x, SR, []) is None


def test_a_part_that_keeps_playing_between_chords_doesnt_read_as_a_long_release():
    x, notes = _pad(release=0.3)
    t = np.arange(x.shape[1]) / SR
    x = x + 0.3 * np.sin(2 * np.pi * 330 * t) * ((t > 2.6) & (t < 3.9))   # another line in the first gap
    got = sound.pad(x, SR, notes)
    assert got["release_s"] < 0.6

"""The lead-line reader and keeping only real notes from Basic Pitch (lead.py, harmony.py)."""

import numpy as np

from utopialab import harmony, lead, midi

SR = 22050


def _saw_line(notes, drive=6.0):
    """A detuned saw lead driven hard, like ETHANOL's synth in the drop."""
    out = []
    for pitch, length in notes:
        t = np.arange(int(length * SR)) / SR
        f = 440 * 2 ** ((pitch - 69) / 12)
        y = (2 * ((t * f) % 1) - 1) + 0.5 * (2 * ((t * f * 1.004) % 1) - 1)
        env = np.minimum(1, t / 0.005) * np.minimum(1, (len(t) - np.arange(len(t))) / (0.01 * SR))
        out.append(np.tanh(drive * y * env) * 0.3)
    return np.concatenate(out).astype(np.float32)


def test_a_distorted_saw_reads_as_its_notes_not_its_overtones():
    tune = [(62, 0.5), (60, 0.5), (59, 1.0), (60, 0.5), (57, 1.0)]
    y = _saw_line(tune)
    found = lead.line(y, SR)
    assert [n.pitch for n in found] == [p for p, _ in tune]
    starts = np.cumsum([0] + [length for _, length in tune[:-1]])
    assert max(abs(n.start - s) for n, s in zip(found, starts)) < 0.06


def test_one_pitch_struck_twice_stays_two_notes():
    # Two C4s back to back: the pitch never moves, so only the new start (from
    # Basic Pitch) and the short dip between them show it's played twice.
    y = _saw_line([(60, 0.6), (60, 0.6), (63, 0.6)])
    y[int(0.585 * SR):int(0.6 * SR)] = 0  # the 15 ms a synth's release takes before the retrigger
    held = [harmony.Note(0.0, 1.2, 60, 100), harmony.Note(1.2, 1.8, 63, 100)]
    heard = [harmony.Note(0.0, 0.6, 60, 90), harmony.Note(0.6, 1.2, 60, 90), harmony.Note(1.2, 1.8, 63, 90)]
    split = lead.split_repeats(y, SR, held, heard)
    assert [(n.pitch, round(n.start, 1)) for n in split] == [(60, 0.0), (60, 0.6), (63, 1.2)]
    # A start Basic Pitch hears right after the note begins is it being late, not a repeat.
    late = [harmony.Note(0.1, 1.2, 60, 90)]
    assert lead.split_repeats(y, SR, held, late) == held


def test_a_single_line_explains_its_overtones():
    line = [harmony.Note(0.0, 1.0, 60, 100)]
    played = [harmony.Note(0.0, 1.0, 60, 90), harmony.Note(0.01, 1.0, 72, 80),
              harmony.Note(0.02, 1.0, 79, 70), harmony.Note(0.0, 1.0, 64, 70)]
    assert harmony.explained(played, line) == [True, True, True, False]  # E4 is a real chord note
    assert abs(harmony.single_line_share(played, line) - 0.75) < 0.01


def test_a_pad_note_that_sits_on_an_overtone_is_not_the_line():
    # The pitch reader caught the pad's root for a moment; the pad's fifth an octave up
    # rings on for the bar. It's on an overtone, but it doesn't start and stop with it.
    line = [harmony.Note(0.0, 0.25, 48, 100)]
    played = [harmony.Note(0.0, 2.0, 67, 90)]
    assert harmony.explained(played, line) == [True]
    assert harmony.single_line_share(played, line) == 0.0


def test_snapping_puts_notes_on_the_grid_and_keeps_slides(tmp_path):
    import mido

    from utopialab.tempo import Grid

    grid = Grid(bpm=120.0, period=0.5, origin=0.0, alternatives=[], fit=1.0, bar_confidence=1.0)
    notes = [(0.013, 0.24, 36, 100),   # a 16th, slightly late
             (0.49, 1.03, 36, 100),    # slides into the next note: overlaps it
             (1.0, 1.49, 41, 100),
             (1.68, 1.84, 48, 100)]   # an 8th-note triplet (beat 3 and 1/3)
    midi.write(tmp_path / "a.mid", grid, [("808", midi.SYNTH_BASS, notes)], snap=True)
    track = mido.MidiFile(str(tmp_path / "a.mid")).tracks[1]
    now, on, off = 0, {}, {}
    for m in track:
        now += m.time
        if m.type == "note_on":
            on.setdefault(m.note, []).append(now)
        elif m.type == "note_off":
            off.setdefault(m.note, []).append(now)
    assert on[36] == [0, 480] and on[41] == [960]
    assert off[36][1] > on[41][0]  # still overlaps, so the 808 glides
    assert on[48] == [1600]  # 1600 ticks = 3 1/3 beats

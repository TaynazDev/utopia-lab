"""The terminal sounds (sounds.py)."""

import io
import wave

from utopialab import sounds


def test_sounds_are_made_once_and_quiet_enough(tmp_path, monkeypatch):
    monkeypatch.setenv("UTOPIA_MODELS", str(tmp_path / "models"))
    for name in sounds.MAKERS:
        path = sounds._file(name)
        with wave.open(str(path)) as w:
            length = w.getnframes() / sounds.SR
            assert w.getframerate() == sounds.SR
            if name == "open":  # bells: BELL_ROUNDS rounds, then one more under the pad
                assert abs(length - sounds.HOME_STEP * len(sounds.HOME_CHORDS) * (sounds.BELL_ROUNDS + 1)) < 0.01
            elif name == "slowing":  # about a minute of slowing, then one slow round
                assert sounds.SLOWING < length < sounds.SLOWING + 2 * sounds.SLOW_STEP * len(sounds.PAD_CHORDS)
            elif name.startswith("home"):  # one slow round
                assert abs(length - sounds.SLOW_STEP * len(sounds.PAD_CHORDS)) < 0.01
            elif name.startswith("screech"):  # a few seconds, plus a long reverb tail
                assert 3 < length < 15
            else:
                assert 0.03 < length < 2.0
        assert path.parent == tmp_path / "sounds"


def test_no_sound_outside_a_terminal_or_when_turned_off(monkeypatch):
    assert not sounds.enabled(io.StringIO())
    monkeypatch.setenv("UTOPIA_SOUNDS", "off")

    class Tty(io.StringIO):
        def isatty(self):
            return True

    assert not sounds.enabled(Tty())

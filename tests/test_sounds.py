"""The terminal sounds (sounds.py)."""

import io
import wave

from utopialab import sounds


def test_sounds_are_made_once_and_quiet_enough(tmp_path, monkeypatch):
    monkeypatch.setenv("UTOPIA_MODELS", str(tmp_path / "models"))
    for name in sounds.MAKERS:
        path = sounds._file(name)
        with wave.open(str(path)) as w:
            assert w.getframerate() == sounds.SR and 0.03 < w.getnframes() / sounds.SR < 2.0
        assert path.parent == tmp_path / "sounds"


def test_no_sound_outside_a_terminal_or_when_turned_off(monkeypatch):
    assert not sounds.enabled(io.StringIO())
    monkeypatch.setenv("UTOPIA_SOUNDS", "off")

    class Tty(io.StringIO):
        def isatty(self):
            return True

    assert not sounds.enabled(Tty())

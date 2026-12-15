"""utopia.lab's own little sounds for the terminal.

Made here in code (soft FM bells and a key click, in C♯ minor), written once to
WAV files, and played with macOS's built-in `afplay` without waiting for them.
Nothing is downloaded. Sounds only play in a terminal, and never when
UTOPIA_SOUNDS=off.

    open   when `utopia` shows its home screen: a rising bell chord
    tick   when a step finishes: a quiet key click
    done   when a track is ready: a quick bright arpeggio
    error  when something fails: two falling notes
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
VERSION = 1  # bump when a sound changes, so the saved WAVs are made again


def enabled(stream=None) -> bool:
    stream = stream or sys.stderr
    if os.environ.get("UTOPIA_SOUNDS", "").lower() in ("off", "0", "no", "false"):
        return False
    return shutil.which("afplay") is not None and hasattr(stream, "isatty") and stream.isatty()


def play(name: str, stream=None) -> None:
    """Play one of the sounds without waiting for it to finish. Never raises."""
    if not enabled(stream):
        return
    try:
        path = _file(name)
        subprocess.Popen(["afplay", str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except (OSError, ValueError):
        pass


def folder() -> Path:
    base = os.environ.get("UTOPIA_MODELS")
    root = Path(base).expanduser().parent if base else Path.home() / "Library" / "Application Support" / "utopia.lab"
    return root / "sounds"


def _file(name: str) -> Path:
    path = folder() / f"{name}-v{VERSION}.wav"
    if not path.is_file():
        y = MAKERS[name]() * LEVEL.get(name, 1.0)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        with wave.open(str(part), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
        part.replace(path)
    return path


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _bell(midi: float, length: float, decay: float, brightness: float = 2.0) -> np.ndarray:
    """A soft FM bell: a sine whose tone starts bright and mellows as it fades."""
    t = np.arange(int(length * SR)) / SR
    f = _hz(midi)
    index = brightness * np.exp(-t / (decay * 0.35))
    y = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * 2 * f * t))
    attack = np.minimum(1.0, t / 0.004)
    return y * attack * np.exp(-t / decay)


def _place(total: float, parts: list[tuple[float, np.ndarray, float]]) -> np.ndarray:
    out = np.zeros(int(total * SR))
    for at, y, gain in parts:
        s = int(at * SR)
        n = min(len(y), len(out) - s)
        out[s:s + n] += gain * y[:n]
    fade = int(0.02 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def _open() -> np.ndarray:
    # C♯ minor, rising: C♯4 G♯4 C♯5 E5, over a quiet low C♯ swell.
    notes = [61, 68, 73, 76]
    parts = [(i * 0.075, _bell(m, 1.3, 0.55, 1.6), 0.16) for i, m in enumerate(notes)]
    t = np.arange(int(1.4 * SR)) / SR
    swell = np.sin(2 * np.pi * _hz(37) * t) * np.minimum(1, t / 0.25) * np.exp(-t / 0.6)
    parts.append((0.0, swell, 0.18))
    return _place(1.5, parts)


def _tick() -> np.ndarray:
    t = np.arange(int(0.05 * SR)) / SR
    click = np.sin(2 * np.pi * 1760 * t) * np.exp(-t / 0.008) + 0.4 * np.sin(2 * np.pi * 3520 * t) * np.exp(-t / 0.003)
    return _place(0.06, [(0.0, click * np.minimum(1, t / 0.0008), 0.12)])


def _done() -> np.ndarray:
    # E5 G♯5 B5 E6: bright and quick.
    notes = [76, 80, 83, 88]
    return _place(1.2, [(i * 0.06, _bell(m, 1.0, 0.35, 2.4), 0.17) for i, m in enumerate(notes)])


def _error() -> np.ndarray:
    # E4 then C4: soft and low, a little hollow (odd harmonics only).
    def hollow(midi: float, length: float) -> np.ndarray:
        t = np.arange(int(length * SR)) / SR
        f = _hz(midi)
        y = sum(np.sin(2 * np.pi * k * f * t) / k for k in (1, 3, 5))
        return y * np.minimum(1, t / 0.006) * np.exp(-t / 0.18)

    return _place(0.6, [(0.0, hollow(64, 0.3), 0.2), (0.14, hollow(60, 0.45), 0.22)])


LEVEL = {"open": 0.55, "done": 0.55, "error": 0.8}  # notification sounds sit politely under music
MAKERS = {"open": _open, "tick": _tick, "done": _done, "error": _error}

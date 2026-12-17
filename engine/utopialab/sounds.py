"""utopia.lab's own little sounds for the terminal.

Made here in code (soft FM bells and a key click, in C♯ minor), written once to
WAV files, and played with macOS's built-in `afplay` without waiting for them.
Nothing is downloaded. Sounds only play in a terminal, and never when
UTOPIA_SOUNDS=off.

    open   when `utopia` shows its home screen: four rising bell chords,
           C♯m → A → E → B, 2 seconds each, twice round with soft brushes in
           the second, then a quieter round as the pad swells in
    slowing  then the pad, warm and dark, slowing from 2 to 4.5 seconds a
           chord over about a minute
    home0-4  then slow rounds of the pad, picked at random: four with a soft,
           far-away music-box melody, one without
    screech1-4  now and then over the pad: a distant bowed-metal screech
    (homeloop.py plays all of these, and stops them the moment anything
    else runs in the Terminal)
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
VERSION = 11  # bump when a sound changes, so the saved WAVs are made again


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


def home(stream=None) -> None:
    """Start the home screen's music: the bells, then the pad, until anything
    else runs in this Terminal. Returns at once: the sound files are made (the
    first time) and played by a background process. Never raises."""
    if not enabled(stream):
        return
    try:
        tty = os.ttyname((stream or sys.stdout).fileno())
        subprocess.Popen([sys.executable, "-m", "utopialab.sounds", tty, str(os.getppid())],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, ValueError):
        pass


def _play_home(tty: str, shell: int) -> None:
    """In the background: make the bells if needed and start them at once, make
    the rest while they play (24 seconds is plenty), then play it all."""
    import threading

    from . import homeloop

    rest = ["slowing", *(f"home{n}" for n in range(MELODIES)), *(f"screech{n}" for n in range(1, len(SCREECHES) + 1))]
    if not all(_path(n).is_file() for n in ["open", *rest]):
        _tidy()
    intro = str(_file("open"))
    threading.Thread(target=lambda: [_file(n) for n in rest], daemon=True).start()
    homeloop.run(tty, shell, str(folder() / "home.playing"), intro, str(_path("slowing")),
                 [str(_path(f"home{n}")) for n in range(MELODIES)],
                 [str(_path(f"screech{n}")) for n in range(1, len(SCREECHES) + 1)])


def _tidy() -> None:
    """Remove sound files made by older versions of utopia.lab."""
    for old in folder().glob("*-v*.wav"):
        if not old.name.endswith(f"-v{VERSION}.wav"):
            old.unlink(missing_ok=True)


def folder() -> Path:
    base = os.environ.get("UTOPIA_MODELS")
    root = Path(base).expanduser().parent if base else Path.home() / "Library" / "Application Support" / "utopia.lab"
    return root / "sounds"


def _path(name: str) -> Path:
    return folder() / f"{name}-v{VERSION}.wav"


def _file(name: str) -> Path:
    path = _path(name)
    if not path.is_file():
        y = MAKERS[name]() * LEVEL.get(name, 1.0)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        with wave.open(str(part), "wb") as w:
            w.setnchannels(1 if y.ndim == 1 else y.shape[1])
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


# The home screen's chords, C♯ minor i → VI → III → VII: C♯m, A, E, B, each
# with its root low underneath. The bells use these voicings; the third, E,
# keeps the first chord's top note (E5) with the rest of it sitting higher.
HOME_CHORDS = [
    ([61, 68, 73, 76], 37),  # C♯m: C♯4 G♯4 C♯5 E5, over C♯2
    ([61, 64, 69, 73], 33),  # A:   C♯4 E4 A4 C♯5, over A1
    ([68, 71, 76], 40),      # E:   G♯4 B4 E5, over E2: the same top, the body lifted
    ([59, 63, 66, 71], 35),  # B:   B3 D♯4 F♯4 B4, over B1
]
# The pad's voicings: three notes each, more spacious, the top held on E5 for
# three chords so it barely moves.
PAD_CHORDS = [
    ([61, 68, 76], 37),  # C♯m: C♯4 G♯4 E5
    ([61, 69, 76], 33),  # A:   C♯4 A4 E5
    ([68, 71, 76], 40),  # E:   G♯4 B4 E5
    ([59, 66, 75], 35),  # B:   B3 F♯4 D♯5
]
HOME_STEP = 2.0  # seconds per chord for the bells, and where the pad starts
SLOW_STEP = 4.5  # seconds per chord once the pad has slowed down
SLOWING = 60.0  # seconds the pad takes to slow from HOME_STEP to SLOW_STEP
BELL_ROUNDS = 2  # the bells go round the four chords this many times, then a quieter round under the pad
BRUSH_GAIN = 0.22  # soft: about 15 dB under the bells
LAST_ROUND_GAIN = (0.5, 0.18)  # the quieter round fades from this to this while the pad swells in
MELODIES = 5  # versions of the slow loop: one with no melody, the rest with different ones
SCALE = [61, 63, 64, 66, 68, 69, 71, 73, 75, 76, 78, 80, 81, 83, 85]  # C♯ minor, C♯4 to C♯6


def _bell_chord(notes: list[int], low: int) -> list[tuple[float, np.ndarray, float]]:
    """One rising bell chord over a quiet low swell, starting at 0."""
    parts = [(i * 0.075, _bell(m, 1.3, 0.55, 1.6), 0.16) for i, m in enumerate(notes)]
    t = np.arange(int(1.4 * SR)) / SR
    swell = np.sin(2 * np.pi * _hz(low) * t) * np.minimum(1, t / 0.25) * np.exp(-t / 0.6)
    return parts + [(0.0, swell, 0.18)]


def _brush(strength: float, rng: np.random.Generator) -> np.ndarray:
    """One soft brush on a snare: a short hush of noise with a little body."""
    from scipy.signal import butter, sosfilt

    t = np.arange(int(0.3 * SR)) / SR
    hush = sosfilt(butter(2, [1200, 7000], btype="bandpass", fs=SR, output="sos"), rng.standard_normal(len(t)))
    hush *= np.minimum(1, t / 0.006) * np.exp(-t / 0.1)
    body = 0.25 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.045)
    return strength * (0.5 * hush / np.max(np.abs(hush)) + body)


def _brushes(rounds: list) -> np.ndarray:
    """Soft, steady brush snares, one bar per chord (2 seconds, so 120 BPM): one
    on every beat, perfectly even, with 2 and 4 a little stronger. `rounds`
    gives each round of four chords its loudness (a number, or one per chord);
    0 is silent."""
    rng = np.random.default_rng(21)
    bar = HOME_STEP
    beat = bar / 4
    parts = []
    for r, loud in enumerate(rounds):
        for c in range(len(HOME_CHORDS)):
            fade = loud[c] if isinstance(loud, list) else loud
            if not fade:
                continue
            start = (r * len(HOME_CHORDS) + c) * bar
            for k, strength in enumerate((0.7, 1.0, 0.7, 1.0)):
                parts.append((start + k * beat, _brush(strength, rng), BRUSH_GAIN * fade))
    total = len(rounds) * len(HOME_CHORDS) * bar
    dry = _place(total, parts)
    room = _hall(np.stack([dry, dry], axis=1), 1.2, np.random.default_rng(22))[: len(dry)]
    return np.stack([dry, dry], axis=1) * 0.8 + room * 0.5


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


def _hall(y: np.ndarray, seconds: float, rng: np.random.Generator) -> np.ndarray:
    """A long, soft reverb: the sound convolved with fading noise, darker as it
    fades, different on each side so it opens out wide."""
    from scipy.signal import butter, fftconvolve, sosfilt

    n = int(seconds * SR)
    t = np.arange(n) / SR
    tail = rng.standard_normal((n, 2)) * np.exp(-t / (seconds / 5))[:, None]
    tail = sosfilt(butter(1, 3500, fs=SR, output="sos"), tail, axis=0)  # a soft, dark hall
    tail /= np.sqrt(np.sum(tail ** 2, axis=0))
    return np.stack([fftconvolve(y[:, c], tail[:, c]) for c in range(2)], axis=1)


def _soft_note(midi: float, length: float, attack: float, release: float, rng: np.random.Generator) -> np.ndarray:
    """One warm pad note in stereo: five sine voices a few cents apart, spread
    left to right, swelling in and fading out slowly."""
    t = np.arange(int(length * SR)) / SR
    f = _hz(midi)
    out = np.zeros((len(t), 2))
    for k, cents in enumerate((-6, -3, 0, 3, 6)):
        fk = f * 2 ** (cents / 1200)
        phase = rng.uniform(0, 2 * np.pi)
        y = np.sin(2 * np.pi * fk * t + phase) + 0.08 * np.sin(2 * np.pi * 2 * fk * t + phase)
        pan = 0.15 + 0.7 * k / 4
        out[:, 0] += y * np.cos(pan * np.pi / 2)
        out[:, 1] += y * np.sin(pan * np.pi / 2)
    env = np.clip(np.minimum(t / attack, (length - t) / release), 0, 1)
    env = 0.5 - 0.5 * np.cos(np.pi * env)  # an S-curve: the swells melt in and out
    return out * env[:, None] / 5


def _steps(durations: list[float]) -> list[tuple[int, float, float]]:
    """(chord, start, length) for chords of these lengths, round and round the four."""
    out, at = [], 0.0
    for i, d in enumerate(durations):
        out.append((i % len(PAD_CHORDS), at, d))
        at += d
    return out


def _slowing_lengths() -> list[float]:
    """Chord lengths after the bells: from HOME_STEP, slowing smoothly to
    SLOW_STEP over about SLOWING seconds, in whole rounds of four, then one
    whole round at SLOW_STEP so the slow loop carries straight on."""
    lengths, at = [], 0.0
    while at < SLOWING or len(lengths) % len(PAD_CHORDS):
        x = min(1.0, at / SLOWING)
        d = HOME_STEP + (SLOW_STEP - HOME_STEP) * (0.5 - 0.5 * np.cos(np.pi * x))
        lengths.append(float(d))
        at += d
    return lengths + [SLOW_STEP] * len(PAD_CHORDS)


def _render_pad(steps: list[tuple[int, float, float]], extra: float = 0.0) -> np.ndarray:
    """The pad, dry, for these steps. A chord always sounds the same (same
    voices), so pieces cut from different renders join without a seam."""
    from scipy.signal import butter, sosfilt

    end = steps[-1][1] + steps[-1][2]
    dry = np.zeros((int((end + SLOW_STEP + extra) * SR), 2))
    for chord, start, length in steps:
        notes, low = PAD_CHORDS[chord]
        rng = np.random.default_rng(7 + chord)
        ring = length * 1.6  # each chord swells in under the last one's long fade
        attack, release = 0.45 * length, 0.75 * length
        voice = sum(_soft_note(m, ring, attack, release, rng) for m in notes)
        voice = voice + 0.5 * _soft_note(low + 12, ring, attack, release, rng)  # the root, soft underneath
        s = int(start * SR)
        n = min(len(voice), len(dry) - s)
        dry[s:s + n] += voice[:n]
    return sosfilt(butter(2, 1600, fs=SR, output="sos"), dry, axis=0)  # warm and dark


def _melody(cycle: float, seed: int) -> np.ndarray:
    """A slow, soft music-box line, far away, for one slow round: one or two
    short phrases moving by step through C♯ minor, always ending well before
    the round does, so its echo is gone when the next round starts."""
    rng = np.random.default_rng(seed)
    parts = []
    at = rng.uniform(0.8, 2.5)
    degree = int(rng.integers(7, 11))  # start around C♯5-E5
    for _ in range(int(rng.integers(1, 3))):
        for _ in range(int(rng.integers(3, 6))):
            if at > cycle * 0.6:
                break
            parts.append((at, _bell(SCALE[degree], 3.2, 1.3, 0.45), rng.uniform(0.035, 0.05)))
            degree = int(np.clip(degree + rng.choice([-2, -1, -1, 1, 1, 2]), 4, len(SCALE) - 1))
            at += rng.choice([0.75, 1.0, 1.125, 1.5, 2.25])
        at += rng.uniform(1.5, 3.0)  # a breath between phrases
    line = _place(cycle, parts) if parts else np.zeros(int(cycle * SR))
    return np.stack([line * 0.9, line * 1.0], axis=1)  # a touch to the right


def _wet(dry: np.ndarray) -> np.ndarray:
    return 0.55 * dry + 0.9 * _hall(dry, 4.0, np.random.default_rng(99))[: len(dry)]


def _slow_loop(variant: int) -> np.ndarray:
    """One slow round (four chords at SLOW_STEP), the second of two so it rings
    over from the one before, the way it does when they follow each other.
    Variant 0 has no melody; the others each have their own."""
    cycle = SLOW_STEP * len(PAD_CHORDS)
    dry = _render_pad(_steps([SLOW_STEP] * 2 * len(PAD_CHORDS)))
    if variant:
        n = int(cycle * SR)
        dry[n:2 * n] += _melody(cycle, 100 + variant)[:n]
    n = int(cycle * SR)
    return _wet(dry)[n:2 * n]


_PAD_GAIN: list[float] = []


def _pad_gain() -> float:
    """One gain for every piece of the pad, so they join at the same level."""
    if not _PAD_GAIN:
        _PAD_GAIN.append(0.16 / float(np.max(np.abs(_slow_loop(0)))))
    return _PAD_GAIN[0]


def _intro_and_slowing() -> tuple[np.ndarray, np.ndarray]:
    """The pad from where it swells in under the last bells (a round at
    HOME_STEP) through the slowing down, in one piece, cut in two: the part
    under the bells, and the slowing part that follows it."""
    lengths = [HOME_STEP] * len(PAD_CHORDS) + _slowing_lengths()
    steps = _steps(lengths)
    mixed = _wet(_render_pad(steps)) * _pad_gain()
    first = int(HOME_STEP * len(PAD_CHORDS) * SR)
    end = int(sum(lengths) * SR)
    return mixed[:first], mixed[first:end]


def _intro_pad() -> np.ndarray:
    """Just the pad's first round, under the last bells. Every part of the pad
    only rings forward in time, so rendering only the chords that start in it
    gives exactly the same sound as the whole render: and it's quick, so the
    bells can start straight away."""
    first = HOME_STEP * len(PAD_CHORDS)
    steps = [st for st in _steps([HOME_STEP] * len(PAD_CHORDS) + _slowing_lengths()) if st[1] < first]
    return (_wet(_render_pad(steps)) * _pad_gain())[: int(first * SR)]


def _open() -> np.ndarray:
    """The home screen's opening, in stereo: the four chords as rising bells,
    BELL_ROUNDS times, with soft brushes from the second round, then once more
    quieter while the pad swells in on top. It ends exactly where the slowing
    pad (`slowing`) starts, on the first chord."""
    loop_len = HOME_STEP * len(HOME_CHORDS)
    total = loop_len * (BELL_ROUNDS + 1)
    start, end = LAST_ROUND_GAIN
    fades = [start + (end - start) * i / (len(HOME_CHORDS) - 1) for i in range(len(HOME_CHORDS))]
    parts = []
    for r in range(BELL_ROUNDS + 1):
        for i, (notes, low) in enumerate(HOME_CHORDS):
            gain = 1.0 if r < BELL_ROUNDS else fades[i]
            parts += [(r * loop_len + i * HOME_STEP + t, y, g * gain) for t, y, g in _bell_chord(notes, low)]
    bells = _place(total, parts)
    out = np.stack([bells, bells], axis=1)
    out += _brushes([0.0] * (BELL_ROUNDS - 1) + [1.0, [f / start for f in fades]])[: len(out)]  # rounds 2 and 3
    pad = _intro_pad()
    pad = pad * (LEVEL["slowing"] / LEVEL["open"])  # at the pad's own level once this file is scaled
    n = len(pad)
    swell = np.sin(np.linspace(0, np.pi / 2, n)) ** 2  # a smooth swell from silence to full
    out[-n:] += pad * swell[:, None]
    return out


def _slowing() -> np.ndarray:
    return _intro_and_slowing()[1]


# The distant metal screeches that now and then drift over the pad: a bow on a
# metal plate far away in a huge space. Each is (base note, glide in semitones,
# seconds, seed): high notes from C♯ minor so they sit with the pad, each sliding
# a little, two up and two down.
SCREECHES = [(80, 0.6, 5.0, 1), (85, -0.8, 4.0, 2), (76, 1.0, 6.0, 3), (88, -0.5, 3.5, 4)]
PLATE = (1.0, 1.593, 2.135, 2.296, 2.653, 3.156)  # a metal plate's out-of-tune overtones


def _screech(midi: float, glide: float, length: float, seed: int) -> np.ndarray:
    """A bowed-metal screech, far away: the plate's overtones, roughened by the
    bow's grain, sliding slowly, swelling and fading, mostly reverb."""
    from scipy.signal import butter, sosfilt

    rng = np.random.default_rng(seed)
    t = np.arange(int(length * SR)) / SR
    slide = 2 ** (glide * (t / length) ** 1.5 / 12)  # starts steady, then bends
    wobble = 1 + 0.004 * np.sin(2 * np.pi * rng.uniform(4.5, 6.5) * t)  # the bow's unsteady hand
    grain = sosfilt(butter(2, 40, fs=SR, output="sos"), rng.standard_normal(len(t)))
    grain = 1 + 2.5 * grain / np.max(np.abs(grain))  # the bow sticking and slipping
    y = np.zeros(len(t))
    for k, ratio in enumerate(PLATE):
        f = _hz(midi) * ratio * slide * wobble
        weight = rng.uniform(0.3, 1.0) / (1 + 0.5 * k)
        y += weight * np.sin(2 * np.pi * np.cumsum(f) / SR + rng.uniform(0, 2 * np.pi))
    rasp = sosfilt(butter(2, [_hz(midi) * 0.8, _hz(midi) * 3.5], btype="bandpass", fs=SR, output="sos"),
                   rng.standard_normal(len(t)))
    y = y * np.clip(grain, 0, None) + 0.8 * rasp / np.max(np.abs(rasp))
    swell = np.clip(np.minimum(t / (0.45 * length), (length - t) / (0.35 * length)), 0, 1) ** 1.5
    y *= swell
    far = sosfilt(butter(2, [250, 5000], btype="bandpass", fs=SR, output="sos"), y)  # distance takes the edges off
    dry = np.stack([far, far], axis=1)
    pad = np.zeros((int(0.12 * SR), 2))  # a gap before the reverb: a big space
    wet = _hall(np.concatenate([pad, dry, np.zeros((int(7 * SR), 2))]), 7.0, rng)
    wet = wet[:len(dry) + len(pad) + int(7 * SR)]
    out = 0.12 * np.concatenate([dry, np.zeros((len(wet) - len(dry), 2))]) + wet
    target = 10 ** (-41 / 20)  # quieter than the pad (about -36 dB): in the distance
    active = out[: int((length + 2) * SR)]
    return out * target / np.sqrt(np.mean(active ** 2))


LEVEL = {"open": 0.55, "done": 0.55, "error": 0.8, "slowing": 0.5}  # notification sounds sit politely under music
MAKERS = {"open": _open, "tick": _tick, "done": _done, "error": _error, "slowing": _slowing}
for _n in range(MELODIES):
    MAKERS[f"home{_n}"] = (lambda v=_n: _slow_loop(v) * _pad_gain())
    LEVEL[f"home{_n}"] = 0.5
for _n, _args in enumerate(SCREECHES, 1):
    MAKERS[f"screech{_n}"] = (lambda a=_args: _screech(*a))


if __name__ == "__main__":  # started by home(): python -m utopialab.sounds TTY SHELL_PID
    try:
        _play_home(sys.argv[1], int(sys.argv[2]))
    except (OSError, ValueError, IndexError, KeyboardInterrupt):
        pass

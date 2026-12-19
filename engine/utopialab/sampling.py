"""`utopia sample`: cut a hit from a stem by ear and make it a Vital sampler preset.

The stems aren't perfectly clean (a bit of synth can sit in the 808 stem), so
the person picks the moment: from a list of likely hits, or by typing a start
and length and scrubbing it, hearing every nudge. The cut goes into Vital's
sample oscillator, tuned so it plays in key across the keyboard (patches.sampled).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio import Audio, load

# What can be sampled: the name you type, where it is, and what the preset is called.
SOURCES = {
    "808": ("stems/bass.wav", "808"),
    "synths": ("stems/other.wav", "synth"),
    "drums": ("stems/drums.wav", "drum hit"),
    "vocals": ("stems/vocals.wav", "vocal"),
    "guitar": ("stems/guitar.wav", "guitar"),
    "piano": ("stems/piano.wav", "piano"),
    "full": (None, "hit"),
}
NUDGE = 0.01       # seconds ← and → move the start
JUMP = 0.1         # seconds , and . move the start
STRETCH = 0.05     # seconds ↑ and ↓ change the length
SHORTEST = 0.05
LONGEST = 8.0
LIST = 9           # hits in the list


@dataclass
class Cut:
    start: float
    length: float
    where: str = ""
    note: str = ""
    pitch: float | None = None   # MIDI note, with cents as the fraction, when it's known

    def label(self) -> str:
        bits = [clock(self.start), f"bar {self.where}" if self.where else "", self.note, f"{self.length:.2f} s"]
        return "  ".join(b for b in bits if b)


def clock(seconds: float) -> str:
    m, s = divmod(max(seconds, 0.0), 60)
    return f"{int(m)}:{s:06.3f}"


def parse_time(text: str) -> float:
    """Seconds from 54.6, 0:54.6 or 1:02:30.5."""
    if not re.fullmatch(r"\s*\d+(:\d+)*(\.\d+)?\s*", text):
        raise ValueError(f"'{text}' isn't a time: try 54.6 or 0:54.6")
    seconds = 0.0
    for part in text.strip().split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def source_audio(folder: Path, source: str, track: Path | None) -> Audio:
    path, _ = SOURCES[source]
    if path is None:
        if track is None or not track.is_file():
            raise FileNotFoundError("--from full needs the song's audio file, like: utopia sample ~/Music/song.mp3")
        return load(track)
    if not (folder / path).is_file():
        raise FileNotFoundError(f"this track has no {source} stem ({path}). Run utopia analyze on it first.")
    return load(folder / path)


def candidates(report: dict, source: str, audio: Audio) -> list[Cut]:
    """Likely clean hits: for the 808 and synths the notes the breakdown found (no slides,
    held a while, hit hard); for anything else, where the sound jumps."""
    y, sr = audio.mono(), audio.sr
    if source in ("808", "synths"):
        notes = report["bass"]["notes"] if source == "808" else (report.get("melody") or {}).get("notes") or []
        plain = [n for n in notes if not n.get("slides") and n["end"] - n["start"] >= 0.25]

        def attack(n):
            a = int(n["start"] * sr)
            return float(np.max(np.abs(y[a:a + int(0.1 * sr)]), initial=0.0))

        if not plain:
            return []
        hardest = max(attack(n) for n in plain)
        strong = [n for n in plain if attack(n) >= hardest * 10 ** (-3 / 20)]
        best = sorted(strong, key=lambda n: n["end"] - n["start"], reverse=True)[:LIST]
        return [Cut(n["start"], min(n["end"] - n["start"], LONGEST), n.get("where", ""), n.get("note", ""),
                    n["pitch"] + (n.get("cents") or 0) / 100) for n in sorted(best, key=lambda n: n["start"])]
    import librosa

    onsets = librosa.onset.onset_detect(y=y.astype(np.float32), sr=sr, units="time", backtrack=True)
    if len(onsets) == 0:
        return []
    gaps = np.diff(np.append(onsets, len(y) / sr))
    level = [float(np.max(np.abs(y[int(t * sr):int(t * sr) + int(0.05 * sr)]), initial=0.0)) for t in onsets]
    order = np.argsort(level)[::-1][:LIST]
    return [Cut(float(onsets[i]), float(np.clip(gaps[i], SHORTEST, 2.0))) for i in sorted(order)]


def pitch_of(y: np.ndarray, sr: int, low: bool) -> float | None:
    """The cut's pitch as a MIDI note (with cents), or None if it hasn't one (a drum)."""
    import librosa

    seg = y[int(0.03 * sr):int(0.5 * sr)].astype(np.float32)
    if len(seg) < 4096:
        return None
    f0, voiced, _ = librosa.pyin(seg, fmin=25 if low else 60, fmax=400 if low else 2000, sr=sr,
                                 frame_length=8192 if low else 2048)
    f0 = f0[voiced] if voiced is not None else f0
    if f0 is None or len(f0) < 3 or np.isnan(f0).all():
        return None
    return float(librosa.hz_to_midi(np.nanmedian(f0)))


def take(audio: Audio, cut: Cut) -> np.ndarray:
    """The cut, stereo (channels, frames), with 5 ms fades so it doesn't click."""
    a = max(0, int(cut.start * audio.sr))
    b = min(audio.samples.shape[-1], a + int(cut.length * audio.sr))
    piece = np.atleast_2d(audio.samples)[:, a:b].astype(np.float64).copy()
    fade = min(piece.shape[-1] // 2, int(0.005 * audio.sr))
    if fade:
        piece[:, :fade] *= np.linspace(0, 1, fade)
        piece[:, -fade:] *= np.linspace(1, 0, fade)
    return piece


def strip(piece: np.ndarray, width: int = 24) -> str:
    """The cut's loudness as a row of bars."""
    mono = np.abs(piece).mean(axis=0)
    if mono.size == 0:
        return ""
    chunks = np.array_split(mono, width)
    level = np.array([c.max(initial=0.0) for c in chunks])
    level = level / (level.max() or 1.0)
    return "".join("▁▂▃▄▅▆▇█"[min(7, int(v * 8))] for v in level)


class Player:
    """Plays a cut with afplay, stopping the one before."""

    def __init__(self):
        self.process = None
        self.file = Path(tempfile.gettempdir()) / f"utopia-sample-{os.getpid()}.wav"

    def play(self, piece: np.ndarray, sr: int) -> None:
        import soundfile as sf

        self.stop()
        sf.write(self.file, piece.T, sr)
        if sys.platform == "darwin":
            self.process = subprocess.Popen(["afplay", str(self.file)], stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL)

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
        self.process = None

    def close(self) -> None:
        self.stop()
        self.file.unlink(missing_ok=True)


def known_pitch(report: dict, source: str, at: float) -> float | None:
    """The pitch of the note the breakdown found playing at `at`, for the 808 and synths:
    surer than measuring a short cut (an 808's pitch drop throws a pitch reader)."""
    if source == "808":
        notes = report["bass"]["notes"]
    elif source == "synths":
        notes = (report.get("melody") or {}).get("notes") or []
    else:
        return None
    for n in notes:
        if n["start"] - 0.03 <= at < n["end"]:
            return n["pitch"] + (n.get("cents") or 0) / 100
    return None


def save(folder: Path, track_name: str, source: str, audio: Audio, cut: Cut, report: dict | None = None) -> Path:
    """Write the cut as a Vital sampler preset in the track's results folder, in place
    of the part's last one."""
    from . import patches

    piece = take(audio, cut)
    pitch = cut.pitch
    if pitch is None and report is not None:
        pitch = known_pitch(report, source, cut.start + 0.05)
    if pitch is None:
        pitch = pitch_of(piece.mean(axis=0), audio.sr, low=source == "808")
    label = SOURCES[source][1]
    preset = patches.sampled(piece, audio.sr, f"{track_name} {label} (sampled)", pitch,
                             about=f"Cut by hand with utopia sample: {cut.label()} from the {source} "
                                   f"{'mix' if source == 'full' else 'stem'}.",
                             mono=source in ("808", "synths", "vocals"))
    # One sampled sound per part: a new cut replaces the last one, so the Vital folder
    # holds one "(sampled)" preset for the 808, one for the synths, and so on.
    return preset.write(folder / "Vital" / f"{track_name} {label} (sampled).vital")


def _home(path: Path) -> str:
    home = str(Path.home())
    return "~" + str(path)[len(home):] if str(path).startswith(home) else str(path)


# The interactive picker -------------------------------------------------------

def _keys():
    """Read single keypresses (arrows as 'left', 'right', 'up', 'down') from the terminal."""
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            ch = os.read(fd, 1).decode(errors="ignore")
            if ch == "\x1b":
                rest = os.read(fd, 2).decode(errors="ignore")
                yield {"[D": "left", "[C": "right", "[A": "up", "[B": "down"}.get(rest, "esc")
            else:
                yield ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def scrub(audio: Audio, cut: Cut, player: Player, out, source: str) -> Cut | None:
    """Nudge a cut by ear. Enter keeps it, q goes back. Every change plays the new cut."""
    print(out.dim("  ← → start 10 ms · , . start 100 ms · ↑ ↓ length 50 ms · space play · enter keep · q back"))
    end = audio.samples.shape[-1] / audio.sr

    def show():
        piece = take(audio, cut)
        sys.stdout.write(f"\r\033[K  {out.bold(clock(cut.start))}  {cut.length:.2f} s  {out.accent(strip(piece))}")
        sys.stdout.flush()
        player.play(piece, audio.sr)

    show()
    for key in _keys():
        if key in ("\n", "\r"):
            print()
            return cut
        if key in ("q", "esc"):
            print()
            return None
        step = {"left": -NUDGE, "right": NUDGE, ",": -JUMP, ".": JUMP}.get(key)
        if step is not None:
            cut.start = float(np.clip(cut.start + step, 0, end - SHORTEST))
            cut.pitch, cut.note, cut.where = None, "", ""   # moved off the note: measure its pitch again
        elif key in ("up", "down"):
            cut.length = float(np.clip(cut.length + (STRETCH if key == "up" else -STRETCH), SHORTEST, LONGEST))
        elif key != " ":
            continue
        show()


def run(folder: Path, report: dict, track: Path | None, source: str | None, at: str | None,
        length: float | None, out) -> int:
    """The `utopia sample` command. Returns the exit code."""
    name = Path(report["source"]["file"]).stem
    if source is None:
        if not sys.stdin.isatty():
            raise ValueError("say what to sample from: --from 808 (or synths, drums, vocals, guitar, piano, full)")
        choices = [s for s in SOURCES if s == "full" or (folder / SOURCES[s][0]).is_file()]
        print(out.head("✶ Sample a sound") + out.dim(f"  ·  {name}"))
        print("  from: " + "  ".join(f"{out.accent(str(i + 1))} {s}" for i, s in enumerate(choices)))
        answer = input("  > ").strip().lower()
        source = choices[int(answer) - 1] if answer.isdigit() and 0 < int(answer) <= len(choices) else answer
        if source not in SOURCES:
            raise ValueError(f"'{answer}' isn't one of: {', '.join(choices)}")
    audio = source_audio(folder, source, track)
    player = Player()
    try:
        if at is not None:   # straight from the flags
            cut = Cut(parse_time(at), float(np.clip(length or 1.0, SHORTEST, LONGEST)))
            player.play(take(audio, cut), audio.sr)
            print(out.good("✓ ") + _home(save(folder, name, source, audio, cut, report)))
            return 0
        hits = candidates(report, source, audio)
        while True:
            print(out.head(f"✶ {SOURCES[source][1]} hits worth sampling") + out.dim(f"  ·  {name}  ·  {source}"))
            for i, cut in enumerate(hits):
                print(f"  {out.accent(str(i + 1))}  {cut.label()}")
            if not hits:
                print(out.dim("  (no clear hits found: use m to pick one by hand)"))
            print(out.dim("  a number to hear it · s and a number to scrub and keep it · m manual · q quit"))
            answer = input("  > ").strip().lower()
            if answer in ("q", "quit", ""):
                return 0
            if answer.isdigit() and 0 < int(answer) <= len(hits):
                player.play(take(audio, hits[int(answer) - 1]), audio.sr)
                continue
            if answer.startswith("s") and answer[1:].strip().isdigit() and 0 < int(answer[1:]) <= len(hits):
                pick = hits[int(answer[1:]) - 1]
                chosen = scrub(audio, Cut(pick.start, pick.length, pick.where, pick.note, pick.pitch), player, out,
                               source)
            elif answer == "m":
                start = parse_time(input("  start (like 0:54.6) > "))
                secs = float(input("  length in seconds (like 1.2) > ") or 1.0)
                chosen = scrub(audio, Cut(start, float(np.clip(secs, SHORTEST, LONGEST))), player, out, source)
            else:
                print(out.warn("  ") + f"'{answer}' isn't a choice")
                continue
            if chosen is not None:
                print(out.good("✓ ") + _home(save(folder, name, source, audio, chosen, report)) + out.dim("  (double-click to open it in Vital)"))
                return 0
    finally:
        player.close()

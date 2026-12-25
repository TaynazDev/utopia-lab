"""The terminal look: utopia.lab's graphite and violet, in text.

Everything utopia.lab prints is written as plain text first (that's what goes
in report.txt and what other programs read). This module paints it for a real
terminal: section names in the accent colour, numbers and notes in bold, the
quiet parts dimmed, drum grids lit up. It changes the look, never the words.

Colour is used only when the output is a terminal, and never when NO_COLOR is
set (https://no-color.org). Pick the accent with `utopia accent mint` (saved,
so every Terminal window keeps it) or for one window with `export
UTOPIA_ACCENT=mint`: violet (the default), ultraviolet, orchid, magenta, blue,
mint, amber, or a hex colour like #9d6cff. Dim and bold come from the terminal's own text colour, so it reads on
light and dark backgrounds alike.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import sys
import threading
import time

ACCENTS = {  # from ultraviolet to orchid, like the app's glow slider, plus a few more
    "violet": (157, 108, 255),
    "ultraviolet": (112, 72, 255),
    "orchid": (214, 112, 230),
    "magenta": (236, 72, 196),
    "blue": (82, 140, 255),
    "mint": (64, 214, 168),
    "amber": (255, 176, 46),
}
WARN = (255, 176, 46)
GOOD = (64, 214, 168)
SPARKS = "·✢✳✶✻✽✻✶✳✢"  # the spinner: a spark that grows and fades


def enabled(stream=None) -> bool:
    stream = stream or sys.stdout
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(stream, "isatty") and stream.isatty()


def settings_file():
    """Where `utopia accent` saves its choice, next to the models and sounds."""
    from pathlib import Path

    base = os.environ.get("UTOPIA_MODELS")
    root = Path(base).expanduser().parent if base else Path.home() / "Library" / "Application Support" / "utopia.lab"
    return root / "settings.json"


def _settings() -> dict:
    try:
        saved = json.loads(settings_file().read_text(encoding="utf-8"))
        return saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        return {}


def parse_accent(name: str) -> tuple[int, int, int] | None:
    """A colour name or a hex colour as RGB, or None if it's neither."""
    name = name.strip().lower()
    if name in ACCENTS:
        return ACCENTS[name]
    hexed = name.lstrip("#")
    if re.fullmatch(r"[0-9a-f]{6}", hexed):
        return tuple(int(hexed[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    return None


def accent_name() -> str:
    """The accent in use: UTOPIA_ACCENT for this window, else the saved one, else violet."""
    for name in (os.environ.get("UTOPIA_ACCENT"), _settings().get("accent")):
        if isinstance(name, str) and parse_accent(name):
            return name.strip().lower()
    return "violet"


def save_accent(name: str) -> None:
    saved = _settings()
    saved["accent"] = name.strip().lower()
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")


def accent_rgb() -> tuple[int, int, int]:
    return parse_accent(accent_name()) or ACCENTS["violet"]


def _rgb(rgb: tuple[int, int, int]) -> str:
    if os.environ.get("COLORTERM") in ("truecolor", "24bit"):
        return "38;2;{};{};{}".format(*rgb)
    r, g, b = (round(c / 255 * 5) for c in rgb)  # the nearest of the 256-colour cube
    return f"38;5;{16 + 36 * r + 6 * g + b}"


class Ink:
    """Wraps text in colour codes, or leaves it alone when colour is off."""

    def __init__(self, on: bool):
        self.on = on
        self.accent_code = _rgb(accent_rgb())

    def _wrap(self, text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.on and text else text

    def accent(self, text: str) -> str:
        return self._wrap(text, self.accent_code)

    def head(self, text: str) -> str:
        return self._wrap(text, f"1;{self.accent_code}")

    def bold(self, text: str) -> str:
        return self._wrap(text, "1")

    def dim(self, text: str) -> str:
        return self._wrap(text, "2")

    def italic(self, text: str) -> str:
        return self._wrap(text, "3")

    def under(self, text: str) -> str:
        return self._wrap(text, "4")

    def warn(self, text: str) -> str:
        return self._wrap(text, _rgb(WARN))

    def good(self, text: str) -> str:
        return self._wrap(text, _rgb(GOOD))


def ink(stream=None) -> Ink:
    return Ink(enabled(stream))


# --- painting text ------------------------------------------------------------

HEADING = re.compile(r"^((?=[A-Z0-9 ]*[A-Z])[A-Z0-9]+(?: [A-Z0-9]+)*)(?=\s{2,}|$)")  # TEMPO, 808 LINE
COMMAND = re.compile(r"(utopia (?:analyze|notes|recipe|reaper|fl|sample|claude|skill|tutorials|genres|example|accent)\b.*?)(?=\s{2,}|$)")
PATH = re.compile(r"(~/[^\s]+(?: [^\s/]+/?)*|/Users/[^\s]+)")
DRUM_ROW = re.compile(r"^(\s+)(kick|snare|hat|perc)(\s+)([xXor. ]+)$")
CAUTION = re.compile(r"^\s+(Distortion|Rough|Stems were skipped|Check|Under half)")


def paint(text: str, out: Ink | None = None) -> str:
    """A report, note sheet or listing in colour. Plain text in, the same words out."""
    out = out or ink()
    if not out.on:
        return text
    return "\n".join(_line(line, out, i == 0) for i, line in enumerate(text.split("\n")))


def _line(line: str, out: Ink, first: bool) -> str:
    if first and line.startswith("utopia.lab  ·"):
        parts = line.split("  ·  ")
        return out.head("✶ utopia.lab") + out.dim("  ·  ") + out.bold(parts[1]) + \
            "".join(out.dim("  ·  ") + p for p in parts[2:])
    drum = DRUM_ROW.match(line)
    if drum:
        indent, name, gap, cells = drum.groups()
        lit = {"X": out.head("X"), "x": out.accent("x"), "o": out.accent("o"), "r": out.warn("r"), ".": out.dim(".")}
        return indent + out.bold(name) + gap + "".join(lit.get(c, c) for c in cells)
    if re.fullmatch(r"\s+1 \. \. \. 2 \. \. \. 3 \. \. \. 4 \. \. \.", line):
        return out.dim(line)
    if line.startswith("  bar  play on"):
        return out.dim(line)
    if CAUTION.match(line):
        return out.warn(line)
    heading = HEADING.match(line)
    if heading and len(heading.group(1)) >= 3:
        word = heading.group(1)
        return out.head(word) + _body(line[len(word):], out)
    if line.startswith("  · ") or line.startswith("  - "):
        return "  " + out.accent("·") + _body(line[3:], out)
    if re.match(r"^\s{1,2}\d+\s{2,}beat", line):  # a note sheet row with its bar number
        bar = re.match(r"^(\s*\d+)", line).group(1)
        return out.bold(bar) + _body(line[len(bar):], out)
    return _body(line, out)


def _body(text: str, out: Ink) -> str:
    """Numbers and notes bold, commands lit, paths underlined, separators dimmed."""
    pieces = []
    last = 0
    spans = []
    for pattern, how in ((COMMAND, out.accent), (PATH, out.under)):
        for m in pattern.finditer(text):
            if not any(m.start() < e and s < m.end() for s, e, _ in spans):
                spans.append((m.start(), m.end(), how))
    for start, end, how in sorted(spans):
        pieces.append(_plain(text[last:start], out))
        pieces.append(how(text[start:end]))
        last = end
    pieces.append(_plain(text[last:], out))
    return "".join(pieces)


INLINE = re.compile(
    r"(?P<slide>slide (?:up|down) to)"
    r"|(?P<sep>  ·  )"
    r"|(?P<note>\b[A-G][♯♭#b]?-?\d\b)"
    r"|(?P<num>(?<![\w♯♭#.])-?\d+(?:\.\d+)?(?:[–-]\d+(?:\.\d+)?)?(?:\s?(?:%|BPM|Hz|LUFS|dBTP|dB|LU|ms|s\b|cents))?)(?![\w♯♭])"
)


def _plain(text: str, out: Ink) -> str:
    """One pass over the text, so the codes it adds are never matched again."""
    def lit(m: re.Match) -> str:
        if m.group("slide"):
            return out.accent(m.group(0))
        if m.group("sep"):
            return out.dim(m.group(0))
        return out.bold(m.group(0))

    return INLINE.sub(lit, text)


def markdown(text: str, out: Ink | None = None) -> str:
    """A recipe or tutorial (Markdown) in colour: headings lit, code dimmed."""
    out = out or ink()
    if not out.on:
        return text
    lines, code = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            code = not code
            lines.append(out.dim(line))
        elif code:
            drum = DRUM_ROW.match("  " + line.strip()) if line.strip() else None
            lines.append(_line("  " + line.strip(), out, False)[2:] if drum else out.dim(line))
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            title = line.lstrip("#").strip()
            lines.append(out.head(("✶ " if level == 1 else "") + title) if level <= 2 else out.bold(title))
        elif re.match(r"^\s*[-*] ", line):
            indent = len(line) - len(line.lstrip())
            lines.append(" " * indent + out.accent("·") + _md_inline(line.lstrip()[1:], out))
        elif re.match(r"^\s*\d+\. ", line):
            m = re.match(r"^(\s*\d+\.)(.*)$", line)
            lines.append(out.accent(m.group(1)) + _md_inline(m.group(2), out))
        else:
            lines.append(_md_inline(line, out))
    return "\n".join(lines)


def _md_inline(text: str, out: Ink) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", lambda m: out.bold(m.group(1)), text)
    text = re.sub(r"`([^`]+)`", lambda m: out.accent(m.group(1)), text)
    return text


# --- banners and progress -----------------------------------------------------

def banner(title: str, lines: list[str], out: Ink | None = None) -> str:
    """A rounded box with the spark, the name and a few lines, like a device's screen."""
    out = out or ink(sys.stderr)
    rows = [f"✶ utopia.lab   {title}"] + lines
    width = max(len(r) for r in rows) + 2
    edge = out.accent
    top = edge("╭" + "─" * (width + 2) + "╮")
    bottom = edge("╰" + "─" * (width + 2) + "╯")
    body = []
    for i, row in enumerate(rows):
        pad = " " * (width - len(row))
        if i == 0:
            shown = out.head("✶ utopia.lab") + "   " + out.dim(title)
        else:
            shown = _body(row, out) if out.on else row
        body.append(edge("│") + "  " + shown + pad + edge("│"))
    return "\n".join([top, *body, bottom])


class Steps:
    """The analysis steps as a live list: a spinning spark while a step runs,
    a tick and its time when it's done. Plain lines when not in a terminal."""

    def __init__(self, stream=None):
        self.stream = stream or sys.stderr
        self.out = ink(self.stream)
        self.live = self.out.on
        self.current: str | None = None
        self.started = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def __call__(self, message: str) -> None:
        self.step(message)

    def step(self, message: str) -> None:
        self.finish()
        if not self.live:
            print(f"  {message}", file=self.stream, flush=True)
            return
        self.current, self.started = message, time.time()
        self._stop.clear()
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def note(self, message: str) -> None:
        """A line that isn't a step (like the saved genre)."""
        self.finish()
        if self.live:
            print(f"  {self.out.dim('·')} {self.out.dim(message)}", file=self.stream, flush=True)
        else:
            print(f"  {message}", file=self.stream, flush=True)

    def _spin(self) -> None:
        for spark in itertools.cycle(SPARKS):
            if self._stop.is_set():
                return
            seconds = time.time() - self.started
            with self._lock:
                self.stream.write(f"\r\033[2K  {self.out.accent(spark)} {self.current}…  "
                                  f"{self.out.dim(_clock(seconds))}")
                self.stream.flush()
            self._stop.wait(0.12)

    def finish(self, failed: bool = False) -> None:
        if not self.live or self.current is None:
            return
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        seconds = time.time() - self.started
        mark = self.out.warn("✗") if failed else self.out.good("✓")
        with self._lock:
            self.stream.write(f"\r\033[2K  {mark} {self.current}  {self.out.dim(_clock(seconds))}\n")
            self.stream.flush()
        self.current = None
        if not failed:
            from . import sounds

            sounds.play("tick", self.stream)


def _clock(seconds: float) -> str:
    return f"{seconds:.0f}s" if seconds < 60 else f"{int(seconds // 60)}m {int(seconds % 60):02d}s"

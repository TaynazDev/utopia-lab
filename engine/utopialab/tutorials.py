"""Tutorials: your own step-by-step guides, saved as Markdown files.

They live in ~/Music/utopia.lab/tutorials. Each one is a recipe for a sound or
a style (say, a type beat) written down from a video, a lesson or your own
notes, so you, and Claude, can follow it when building a beat. When a track is
analysed with a genre, its recipe lists the tutorials whose name or title
mentions that sub-genre or style.
"""

from __future__ import annotations

import re
from pathlib import Path

TEMPLATE = """# Title: what this teaches (for example, "Dark drill type beat")

Where it's from: the video, the lesson or your own notes.

## The setup
- Tempo:
- Key and scale:
- Swing:

## Drums
- Kick:
- Snare or clap:
- Hats and rolls:

## 808
- Sound (distortion, layers, pitch drop, glide):
- Pattern:

## Chords and melody
- Progression:
- Sounds:

## Arrangement
- Intro, drop, switch-ups, outro:

## Mix
- Loudness, effects, width:

## Steps
1.
2.
3.
"""


def _where() -> Path:
    from .pipeline import RESULTS

    return RESULTS / "tutorials"


def folder() -> Path:
    """The tutorials folder, made (with a template to copy) if it isn't there yet."""
    path = _where()
    path.mkdir(parents=True, exist_ok=True)
    template = path / "_template.md"
    if not template.exists():
        template.write_text(TEMPLATE)
    return path


def listing() -> list[tuple[Path, str]]:
    """Every tutorial with its title (the first heading), skipping the template."""
    out = []
    for path in sorted(folder().glob("*.md")):
        if path.name.startswith("_"):
            continue
        title = path.stem
        for line in path.read_text(errors="replace").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        out.append((path, title))
    return out


def matching(words: list[str]) -> list[tuple[Path, str]]:
    """Tutorials whose file name or title mentions any of `words` (a sub-genre or
    a style, say), ignoring case, spaces and dashes: "lo-fi" matches "lofi"."""
    wanted = [p for p in (_plain(w) for w in words) if p]
    if not wanted or not _where().is_dir():
        return []
    return [(path, title) for path, title in listing()
            if any(w in _plain(f"{path.stem} {title}") for w in wanted)]


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def find(name: str) -> Path | None:
    """A tutorial whose file name or title contains `name` (case doesn't matter)."""
    wanted = name.lower().removesuffix(".md")
    found = listing()
    for path, title in found:
        if path.stem.lower() == wanted:
            return path
    for path, title in found:
        if wanted in path.stem.lower() or wanted in title.lower():
            return path
    return None

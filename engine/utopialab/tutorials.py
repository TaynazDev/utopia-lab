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

Fits: the genres and styles it suits, from `utopia genres` (for example: Trap, Drill, dark,
melodic), or "any". A song analysed with one of these lists this tutorial in its recipe.

Where it's from: the video, the lesson or your own notes. Say what's missing (settings only shown
on screen, say), so whoever follows it knows what to fill in by ear.

**How to read this:** each step says what to do, why, and how to check it. Mark anything that's
your own general advice, not from the source, with *(general how-to)*. Put new words in the
glossary at the end.

## The idea in one minute
- What makes this style sound like itself, in 3 or 4 short points:

## Before you start
- DAW:
- Sounds (drums, 808, synths, effects):
- Effects:
- Reference song to compare against:

## 1. Set up the project
- Tempo (BPM):
- Key and scale:
- Swing:

**Check:** how should it feel with just the metronome?

## 2. Drums
**Why:** what the drums do in this style.

1. Kick:
2. Snare or clap:
3. Hats and rolls:
4. Processing (clipper, EQ, distortion):

**Check:** what should the drums sound like on their own?

## 3. The 808
1. Sound (distortion, layers, pitch drop, glide):
2. Pattern:

**Check:**

## 4. Chords and melody
1. Progression:
2. Sounds:
3. Tricks (layers, octaves, shorter notes):

**Check:**

## 5. Arrangement
1. Intro:
2. Verse or main part (how many bars):
3. Switch-ups and transitions:
4. Outro:

## 6. Mix
1. Loudness:
2. Effects:
3. Width:

**Check:** compare with the reference song at the same volume.

## Steps (quick version)
1.
2.
3.

## Glossary
- **word:** what it means, in plain words.
"""


#: The tutorials that come with utopia.lab. One of yours with the same file name wins.
BUILT_IN = Path(__file__).parent / "tutorial_library"


def _where() -> Path:
    from .pipeline import RESULTS

    return RESULTS / "tutorials"


def folder() -> Path:
    """The tutorials folder, made (with a template to copy) if it isn't there yet."""
    path = _where()
    path.mkdir(parents=True, exist_ok=True)
    template = path / "_template.md"
    if not template.exists():
        template.write_text(TEMPLATE, encoding="utf-8")
    return path


def listing() -> list[tuple[Path, str]]:
    """Every tutorial with its title (the first heading), skipping the template:
    yours, then the built-in ones you haven't replaced, sorted by name."""
    out = []
    mine = sorted(_where().glob("*.md")) if _where().is_dir() else []
    names = {p.name for p in mine}
    built_in = sorted(BUILT_IN.glob("*.md")) if BUILT_IN.is_dir() else []
    for path in sorted(mine + [p for p in built_in if p.name not in names], key=lambda p: p.name.lower()):
        if path.name.startswith("_"):
            continue
        title = path.stem
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        out.append((path, title))
    return out


def fits(path: Path) -> list[str]:
    """The genres and styles a tutorial says it suits, from its "Fits:" line
    ("Fits: Trap, melodic, lo-fi"). "any" means every genre. An artist's name
    never matches a genre, so this is how an artist tutorial finds its songs."""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:30]:
        m = re.match(r"\s*\**fits:?\**:?\s*(.+)", line, re.I)
        if m:
            return [w.strip(" .*") for w in m.group(1).split(",") if w.strip(" .*")]
    return []


def matching(words: list[str]) -> list[tuple[Path, str]]:
    """Tutorials whose file name, title or "Fits:" line mentions any of `words`
    (a sub-genre or a style, say), ignoring case, spaces and dashes: "lo-fi"
    matches "lofi". A tutorial that fits "any" matches every choice."""
    wanted = [p for p in (_plain(w) for w in words) if p]
    if not wanted:
        return []
    out = []
    for path, title in listing():
        fit = [_plain(f) for f in fits(path)]
        if "any" in fit or any(w in _plain(f"{path.stem} {title}") or w in fit for w in wanted):
            out.append((path, title))
    return out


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

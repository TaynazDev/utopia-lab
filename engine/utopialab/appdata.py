"""What the apps read, as JSON: one song's results, or the library's reading matter.

    python -m utopialab.appdata song ~/Music/utopia.lab/ETHANOL
    python -m utopialab.appdata library
    python -m utopialab.appdata home FOLDER     # puts the home screen's music and the little sounds in FOLDER
    python -m utopialab.appdata models          # downloads every AI model an analysis can use, saying how far it is

The app keeps its own looks; the engine stays the one place that knows how to read results.
Times are seconds from the start of the audio. Each note is [start, end, pitch, slide-to pitch or null].
"""
# SPDX-License-Identifier: GPL-3.0-or-later
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

STEMS = ("drums", "bass", "other", "vocals")


def plain(markdown: str) -> str:
    """Markdown without bold and italics, for a screen."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", markdown)
    return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text).strip()


def bass_pieces(notes: list[dict]) -> list:
    """The 808 notes, cut where each slide starts."""
    out = []
    for n in notes:
        slides = n.get("slides") or []
        bounds = [n["start"]] + [g["start"] for g in slides] + [n["end"]]
        pitches = [n["pitch"]] + [g["pitch"] for g in slides]
        for i, p in enumerate(pitches):
            out.append((bounds[i], bounds[i + 1], p, pitches[i + 1] if i + 1 < len(pitches) else None))
    return out


def rounded(notes) -> list:
    return [[round(s, 3), round(e, 3), int(p), g] for s, e, p, g in sorted(notes)]


def recipe_steps(path: Path) -> list[dict]:
    """The recipe cut at its ## headings. The glossary is a page to read, not a step."""
    if not path.is_file():
        return []
    steps, title, body = [], None, []
    for line in path.read_text(encoding="utf-8").splitlines() + ["## (end)"]:
        if line.startswith("## "):
            if title:
                steps.append({"title": re.sub(r"^\d+\.\s*", "", title), "n": (re.match(r"(\d+)\.", title) or [None, None])[1], "body": plain("\n".join(body)),
                              "ref": title.lower() == "glossary"})
            title, body = line[3:].strip(), []
        elif title:
            body.append(line)
    return steps


def tips(md: str) -> dict[str, list[str]]:
    """The how-to-play bullets of the recipe's 808 and chords-and-melody steps."""
    def section(title: str) -> list[str]:
        m = re.search(rf"^##+ \d+\. {re.escape(title)}\n(.*?)(?=^##+ |\Z)", md, re.M | re.S)
        lines = [ln[2:].strip() for ln in (m.group(1).splitlines() if m else []) if ln.startswith("- ")]
        return [plain(ln) for ln in lines if not ln.startswith("beat ")]

    both = section("Chords and melody")
    chords = [ln for ln in both if "chord" in ln.lower() or ln.startswith("Progression")]
    return {"808": section("The 808"), "chords": chords, "melody": [ln for ln in both if ln not in chords]}


def hits(report: dict, folder: Path) -> dict:
    """The clean hits `utopia sample` suggests, per source: [start, length, note]."""
    from . import sampling
    from .audio import load

    out = {}
    for source, stem in (("808", "bass"), ("synths", "other")):
        path = folder / "stems" / f"{stem}.wav"
        if path.is_file():
            try:
                out[source] = [[round(c.start, 3), round(c.length, 3), c.note]
                               for c in sampling.candidates(report, source, load(path))]
            except Exception:  # a hit list is a nicety; the song still opens without it
                out[source] = []
    return out


def song(folder: Path, with_hits: bool = True) -> dict:
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    tempo, key, mix = report.get("tempo", {}), report.get("key", {}), report.get("mix") or {}
    offset = float(tempo.get("bar_one") or 0.0)
    md = folder / "recipe.md"
    how = tips(md.read_text(encoding="utf-8")) if md.is_file() else {}
    parts = {}
    # the MIDI files start at the song bar the report names: bar 1, or a bar or more earlier when there's a pickup.
    # Their time 0 is that bar, so a pickup file read as if it started at bar 1 puts every note a bar late.
    bar = 60.0 / float(tempo.get("exact_bpm") or tempo.get("bpm") or 120) * int(tempo.get("beats_per_bar") or 4)
    first_bar = (report.get("bass") or {}).get("midi_starts_at_bar")
    first_bar = 1 if first_bar is None else int(first_bar)   # 0 is a real answer: a pickup
    at = offset + (first_bar - 1) * bar
    if report.get("bass", {}).get("notes"):
        parts["808"] = {"notes": rounded(bass_pieces(report["bass"]["notes"])), "tips": how.get("808", []), "midi": "808.mid"}
    for part, file in (("chords", "chords.mid"), ("melody", "melody.mid")):
        path = folder / file
        if path.is_file():
            import pretty_midi

            midi = pretty_midi.PrettyMIDI(str(path))
            notes = [(n.start + at, n.end + at, n.pitch, None) for i in midi.instruments for n in i.notes]
            parts[part] = {"notes": rounded(notes), "tips": how.get(part, []), "midi": file}
    drums = [[h["time"], h["kind"]] for h in report.get("drums", {}).get("hits", [])]
    chords = report.get("chords", {})
    return {
        "title": folder.name, "folder": str(folder),
        "bpm": tempo.get("bpm"), "barOne": offset, "midiAt": at, "beatsPerBar": tempo.get("beats_per_bar", 4),
        "length": report.get("source", {}).get("duration"), "source": report.get("source", {}).get("file"),
        "key": key.get("name"), "camelot": key.get("camelot"), "relative": key.get("relative"),
        "genre": (report.get("genre") or {}).get("label"), "lufs": mix.get("lufs"),
        "stems": {s: str(folder / "stems" / f"{s}.wav") for s in STEMS if (folder / "stems" / f"{s}.wav").is_file()},
        "parts": parts, "drums": drums,
        "sections": report.get("arrangement") or [],
        "progression": [{"bar": c.get("bar"), "name": c["name"], "roman": c.get("roman", "")} for c in (chords.get("progression") or [])[:4]],
        "chords": [{"start": c["start"] + offset, "end": c["end"] + offset, "name": c["name"]} for c in chords.get("chords", [])],
        "steps": recipe_steps(md),
        "rebuilds": {"reaper": next((p.name for p in sorted(folder.glob("*.RPP"))), None),
                     "fl": "FL Studio" if (folder / "FL Studio").is_dir() else None},
        "midi": [f for f in report.get("midi_files", []) if (folder / f).is_file()],
        "mix": mix, "sounds": report.get("sound") or {}, "presets": report.get("vital") or {},
        "hits": hits(report, folder) if with_hits else {},
    }


def library() -> dict:
    from .cli import handbook
    from .genres import GENRES, STYLES
    from .skill import INSTALL_STEPS
    from .tutorials import listing

    def body(md: str) -> str:
        return plain(md.split("\n", 1)[1] if md.startswith("#") else md)

    return {
        "guide": [{"n": n, "word": w, "title": re.match(r"## \d+\. (.+)", md).group(1), "body": body(md)} for n, w, md in handbook()],
        "skill": list(INSTALL_STEPS),
        "tutorials": [{"name": p.stem, "title": t, "body": body(p.read_text(encoding="utf-8", errors="replace"))} for p, t in listing()],
        "genres": {g: {s: {"tempo": list(sub.tempo), "minor": sub.minor, "tips": list(sub.tips)} for s, sub in subs.items()}
                   for g, subs in GENRES.items()},
        "styles": list(STYLES),
    }


def home(out: Path) -> dict:
    """The home screen's music and the CLI's own little sounds, copied into a folder, and what's what."""
    import shutil

    from . import sounds

    out.mkdir(parents=True, exist_ok=True)

    def put(name: str) -> str:
        shutil.copyfile(sounds._file(name), out / f"{name}.wav")
        return f"{name}.wav"

    data = {"intro": put("open"), "slowing": put("slowing"), "loops": [put(f"home{n}") for n in range(sounds.MELODIES)],
            "screeches": [put(f"screech{n}") for n in range(1, len(sounds.SCREECHES) + 1)],
            "cli": {n: put(n) for n in ("tick", "done", "error")}}
    (out / "home.json").write_text(json.dumps(data), encoding="utf-8")  # last, so a folder with it is a whole one
    return data


def main(argv: list[str]) -> int:
    if argv[:1] == ["library"]:
        data = library()
    elif argv[:1] == ["song"] and len(argv) >= 2:
        data = song(Path(argv[1]).expanduser(), with_hits="--no-hits" not in argv)
    elif argv[:1] == ["home"] and len(argv) >= 2:
        data = home(Path(argv[1]).expanduser())
    elif argv[:1] == ["models"]:   # not JSON: a line as each one arrives
        from .fetch import everything

        everything(lambda line: print(line, flush=True))
        return 0
    else:
        print(__doc__, file=sys.stderr)
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows would use its own code page, which has no ♯
    json.dump(data, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

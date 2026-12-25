"""The utopia.lab breakdown: one Markdown file with everything an analysis found,
written to be handed to Claude (or read by a person).

The format is plain Markdown with a small YAML header, so it opens anywhere.
The header names the format and its version; the utopia.lab skill for Claude
knows how to read it, and a short note at the top explains it for a Claude
without the skill.
"""

from __future__ import annotations

from pathlib import Path

from . import __version__, drums, recipe
from .music import clock
from .report import _bpm, _seconds, by_bar, note_sheet

FORMAT = "utopia.lab breakdown"
VERSION = 1


def file_name(data: dict) -> str:
    return f"{Path(data['source']['file']).stem} (utopia.lab breakdown).md"


def write(data: dict, folder: Path) -> Path:
    path = folder / file_name(data)
    path.write_text(build(data), encoding="utf-8")
    return path


def build(data: dict) -> str:
    src, tempo, key = data["source"], data["tempo"], data["key"]
    genre = data.get("genre") or {}
    name = Path(src["file"]).stem
    bpm = _bpm(tempo["bpm"])
    head = [
        "---",
        f"format: {FORMAT}",
        f"format_version: {VERSION}",
        f"made_with: utopia.lab {__version__}",
        f"track: {_yaml(src['file'])}",
        f"length: \"{clock(src['duration'])}\"",
        f"tempo_bpm: {bpm}",
        f"time_signature: {tempo.get('beats_per_bar', 4)}/4",
        f"key: {_yaml(key['name'])}",
        f"camelot: {key['camelot']}",
        f"genre: {_yaml(genre.get('label') or 'not given')}",
        "---",
        "",
        f"# {name}: utopia.lab breakdown",
        "",
        "> **For Claude:** this file was made by utopia.lab, an open-source tool that takes a track apart "
        "(stems, tempo, key, 808 line, drums, chords, melody, sound and mix). The numbers are measurements, "
        "not guesses, but each section says how sure it is. Use it to explain how the track was made and to "
        "help rebuild it step by step. Bars and beats count from 1; \"beat 2½\" is the off-beat after beat 2. "
        "Note names use C4 as middle C (MIDI 60).",
        "",
    ]
    out = head + _glance(data) + _sections(data) + _bass(data) + _drums(data) + _chords(data) + \
        _melody(data) + _sound(data) + _mix(data) + _confidence(data) + _recipe(data)
    return "\n".join(out).rstrip() + "\n"


def _glance(data: dict) -> list[str]:
    tempo, key = data["tempo"], data["key"]
    also = ", ".join(_bpm(a) for a in tempo.get("also_reads_as") or [])
    rows = [
        ("Tempo", f"{_bpm(tempo['bpm'])} BPM" + (f" (also reads as {also})" if also else "")),
        ("Bar 1 starts", f"{_seconds(tempo['bar_one'])} s into the file"),
        ("Key", f"{key['name']} ({key['camelot']}), relative {key['relative']}, {key['strength']} confidence"),
        ("Length", clock(data["source"]["duration"])),
    ]
    stems = data.get("stems")
    if stems:
        rows.append(("Stem energy", ", ".join(f"{n} {round(100 * s)}%" for n, s in stems["share"].items())))
    genre = data.get("genre") or {}
    if genre.get("label"):
        rows.append(("Genre (given by the user)", genre["label"]))
    out = ["## At a glance", "", "| | |", "|---|---|"]
    out += [f"| {a} | {b} |" for a, b in rows]
    return out + [""]


def _sections(data: dict) -> list[str]:
    parts = data.get("arrangement") or []
    if not parts:
        return []
    out = ["## Sections", "", "| Bars | Section | What plays |", "|---|---|---|"]
    for s in parts:
        first, last = s["bars"]
        out.append(f"| {first}–{last} | {s['name']} | {', '.join(s['parts']) or 'nothing'} |")
    return out + [""]


def _bass(data: dict) -> list[str]:
    line = data["bass"]
    notes = line["notes"]
    out = ["## 808 / bass line", ""]
    if not notes:
        return out + ["No 808 or bass line was found.", ""]
    slides = sum(len(n["slides"]) for n in notes)
    out.append(f"{len(notes)} notes, {slides} slides. Every note, bar by bar "
               "(\"hold for\" is how long the note rings; a slide glides into the next pitch):")
    out += ["", "```", *note_sheet(by_bar(notes)), "```", ""]
    if line.get("tips"):
        out += ["How to play it:", ""] + [f"- {t}" for t in line["tips"]] + [""]
    return out


def _drums(data: dict) -> list[str]:
    d = data.get("drums") or {}
    hits = d.get("hits") or []
    if not hits:
        return []
    out = ["## Drums", ""]
    counts = ", ".join(f"{k} {n}" for k, n in d["counts"].items())
    extra = []
    if d.get("swing") is not None:
        extra.append(f"swing {d['swing']:g}%")
    if d.get("rolls"):
        extra.append(f"{len(d['rolls'])} hat rolls")
    out.append(f"Hits: {counts}" + (f"; {', '.join(extra)}" if extra else "") + ".")
    if d.get("rough"):
        out.append("Caution: read without stems, so other instruments' attacks can show up as drum hits.")
    out += [f"Caution: {c}" for c in d.get("check") or []]
    out += ["", "Each bar on a 16-step grid (4 steps per beat). x = hit, X = accent, o = open hat, "
            "r = roll or off-grid hit, . = rest. Bars with no hits are left out.", "", "```",
            f"{'bar':5}{'':7}1 . . . 2 . . . 3 . . . 4 . . ."]
    for bar in sorted({h["bar"] for h in hits}):
        rows = drums.grid_rows(hits, bar)
        for i, (row, cells) in enumerate(rows.items()):
            out.append(f"{(str(bar) if i == 0 else ''):5}{row:7}{cells}")
    out += ["```", ""]
    return out


def _chords(data: dict) -> list[str]:
    c = data.get("chords") or {}
    if not c.get("chords"):
        return []
    out = ["## Chords", ""]
    prog = c.get("progression") or []
    if prog:
        loop = f" It repeats every {c['loop_bars']} bars." if c.get("loop_bars") else ""
        out.append("Main progression: " + " | ".join(f"{p['name']} ({p['roman']})" for p in prog) + "." + loop)
    if c.get("outlined"):
        out.append("Note: the parts mostly play one or two notes at a time, so these chords are outlined by "
                   "single-note lines rather than played as stacked chords.")
    out += ["", "| Where | Chord | Numeral |", "|---|---|---|"]
    out += [f"| {ch['where']} | {ch['name']} | {ch['roman']} |" for ch in c["chords"]]
    return out + [""]


def _melody(data: dict) -> list[str]:
    notes = (data.get("melody") or {}).get("notes") or []
    if not notes:
        return []
    return ["## Melody", "", f"{len(notes)} notes, bar by bar:", "", "```", *note_sheet(by_bar(notes)), "```", ""]


def _sound(data: dict) -> list[str]:
    sound = data.get("sound") or {}
    lines = [f"- 808: {n}" for n in (sound.get("808") or {}).get("notes", [])]
    lines += [f"- Melody synth: {n}" for n in (sound.get("synths") or {}).get("notes", [])]
    return ["## Sound", "", *lines, ""] if lines else []


def _mix(data: dict) -> list[str]:
    mix = data.get("mix")
    if not mix:
        return []
    out = ["## Mix", ""]
    if mix.get("lufs") is not None:
        out.append(f"Loudness {mix['lufs']:g} LUFS, peaks {mix['true_peak_db']:+g} dBTP, "
                   f"loudness range {mix['loudness_range_lu']:g} LU.")
    if mix.get("balance"):
        out.append("Energy by band: " + ", ".join(f"{b} {round(100 * v)}%" for b, v in mix["balance"].items()) + ".")
    out += [""] + [f"- {n}" for n in mix.get("notes") or []]
    return out + [""]


def _confidence(data: dict) -> list[str]:
    tempo, key = data["tempo"], data["key"]
    out = ["## How sure it is", ""]
    out.append(f"- Tempo: {round(100 * tempo['grid_fit'])}% of the hits sit on the 16th-note grid.")
    ranking = key.get("ranking") or []
    if len(ranking) > 1:
        out.append(f"- Key: {key['strength']}. Runner-up: {ranking[1]['key']}.")
    stems = data.get("stems")
    out.append("- Stems: " + (f"split with {stems['model']}, {stems.get('passes', 1)} passes." if stems
                              else "not split, so parts can bleed into each other."))
    out.append("- Known limits: heavy distortion can make clicks read as drum hits and hide snares; "
               "very low 808 notes and fast slides are hardest to pin down.")
    return out + [""]


def _recipe(data: dict) -> list[str]:
    text = recipe.write(data)
    lines = text.split("\n")
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    # One level down, so the recipe sits inside this file's outline.
    lines = [("#" + line) if line.startswith("#") else line for line in lines]
    return ["## utopia.lab's recipe", "", *lines]


def _yaml(text: str) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'

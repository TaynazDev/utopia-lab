"""The recipe: how to make a beat like the one analysed, step by step.

Written from the report. It's a starting point for a beat of your own, built
from the same techniques, not a way to copy the track.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from . import genres, music, tutorials
from .report import OUTLINED
from .stems import LEAK, energy_share

PART_NAMES = {"drums": "drums", "bass": "808", "other": "melody", "vocals": "vocals"}


def sections(parts: dict, grid, duration: float) -> list[dict]:
    """Which parts play in each bar, grouped into sections:
    [{'bars': [first, last], 'parts': [...], 'name': ...}]."""
    if not parts:
        return []
    bars = int(np.ceil(float(grid.beats(duration)) / grid.beats_per_bar))
    levels: dict[str, list[float]] = {}
    for name, audio in parts.items():
        mono = audio.samples.mean(axis=0)
        levels[name] = []
        for bar in range(bars):
            a = int(max(0.0, float(grid.time(bar * 4))) * audio.sr)
            b = int(max(0.0, float(grid.time((bar + 1) * 4))) * audio.sr)
            chunk = mono[a:b]
            levels[name].append(float(np.sqrt(np.mean(chunk ** 2))) if len(chunk) else 0.0)
    tops = {name: float(np.percentile(v, 90)) if v else 0.0 for name, v in levels.items()}
    loudest = max(tops.values()) if tops else 0.0
    share = energy_share(parts)
    active: dict[str, list[bool]] = {}
    for name, values in levels.items():
        # A part plays in a bar when it's well above its own quiet moments, and it
        # isn't just a trace of another part leaking into its stem.
        real = tops[name] > 0.04 * loudest and share.get(name, 0.0) >= LEAK
        active[name] = [real and level > 0.08 * tops[name] for level in values]
    out: list[dict] = []
    for bar in range(bars):
        playing = [PART_NAMES[n] for n in ("drums", "bass", "other", "vocals") if n in active and active[n][bar]]
        if out and out[-1]["parts"] == playing:
            out[-1]["bars"][1] = bar + 1
        else:
            out.append({"bars": [bar + 1, bar + 1], "parts": playing})
    # Fold one-bar blips (a fill or a drop-out) into the section before them.
    tidy: list[dict] = []
    for s in out:
        if tidy and s["bars"][1] == s["bars"][0] and len(out) > 2:
            tidy[-1]["bars"][1] = s["bars"][1]
            continue
        if tidy and tidy[-1]["parts"] == s["parts"]:
            tidy[-1]["bars"][1] = s["bars"][1]
            continue
        tidy.append(s)
    _name(tidy)
    return tidy


def _name(sections: list[dict]) -> None:
    """Full beat where the drums and 808 both play; before the first one is the
    intro, after the last one the outro, and anything between is a breakdown."""
    full = [i for i, s in enumerate(sections) if "drums" in s["parts"] and "808" in s["parts"]]
    last = len(sections) - 1
    for i, s in enumerate(sections):
        if not s["parts"]:
            s["name"] = "silence"
        elif i in full:
            s["name"] = "full beat" + (" with vocals" if "vocals" in s["parts"] else "")
        elif i < (full[0] if full else 1):
            s["name"] = "intro"
        elif i > (full[-1] if full else last - 1):
            s["name"] = "outro"
        else:
            s["name"] = "breakdown"


def write(report: dict) -> str:
    """The recipe as Markdown."""
    src, tempo, key = report["source"], report["tempo"], report["key"]
    title = src["file"].rsplit(".", 1)[0]
    flats = music.uses_flats(key["pitch_class"], key["mode"])
    scale = [music.note_name(60 + (key["pitch_class"] + step) % 12, flats)[:-1]
             for step in music.SCALES[key["mode"]]]
    out = [f"# How to make a beat like {title}", "",
           "Made by utopia.lab from its analysis. Use it to learn the techniques and build your own beat, "
           "not to copy this one.", ""]
    number = iter(range(1, 20))

    def heading(text: str) -> None:
        out.extend([f"## {next(number)}. {text}", ""])

    # Set up
    genre = report.get("genre") or {}
    choice = genres.Choice.from_json(genre)
    swing = (report.get("drums") or {}).get("swing")
    usual = ""
    if genre.get("tempo_range"):
        lo, hi = genre["tempo_range"]
        usual = f" {genre['sub']} is usually {lo}–{hi} BPM."
    heading("Set up the project")
    out += [f"- **Tempo:** {tempo['bpm']:g} BPM, 4/4"
            + (f" (it also works as {' or '.join(f'{a:g}' for a in tempo['also_reads_as'])} BPM)"
               if tempo["also_reads_as"] else "") + "." + usual,
            f"- **Key:** {key['name']} ({key['camelot']} on the Camelot wheel). The notes that fit: "
            f"{' '.join(scale)}."]
    if swing is not None:
        feel = "straight" if swing < 53 else "a light shuffle" if swing < 58 else "a heavy shuffle"
        out.append(f"- **Swing:** about {swing:g}% ({feel}). Set your project or drum swing to match.")
    out.append("")

    # The style
    if choice:
        heading(f"The style: {choice.label()}")
        out += [f"- {tip}" for tip in choice.tips()] or [
            f"- utopia.lab has no notes on {choice.label()} yet: run `utopia genres` to see the ones it knows."]
        found = tutorials.matching(choice.words())
        if found:
            out.append("- **Your tutorials for this style:** "
                       + ", ".join(f"{path.stem} ({name})" for path, name in found)
                       + f". Show one with `utopia tutorials {found[0][0].stem}`.")
        else:
            out.append("- None of your tutorials match this style yet. Save one as a Markdown file in "
                       "~/Music/utopia.lab/tutorials (copy _template.md there) with the style in its name, "
                       "and it will be listed here.")
        out.append("")

    # Drums
    drums = report.get("drums")
    if drums and drums.get("hits"):
        heading("Drums")
        if drums.get("rough"):
            out += ["(Rough: this was analysed without stems, so some hits below are really the 808 or "
                    "other instruments. Analyse it with stems for a clean pattern.)", ""]
        out += [f"({check})" for check in drums.get("check") or []]
        out += [""] if drums.get("check") else []
        patterns = drums.get("patterns") or []
        if patterns:
            rows, used = patterns[0]["rows"], patterns[0]["bars"]
            out += [f"The main pattern, used in {len(used)} bar{'s' if len(used) != 1 else ''} "
                    f"(bars {_ranges(used)}):", "", "```", f"{'':8}1 . . . 2 . . . 3 . . . 4 . . ."]
            out += [f"{name:8}{cells}" for name, cells in rows.items()]
            out += ["```", "", "x = hit, X = accent, o = open hat, r = roll or off-grid hit.", ""]
        if len(patterns) > 1:
            rows, used = patterns[1]["rows"], patterns[1]["bars"]
            out += [f"The second pattern (bar{'s' if len(used) != 1 else ''} {_ranges(used)}):", "", "```",
                    f"{'':8}1 . . . 2 . . . 3 . . . 4 . . ."]
            out += [f"{name:8}{cells}" for name, cells in rows.items()]
            out += ["```", ""]
        rolls = drums.get("rolls") or []
        if rolls:
            kinds = Counter(r["speed"] for r in rolls)
            out.append(f"- **Hi-hat rolls:** {len(rolls)}, mostly {kinds.most_common(1)[0][0]} rolls. "
                       "Add them at the end of a bar or before the snare to keep the hats moving.")
        counts = drums.get("counts") or {}
        out.append("- **Kit:** " + ", ".join(f"{n} {k}{'s' if n != 1 else ''}" for k, n in counts.items()) + ".")
        out.append("- Drag **drums.mid** into your DAW and put your own kit on it "
                   "(kick on C1, snare D1, closed hat F♯1, open hat A♯1, perc C♯1).")
        out.append("")

    # 808
    line = report.get("bass") or {}
    if line.get("notes"):
        heading("The 808")
        loop = _main_808_bar(line["notes"])
        if loop:
            bar, notes = loop
            out += [f"The 808 pattern that repeats most (first heard in bar {bar}):", ""]
            out += [f"- beat {_beat_text(n['where'])}: **{n['note']}**, hold {music.beats_text(n['beats'])}"
                    + "".join(f", slide to {s['note']}" for s in n["slides"]) for n in notes]
            out.append("")
        clues = ((report.get("sound") or {}).get("808") or {}).get("notes") or []
        if clues:
            out += ["How the 808 sounds:", ""] + [f"- {c}" for c in clues] + [""]
        tips = [t for t in line.get("tips", []) if not t.startswith("Stems were skipped")]
        out += [f"- {t}" for t in tips]
        out += ["- Drag **808.mid** into your DAW and put your 808 on it.", ""]

    # Chords and melody
    chords = report.get("chords")
    tune = report.get("melody")
    if chords or tune:
        heading("Chords and melody")
        if chords and chords.get("progression"):
            prog = chords["progression"]
            out.append(f"- **Progression:** {' | '.join(p['name'] for p in prog)}  "
                       f"({' – '.join(p['roman'] for p in prog)})"
                       + (f", repeating every {chords['loop_bars']} bars." if chords.get("loop_bars") else "."))
            if chords.get("outlined"):
                out.append(f"- {OUTLINED} Use them as a guide for your own lines, or play them as "
                           "chords if you want a fuller sound.")
            out.append("- Drag **chords.mid** in for the chords as simple block chords, then revoice them "
                       "or play them with your own rhythm.")
        if tune and tune.get("notes"):
            first = tune["notes"][:12]
            out.append("- **Melody starts:** " + " ".join(n["note"] for n in first) + " …")
            out.append("- Drag **melody.mid** in for the top line, and **keys.mid** for everything the "
                       "melody instruments play.")
        clues = ((report.get("sound") or {}).get("synths") or {}).get("notes") or []
        out += [f"- {c}" for c in clues] + [""]

    # Arrangement
    parts = report.get("arrangement") or []
    if parts:
        heading("Arrangement")
        for s in parts:
            first, last = s["bars"]
            span = f"Bar {first}" if first == last else f"Bars {first}–{last}"
            out.append(f"- **{span}:** {s['name']} ({', '.join(s['parts']) or 'nothing'})")
        out.append("")

    # Mix
    mix = report.get("mix")
    if mix:
        heading("Mix")
        out += [f"- {n}" for n in mix.get("notes", [])] + [""]

    heading("Make it yours")
    out += ["- Keep the tempo, key and 808 sound, but write your own chord progression from the notes above.",
            "- Move one or two kicks in the drum pattern, or change where the hat rolls go.",
            "- Swap the melody instrument for one of your own sounds, then change a few notes.",
            "- Build your own arrangement: where the drums drop out, where the 808 comes in.", ""]
    return "\n".join(out)


def _ranges(bars: list[int]) -> str:
    out, start = [], None
    for i, b in enumerate(bars):
        if start is None:
            start = b
        if i + 1 == len(bars) or bars[i + 1] != b + 1:
            out.append(str(start) if start == b else f"{start}–{b}")
            start = None
    return ", ".join(out[:6]) + (" …" if len(out) > 6 else "")


def _beat_text(where: str) -> str:
    _, beat, sixteenth = (int(x) for x in where.split("."))
    return f"{beat}{('', '¼', '½', '¾')[sixteenth - 1]}"


def _main_808_bar(notes: list[dict]):
    """The bar whose 808 notes repeat most often elsewhere."""
    bars: dict[int, list[dict]] = {}
    for n in notes:
        bars.setdefault(int(n["where"].split(".")[0]), []).append(n)
    shapes = Counter()
    first: dict[tuple, int] = {}
    for bar, ns in sorted(bars.items()):
        shape = tuple((n["where"].split(".", 1)[1], n["pitch"]) for n in ns)
        shapes[shape] += 1
        first.setdefault(shape, bar)
    if not shapes:
        return None
    shape, _ = shapes.most_common(1)[0]
    bar = first[shape]
    return bar, bars[bar]

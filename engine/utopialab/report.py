"""The report: a JSON file for the apps to read, and text for people."""

from __future__ import annotations

from fractions import Fraction

from . import __version__
from .music import beats_text, clock, hz, note_name

SHOW_BARS = 4  # bars of the 808 line printed in the text report
OUTLINED = ("The parts mostly play one or two notes at a time, so these are the chords their lines "
            "outline, not chords played together.")


def build(*, track, sha, audio, stems, grid, key, notes, tips, midi_bar, extra=None) -> dict:
    """Everything that was found, as plain data."""
    flats = key.flats

    def slide(g):
        return {
            "start": round(g.start, 3),
            "end": round(g.end, 3),
            "where": grid.where(g.start),
            "pitch": g.pitch,
            "note": note_name(g.pitch, flats),
            "ms": int(round(g.time * 1000)),
        }

    def note(n):
        return {
            "start": round(n.start, 3),
            "end": round(n.end, 3),
            "where": grid.where(n.start),
            "pitch": n.pitch,
            "note": note_name(n.pitch, flats),
            "hz": round(hz(n.pitch), 2),
            "cents": n.cents,
            "beats": round(n.length / grid.period, 3),
            "velocity": n.velocity,
            "slides": [slide(g) for g in n.glides],
            "drop": None if not getattr(n, "drop", None) else
            {"semitones": n.drop[0], "ms": int(round(n.drop[1] * 1000))},
        }

    data = {
        "utopia_lab": __version__,
        "source": {
            "file": track.name,
            "sha1": sha,
            "duration": round(audio.duration, 3),
            "sample_rate": audio.sr,
            "channels": audio.channels,
        },
        "stems": stems,
        "tempo": {
            "bpm": grid.bpm,
            "exact_bpm": round(60.0 / grid.period, 3),
            "also_reads_as": grid.alternatives,
            "beats_per_bar": grid.beats_per_bar,
            "bar_one": round(grid.origin, 3),
            "grid_fit": round(grid.fit, 2),
            "bar_confidence": round(grid.bar_confidence, 2),
        },
        "key": {
            "name": key.name,
            "mode": key.mode,
            "pitch_class": key.pc,
            "camelot": key.camelot,
            "relative": key.relative,
            "confidence": key.confidence,
            "strength": key.strength,
            "tuning_cents": key.tuning_cents,
            "ranking": [{"key": k, "score": s} for k, s in key.ranking],
        },
        "bass": {
            "midi": "808.mid" if notes else None,
            "midi_starts_at_bar": midi_bar,
            "notes": [note(n) for n in notes],
            "tips": tips,
        },
    }
    data.update(extra or {})
    return data


def plain_note(n, grid, flats: bool) -> dict:
    """A melody or keys note in the same shape as an 808 note."""
    return {
        "start": round(n.start, 3),
        "end": round(n.end, 3),
        "where": grid.where(n.start),
        "pitch": n.pitch,
        "note": note_name(n.pitch, flats),
        "hz": round(hz(n.pitch), 2),
        "cents": None,
        "beats": round((n.end - n.start) / grid.period, 3),
        "velocity": n.velocity,
        "slides": [],
    }


def note_sheet(bars: list[tuple[int, list[dict]]]) -> list[str]:
    """The 808 line as lines of text, bar by bar: where each note lands, what it
    is and how long to hold it. A bar that repeats an earlier one says so."""
    out = [f"  {'bar':5}{'play on':10}{'note':7}{'hold for':22}then"]
    seen: dict[tuple, int] = {}
    for bar, notes in bars:
        shape = tuple((n["where"].split(".", 1)[1], n["pitch"], round(n["beats"] * 4),
                       tuple((s["where"], s["pitch"]) for s in n["slides"]
                             if s["where"].split(".")[0] == str(bar)))
                      for n in notes)
        shape = tuple((w, p, q, tuple((sw.split(".", 1)[1], sp) for sw, sp in sl))
                      for w, p, q, sl in shape)
        if shape in seen:
            out.append(f"  {bar:<5}same as bar {seen[shape]}")
            continue
        seen[shape] = bar
        for i, n in enumerate(notes):
            then = "   ".join(
                f"slide {'up' if s['pitch'] > n['pitch'] else 'down'} to {s['note']} on "
                f"{_on_beat(s['where'], bar)}" for s in n["slides"]
            )
            out.append(f"  {str(bar) if i == 0 else '':5}{_on_beat(n['where'], bar):10}{n['note']:7}"
                       f"{_hold(n['beats']):22}{then}".rstrip())
    out.append("  Beats are counted 1 to 4 in each bar; ¼ beat is a 16th note.")
    return out


def by_bar(notes: list[dict]) -> list[tuple[int, list[dict]]]:
    bars: dict[int, list[dict]] = {}
    for n in notes:
        bars.setdefault(int(n["where"].split(".")[0]), []).append(n)
    return sorted(bars.items())


def _on_beat(where: str, bar: int) -> str:
    """'7.2.3' -> 'beat 2½'. A slide that lands in a later bar names the bar."""
    b, beat, sixteenth = (int(x) for x in where.split("."))
    text = f"beat {beat}{_QUARTER_MARKS[sixteenth - 1]}"
    return text if b == bar else f"bar {b} {text}"


_QUARTER_MARKS = ("", "¼", "½", "¾")


def _hold(beats: float) -> str:
    """'¾ beat (3/16 bar)', '2 beats (½ bar)', '4 beats (1 bar)'."""
    sixteenths = max(1, round(beats * 4))
    whole, rest = divmod(sixteenths, 16)
    part = Fraction(rest, 16)
    part_text = _BAR_PARTS.get(part, f"{part.numerator}/{part.denominator}") if rest else ""
    if whole == 0:
        of_bar = f"{part_text} bar"
    else:
        gap = " " if "/" in part_text else ""
        of_bar = f"{whole}{gap}{part_text} bar{'s' if sixteenths > 16 else ''}"
    return f"{beats_text(sixteenths / 4)} ({of_bar})"


_BAR_PARTS = {Fraction(1, 2): "½", Fraction(1, 4): "¼", Fraction(3, 4): "¾", Fraction(1, 8): "⅛",
              Fraction(3, 8): "⅜", Fraction(5, 8): "⅝", Fraction(7, 8): "⅞"}


def _seconds(t: float) -> str:
    """Seconds to 2 places, without a "-0.00" for a hair before the start."""
    return f"{0.0 if -0.005 < t <= 0 else t:.2f}"  # catches -0.0 too


def render(report: dict, folder=None, full: bool = False) -> str:
    """The report as text. `full` lists every 808 note (report.txt); otherwise
    the first few bars (the terminal)."""
    src, tempo, key, line = report["source"], report["tempo"], report["key"], report["bass"]
    out = [f"utopia.lab  ·  {src['file']}  ·  {clock(src['duration'])}", ""]

    genre = report.get("genre") or {}
    if genre.get("genre") or genre.get("sub") or genre.get("styles"):
        out.append(f"GENRE   {genre['label']}")
        out += [f"        {note}" for note in genre.get("adjusted") or []]
    also = " or ".join(_bpm(a) for a in tempo["also_reads_as"])
    out.append(f"TEMPO   {_bpm(tempo['bpm'])} BPM" + (f"  ·  also reads as {also}" if also else ""))
    out.append(f"        bar 1 starts {_seconds(tempo['bar_one'])} s in  ·  "
               f"{round(100 * tempo['grid_fit'])}% of the hits sit on the 16th-note grid")
    out.append(f"KEY     {key['name']}  ·  {key['camelot']} on the Camelot wheel  ·  {key['strength']}")
    out.append(f"        relative {'major' if key['mode'] == 'minor' else 'minor'}: {key['relative']}"
               + (f"  ·  tuned {key['tuning_cents']:+.0f} cents" if abs(key["tuning_cents"]) >= 15 else ""))
    if report["stems"]:
        shares = "  ·  ".join(f"{name} {round(100 * share)}%"
                              for name, share in report["stems"]["share"].items())
        out.append(f"STEMS   {shares}")
    out.append("")

    notes = line["notes"]
    if not notes:
        out.append("808 LINE   no 808 or bass line found")
    else:
        pitches = [n["pitch"] for n in notes] + [s["pitch"] for n in notes for s in n["slides"]]
        low, high = min(pitches), max(pitches)
        lowest = next(_name(n, low) for n in notes if low in _pitches(n))
        highest = next(_name(n, high) for n in notes if high in _pitches(n))
        slides = sum(len(n["slides"]) for n in notes)
        out.append(f"808 LINE   {len(notes)} notes  ·  {lowest} to {highest} "
                   f"({hz(low):.0f}–{hz(high):.0f} Hz)  ·  {slides} slide{'s' if slides != 1 else ''}")
        out.append("")
        bars = by_bar(notes)
        shown = bars if full else bars[:SHOW_BARS]
        out += note_sheet(shown)
        if full:
            out.append(f"  All {len(notes)} notes are also in 808.mid.")
        else:
            out.append(f"  Bars {bars[0][0]}–{shown[-1][0]} shown. Every note, bar by bar, is in "
                       f"report.txt, or run:  utopia notes \"{src['file']}\"")
        out.append("")
        out.append("HOW TO PLAY IT")
        for tip in line["tips"]:
            out.append(f"  · {tip}")
    out.append("")

    out += _more_sections(report, full)

    if folder is not None:
        out.append(f"SAVED IN  {_home(folder)}")
        files = []
        if report["stems"]:
            files.append("  ".join(f"stems/{name}.wav" for name in report["stems"]["share"]))
        files.append("  ".join(report.get("midi_files") or (["808.mid"] if notes else [])))
        files.append("  ".join(f"Vital/{f}" for k, f in (report.get("vital") or {}).items() if k != "error"))
        files.append("recipe.md  report.txt  report.json")
        out += [f"  {f}" for f in files if f]
        if notes:
            start_bar = line["midi_starts_at_bar"]
            out.append(f"  The MIDI files start at bar {start_bar} and are set to {_bpm(tempo['bpm'])} BPM. "
                       f"In the audio, bar 1 is {_seconds(tempo['bar_one'])} s in, so move the audio "
                       f"{_seconds(tempo['bar_one'])} s earlier to line them up.")
        out.append(f"  How to make a beat like this: recipe.md, or run:  utopia recipe \"{src['file']}\"")
    return "\n".join(out) + "\n"


def _more_sections(report: dict, full: bool) -> list[str]:
    """Drums, chords, melody, sound, mix and arrangement."""
    out: list[str] = []
    drums = report.get("drums")
    if drums and drums.get("hits"):
        counts = "  ·  ".join(f"{k} {n}" for k, n in drums["counts"].items())
        extra = []
        if drums.get("swing") is not None:
            extra.append(f"swing {drums['swing']:g}%")
        if drums.get("rolls"):
            extra.append(f"{len(drums['rolls'])} hat rolls")
        out.append(f"DRUMS   {counts}" + (f"  ·  {'  ·  '.join(extra)}" if extra else ""))
        if drums.get("rough"):
            out.append("  Rough: without stems, attacks from the 808 and other instruments show up as "
                       "drum hits. Run it again without --no-stems for a clean pattern.")
        out += [f"  {check}" for check in drums.get("check") or []]
        for i, pattern in enumerate((drums.get("patterns") or [])[:2]):
            used = len(pattern["bars"])
            title = "main pattern" if i == 0 else "second pattern"
            out.append(f"  {title}, in {used} bar{'s' if used != 1 else ''} (first in bar {pattern['bars'][0]}):")
            out.append(f"  {'':8}1 . . . 2 . . . 3 . . . 4 . . .")
            out += [f"  {name:8}{cells}" for name, cells in pattern["rows"].items()]
        out.append("")
    chords = report.get("chords")
    if chords and chords.get("progression"):
        prog = chords["progression"]
        loop = f"  ·  repeats every {chords['loop_bars']} bars" if chords.get("loop_bars") else ""
        out.append(f"CHORDS  {' | '.join(p['name'] for p in prog)}   ({' – '.join(p['roman'] for p in prog)}){loop}")
        if chords.get("outlined"):
            out.append(f"  {OUTLINED}")
        out.append("")
    tune = report.get("melody")
    if tune and tune.get("notes"):
        notes = tune["notes"]
        more = " …" if len(notes) > 8 else ""
        out.append(f"MELODY  {len(notes)} notes from bar {notes[0]['where'].split('.')[0]}  ·  "
                   f"{' '.join(n['note'] for n in notes[:8])}{more}")
        if full:
            out += note_sheet(by_bar(notes))
        else:
            out.append(f"  Every note:  utopia notes \"{report['source']['file']}\" --part melody")
        out.append("")
    sound = report.get("sound") or {}
    lines = [f"808: {c}" for c in (sound.get("808") or {}).get("notes", [])]
    lines += [f"melody: {c}" for c in (sound.get("synths") or {}).get("notes", [])]
    if lines:
        out.append("SOUND")
        out += [f"  · {c}" for c in lines]
        out.append("")
    mix = report.get("mix")
    if mix:
        if mix["lufs"] is None:
            out.append(f"MIX     {mix['notes'][0]}")
        else:
            out.append(f"MIX     {mix['lufs']:g} LUFS  ·  peaks {mix['true_peak_db']:+g} dBTP  ·  "
                       f"loudness range {mix['loudness_range_lu']:g} LU")
            out += [f"  · {n}" for n in mix["notes"]]
        out.append("")
    parts = report.get("arrangement") or []
    if parts:
        out.append("SECTIONS")
        for s in parts:
            first, last = s["bars"]
            span = f"bar {first}" if first == last else f"bars {first}–{last}"
            out.append(f"  {span:12}{s['name']}  ({', '.join(s['parts']) or 'nothing'})")
        out.append("")
    return out


def _bpm(value: float) -> str:
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def _pitches(n: dict) -> list[int]:
    return [n["pitch"]] + [s["pitch"] for s in n["slides"]]


def _name(n: dict, pitch: int) -> str:
    if n["pitch"] == pitch:
        return n["note"]
    return next(s["note"] for s in n["slides"] if s["pitch"] == pitch)


def _home(folder) -> str:
    from pathlib import Path

    folder = Path(folder)
    try:
        return "~/" + str(folder.resolve().relative_to(Path.home().resolve()))
    except ValueError:
        return str(folder)

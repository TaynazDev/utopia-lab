"""Turn utopia.lab results into the note files the 3D prototype's NOTES screen reads.

    .venv/bin/python prototypes/device-3d/tools/notes_json.py --example
        writes notes/example_track.json: the synthetic example track, safe to commit
    .venv/bin/python prototypes/device-3d/tools/notes_json.py ~/Music/utopia.lab/ETHANOL
        writes audio/ETHANOL.notes.json: audio/ is gitignored, so your own music stays on your Mac

Also puts the song's stems (drums, bass, other, vocals) in audio/<track>/ for SOLO, the sampler and the STEMS mixer:
links to your results folder, or written fresh for the example. The sampler's dots are the clean hits
`utopia sample` suggests, from the engine's own sampling.candidates.
Times are in seconds from the start of the audio, so the piano roll follows the song.
Each note is [start, end, pitch, slide-to pitch or null].
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
FLATS = ["C", "D♭", "D", "E♭", "E", "F", "G♭", "G", "A♭", "A", "B♭", "B"]  # for keys written with flats, like F minor


def name(pitch: int, names=NAMES) -> str:
    return f"{names[pitch % 12]}{pitch // 12 - 1}"


def rounded(notes):
    return [[round(s, 3), round(e, 3), int(p), g] for s, e, p, g in sorted(notes)]


def bass_pieces(notes):
    """report.json's 808 notes, cut where each slide starts: [start, end, pitch, the pitch it slides to]."""
    out = []
    for n in notes:
        slides = n.get("slides") or []
        bounds = [n["start"]] + [g["start"] for g in slides] + [n["end"]]
        pitches = [n["pitch"]] + [g["pitch"] for g in slides]
        for i, p in enumerate(pitches):
            out.append((bounds[i], bounds[i + 1], p, pitches[i + 1] if i + 1 < len(pitches) else None))
    return out


def tips_from_recipe(md: str) -> dict[str, list[str]]:
    """The how-to-play bullets of the recipe's 808 and chords-and-melody steps."""
    def section(title: str) -> list[str]:
        m = re.search(rf"^##+ \d+\. {re.escape(title)}\n(.*?)(?=^##+ |\Z)", md, re.M | re.S)
        lines = [ln[2:].strip() for ln in (m.group(1).splitlines() if m else []) if ln.startswith("- ")]
        return [re.sub(r"\*+(.*?)\*+", r"\1", ln) for ln in lines if not ln.startswith("beat ")]

    bass = section("The 808")
    both = section("Chords and melody")
    chords = [ln for ln in both if "chord" in ln.lower() or ln.startswith("Progression")]
    return {"808": bass, "chords": chords, "melody": [ln for ln in both if ln not in chords]}


def from_results(folder: Path) -> tuple[str, dict]:
    import pretty_midi

    report = json.loads((folder / "report.json").read_text())
    tempo = report.get("tempo", {})
    offset = float(tempo.get("bar_one") or 0.0)  # the MIDI files' bar 1 is the song's bar 1
    # recipe.md is written with every analysis; an older breakdown file may be left from an earlier run
    md = folder / "recipe.md" if (folder / "recipe.md").exists() else next(folder.glob("*(utopia.lab breakdown).md"), None)
    tips = tips_from_recipe(md.read_text()) if md else {}
    parts = {}
    if report.get("bass", {}).get("notes"):  # the report has the slides written out; the MIDI only overlaps them
        parts["808"] = {"notes": rounded(bass_pieces(report["bass"]["notes"])), "tips": tips.get("808", [])}
    for part, file in (("chords", "chords.mid"), ("melody", "melody.mid")):
        path = folder / file
        if not path.exists():
            continue
        midi = pretty_midi.PrettyMIDI(str(path))
        notes = [(n.start + offset, n.end + offset, n.pitch, None) for i in midi.instruments for n in i.notes]
        parts[part] = {"notes": rounded(notes), "tips": tips.get(part, [])}
    title = folder.name
    stems = HERE / "audio" / title
    stems.mkdir(parents=True, exist_ok=True)
    for stem in MIX:
        src, link = folder / "stems" / f"{stem}.wav", stems / f"{stem}.wav"
        if src.exists() and not link.exists():
            link.symlink_to(src)
    have = [stem for stem in MIX if (stems / f"{stem}.wav").exists()]
    song = next((HERE / "audio" / f"{title}{ext}" for ext in (".mp3", ".wav", ".flac", ".m4a") if (HERE / "audio" / f"{title}{ext}").is_file()), None)
    hits = sample_hits(report, {"808": folder / "stems" / "bass.wav", "synths": folder / "stems" / "other.wav", "full": song})
    return title, {"title": title, "stems": STEMS(title), "mix": MIXER(title, have), "bpm": tempo.get("bpm"), "barOne": offset, "beatsPerBar": tempo.get("beats_per_bar", 4),
                   "parts": parts, "hits": hits, "overview": overview_of(report),
                   "steps": recipe_steps(folder / "recipe.md"), "rebuilds": {"reaper": next((p.name for p in sorted(folder.glob("*.RPP"))), None), "fl": "FL Studio" if (folder / "FL Studio").is_dir() else None}, "master": report.get("mix") or None, "sounds": {**(report.get("sound") or {}), "presets": report.get("vital") or {}}}


def recipe_steps(path: Path) -> list[dict]:
    """The recipe, cut at its ## headings, for REBUILD's checklist. The glossary comes last, as a page to read, not a step."""
    if not path.is_file():
        return []
    steps, title, body = [], None, []
    for line in path.read_text().splitlines() + ["## (end)"]:
        if line.startswith("## "):
            if title:
                text = "\n".join(body).strip()
                text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)  # bold and italics are for the Markdown file, not the screen
                text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
                steps.append({"title": re.sub(r"^\d+\.\s*", "", title), "n": (re.match(r"^(\d+)\.", title) or [None, None])[1],
                              "body": text, "ref": title.lower() == "glossary"})
            title, body = line[3:].strip(), []
        elif title:
            body.append(line)
    return steps


def overview_of(report: dict) -> dict:
    """What OVERVIEW shows: the sections and which parts play in each, the first four chords, the big facts."""
    key, chords = report.get("key", {}), report.get("chords", {})
    return {
        "length": report.get("source", {}).get("duration"), "key": key.get("name"), "camelot": key.get("camelot"), "relative": key.get("relative"),
        "genre": (report.get("genre") or {}).get("label"), "lufs": (report.get("mix") or {}).get("lufs"),
        "sections": report.get("arrangement") or [],
        "progression": [{"bar": c["bar"], "name": c["name"], "roman": c.get("roman", "")} for c in (chords.get("progression") or [])[:4]],
    }


def sample_hits(report: dict, sources: dict) -> dict:
    """The clean hits `utopia sample` marks under the song, per source: [start, length, note]."""
    sys.path.insert(0, str(HERE.parent.parent / "engine"))
    from utopialab import sampling
    from utopialab.audio import Audio, load

    out = {}
    for source, audio in sources.items():
        if isinstance(audio, Path):
            if not audio.is_file():
                continue
            audio = load(audio)
        elif not isinstance(audio, Audio):
            continue
        out[source] = [[round(c.start, 3), round(c.length, 3), c.note] for c in sampling.candidates(report, source, audio)]
    return out


MIX = ("drums", "bass", "other", "vocals")


def MIXER(title: str, have) -> dict:
    """The STEMS mixer's four strips, in order; a stem the song doesn't have is left out."""
    return {stem: f"audio/{title}/{stem}.wav" for stem in MIX if stem in have}


def STEMS(title: str) -> dict:
    return {"808": f"audio/{title}/bass.wav", "chords": f"audio/{title}/other.wav", "melody": f"audio/{title}/other.wav"}


def example() -> dict:
    sys.path.insert(0, str(HERE.parent.parent / "engine"))
    from utopialab import example as ex
    from utopialab.music import PITCH_CLASSES

    import soundfile as sf

    track = ex.make()
    stems = HERE / "audio" / "example_track"
    stems.mkdir(parents=True, exist_ok=True)
    for stem in track.parts:
        sf.write(stems / f"{stem}.wav", track.parts[stem].T, track.sr, subtype="PCM_16")
    beat, home = 60.0 / track.bpm, PITCH_CLASSES[track.tonic]
    bar = 4 * beat
    at = lambda b, beats: track.bar_one + b * bar + beats * beat  # noqa: E731
    bass = [(n.start, n.end, n.pitch, n.glide_to) for n in track.bass_notes]
    chords, melody, names = [], [], []
    tune = ex.MELODIES[track.mode]
    for b in range(16):
        root, quality = ex.PROGRESSIONS[track.mode][b % 4]
        pitches = [48 + (home + root) % 12 + i for i in ex.TRIADS[quality]]
        chords += [(at(b, 0), at(b, 4), p, None) for p in pitches]
        if b < 4:
            names.append(FLATS[(home + root) % 12] + ("m" if quality == "min" else ""))
        for i, step in enumerate(tune[(b % 2) * 8:(b % 2) * 8 + 8]):
            if step is not None:
                melody.append((at(b, i * 0.5), at(b, i * 0.5 + 0.45), 72 + home + step, None))
    first = melody[0][2]
    from utopialab.audio import Audio

    as_report = lambda ns: [{"start": a, "end": b, "pitch": p, "note": name(p, FLATS), "slides": [1] if g is not None else []} for a, b, p, g in ns]  # noqa: E731
    report = {"bass": {"notes": as_report(bass)}, "melody": {"notes": as_report(melody)}}
    hits = sample_hits(report, {"808": Audio(track.parts["bass"].astype("float32"), track.sr),
                                "synths": Audio(track.parts["other"].astype("float32"), track.sr),
                                "full": Audio(track.mix.astype("float32"), track.sr)})
    from types import SimpleNamespace as N

    from utopialab import mix as mixing, music, recipe, sound
    from utopialab.tempo import Grid

    pc = PITCH_CLASSES[track.tonic]
    grid = Grid(bpm=track.bpm, period=60.0 / track.bpm, origin=track.bar_one, alternatives=[], fit=1.0, bar_confidence=1.0)
    length = track.mix.shape[1] / track.sr
    overview = {
        "length": round(length, 3), "key": music.key_name(pc, track.mode), "camelot": music.camelot(pc, track.mode),
        "relative": music.key_name(*music.relative_key(pc, track.mode)), "genre": None, "lufs": None,
        "sections": recipe.sections({n: Audio(a.astype("float32"), track.sr) for n, a in track.parts.items()}, grid, length),
        "progression": [{"bar": i + 1, "name": n, "roman": ""} for i, n in enumerate(names)],
    }
    # the sounds, measured by the engine the same way analyze does; the 808's slides use the generator's own slide time
    notes808 = [N(start=n.start, end=n.end, length=n.end - n.start, pitch=n.pitch, cents=0, drop=None, velocity=100,
                  glides=[N(start=n.glide_at, end=n.glide_at + ex.GLIDE_TIME, pitch=n.glide_to, time=ex.GLIDE_TIME)] if n.glide_at else [])
                for n in track.bass_notes]
    played = [N(start=a, end=b, length=b - a, pitch=p, velocity=100) for a, b, p, _ in chords + melody]
    sounds = {"808": sound.eight08(track.parts["bass"], track.sr, notes808), "synths": sound.synths(track.parts["other"], track.sr, played), "presets": {}}
    held = {}
    for s, e, p, _ in bass:
        held[p] = held.get(p, 0) + e - s
    return {
        "title": "example track", "stems": STEMS("example_track"), "mix": MIXER("example_track", track.parts), "overview": overview, "master": mixing.measure(track.mix, track.sr), "sounds": sounds, "bpm": track.bpm, "barOne": track.bar_one, "beatsPerBar": 4,
        "parts": {
            "808": {"notes": rounded(bass), "tips": [
                "It comes in on bar 3 and follows the root of each chord.",
                "It slides once every bar. Set your 808 to mono with glide on, about 80 ms.",
                f"It spends the most time on {name(max(held, key=held.get), FLATS)}.",
                "Drag 808.mid into your DAW and put your 808 on it."]},
            "chords": {"notes": rounded(chords), "tips": [
                "Progression: " + " | ".join(names) + "  (i – i – VI – VII), one chord per bar.",
                "A soft pad holds each chord for the whole bar.",
                "Play them as simple three-note chords, then try spreading the notes out."]},
            "melody": {"notes": rounded(melody), "tips": [
                f"A bell plays eighth notes: two bars that repeat, starting on {name(first, FLATS)}.",
                "Short notes with a fast decay. Leave the gaps in: they make the bounce.",
                "Pan it a little to the left so it sits beside the 808."]},
        },
        "hits": hits,
    }


def main() -> None:
    args = sys.argv[1:]
    if args == ["--example"]:
        out = HERE / "notes" / "example_track.json"
        data = example()
    elif len(args) == 1:
        title, data = from_results(Path(args[0]).expanduser())
        out = HERE / "audio" / f"{title}.notes.json"
    else:
        sys.exit(__doc__)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    counts = ", ".join(f"{k} {len(v['notes'])}" for k, v in data["parts"].items())
    counts += "; hits " + ", ".join(f"{k} {len(v)}" for k, v in data.get("hits", {}).items())
    print(f"wrote {out.relative_to(HERE)}: {counts}")


if __name__ == "__main__":
    main()

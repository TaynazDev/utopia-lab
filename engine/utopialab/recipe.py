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

PART_NAMES = {"drums": "drums", "bass": "808", "other": "synths", "vocals": "vocals"}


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
    """The recipe as Markdown: a step-by-step lesson a beginner can follow."""
    src, tempo, key = report["source"], report["tempo"], report["key"]
    title = src["file"].rsplit(".", 1)[0]
    flats = music.uses_flats(key["pitch_class"], key["mode"])
    scale = [music.note_name(60 + (key["pitch_class"] + step) % 12, flats)[:-1]
             for step in music.SCALES[key["mode"]]]
    stems = report.get("stems") or {}
    pieces = sorted(((stems.get("drum_pieces") or {}).get("files") or {}))
    out = [f"# How to make a beat like {title}", "",
           "Made by utopia.lab from its analysis. Use it to learn the techniques and build your own beat, "
           "not to copy this one.", "",
           "Each step says **what** you're making, **why** it matters, **how** to do it, and how to "
           "**check** it. Words in *italics* are explained in the glossary at the end. You don't need to "
           "do it all at once: steps 1 to 4 already give you a loop that sounds like the track.", ""]

    # Before you start
    files = [name for name in ("808.mid", "drums.mid", "chords.mid", "melody.mid", "keys.mid",
                               "guitar.mid", "piano.mid", "vocals.mid")
             if name in (report.get("midi_files") or [])]
    out += ["## Before you start", "",
            "**What you need:** a *DAW* (any music program: FL Studio, REAPER, Ableton, Logic, GarageBand or "
            "Soundtrap all work), an *808* sound, a drum kit and one or two synth sounds. Free ones are fine.", "",
            "**What utopia.lab made for you,** in the same folder as this recipe:", ""]
    describe = {"808.mid": "the 808 line, note for note, read from the 808 stem",
                "drums.mid": "every drum hit, each drum read from its own track (one note lane per drum)",
                "chords.mid": "the chords, as simple block chords", "melody.mid": "the synth's top line, read from the synth stem",
                "keys.mid": "every note in the synth stem (lead and chords)",
                "guitar.mid": "the guitar, read from the guitar stem",
                "piano.mid": "the piano, read from the piano stem",
                "vocals.mid": "the tune the vocals sing, read from the vocal stem"}
    out += [f"- **{name}**: {describe[name]}." for name in files]
    if stems.get("files"):
        out.append("- **stems/**: the song split into its parts (drums, 808, synths, vocals). Play one on its own "
                   "to hear exactly what that part does.")
    if pieces:
        out.append(f"- **stems/drums/**: the drums split further, one file per drum ({', '.join(pieces)}).")
    out += ["",
            "**How to use a MIDI file:** a *MIDI* file holds notes, not sound. Drag it onto an instrument "
            "track in your DAW and that instrument plays the notes. If the notes land in the wrong place, "
            "drag the clip so it starts at bar 1.", "",
            "**Shortcut:** `utopia reaper` builds a ready-made REAPER project from all of this, and `utopia fl` "
            "makes a folder laid out for FL Studio, with a step-by-step guide.", ""]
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
    out += ["**What:** the tempo (how fast) and the key (which notes sound right together). "
            "**Why:** set them first and every MIDI file and loop you add will line up and sound in tune.", "",
            f"- **Tempo:** {tempo['bpm']:g} *BPM*, 4/4"
            + (f" (it also works as {' or '.join(f'{a:g}' for a in tempo['also_reads_as'])} BPM)"
               if tempo["also_reads_as"] else "") + "." + usual,
            f"- **Key:** {key['name']} ({key['camelot']} on the *Camelot wheel*). The notes that fit: "
            f"{' '.join(scale)}."]
    if swing is not None:
        feel = "straight" if swing < 53 else "a light shuffle" if swing < 58 else "a heavy shuffle"
        out.append(f"- **Swing:** about {swing:g}% ({feel}). Set your project or drum *swing* to match.")
    out += ["", "**How:**", "",
            f"1. Type {tempo['bpm']:g} into your DAW's tempo box (usually at the top of the screen).",
            "2. Leave the time signature at 4/4: four beats in each bar.",
            f"3. Write the key somewhere you'll see it. When you write notes, stick to {' '.join(scale)} "
            "and they'll fit.", "",
            "**Check:** press play with the metronome on. It should feel as fast as the original. If it feels "
            "twice as fast or slow, use one of the other tempos above.", ""]

    # The style
    if choice:
        heading(f"The style: {choice.label()}")
        out += ["**What:** the habits of this style: the sounds and tricks that make a beat sound like it.", ""]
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
        out += ["**What:** the beat's rhythm: the kick (the low thump), the snare or clap (the crack), and the "
                "hi-hats (the ticking on top). **Why:** the drums set the groove everything else sits on.", ""]
        if drums.get("rough"):
            out += ["(Rough: this was analysed without stems, so some hits below are really the 808 or "
                    "other instruments. Analyse it with stems for a clean pattern.)", ""]
        out += [f"({check})" for check in drums.get("check") or []]
        out += [""] if drums.get("check") else []
        patterns = drums.get("patterns") or []
        if patterns:
            out += ["**How to read the grid:** each row is one drum. Each row is one bar, cut into 16 steps "
                    "(the numbers are the 4 beats). Put a hit wherever you see a letter, and leave the dots "
                    "empty. This is exactly how a *step sequencer* works, so you can copy it straight in.", ""]
            rows, used = patterns[0]["rows"], patterns[0]["bars"]
            out += [f"The main pattern, used in {len(used)} bar{'s' if len(used) != 1 else ''} "
                    f"(bars {_ranges(used)}):", "", "```", f"{'':8}1 . . . 2 . . . 3 . . . 4 . . ."]
            out += [f"{name:8}{cells}" for name, cells in rows.items()]
            out += ["```", "", "x = hit, X = accent (hit harder: a higher *velocity*), o = open hat, "
                    "r = roll or off-grid hit.", ""]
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
                       "A *roll* is a burst of fast hats. Add them at the end of a bar or before the snare to "
                       "keep the hats moving.")
        counts = drums.get("counts") or {}
        out.append("- **Kit:** " + ", ".join(f"{n} {k}{'s' if n != 1 else ''}" for k, n in counts.items()) + ".")
        out += ["", "**How:**", "",
                "1. Make a drum track and load a kit: one kick, one snare or clap, one closed and one open hi-hat.",
                "2. Either copy the grid above into your step sequencer, or drag **drums.mid** onto the kit. "
                "It uses the standard drum notes: kick on C1, snare D1, closed hat F♯1, open hat A♯1, "
                "perc C♯1, tom B1, cymbal C♯2. If a drum plays the wrong sound, move its notes to the key "
                "your kit uses for that drum.",
                "3. Loop the bar and pick sounds by ear: try a few kicks until one sits well with the others."]
        if pieces:
            out.append("4. Not sure what a drum sounds like? Play its file in stems/drums/ on its own.")
        out += ["", "**Check:** play your loop next to stems/drums.wav. The hits should land in the same places.",
                ""]

    # 808
    line = report.get("bass") or {}
    if line.get("notes"):
        heading("The 808")
        out += ["**What:** the *808* is the deep bass that plays notes, the low end most trap, drill and rap beats "
                "are built on. **Why:** it carries the beat's weight and its melody in the low end.", ""]
        loop = _main_808_bar(line["notes"])
        if loop:
            bar, notes = loop
            out += [f"The 808 pattern that repeats most (first heard in bar {bar}). \"Beat 1½\" means halfway "
                    "between beat 1 and beat 2:", ""]
            out += [f"- beat {_beat_text(n['where'])}: **{n['note']}**, hold {music.beats_text(n['beats'])}"
                    + "".join(f", slide to {s['note']}" for s in n["slides"]) for n in notes]
            out.append("")
        clues = ((report.get("sound") or {}).get("808") or {}).get("notes") or []
        if clues:
            out += ["How the 808 sounds:", ""] + [f"- {c}" for c in clues] + [""]
        tips = [t for t in line.get("tips", []) if not t.startswith("Stems were skipped")]
        out += [f"- {t}" for t in tips]
        out += ["", "**How:**", "",
                "1. Make an instrument track with an 808: a sampler with an 808 sample, or an 808 synth.",
                "2. Set it to *mono*, so only one note plays at a time; that's what lets notes *glide* into each "
                "other.",
                "3. Drag **808.mid** onto it, or type in the pattern above.",
                "4. Shape the sound with the notes under \"How the 808 sounds\".", "",
                "**Check:** play it with stems/bass.wav. Same notes, same slides? Then turn the 808 up until it's "
                "as heavy as the original.", ""]

    # Chords and melody
    chords = report.get("chords")
    tune = report.get("melody")
    if chords or tune:
        heading("Chords and melody")
        out += ["**What:** the *chords* are notes played together that set the mood; the *melody* is the tune "
                "on top. **Why:** they're what people hum, and they give the beat its feeling.", ""]
        if chords and chords.get("progression"):
            prog = chords["progression"]
            out.append(f"- **Progression:** {' | '.join(p['name'] for p in prog)}  "
                       f"({' – '.join(p['roman'] for p in prog)})"
                       + (f", repeating every {chords['loop_bars']} bars." if chords.get("loop_bars") else "."))
            out.append("- The *Roman numerals* say where each chord sits in the key, so you can play the same "
                       "progression in any key.")
            if chords.get("outlined"):
                out.append(f"- {OUTLINED} Use them as a guide for your own lines, or play them as "
                           "chords if you want a fuller sound.")
            out.append("- Drag **chords.mid** in for the chords as simple block chords, then revoice them "
                       "or play them with your own rhythm.")
        if tune and tune.get("notes"):
            first = tune["notes"][:12]
            out.append("- **Melody starts:** " + " ".join(n["note"] for n in first) + " … (the number is the "
                       "*octave*: C4 is middle C).")
            out.append("- Drag **melody.mid** in for the top line, and **keys.mid** for everything the "
                       "melody instruments play.")
        clues = ((report.get("sound") or {}).get("synths") or {}).get("notes") or []
        out += [f"- {c}" for c in clues]
        out += ["", "**How:**", "",
                "1. Make an instrument track with a synth or keys sound (a pluck, bell or pad is a good start).",
                "2. Drag **chords.mid** onto it and listen. Then try **melody.mid** on a second sound.",
                "3. Change a few notes, using only the notes of the key from step 1, until it feels like yours.", "",
                "**Check:** play it with stems/other.wav. The mood should match, even if your notes are different.",
                ""]

    # Arrangement
    parts = report.get("arrangement") or []
    if parts:
        heading("Arrangement")
        out += ["**What:** the order of the song's sections: which parts play when. **Why:** a beat that changes "
                "keeps the listener (and the rapper) interested. A *bar* is 4 beats.", ""]
        for s in parts:
            first, last = s["bars"]
            span = f"Bar {first}" if first == last else f"Bars {first}–{last}"
            out.append(f"- **{span}:** {s['name']} ({', '.join(s['parts']) or 'nothing'})")
        out += ["", "**How:** copy your loop along the timeline to the last bar above, then delete or mute "
                "parts so each section has only the parts listed for it. Bring parts in and take them out on "
                "the first beat of a bar.", ""]

    # Mix
    mix = report.get("mix")
    if mix:
        heading("Mix")
        out += ["**What:** balancing the parts and setting the final loudness. **Why:** a good mix lets every "
                "part be heard and makes the beat hit as hard as the original.", ""]
        out += [f"- {n}" for n in mix.get("notes", [])]
        out += ["", "**How:**", "",
                "1. Balance first: start with the 808 and kick, then bring up the rest until everything is heard.",
                "2. Keep the 808 and kick in *mono*.",
                "3. On the master, put a *limiter* last, with its ceiling at -1 dB, and turn it up until the beat "
                "is about as loud as the original (*LUFS* above).", "",
                "**Check:** switch between your beat and the original at the same volume. Which parts are louder "
                "or quieter in yours?", ""]

    heading("Make it yours")
    out += ["- Keep the tempo, key and 808 sound, but write your own chord progression from the notes above.",
            "- Move one or two kicks in the drum pattern, or change where the hat rolls go.",
            "- Swap the melody instrument for one of your own sounds, then change a few notes.",
            "- Build your own arrangement: where the drums drop out, where the 808 comes in.", ""]

    out += ["## Glossary", ""] + [f"- **{word}:** {meaning}" for word, meaning in GLOSSARY] + [""]
    return "\n".join(out)


GLOSSARY = [
    ("808", "a deep, booming bass sound that plays notes, named after the Roland TR-808 drum machine."),
    ("bar", "a group of 4 beats. Songs are counted in bars."),
    ("BPM", "beats per minute: how fast the song is."),
    ("Camelot wheel", "a way of numbering keys so DJs and producers can see which keys go together."),
    ("chord", "two or more notes played together."),
    ("DAW", "digital audio workstation: the program you make music in."),
    ("glide", "a slide from one note to the next (also called portamento)."),
    ("LUFS", "how loud a song sounds overall. Higher numbers (closer to 0) are louder."),
    ("limiter", "an effect that stops the sound going over a set level, so you can make it louder "
                "without it distorting."),
    ("melody", "the tune: the notes you'd hum."),
    ("MIDI", "notes stored as data (which note, when, how long, how hard), with no sound of its own."),
    ("mono", "one channel, the same in both speakers. For an instrument, also: one note at a time."),
    ("octave", "the jump from one note to the next note with the same name, like C3 to C4."),
    ("roll", "a fast burst of hits, usually hi-hats."),
    ("Roman numerals", "chords named by their place in the key (I is the first, IV the fourth), so a "
                       "progression works in any key."),
    ("step sequencer", "a grid where you click to place drum hits, like FL Studio's channel rack."),
    ("swing", "pushing every second hit a little late, so the beat shuffles instead of marching."),
    ("velocity", "how hard a note or hit is played: louder, and often brighter."),
]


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

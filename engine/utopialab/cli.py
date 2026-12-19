"""The `utopia` command."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import warnings
from pathlib import Path

from . import __version__, sounds
from .style import Steps, banner, ink, markdown, paint


class _Parser(argparse.ArgumentParser):
    """argparse, but a mistake in the command gets utopia.lab's look and its error sound."""

    def error(self, message: str):  # type: ignore[override]
        match = re.search(r"invalid choice: '([^']*)'", message)
        if match and "command" in message:
            message = f"'{match.group(1)}' isn't a utopia command. Type utopia to see them all."
        _error(message)
        print(ink(sys.stderr).dim(f"usage: {self.format_usage().removeprefix('usage: ').strip()}"), file=sys.stderr)
        sys.exit(2)


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(
        prog="utopia",
        description="utopia.lab: take a track apart and learn how it was made.",
    )
    parser.add_argument("--version", action="version", version=f"utopia.lab {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="command")

    analyze = commands.add_parser(
        "analyze",
        help="take a track apart: tempo, key, 808, drums, chords, melody, sound and mix",
        description="Split a track into stems and read its tempo, key, 808 line, drums, chords, melody, "
        "sound and mix. Writes the stems, MIDI files, a report and a recipe to "
        "~/Music/utopia.lab/<track name>. In a terminal it asks for the genre once per track.",
    )
    parser.epilog = "Sounds: UTOPIA_SOUNDS=off turns them off."
    analyze.add_argument("track", help="the audio file: WAV, MP3, FLAC, AIFF or OGG")
    analyze.add_argument("--out", metavar="FOLDER",
                         help="where to save the results (default: ~/Music/utopia.lab/<track name>)")
    analyze.add_argument("--no-stems", action="store_true",
                         help="skip stem splitting: much faster, less accurate")
    analyze.add_argument("--fresh", action="store_true",
                         help="split the stems again, even if they were saved last time")
    analyze.add_argument("--model", default="htdemucs",
                         help="stem model: htdemucs (default), htdemucs_ft (better, about 4x slower) or "
                              "bs-roformer-sw (6 stems, 700 MB download once; can mistake a distorted kick for 808)")
    analyze.add_argument("--device", default="auto", choices=["auto", "mps", "cpu", "cuda"],
                         help="where stem splitting runs (default: the Mac's GPU if it has one)")
    analyze.add_argument("--passes", type=int, default=None, metavar="N",
                         help="how many times to split the stems and average them: more is cleaner "
                              "but slower (default: 4, about 1.3 minutes for a 5-minute song)")
    analyze.add_argument("--json", action="store_true", help="print the report as JSON")
    analyze.add_argument("--genre", help='the genre, like hiphop or electronic (see: utopia genres)')
    analyze.add_argument("--sub-genre", dest="sub_genre", metavar="SUB", help="the sub-genre, like drill or trap")
    analyze.add_argument("--style", help="one or more styles, like distorted or distorted,dark")
    analyze.add_argument("--ask", action="store_true",
                         help="ask for the genre again, even though it was saved last time")

    notes = commands.add_parser(
        "notes",
        help="show every note of a track you've analyzed, bar by bar",
        description="Show every note of an analyzed track: the bar, the beat it lands on, the note "
        "and how long to hold it. Reads the saved results; run `utopia analyze` first.",
    )
    notes.add_argument("track", help="the audio file you analyzed")
    notes.add_argument("--part", choices=["808", "melody"], default="808",
                       help="which part to show (default: 808)")
    notes.add_argument("--out", metavar="FOLDER",
                       help="the results folder, if you chose one (default: ~/Music/utopia.lab/<track name>)")

    cook = commands.add_parser(
        "recipe",
        help="show how to make a beat like a track you've analyzed",
        description="Show the recipe for a track you've analyzed: tempo, drums, 808, chords, melody, "
        "arrangement and mix, step by step. Reads the saved results; run `utopia analyze` first.",
    )
    cook.add_argument("track", help="the audio file you analyzed")
    cook.add_argument("--out", metavar="FOLDER",
                      help="the results folder, if you chose one (default: ~/Music/utopia.lab/<track name>)")

    rebuild = commands.add_parser(
        "reaper",
        help="rebuild a track you've analyzed as a REAPER project",
        description="Write a REAPER project for an analyzed track: the song's tempo, the original "
        "(muted), the stems, a MIDI track for each part and a region for each section, all lined "
        "up on the grid. Reads the saved results; run `utopia analyze` first.",
    )
    rebuild.add_argument("track", help="the audio file you analyzed")
    rebuild.add_argument("--out", metavar="FOLDER",
                         help="the results folder, if you chose one (default: ~/Music/utopia.lab/<track name>)")
    rebuild.add_argument("--open", action="store_true", help="open the project in REAPER")

    folder = commands.add_parser(
        "fl",
        help="make a folder to rebuild a track you've analyzed in FL Studio",
        description="Write a folder for FL Studio: the original and the stems as WAVs, the 808, "
        "chords and melody as MIDI, one MIDI file per drum, and a step-by-step guide. Everything "
        "starts at bar 1, so it lines up when you drag it in. Reads the saved results; run "
        "`utopia analyze` first.",
    )
    folder.add_argument("track", help="the audio file you analyzed")
    folder.add_argument("--out", metavar="FOLDER",
                        help="the results folder, if you chose one (default: ~/Music/utopia.lab/<track name>)")
    folder.add_argument("--open", action="store_true", help="show the folder in Finder")

    cutter = commands.add_parser(
        "sample",
        help="cut a hit from a stem by ear and make it a Vital sampler preset",
        description="Pick a moment from one of a track's stems, or the full song, and turn it into a "
        "Vital preset that plays it across the keyboard, in tune. Browse a list of likely hits, or type a "
        "start and length and scrub it by ear. Opens a floating sampler where the song scrolls under a window "
        "(--page opens it in the browser, --text picks in the terminal). Reads the saved results; run `utopia analyze` first.",
    )
    cutter.add_argument("track", help="the audio file you analyzed, or its name (like ETHANOL)")
    cutter.add_argument("--from", dest="source", choices=["808", "synths", "drums", "vocals", "guitar", "piano",
                                                          "full"], help="what to sample from (asked if left out)")
    cutter.add_argument("--at", metavar="TIME", help="start of the cut, like 0:54.6, to skip the list")
    cutter.add_argument("--length", type=float, metavar="SECONDS", help="length of the cut (default: 1)")
    cutter.add_argument("--page", action="store_true", help="open the sampler in your browser, not its own window")
    cutter.add_argument("--text", action="store_true",
                        help="pick in the terminal instead of the visual page in your browser")
    cutter.add_argument("--out", metavar="FOLDER",
                        help="the results folder, if you chose one (default: ~/Music/utopia.lab/<track name>)")

    talk = commands.add_parser(
        "claude",
        help="write a breakdown of a track to give to Claude",
        description="Write a utopia.lab breakdown: one Markdown file with everything the analysis "
        "found (every 808 and melody note, the drums bar by bar, chords, sound, mix, sections and the "
        "recipe). Drag it into a chat in the Claude app and ask how to rebuild the track. Install the "
        "utopia.lab skill once (utopia skill) so Claude knows the format. Reads the saved results; "
        "run `utopia analyze` first.",
    )
    talk.add_argument("track", help="the audio file you analyzed")
    talk.add_argument("--out", metavar="FOLDER",
                      help="the results folder, if you chose one (default: ~/Music/utopia.lab/<track name>)")
    talk.add_argument("--open", action="store_true", help="also open the Claude app (or claude.ai)")

    commands.add_parser(
        "skill",
        help="make the utopia.lab skill to add to Claude",
        description="Package the utopia.lab skill as a .zip to upload to the Claude app, once. "
        "With it, Claude knows how to read utopia.lab breakdowns and coach you through a rebuild.",
    )

    guides = commands.add_parser(
        "tutorials",
        help="list your tutorials, or show one",
        description="Tutorials are step-by-step guides saved as Markdown files in "
        "~/Music/utopia.lab/tutorials. List them, or show one by name.",
    )
    guides.add_argument("name", nargs="?", help="the tutorial to show (part of its name is enough)")

    guide = commands.add_parser(
        "guide",
        help="how to use utopia.lab, in plain words, chapter by chapter",
        description="The utopia.lab guide: what it does by itself, how to sample a sound for Vital "
        "and how to change it, and every command, in plain words. On its own, lists the chapters.",
    )
    guide.add_argument("chapter", nargs="?",
                       help="a chapter's number or word, like 5 or sample, or all for the whole guide")

    commands.add_parser(
        "genres",
        help="list the genres and styles that tune the analysis",
        description="List the genres, sub-genres and styles utopia.lab knows. Picking one when you "
        "analyze a track tunes the tempo and key reading a little and adds style tips to the recipe.",
    )

    example = commands.add_parser(
        "example",
        help="make a 30-second example track to try it on",
        description="Make a 30-second example track (trap, 140 BPM, F minor) with known answers.",
    )
    example.add_argument("path", nargs="?", default="example_track.wav",
                         help="where to save it (default: example_track.wav)")

    accent = commands.add_parser(
        "accent",
        help="pick utopia.lab's colour, saved for every Terminal window",
        description="Pick the accent colour and save it, so every Terminal window uses it. "
        "On its own, shows every colour. UTOPIA_ACCENT still works for one window and wins over the saved one.",
    )
    accent.add_argument("colour", nargs="?",
                        help="violet, ultraviolet, orchid, magenta, blue, mint, amber, or a hex colour like #9d6cff")

    args = parser.parse_args(argv)
    if args.command is None:
        if not _home_screen():
            parser.print_help()
        return 0
    # librosa and friends warn about things that don't matter here.
    warnings.filterwarnings("ignore", category=UserWarning)
    warnings.filterwarnings("ignore", category=FutureWarning)
    try:
        if args.command == "example":
            return _example(Path(args.path))
        if args.command == "accent":
            return _accent(args.colour)
        if args.command == "notes":
            return _notes(args)
        if args.command == "recipe":
            return _recipe(args)
        if args.command == "claude":
            return _claude(args)
        if args.command == "skill":
            return _skill()
        if args.command == "fl":
            return _fl(args)
        if args.command == "reaper":
            return _reaper(args)
        if args.command == "sample":
            return _sample(args)
        if args.command == "tutorials":
            return _tutorials(args)
        if args.command == "guide":
            return _guide(args.chapter)
        if args.command == "genres":
            from .genres import listing

            print(paint(listing()))
            return 0
        return _analyze(args)
    except KeyboardInterrupt:
        print("\n" + ink(sys.stderr).warn("Stopped."), file=sys.stderr)
        return 130


def _error(message: str) -> None:
    out = ink(sys.stderr)
    print(out.warn("✗ ") + out.bold("utopia: ") + paint(message, out), file=sys.stderr)
    sounds.play("error")


def _done(message: str) -> None:
    out = ink()
    print(out.good("✓ ") + paint(message, out))
    sounds.play("done", sys.stdout)


def _accent(colour: str | None) -> int:
    """`utopia accent`: show the colours, or save one."""
    from . import style

    if colour is None:
        out = ink()
        current = style.accent_name()
        print(out.bold("utopia.lab colours") + out.dim("   (pick one: utopia accent NAME)"))
        print()
        for name, rgb in style.ACCENTS.items():
            swatch = f"\033[{style._rgb(rgb)}m■■■\033[0m" if out.on else "■■■"
            mark = out.good("  ← in use") if name == current else ""
            print(f"  {swatch}  {name}{mark}")
        if current not in style.ACCENTS:
            print(f"  {out.accent('■■■')}  {current}{out.good('  ← in use')}")
        print()
        print(out.dim("Or any hex colour, like: utopia accent #9d6cff"))
        if os.environ.get("UTOPIA_ACCENT"):
            print(out.warn(f"UTOPIA_ACCENT={os.environ['UTOPIA_ACCENT']} is set in this window, so it wins over the saved colour."))
        return 0
    if style.parse_accent(colour) is None:
        _error(f"'{colour}' isn't a colour utopia.lab knows. Try one of: {', '.join(style.ACCENTS)}, or a hex colour like #9d6cff.")
        return 2
    style.save_accent(colour)
    out = ink()
    print(f"{out.good('✓')} Saved. utopia.lab is {out.accent(colour.strip().lower())} now, in every Terminal window.")
    if os.environ.get("UTOPIA_ACCENT"):
        print(out.warn(f"This window still uses UTOPIA_ACCENT={os.environ['UTOPIA_ACCENT']}. Run: unset UTOPIA_ACCENT"))
    return 0


def _home_screen() -> bool:
    """What `utopia` on its own shows in a terminal: the name and the commands."""
    out = ink()
    if not out.on:
        return False
    rows = [
        ("analyze TRACK", "take a track apart: tempo, key, 808, drums, chords, melody, mix"),
        ("notes TRACK", "every note, bar by bar  (--part 808 or melody)"),
        ("recipe TRACK", "how to make a beat like it, step by step"),
        ("reaper TRACK", "rebuild it as a REAPER project  (--open)"),
        ("fl TRACK", "a folder to drag into FL Studio  (--open)"),
        ("sample TRACK", "cut a hit by ear into a Vital sampler preset"),
        ("guide", "how to use it, in plain words, chapter by chapter"),
        ("tutorials", "your own tutorials"),
        ("genres", "the genres and styles that tune the analysis"),
        ("example", "make a 30-second example track to try it on"),
        ("accent COLOUR", "pick utopia.lab's colour, saved for every Terminal window"),
    ]
    print(banner(f"v{__version__}", ["Take a track apart and learn how it was made."], out))
    sounds.home(sys.stdout)  # the bell, then soft music until anything else runs
    print()
    for name, what in rows:
        print(f"  {out.accent('utopia')} {out.bold(f'{name:14}')} {out.dim(what)}")
    print()
    print(f"  {out.dim('Start here:')}  {out.accent('utopia example')}  {out.dim('then')}  "
          f"{out.accent('utopia analyze example_track.wav')}")
    print(f"  {out.dim('More:')}  {out.accent('utopia COMMAND --help')}  "
          f"{out.dim('·  colour:')}  {out.accent('utopia accent')}  {out.dim('·  music off: UTOPIA_SOUNDS=off')}")
    from . import update

    update.check(out)  # quiet unless GitHub has something new
    return True


def _saved(args) -> dict | None:
    from .pipeline import results_folder

    folder = Path(args.out).expanduser() if args.out else results_folder(Path(args.track).expanduser())
    saved = folder / "report.json"
    if not saved.is_file():
        _error(f"no results for this track yet. Run:  utopia analyze \"{args.track}\"")
        return None
    data = json.loads(saved.read_text())
    data["_folder"] = str(folder)
    return data


def _sample(args) -> int:
    from . import sampling
    from .pipeline import RESULTS

    given = Path(args.track).expanduser()
    if not given.is_file() and not args.out and (RESULTS / args.track / "report.json").is_file():
        args.out = str(RESULTS / args.track)   # a track's name works too: utopia sample ETHANOL
    data = _saved(args)
    if data is None:
        return 1
    track = given if given.is_file() else None
    try:
        if args.at is None and not args.text:
            from . import picker

            return picker.serve(picker.Sampler(Path(data["_folder"]), data, track), args.source, out=ink(),
                                window=not args.page)
        return sampling.run(Path(data["_folder"]), data, track, args.source, args.at, args.length, ink())
    except (ValueError, FileNotFoundError) as e:
        _error(str(e))
        return 2
    except (KeyboardInterrupt, EOFError):
        print()
        return 130


def _notes(args) -> int:
    from .report import by_bar, note_sheet

    data = _saved(args)
    if data is None:
        return 1
    if args.part == "melody":
        found = (data.get("melody") or {}).get("notes") or []
        label, missing = "Melody", "No melody was found in this track."
    else:
        found = data["bass"]["notes"]
        label, missing = "808", "No 808 or bass line was found in this track."
    if not found:
        print(paint(missing))
        return 0
    tempo = data["tempo"]["bpm"]
    out = ink()
    print(out.head(f"✶ {label} notes") + paint(f"  ·  {data['source']['file']}  ·  {tempo:g} BPM  ·  {data['key']['name']}  ·  "
          f"{len(found)} notes\n", out) if out.on else f"{label} notes  ·  {data['source']['file']}  ·  "
          f"{tempo:g} BPM  ·  {data['key']['name']}  ·  {len(found)} notes\n")
    print(paint("\n".join(note_sheet(by_bar(found))), out))
    return 0


def _recipe(args) -> int:
    from .recipe import write

    data = _saved(args)
    if data is None:
        return 1
    print(markdown(write(data)))  # written fresh, so tutorials added since the analysis are listed
    return 0


def _reaper(args) -> int:
    import subprocess

    from . import reaper

    data = _saved(args)
    if data is None:
        return 1
    folder = Path(data.pop("_folder"))
    path = reaper.write(data, folder, Path(args.track).expanduser())
    _done(f"Saved {path}")
    if args.open:
        if sys.platform != "darwin":
            _error("--open works on a Mac; open the project from REAPER.")
            return 1
        opened = subprocess.run(["open", "-a", "REAPER", str(path)], capture_output=True)
        if opened.returncode != 0:
            _error("REAPER isn't installed here; open the project from REAPER.")
            return 1
    return 0


def _fl(args) -> int:
    import subprocess

    from . import fl

    data = _saved(args)
    if data is None:
        return 1
    folder = Path(data.pop("_folder"))
    out = fl.write(data, folder, Path(args.track).expanduser())
    _done(f"Saved {out}")
    print(paint(f"  Start with: {out / 'How to rebuild it in FL Studio.txt'}"))
    if args.open and sys.platform == "darwin":
        subprocess.run(["open", str(out)], capture_output=True)
    return 0


def _claude(args) -> int:
    import subprocess

    from . import breakdown, skill

    data = _saved(args)
    if data is None:
        return 1
    folder = Path(data.pop("_folder"))
    path = breakdown.write(data, folder)
    _done(f"Saved {path}")
    out = ink()
    zipped = skill.default_path()
    steps = [
        ("Add the skill to Claude, once:", f"utopia skill   (then upload {zipped.name})" if not zipped.exists()
         else f"upload {zipped}   (skip if you already have)"),
        ("Start a chat and drag the breakdown in:", path.name),
        ("Ask anything, like:", "\"How was this made? Walk me through rebuilding it in FL Studio.\""),
    ]
    print()
    for i, (what, detail) in enumerate(steps, 1):
        print(f"  {out.accent(str(i))}  {paint(what, out)}  {out.dim(detail) if out.on else detail}")
    if sys.platform == "darwin":
        subprocess.run(["open", "-R", str(path)], capture_output=True)  # show it in Finder, ready to drag
        if args.open:
            opened = subprocess.run(["open", "-a", "Claude"], capture_output=True)
            if opened.returncode != 0:
                subprocess.run(["open", "https://claude.ai/new"], capture_output=True)
    return 0


def _skill() -> int:
    from . import skill

    path = skill.package()
    _done(f"Saved {path}")
    out = ink()
    print()
    print(paint("  Add it to Claude, once:", out))
    for i, step in enumerate(skill.INSTALL_STEPS, 1):
        print(f"  {out.accent(str(i))}  {step}")
    if sys.platform == "darwin":
        import subprocess

        subprocess.run(["open", "-R", str(path)], capture_output=True)
    return 0


def _tutorials(args) -> int:
    from .tutorials import find, folder, listing

    if not args.name:
        found = listing()
        if not found:
            print(paint(f"No tutorials yet. Save them as Markdown (.md) files in {folder()}"))
            return 0
        out = ink()
        print(out.head("✶ Tutorials") + paint(f"  in {folder()}\n", out))
        for path, title in found:
            print(f"  {out.bold(f'{path.stem:28}')} {out.dim(title)}")
        print(paint("\nShow one with:  utopia tutorials NAME", out))
        return 0
    path = find(args.name)
    if path is None:
        _error(f"no tutorial matches \"{args.name}\". Run `utopia tutorials` to see them all.")
        return 1
    print(markdown(path.read_text()))
    return 0


def handbook() -> list[tuple[str, str, str]]:
    """The guide's chapters: (number, word, the chapter's Markdown), from handbook.md.
    A chapter's heading is "## 5. Make a Vital sound (sample)": its number and its word."""
    from importlib.resources import files

    text = files("utopialab").joinpath("handbook.md").read_text(encoding="utf-8")
    chapters = []
    for part in text.split("\n## ")[1:]:
        heading = part.split("\n", 1)[0]
        m = re.match(r"(\d+)\. (.+) \((\w+)\)$", heading)
        number, title, word = m.groups()
        chapters.append((number, word, f"## {number}. {title}\n" + part.split("\n", 1)[1]))
    return chapters


def _guide(chapter: str | None) -> int:
    """`utopia guide`: the chapters, one chapter, or all of it."""
    chapters = handbook()
    out = ink()
    if chapter is None:
        print(out.head("✶ The utopia.lab guide") + out.dim("  ·  pick a chapter\n"))
        for number, word, body in chapters:
            title = re.sub(r"^## \d+\. ", "", body.split("\n", 1)[0])
            print(f"  {out.accent(f'{number:>2}')}  {out.bold(f'{title:34}')} {out.dim('utopia guide ' + word)}")
        print("\n  " + out.dim("Read one:") + "  " + out.accent("utopia guide 1") + out.dim("  ·  everything:  ")
              + out.accent("utopia guide all"))
        return 0
    wanted = chapter.strip().lower()
    if wanted == "all":
        print(markdown("\n".join(body for _, _, body in chapters)))
        return 0
    for number, word, body in chapters:
        if wanted in (number, word):
            print(markdown(body.rstrip()))
            nxt = int(number) + 1
            if nxt <= len(chapters):
                print("\n  " + out.dim("Next:") + "  " + out.accent(f"utopia guide {nxt}"))
            return 0
    _error(f"there's no chapter \"{chapter}\". Run `utopia guide` to see them all.")
    return 1


def _analyze(args) -> int:
    from .audio import AudioError
    from .pipeline import analyze

    steps = Steps()
    track = Path(args.track).expanduser()
    if steps.live and track.is_file():
        print(banner(track.name, ["Taking it apart. A 5-minute song takes a few minutes."], steps.out),
              file=sys.stderr)
    genre = _genre(args, steps)
    started = time.time()
    try:
        extra = {"passes": max(1, args.passes)} if args.passes else {}
        data, text, _ = analyze(args.track, args.out, use_stems=not args.no_stems, fresh=args.fresh,
                                model=args.model, device=args.device, genre=genre, say=steps, **extra)
    except AudioError as err:
        steps.finish(failed=True)
        _error(str(err))
        return 1
    except BaseException as err:
        steps.finish(failed=True)
        if not isinstance(err, KeyboardInterrupt):
            sounds.play("error")
        raise
    steps.finish()
    sounds.play("done")
    took = time.time() - started
    if steps.live:
        print(f"  {steps.out.good('✓')} {steps.out.bold('done')} {steps.out.dim(f'in {took:.0f} s')}",
              file=sys.stderr)
    else:
        steps(f"done in {took:.0f} s")
    print()
    print(json.dumps(data, indent=2, ensure_ascii=False) if args.json else paint(text), end="")
    return 0


def _genre(args, steps=None):
    """The genre from the flags, or saved last time, or asked for in the terminal."""
    from . import genres
    from .pipeline import results_folder, saved_genre

    if args.genre or args.sub_genre or args.style:
        return genres.parse(args.genre, args.sub_genre, args.style)
    track = Path(args.track).expanduser()
    if not track.is_file():
        return None  # analyze says the file is missing; no questions first
    folder = Path(args.out).expanduser() if args.out else results_folder(track)
    saved = None if args.ask else saved_genre(folder)
    if saved is not None:
        if saved:
            (steps.note if steps else print)(f"genre: {saved.label()} (saved last time; change it with --ask)")
        return saved
    if args.ask or sys.stdin.isatty():
        return genres.ask(write=_asker())  # skipping it is saved too, so it's asked only once per track
    return None


def _asker():
    """The genre questions, in colour when the terminal has it."""
    out = ink(sys.stderr)

    def write(text: str, end: str = "\n") -> None:
        if out.on:
            if text == "> ":
                text = out.accent("❯ ")
            elif text.strip().endswith(":") and not text.startswith(" "):
                text = re.sub(r"(\S[^:]*:)", lambda m: out.head(m.group(1)), text, count=1)
            elif re.match(r"^\s+\d", text):
                text = re.sub(r"(\d+)", lambda m: out.accent(m.group(1)), text)
                text = re.sub(r"(\d+–\d+ BPM)", lambda m: out.dim(m.group(1)), text)
            else:
                text = paint(text, out)
        print(text, end=end, file=sys.stderr, flush=True)

    return write


def _example(path: Path) -> int:
    from . import example
    from .music import clock

    track = example.make()
    path.parent.mkdir(parents=True, exist_ok=True)
    example.save(track, path)
    seconds = track.mix.shape[1] / track.sr
    _done(f"Saved {path} ({clock(seconds)}).")
    print(paint(f"  It's {track.bpm:.0f} BPM in {track.key}, and the 808 comes in at bar {track.first_808_bar}."))
    print(paint(f"  Try it:  utopia analyze {path}"))
    return 0

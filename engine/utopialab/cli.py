"""The `utopia` command."""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

from . import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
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
    analyze.add_argument("track", help="the audio file: WAV, MP3, FLAC, AIFF or OGG")
    analyze.add_argument("--out", metavar="FOLDER",
                         help="where to save the results (default: ~/Music/utopia.lab/<track name>)")
    analyze.add_argument("--no-stems", action="store_true",
                         help="skip stem splitting: much faster, less accurate")
    analyze.add_argument("--fresh", action="store_true",
                         help="split the stems again, even if they were saved last time")
    analyze.add_argument("--model", default="htdemucs",
                         help="Demucs model: htdemucs (default) or htdemucs_ft (better, about 4x slower)")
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

    guides = commands.add_parser(
        "tutorials",
        help="list your tutorials, or show one",
        description="Tutorials are step-by-step guides saved as Markdown files in "
        "~/Music/utopia.lab/tutorials. List them, or show one by name.",
    )
    guides.add_argument("name", nargs="?", help="the tutorial to show (part of its name is enough)")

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

    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    # librosa and friends warn about things that don't matter here.
    warnings.filterwarnings("ignore", category=UserWarning)
    warnings.filterwarnings("ignore", category=FutureWarning)
    try:
        if args.command == "example":
            return _example(Path(args.path))
        if args.command == "notes":
            return _notes(args)
        if args.command == "recipe":
            return _recipe(args)
        if args.command == "fl":
            return _fl(args)
        if args.command == "reaper":
            return _reaper(args)
        if args.command == "tutorials":
            return _tutorials(args)
        if args.command == "genres":
            from .genres import listing

            print(listing())
            return 0
        return _analyze(args)
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130


def _say(message: str) -> None:
    print(f"  {message}", file=sys.stderr, flush=True)


def _saved(args) -> dict | None:
    from .pipeline import results_folder

    folder = Path(args.out).expanduser() if args.out else results_folder(Path(args.track).expanduser())
    saved = folder / "report.json"
    if not saved.is_file():
        print(f"utopia: no results for this track yet. Run:  utopia analyze \"{args.track}\"",
              file=sys.stderr)
        return None
    data = json.loads(saved.read_text())
    data["_folder"] = str(folder)
    return data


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
        print(missing)
        return 0
    tempo = data["tempo"]["bpm"]
    print(f"{label} notes  ·  {data['source']['file']}  ·  {tempo:g} BPM  ·  {data['key']['name']}  ·  "
          f"{len(found)} notes\n")
    print("\n".join(note_sheet(by_bar(found))))
    return 0


def _recipe(args) -> int:
    from .recipe import write

    data = _saved(args)
    if data is None:
        return 1
    print(write(data))  # written fresh, so tutorials added since the analysis are listed
    return 0


def _reaper(args) -> int:
    import subprocess

    from . import reaper

    data = _saved(args)
    if data is None:
        return 1
    folder = Path(data.pop("_folder"))
    path = reaper.write(data, folder, Path(args.track).expanduser())
    print(f"Saved {path}")
    if args.open:
        if sys.platform != "darwin":
            print("utopia: --open works on a Mac; open the project from REAPER.", file=sys.stderr)
            return 1
        opened = subprocess.run(["open", "-a", "REAPER", str(path)], capture_output=True)
        if opened.returncode != 0:
            print("utopia: REAPER isn't installed here; open the project from REAPER.", file=sys.stderr)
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
    print(f"Saved {out}")
    print(f"Start with: {out / 'How to rebuild it in FL Studio.txt'}")
    if args.open and sys.platform == "darwin":
        subprocess.run(["open", str(out)], capture_output=True)
    return 0


def _tutorials(args) -> int:
    from .tutorials import find, folder, listing

    if not args.name:
        found = listing()
        if not found:
            print(f"No tutorials yet. Save them as Markdown (.md) files in {folder()}")
            return 0
        print(f"Tutorials in {folder()}:\n")
        for path, title in found:
            print(f"  {path.stem:28} {title}")
        print("\nShow one with:  utopia tutorials NAME")
        return 0
    path = find(args.name)
    if path is None:
        print(f"utopia: no tutorial matches \"{args.name}\". Run `utopia tutorials` to see them all.",
              file=sys.stderr)
        return 1
    print(path.read_text())
    return 0


def _analyze(args) -> int:
    from .audio import AudioError
    from .pipeline import analyze

    genre = _genre(args)
    started = time.time()
    try:
        extra = {"passes": max(1, args.passes)} if args.passes else {}
        data, text, _ = analyze(args.track, args.out, use_stems=not args.no_stems, fresh=args.fresh,
                                model=args.model, device=args.device, genre=genre, say=_say, **extra)
    except AudioError as err:
        print(f"utopia: {err}", file=sys.stderr)
        return 1
    _say(f"done in {time.time() - started:.0f} s")
    print()
    print(json.dumps(data, indent=2, ensure_ascii=False) if args.json else text, end="")
    return 0


def _genre(args):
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
            _say(f"genre: {saved.label()} (saved last time; change it with --ask)")
        return saved
    if args.ask or sys.stdin.isatty():
        return genres.ask()  # skipping it is saved too, so it's asked only once per track
    return None


def _example(path: Path) -> int:
    from . import example
    from .music import clock

    track = example.make()
    path.parent.mkdir(parents=True, exist_ok=True)
    example.save(track, path)
    seconds = track.mix.shape[1] / track.sr
    print(f"Saved {path} ({clock(seconds)}).")
    print(f"It's {track.bpm:.0f} BPM in {track.key}, and the 808 comes in at bar {track.first_808_bar}.")
    print(f"Try it:  utopia analyze {path}")
    return 0

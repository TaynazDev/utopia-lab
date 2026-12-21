# utopia.lab for the Mac

The Mac app runs the same engine as the `utopia` command: nothing is analysed twice, and the CLI keeps working on its own.

```sh
sh apps/mac/build.sh                     # builds apps/mac/build/utopia.lab.app
open apps/mac/build/utopia.lab.app
```

It finds `utopia` in `.venv/bin`, `~/.local/bin`, Homebrew, or the path set in OPTIONS. Song data comes from
`python -m utopialab.appdata` (engine/utopialab/appdata.py), so the app never re-implements the engine's logic.

## How it's built

- `Model.swift`: the app's state and every action (slot a tape, analyze, run the commands, options). No drawing.
- `Engine.swift`: runs `utopia` and the appdata helper, streaming what they print.
- `Audio.swift`: the stems in sync (mixer, speed, solo, export), a part's notes on the Mac's built-in synth,
  the CLI's own home music and sounds.
- `Data.swift`: the library on disk and a song's results.
- The views (`App.swift`, `Screens.swift`, `SongScreens.swift`) are plain for now. The 3D device goes on top
  of the same model.

## Checking it

```sh
apps/mac/build/utopia.lab.app/Contents/MacOS/utopia.lab -selftest /tmp/utopia-selftest -analyze 1
```

drives the real features with no clicking (stems in time, half speed, the notes on a synth, the mix export,
recipe ticks, the home music, a full analysis of the example track and the REAPER / FL / Claude commands on it),
prints PASS or FAIL for each, and quits. It never saves options. `-screen notes -slot "<song>"` opens a screen
directly.

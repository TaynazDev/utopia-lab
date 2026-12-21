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
- The device (`Device3D.swift`, `DeviceUI.swift`, `LCD.swift`): the window is the 3D device floating over the
  desktop (no box), in RealityKit, laid out like the three.js prototype. A tray on its left holds the tapes
  standing in slots, with the bin in a cupholder at the front. In full screen the tapes come out into a stack,
  the tray slides away and the bin turns into a mesh bin. Its keys click and light, the LCD runs the whole home
  menu, and the readouts show BPM / KEY / LUFS. Drag the device to move the window. The arrow keys, return and
  delete work too.
- The big views (`Rig.swift`, `BigKit.swift`, and one file each): picking one morphs the device into a piece of
  hardware for it. NOTES `Keys3D`, STEMS `Mixer3D`, OVERVIEW `Arranger3D`, MIX `Meter3D`, SOUNDS `Synths3D`,
  RECIPE `Console3D`. `Imp.swift` holds the imp, who recolours the device, and the dancer.
- The plain screens (`Screens.swift`, `SongScreens.swift`) stay for testing: View › Plain Window.

## Checking it

```sh
apps/mac/build/utopia.lab.app/Contents/MacOS/utopia.lab -selftest /tmp/utopia-selftest -analyze 1
```

drives the real features with no clicking (stems in time, half speed, the notes on a synth, the mix export,
recipe ticks, the home music, a full analysis of the example track and the REAPER / FL / Claude commands on it),
prints PASS or FAIL for each, and quits. It never saves options. `-screen notes -slot "<song>"` opens a screen
directly, and `-keys recipe,ok` presses the device's keys at start (for screenshots).

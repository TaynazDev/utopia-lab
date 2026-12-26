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

## Models

The parts made in Blender live in `Models/`: each `NAME.py` is a Blender script that builds one part from
code and writes `NAME.usdz`, which `build.sh` copies into the app. Rebuild them with
`sh apps/mac/Models/make.sh` (needs Blender). The `.usdz` files are committed, so building the app
doesn't need Blender. A part whose model is missing falls back to the simple shape made in Swift.

- `device.py`: the case (soft edges, a seam round the sides, a narrower base so it floats) and the raised
  frames round the screen and readout and the tape slot's housing, which fade when the device morphs.
- `keys.py`: every keycap, sized from the `KEYS` list in `Device3D.swift`: tapered sides, rounded tops, and a
  ridged grip on the + knob.
- `tray.py`: the tape tray, with a real groove for every tape and the cupholder's round hole. It's split at
  its sharp edges so the thin walls between grooves keep their own light.
- `bin.py`: the wire bin on the desk (upright wires, rings, a rolled rim, a base), squashed to 1 x 1 because
  the app scales it as it flies from the cupholder.
- `parts.py`: what the big views share: the fader cap, the knob (made 1 x 1 and stretched to each knob), the
  pitch/mod wheel, the piano keys and the meter's hub. The big views' bodies reuse the device case, stretched.
- `tape.py`: the cassette, with toothed hubs, wound tape behind the window, screws and the head plate.

## Checking it

```sh
apps/mac/build/utopia.lab.app/Contents/MacOS/utopia.lab -selftest /tmp/utopia-selftest -analyze 1
```

drives the real features with no clicking (stems in time, half speed, the notes on a synth, the mix export,
recipe ticks, the home music, a full analysis of the example track and the REAPER / FL / Claude commands on it),
prints PASS or FAIL for each, and quits. It never saves options. `-screen notes -slot "<song>"` opens a screen
directly, and `-keys recipe,ok` presses the device's keys at start (for screenshots).
`-selftest FOLDER -monkey 40 -seed 7` presses random buttons for 40 seconds instead. All of it is silent, and none of
it opens Finder or another app.

# utopia.lab for Windows

The three.js device (`device/`) in its own window, made with Electron. It's built and tried on a Mac
too, since Electron runs on both. The plan, segment by segment, is in ROADMAP.md (7.1b).

## Run it

Needs Node.js (`brew install node` on a Mac).

```sh
cd apps/windows
npm install      # once: fetches Electron
npm start
```

## How it's put together

- `main.js` opens the window and serves `device/` at `utopia://app/`. The address never changes,
  so the device's saved options are kept between runs. It answers byte-range requests, which audio
  needs to start partway through a song.
- `device/` is the device itself (see its README). It still runs in a browser with `tools/serve.py`.
- Links open in your browser, never in the app.

- `engine.js` finds the engine, runs it, and reads your songs from `~/Music/utopia.lab`. It gets the same
  data the Mac app does (`python -m utopialab.appdata`). A whole song plays as its stems added back up,
  so it lines up with the notes exactly.
- `preload.js` is the only way the device can reach your files: a short list of things it may ask for.
- Deleting a tape sends its folder to the Recycle Bin (the Trash on a Mac).

- `models/*.glb` in `device/` are the Blender models (made by `apps/mac/Models/make.sh`), read by `device/models.js`.
- `setup.js` is the first start on a computer with no engine: it fetches Python, the engine's packages and the AI
  models into the app's own folder, with a bar on the device's screen. It can be stopped and carries on where it was.

From a checkout the app uses the engine in this repo's `.venv` (see the main README: `python3.13 -m venv .venv`,
then `.venv/bin/pip install -e .`), or the one `UTOPIA_BIN` points at.

## The kit

Setup works from a small folder that comes with the installer: `uv` (fetches Python and packages), the engine
itself, and `engine-lock.txt`, the exact packages with checksums.

```sh
sh build/kit.sh         # kit/, for Windows
sh build/kit.sh mac     # kit-mac/, to try setup on this Mac
sh build/lock.sh        # after changing the engine's dependencies: writes engine-lock.txt again
```

`ncls` is left out of the list on purpose: it has no ready-made Windows package, and Transkun only uses it for training.

## The installer

```sh
npm run installer       # dist/utopia.lab Setup 0.1.0.exe, about 126 MB; works on a Mac too
```

It installs for you only (no admin password). The build stops if any music would end up inside. It isn't signed, so
Windows shows a blue "Windows protected your PC" box the first time: More info, then Run anyway. Uninstalling removes
the engine, asks about the AI models, and leaves your songs alone. The icon is `build/icon.svg`; `npx electron build/icon.js`
draws the files from it.

## Test it

```sh
npm test              # the engine module, setup and the progress bar, seconds
npm run selftest      # the real app: every screen and button on copies of a song, under a minute
```

`UTOPIA_ONLY=monkey npm run selftest` presses random buttons for 45 seconds, looking for crashes. All of it is silent and
never opens a folder or another app.

The self-test works in throwaway folders, never on your library. Give it a folder for the pictures and any
results folders to copy: `sh test/selftest.sh /tmp/pictures ~/Music/utopia.lab/ETHANOL`. With
`UTOPIA_ANALYZE=track.wav` it also reads that track for real. `UTOPIA_ONLY=setup` starts with no engine and sets
one up for real (about 500 MB, under two minutes).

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

It looks for the engine in this repo's `.venv`, so run `install.sh` first (or set `UTOPIA_BIN`).

## Test it

```sh
npm test              # the engine module and the progress bar, seconds
npm run selftest      # the real app: every screen and button on copies of a song, under a minute
```

The self-test works in throwaway folders, never on your library. Give it a folder for the pictures and any
results folders to copy: `sh test/selftest.sh /tmp/pictures ~/Music/utopia.lab/ETHANOL`. With
`UTOPIA_ANALYZE=track.wav` it also reads that track for real.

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

Still simulated until W2: the analysis. Songs come from the files in `device/audio/` (not in git).

# utopia.lab device: 3D prototype

A throwaway try-out of the Mac app's look and feel in real 3D, before the SwiftUI and RealityKit app is built. Nothing in the engine uses it.

## Run it

```sh
cd ~/Projects/utopia-lab
.venv/bin/python -m http.server 8791 -d prototypes/device-3d
```

Then open http://localhost:8791. It works offline, because three.js and the fonts are in this folder.

## Try

- Press the keys. They squash like rubber, and the lit ones glow through their edges.
- Drag a tape: it swings from where you grabbed it. Drop it on the device to slot it in, near the pile to put it back, or anywhere on the desk to leave it there.
- Click a tape to load it, and click the one in the slot to eject it.
- Press **+**, or drop a song file on the window, to start a fake analysis that takes 24 seconds.
- **…** (top right): body finish, light colour, glowing dark keys, and how often the easter eggs appear.

## What's in here

| Path | What it is | Licence |
|---|---|---|
| `main.js` | the scene and the app logic | GPL-3.0-or-later, like the rest of utopia.lab |
| `vendor/three/` | three.js r187 and two of its add-ons | MIT, see `vendor/three/LICENSE` |
| `fonts/` | Caveat, VT323, Cinzel, Cormorant Garamond | SIL OFL 1.1, see `fonts/LICENSE-*` |

The sounds are stand-ins until real samples are recorded.

# utopia.lab device (three.js)

The device in real 3D, in the browser. It began as a try-out for the Mac app; now it's the Windows app's front end (`apps/windows`, which wraps it in Electron). Nothing in the engine uses it.

## Run it

As the app: see `apps/windows/README.md`. In a browser:

```sh
cd ~/Projects/utopia-lab
.venv/bin/python apps/windows/device/tools/serve.py
```

Then open http://localhost:8791. (`python -m http.server` works too, but it can't start a song partway through, which NOTES needs.) It works offline, because three.js and the fonts are in this folder.

## Try

- The layout: a square screen on the left, and the slot on the right with the four command keys stacked under it. Along the bottom are ▲▼ with BACK and OK beside them, **+** with PLAY and MUSIC under it, and ART, ASK and the BPM / KEY / LUFS readout on the right.
- **ART** turns the home screen into "MUSIC IS ART" with moving lines. **ASK** shows how Claude would answer questions about the slotted song.
- While a song is being analysed, the readouts roll and then lock in one by one, and a ring around **+** fills up.
- Press the keys. They squash like rubber. White keys light up with an LED strip around their base, and PLAY and MUSIC have a small LED next to them.
- Drag a tape: it swings from where you grabbed it. Drop it on the device to slot it in, near the pile to put it back, or anywhere on the desk to leave it there. Tapes dropped on each other pile up, and a throw never lands on the device.
- The eject key spits the tape out, and it lands somewhere random on the desk. **TIDY** puts every desk tape back on the pile, one at a time.
- Click a tape to pick it (it gets an outline), then press **PLAY** to hear it. Click it again to load it, or to eject it if it's in the slot.
- Throw or drop a tape into the mesh basket to delete it. A popup asks first, and **Keep it** puts it back on the pile.
- Press **+**, or drop a song file on the window, to start a fake analysis that takes 24 seconds.
- There's no queue. Press **+** (or drop a song) while one is being analysed and a new tape goes on the pile, marked "not read yet", with a popup on the screen. It waits until you start it: drag it onto the device, click it twice, or press OK on it in the library. Starting one while another is still being read just tells you to wait.
- **library** (home menu): every tape you own. ▲▼ moves through them and outlines the tape on the desk; OK loads it, PLAY plays it.
- **ANALYZE** shows every option the CLI has: genre, sub-genre, styles, stem model, passes, splitting the stems (or again), the GPU, and the ping. The bottom of the screen shows the exact `utopia analyze` command those choices make.
- **genre** (from ANALYZE or **genres** on the home menu): pick a genre, then a sub-genre (with its usual BPM), then switch styles on and off. BACK goes back to where you came from.
- Before ANALYZE, REAPER or FL STUDIO save anything, a page shows where it will go, with **change folder** and **don't show this again** (turn it back on in options). Another folder adds `--out` to the command.
- The computer keyboard works the device: ↑ ↓ move, Enter is OK, Delete is BACK, and ← → turn the **+** dial in options. The keys on the device press down with you.
- **overview** (home menu, with a tape in the slot): the device turns into an arranger. Big displays show BPM (with bars), KEY (Camelot and relative key) and LENGTH (with loudness and genre). Under them, one white rubber pad per section (INTRO, FULL BEAT…, OUTRO), as long as its bars: press one to play the song from there, and the one playing lights up. A row of bar lights follows the song, and four LED rows show which parts (drums, 808, synths, vocals) play in every bar, so you can see the 808 drop out or the synths come back. Click the rows to jump to a bar. The first four chords sit on keycaps with their roman numerals: press one to hear it, played from the song's own chord notes. Keys: ▲▼ or ← → pick a section, Enter plays from it, space plays or stops, BACK or Escape turns it back into the device.
- **notes** (home menu, with a tape in the slot): the 808, chords or melody as a small piano roll. ▲▼ switch part, PLAY plays it and the roll follows. **OK** turns the device into a 37-key keyboard: its keys sink, the body stretches, and the piano keys rise. The naturals are the body's colour and are backlit: when one plays, light spills out from under it onto the panel. The sharps are the same white rubber as the buttons, lit brightly through their edges all the time; the one playing just switches its light off. The notes come in as a transmission: static, sparks flying into the screen, signal bars filling, then the notes resolve. While it plays the transmission carries on quietly: sparks beam onto the screen as each note arrives, each new bar crackles, a jump re-tunes with a flicker, and dust in your light colour drifts up off the keys being played. The keys don't move with the music, the light guide over them shows the part's notes, and on the wide screen the notes fall onto the key that plays them, with a how-to-play tip along the top. Knobs along the top: VOLUME, SPEED (½ ¾ 1×), ZOOM (1, 2 or 4 bars on the screen) and LIGHT; drag or scroll to turn them, and the readout shows the value. Under them: 808 / CHORDS / MELODY, PLAY, SOLO (just that part's stem), MIDI (the part as a MIDI file) and BACK. OCTAVE − + shift the keys; PITCH (springs back) and MOD wheels bend and shake the notes you play. Click a key to hear it, click the screen to jump there, scroll it to look ahead. Space plays, ← → jump a bar, BACK or Escape turns it back into the device.
- **stems** (home menu, with a tape in the slot): the device turns into a small studio mixer, the same morph as NOTES at a different size. One channel strip per stem (DRUMS, 808, SYNTHS, VOCALS) and a MASTER, each with a long fader and an LED meter showing what that strip actually sends. All four stems play together, in sync, and the mix changes live: SOLO (white, lights up) and MUTE (dark, glows round its edge) on every strip. The wide screen shows the four stems with the playhead (click or drag it to jump there, scroll to skip), and the readout shows the time, or the dB as you move a fader. A stem the song doesn't have stays dark. **EXPORT** is always lit: it saves what you hear, through the save step, as one stem if you solo it, or "ETHANOL without vocals" if you mute one. Keys: ← → pick a strip, ↑ ↓ move its fader, Enter solos it, M mutes it, space plays, BACK or Escape turns it back into the device.
- **mix** (home menu, with a tape in the slot): the device turns into a mastering meter. A big backlit cream LUFS dial with a real needle: it rests on the song's measured loudness, and while the song plays it swings with a rough live reading. The dial marks where streaming plays songs (−14) and where trap and drill usually sit (−9 to −6). Six lit columns show how the energy splits from SUB to HIGH, with a bright light riding at the live level while it plays, and a width light under each (just the middle = mono, out to the sides = wide). Displays show TRUE PEAK (red when it's over −1), RANGE and PUNCH, and a screen steps through the breakdown's mix notes in plain words (▲▼ or click it). PLAY plays the song, BACK or Escape turns it back into the device.
- **sounds** (home menu, with a tape in the slot): the device turns into two synth modules side by side, **808** and **SYNTHS**. Each has six knobs that turn to what the breakdown measured, with a ring of lights showing how far: DRIVE, WIDTH, PITCH (drop), DROP (time), GLIDE and TAIL for the 808; TONE, WIDTH, UNISON, DETUNE, LENGTH and PLUCK for the synths. The reading is printed under each knob. They show readings and don't change them: nudge one and it springs back. A screen per module has the how-to tips (NEXT TIP, ▲▼, or click it) and the Vital presets made for it, and **AUDITION** plays that part's stem from its first note. Keys: ← → pick a module, Enter or space auditions it, BACK or Escape turns it back into the device.
- **recipe** (home menu, with a tape in the slot): the device turns into the REBUILD console, the recipe one step at a time. A column of rubber keys on the left, one per step (with the glossary last), and a big screen with that step: what, why, how and how to check it. ▲▼ (or the wheel, or clicking the screen) scroll it. **DONE** ticks the step off: its light comes on, a light fills in on the PROGRESS row, and it moves on to the next step you haven't done. Ticks are kept per song, so it opens where you left off. Keys: ← → change step, Enter ticks it, BACK or Escape turns it back into the device.
- **sample** (home menu): the sampler is its own little device. It slides up to the front of the main one, the magnets pull it the last bit and it snaps on with a click, and a line of light runs along the seam. It's the same sampler as `utopia sample`: pick **808**, **SYNTHS** or **FULL**, and the song scrolls under a lit window. Whatever is in the window loops, and it starts on the first clean hit, like the CLI. Move through the song by dragging the screen, spinning the jog wheel or scrolling, and set the length with the **LENGTH** fader or **−** and **+** (pinch on the screen works too). The notes the breakdown found run along the top, and dots under the song mark clean hits worth sampling. The readout shows START, NOTE and LENGTH. **KEEP** saves it as a Vital preset, through the save page. While it's on, the main screen shows the whole song with your cut boxed, and the exact `utopia sample` command. The computer keyboard works too: ← → nudge 10 ms (100 with shift), ↑ ↓ change the length, space plays, Enter keeps. To put it away, grab the sampler and pull it off (a small tug and the magnets hold on), or press BACK or Escape. Bring it back close while you're still holding it and the magnets take it again. You can slot a different tape while it's on, and it follows. Desk tapes in its way get pushed aside.
- **home music** (the MUSIC key turns it on and off): the CLI's own home-screen music. The bells go once round, then the pad slows down, then slow rounds of the pad play in random order, never the same one twice running, with a far-off screech now and then. It plays while you're on the home menu and fades out as soon as you open anything else, the way the CLI's stops when a command runs. Back home, the pad fades in again. Make the files once with `tools/home_music.py` (below).
- **learn** (home menu, with a tape in the slot): a lesson for each part: the 808, the chords, the melody. Each one plays it **in the song**, **on its own** (its stem; the synths' stem for chords and melody), and as **just the notes** the breakdown wrote, on a soft synth. Hear all three: where the notes sound different from the real thing is where to listen harder. **how to make it** opens that part of the recipe. OK plays or stops a row, BACK steps out.
- **guide**, **tutorials** (home menu): the CLI's guide, chapter by chapter, and your own tutorials, each a list on the screen. OK opens one as a page: ▲▼ scroll it, BACK goes back to the list, on the one you were reading.
- **rebuilds** (home menu): every song you've read, with REAPER and FL beside the ones that have a rebuild. OK says what's in it and where it is.
- **skill**, **example** (home menu): how to add the utopia.lab skill to Claude, and where the example track is (its tape lights up).
- **easter eggs**: now and then a little pixel dancer does a short dance on the screen. And sometimes **the imp** drops onto the device: a pixel guy made of blocks who walks along the front edge. Every few seconds he hops and gets up to something: he repaints the device (a new body finish and a new light colour), flips the music, moves the menu cursor or just squeals. Grab him and throw him off, or drop him in the bin and he goes poof in a puff of smoke. Either way your colours come back. Let go gently and he drops and carries on. He runs off when a big view opens. **options → easter eggs** sets how often they turn up (often, normal, off).
- **options** (last item on the home menu): body finish, light colour and its tone, glow strength, glowing dark keys, the under-glow strip, easter eggs and sounds. ▲▼ pick a row, OK changes it. On **tone** and **glow**, drag around the big **+** (or scroll over it) to turn it like a dial: the ring around it shows where it is. Violet runs from ultraviolet to orchid, the CLI's own colours, and the screen shows the matching `utopia accent` command. Your choices are kept for next time.

## What's in here

| Path | What it is | Licence |
|---|---|---|
| `main.js` | the scene and the app logic | GPL-3.0-or-later, like the rest of utopia.lab |
| `notes.js` | loading a tape's notes, the LCD's small piano roll, MIDI export | GPL-3.0-or-later |
| `keyboard.js` | the keyboard the device turns into for NOTES | GPL-3.0-or-later |
| `sampler.js` | the sampler that snaps onto the front for SAMPLE | GPL-3.0-or-later |
| `mixer.js` | the STEMS mixer the device morphs into | GPL-3.0-or-later |
| `overview.js` | the OVERVIEW arranger the device morphs into | GPL-3.0-or-later |
| `mixdown.js` | the MIX meter the device morphs into | GPL-3.0-or-later |
| `sounds.js` | the SOUNDS synth modules the device morphs into | GPL-3.0-or-later |
| `imp.js` | the imp easter egg | GPL-3.0-or-later |
| `rebuild.js` | the REBUILD recipe checklist the device morphs into | GPL-3.0-or-later |
| `notes/guide.json` | the guide's chapters and the skill's install steps, from the engine's handbook | GPL-3.0-or-later |
| `notes/example_track.json` | the example track's notes and tips, from the engine's own generator | GPL-3.0-or-later |
| `tools/serve.py` | the server, with byte ranges so audio can start partway | GPL-3.0-or-later |
| `tools/notes_json.py` | makes the note files NOTES, OVERVIEW, MIX, SOUNDS, REBUILD (the recipe cut into steps), the sampler and the STEMS mixer read | GPL-3.0-or-later |
| `vendor/three/` | three.js r187 and the add-ons it uses (rounded boxes, room lighting, bloom) | MIT, see `vendor/three/LICENSE` |
| `fonts/` | Caveat, VT323, Cinzel, Cormorant Garamond | SIL OFL 1.1, see `fonts/LICENSE-*` |

The sounds are stand-ins until real samples are recorded. To try a real snap, put a recording at `audio/snap.wav` (and `audio/unsnap.wav` for pulling it off): the sampler plays those instead.

The demo tapes play `audio/ETHANOL.mp3` and `audio/example_track.wav` if they're there. Copy them in yourself: `audio/` stays out of git. A song you drop on the window plays from your own file.

NOTES reads a note file for each tape. Make them with:

```sh
.venv/bin/python apps/windows/device/tools/notes_json.py --example                  # the example track, plus its stems for SOLO
.venv/bin/python apps/windows/device/tools/notes_json.py ~/Music/utopia.lab/ETHANOL  # any song you've analysed
```

The home music is the engine's own, made in code. Copy it in once (about 40 MB, so it stays in `audio/`, out of git):

```sh
.venv/bin/python apps/windows/device/tools/home_music.py
```

The guide's chapters and your tutorials come from the engine too:

```sh
.venv/bin/python apps/windows/device/tools/library_json.py  # notes/guide.json, and audio/tutorials.json (yours, so it stays out of git)
```

A song's notes, tips and stem links go in `audio/`, so your own music never leaves your Mac. The tips come from the song's `recipe.md`, and the sampler's clean hits come from the engine's own `utopia sample` suggestions. For the FULL hits, copy the song into `audio/` first.

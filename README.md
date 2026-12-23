**FUNCTIONALITY. PERSONALITY.**

Our motto at the "team" behind utopia.lab tools.

We build the functionality first and the personality after, but they must go hand in hand or we're not satisfied.

---

# utopia.lab

**Take a track apart and learn how it was made.**

**Website:** https://taynazdev.github.io/utopia-lab-site/

utopia.lab is an open-source music reverse-engineering tool for producers. Give it a song and it splits the track into its parts, reads the tempo, key, chords, drum pattern and 808 line, measures the mix, and explains what it found in plain language. Then it hands you everything you need to rebuild it: MIDI for every part, the stems, a step-by-step recipe, and a ready-made project for REAPER or a drag-in folder for FL Studio.

It's built for futuristic, synth-heavy and 808-heavy music, the kind where you hear a sound and have no idea how it was made. Everything runs on your own Mac, offline.

> **Status: Phase I.** The engine works today as a command-line tool, Vital presets included: everything below runs now. The Mac app and the REAPER window come next. Follow the repo to watch it get built.

---

## Get started

### 1. Install it (once)

You need a Mac with Apple Silicon (M1 or newer) and about 2 GB of free space. Open **Terminal** and paste these in, one block at a time.

If you don't have [Homebrew](https://brew.sh) yet, install it first, then get Python 3.13 and Git:

```sh
brew install python@3.13 git
```

Download utopia.lab and set it up (this takes a few minutes; most of it is the AI libraries):

```sh
git clone https://github.com/TaynazDev/utopia-lab.git ~/utopia-lab
cd ~/utopia-lab
python3.13 -m venv .venv
.venv/bin/pip install -e .
```

### 2. Turn it on

Each time you open a new Terminal window, run this once and the `utopia` command is ready:

```sh
source ~/utopia-lab/.venv/bin/activate
```

(That's for a copy of utopia-lab in your home folder. If you put it somewhere else, use that path instead, for example `source ~/Projects/utopia-lab/.venv/bin/activate`.)

Type `utopia` on its own to see the home screen with every command. New to it? `utopia guide` explains everything in plain words, chapter by chapter: what it does by itself, how to sample a sound for Vital, and how to change it.

utopia.lab glows violet by default. To change the accent light, pick a colour and it's saved for every Terminal window:

```sh
utopia accent          # see every colour, and which one is in use
utopia accent orchid   # violet, ultraviolet, orchid, magenta, blue, mint, amber, or a hex colour like #9d6cff
```

For one Terminal window only, `export UTOPIA_ACCENT=mint` wins over the saved colour. (It needs `export`: `UTOPIA_ACCENT=mint` on a line of its own doesn't reach utopia.lab.)

On the home screen, four bell chords play (C♯m, A, E, B), then the same chords loop quietly as a soft pad. It stops as soon as you run anything else in that Terminal. Shell built-ins like `cd` and `echo` don't count, because they don't start a program. To turn off all of utopia.lab's sounds, `export UTOPIA_SOUNDS=off`.

Colour turns itself off when the output goes to a file or another program, and whenever `NO_COLOR` is set.

### 3. Try it on the example

utopia.lab can make its own 30-second test beat, with known answers, so you can see it work straight away:

```sh
utopia example
utopia analyze example_track.wav
```

It should find 140 BPM, F minor, and the 808 coming in at bar 3. The first run also downloads the stem-splitting model (about 80 MB, once). After that, everything works offline.

### 4. Take apart your own song

Drag a song file into Terminal after typing `utopia analyze `, or type its path:

```sh
utopia analyze ~/Music/my-song.mp3
```

WAV, MP3, FLAC, AIFF and OGG all work. It asks for the genre (say Hip-hop/Rap, then Drill, then a style like distorted), which tunes the analysis a little; press Enter to skip. A 5-minute song takes a few minutes. You get a report like this:

```
utopia.lab  ·  ETHANOL.mp3  ·  1:22

GENRE   distorted
TEMPO   120 BPM  ·  also reads as 60 or 240
        bar 1 starts 0.00 s in  ·  100% of the hits sit on the 16th-note grid
KEY     C♯ minor  ·  12A on the Camelot wheel  ·  fair
808 LINE   180 notes  ·  B0 to F2 (31–87 Hz)  ·  16 slides

  bar  play on   note   hold for              then
  5    beat 1    G♯1    ½ beat (⅛ bar)
       beat 1¼   D1     1¼ beats (5/16 bar)
       beat 4    F1     1¼ beats (5/16 bar)   slide down to E1 on bar 6 beat 1
  ...
```

It goes on with the drum pattern, chords, melody, sounds, mix and song sections.

Everything is saved in `~/Music/utopia.lab/<song name>/`:

| File | What's in it |
|---|---|
| `stems/` | the song split into drums, 808/bass, synths and vocals (plus guitar and piano when they play) |
| `stems/drums/` | the drums split further: kick, snare, toms, hats and cymbals, one file each |
| `808.mid`, `drums.mid`, `melody.mid`, `keys.mid`, `chords.mid` | MIDI for each part, each read from its own stem (see below), lined up and snapped to the grid |
| `guitar.mid`, `piano.mid`, `vocals.mid` | the same for guitar, piano and the vocal tune, when the song has them |
| `report.txt` | everything it found, in plain language |
| `recipe.md` | how to make a beat like it, step by step |
| `report.json` | the same results for other programs |
| `Vital/` | starting [Vital](https://vital.audio) presets for the 808, the melody and the chords, built from the song (see [Vital presets](#vital-presets)) |

**Every MIDI file comes from its own stem**, read by whatever reads that instrument best. Each reader was picked by testing it against the others on stems where the true notes were known (drums, 808, leads, pads, supersaw chords, piano, guitar, plucks and vocals, each with some drum and 808 bleed, like a real stem). The score is the share of notes found with the right pitch and start (1.00 is all of them):

| MIDI | Read from | Read with | Score |
|---|---|---|---|
| `808.mid` | the 808/bass stem | utopia.lab's 808 reader: follows the pitch; slides are overlapping notes, so a mono 808 glides | 0.82 (RMVPE 0.07, YourMT3+ 0.29) |
| `drums.mid` | each drum's own track in `stems/drums/` | utopia.lab's hit reader, on each of kick, snare, hats, toms and cymbals; one note lane each | kick 0.98–1.00, snare 0.80–1.00, hats 0.85–0.99 |
| `melody.mid` | the synth stem | utopia.lab's pitch reader (a synth playing one note at a time is read by its pitch, so overtones aren't mistaken for notes), with Basic Pitch's note starts to catch the same note played twice | 0.89 (Basic Pitch 0.77, RMVPE 0.80) |
| `keys.mid` | the synth stem | every note: [YourMT3+](https://github.com/mimbres/YourMT3), read twice and joined (see below); for a lead, the lead plus the notes YourMT3+ hears under it | pads 0.55, supersaws 0.57 (Basic Pitch 0.19 and 0.20) |
| `piano.mid` | the piano stem | [Transkun](https://github.com/Yujia-Yan/Transkun) | 0.99 (Basic Pitch 0.67) |
| `guitar.mid` | the guitar stem | YourMT3+, or by pitch if it's one note at a time | 0.79 with lengths right 0.75 (Basic Pitch 0.85, but lengths right 0.07) |
| `vocals.mid` | the vocal stem | [RMVPE](https://github.com/Dream-High/RMVPE)'s pitch, through utopia.lab's note finder | 0.81 (ours 0.74) |
| `chords.mid` | all the notes above | the chord on each beat, with the 808 as the root | |

Synth chords and pads are the hardest part. [YourMT3+](https://github.com/mimbres/YourMT3) reads them far better than Basic Pitch, which writes four to six times too many notes on a pad or a supersaw. YourMT3+ listens in 2-second chunks and tends to lose a note that runs past the end of one, so utopia.lab reads each stem twice, the second time with the chunks a second later, and joins the two (notes right 0.60 to 0.72, lengths right 0.44 to 0.49). On a heavily distorted song like ETHANOL, a long-held supersaw can still come out as one short note. Where Basic Pitch hears most of the same notes (70% or more), a note only YourMT3+ heard is dropped (guitar 0.85 to 0.96). A synth that's only just one line, like ETHANOL's distorted saw, keeps the lead reader for `melody.mid` and gets YourMT3+'s notes in `keys.mid`. It takes about 20 seconds a stem. To read chords with Basic Pitch alone, the way it was before, `export UTOPIA_YOURMT3=off`.

On songs made in a DAW (the hits sit on the grid, like ETHANOL from Soundtrap), every note snaps to the nearest 16th or triplet, the way it was drawn.

### Sample a sound for Vital

```sh
utopia sample ETHANOL                              # opens the sampler window
utopia sample ETHANOL --from 808 --at 0:54.6 --length 1.2
```

Every analysis already writes starting Vital presets (below). To use a real sound from the song instead, `utopia sample` cuts a moment from one of the stems (808, synths, drums, vocals, guitar, piano) or the full song and saves it as a Vital preset that plays it on every key, in tune, in `Vital/` in the track's folder, named "(sampled)" so a new analysis never writes over it. There's one sampled sound per part: sampling the 808 again replaces `<song> 808 (sampled)`, so rename the old one first if you want to keep it.

A small window floats up with the song as a wave. Scroll or drag to slide the song under the glowing box: whatever is in the box is your sound. Dots under the wave mark clean hits, space plays the cut, ↑ ↓ make it longer or shorter, and Enter keeps it. `--page` opens the sampler in your browser instead, `--text` picks in the terminal (for drums and vocals), and `--at` with `--length` cuts an exact moment straight away. `utopia guide sample` walks through it step by step.

### 5. Rebuild it in your DAW

```sh
utopia reaper ~/Music/my-song.mp3 --open   # a REAPER project: tempo, stems, MIDI with instruments, sections
utopia fl ~/Music/my-song.mp3 --open       # a folder to drag into FL Studio, with a step-by-step guide
```

In REAPER every MIDI part plays straight away. With [Vital](https://vital.audio) installed, the 808, melody and chords open in Vital with the presets the analysis built from the song (see [Vital presets](#vital-presets)). Without it, the 808 gets utopia.lab's own 808, set from what the analysis measured (glide, pitch drop, distortion, fade), and the chords and melody get REAPER's ReaSynth. The drums get a small utopia.lab drum synth. In FL Studio, the folder brings the same Vital presets, and its guide says which one goes on which part. They're starting points: swap in your own sounds whenever you like. (`utopia reaper` copies the two utopia.lab instruments into REAPER's Effects folder, under `utopia.lab`.)

### 6. Ask Claude about it

utopia.lab writes everything it found into one file in its own format, a **utopia.lab breakdown**, and comes with a skill that teaches Claude how to read it. No API key needed: it works in the Claude app.

```sh
utopia skill                          # once: makes utopia-lab-skill.zip to add to Claude
utopia claude ~/Music/my-song.mp3     # writes "my-song (utopia.lab breakdown).md" and shows it in Finder
```

Add the skill in the Claude app under Settings › Capabilities › Skills (it needs code execution turned on). Then drag the breakdown into a chat and ask something like *"How was this made? Walk me through rebuilding it in FL Studio."* Claude quotes the real notes and patterns, tells you which parts to check by ear, and coaches you one step at a time.

### More commands

```sh
utopia notes my-song.mp3 --part 808   # every note, bar by bar: which beat it lands on and how long to hold it
utopia notes my-song.mp3 --part melody
utopia recipe my-song.mp3             # the recipe again
utopia tutorials                      # built-in tutorials, plus your own (Markdown files in ~/Music/utopia.lab/tutorials)
utopia genres                         # the genres and styles that tune the analysis
utopia guide                          # how to use it, in plain words, chapter by chapter
utopia --help                         # everything else
```

### Update it

It updates itself. Each time you type `utopia` on its own, it checks GitHub for anything new and installs it, with a progress bar in your accent colour, then tells you what changed. With no internet it says nothing and carries on.

It only updates when the utopia-lab folder is on `main` with nothing uncommitted, so it never touches changes you're making yourself. To turn it off, `export UTOPIA_UPDATE=off`. To update by hand:

```sh
cd ~/utopia-lab && git pull && .venv/bin/pip install -e .
```

---

## Contents

- [Get started](#get-started)
- [Why utopia.lab](#why-utopialab)
- [What it will do](#what-it-will-do)
- [How it works](#how-it-works)
- [Where you'll use it](#where-youll-use-it)
- [Offline first, online when you want it](#offline-first-online-when-you-want-it)
- [Recipes, tutorials and genres](#recipes-tutorials-and-genres)
- [Vital presets](#vital-presets)
- [Learning mode](#learning-mode)
- [How accurate is it?](#how-accurate-is-it)
- [Roadmap](#roadmap)
- [Tech](#tech)
- [Project layout](#project-layout)
- [Requirements](#requirements)
- [FAQ](#faq)
- [Contributing](#contributing)
- [Credits](#credits)
- [License](#license)

---

## Why utopia.lab

Most producers learn by ear. You loop a section, guess at the drums, hunt for the 808 notes, and try presets until something sounds close. That works, but it's slow, and the hardest sounds to figure out are usually the ones you most want to learn.

utopia.lab does the measuring for you so you can spend your time on the part that matters: understanding *why* a track hits the way it does and using that in your own music. It's meant to help you move away from premade loops and toward making your own sounds from scratch.

The goal is never to copy a song. It's to learn the techniques behind it and make something that's yours.

## What it will do

### 1. Stem separation
Split a finished track into vocals, drums, bass/808 and everything else, locally on your computer with no upload. Solo the 808 to hear its tone and glide, or mute the vocals to hear the beat underneath.

### 2. Tempo and groove
- BPM, including half-time and double-time readings so you can pick the one that feels right
- Beat and bar grid, so everything else lines up
- Swing amount, plus how far off the grid the hits are (humanisation)

### 3. Key, scale and chords
- Key and scale, with a confidence score
- Chord progression over time
- Which notes the melody and bass actually use, so you can see when a track borrows outside the key

### 4. 808 and bass line
- The 808 note line as MIDI, including slides and glides between notes
- Note lengths and how they sit against the kick
- Tone clues: how much distortion, how long the tail is, how much sub against mid-bass

### 5. Drum patterns
- Kick, snare/clap, hi-hat and percussion hits found and snapped to the grid
- Hi-hat rolls and triplet patterns kept intact, not flattened onto a plain grid
- Exported as MIDI you can drop straight onto your own drum kit

### 6. Melody and synth lines
- Lead and counter-melodies transcribed to MIDI where the stem is clean enough
- Sound-design clues for each synth layer: brightness, movement, stereo spread, and whether it sounds detuned, filtered or plucked

### 7. Mix analysis
- Loudness (LUFS), peak level and dynamic range
- Frequency balance: where the energy sits from sub to air
- Stereo width per frequency range
- Saturation and distortion estimates
- Each number comes with a short note on what it means and how to get something similar in your own mix

### 8. Similar-style recipes
A written recipe for building something in the same spirit: tempo range, drum pattern ideas, 808 approach, synth types, chord moves and mix targets. It's a starting point for your own track, not a template of someone else's.

## How it works

```
 your track (.wav / .mp3 / .flac)
        │
        ▼
 ┌───────────────────┐
 │ 1. Stem split     │  vocals · drums · bass/808 · other
 └───────────────────┘
        │
        ▼
 ┌───────────────────┐
 │ 2. Analysis       │  tempo · grid · key · chords · notes · drum hits · mix measurements
 └───────────────────┘
        │
        ▼
 ┌───────────────────┐
 │ 3. Breakdown      │  a readable report: what's happening and why it works
 └───────────────────┘
        │
        ▼
 ┌───────────────────┐
 │ 4. Build your own │  MIDI files · sound recipe · Vital preset · optional Claude help
 └───────────────────┘
```

Steps 1–4 all run on your own machine; only the optional Claude help goes online. Results are saved per track, so opening the same song again is instant.

## Where you'll use it

| | What it is | Best for |
|---|---|---|
| **Inside REAPER** | A utopia.lab window that opens inside your DAW | Analyzing a track and dragging MIDI and stems straight into your project |
| **Standalone app** | Its own Mac app, no DAW needed | Quick breakdowns, listening and learning away from a session |
| **iPhone and iPad** *(future)* | The same features as the Mac app, with fewer customisation options | Learning and play-along away from the computer |
| **FL Studio plugin** *(future)* | The same tools inside FL Studio | FL users, once the core is stable |

REAPER comes first because it can be scripted deeply and is free to evaluate, which makes it a good home for an open-source tool.

## Offline first, online when you want it

**Offline (always free, no account):**
- Stem separation, all analysis, the breakdown report, MIDI export and Vital presets
- Nothing leaves your computer

**Online (optional): connect Claude**
- Ask questions about the breakdown: "why does this 808 sound so wide?", "how would I get this hi-hat bounce?"
- Get direction, tips and step-by-step help while you build your own version
- Turn a breakdown into a personalised lesson
- Only the analysis results (numbers and notes) are sent, never the audio, and only when you ask

You'll bring your own Anthropic API key. The app will work fully without one.

## Recipes, tutorials and genres

**Recipes.** Every analysis writes `recipe.md`: how to make a beat like the one you analysed. It covers the project setup (tempo, key, swing), the drum pattern as a step grid, the 808 pattern and sound, the chords and melody, the arrangement and the mix, then ideas for making it your own.

**Tutorials.** Step-by-step guides. utopia.lab comes with type-beat tutorials (EsDeeKid, moshc0re, Drake ICEMAN and HABIBTI, Tyler, The Creator, fakemink) and two techniques (distortion and call and response), each written from a video. Add your own as Markdown files in `~/Music/utopia.lab/tutorials`; one with the same file name as a built-in one replaces it. A tutorial's `Fits:` line says which genres and styles it suits, so recipes can list it. Write one from a video, a lesson or your own notes (the folder has a `_template.md` to copy). `utopia tutorials` lists them and `utopia tutorials drill` shows one.

**Genres.** Tell utopia.lab what kind of track it is (genre, sub-genre and style, like *Hip-hop/Rap › Drill · distorted*) with the `--genre`, `--sub-genre` and `--style` options, or answer when it asks in the terminal. It remembers the answer for that track. The genre tunes the analysis a little:

- **Tempo:** a beat can be counted at half or double speed (70 or 140 BPM). The sub-genre's usual range settles which one you see.
- **Key:** drill, trap, phonk, dubstep and dark styles are nearly always in a minor key, so a near-tie between a minor key and its relative major goes to the minor one. A clear answer, or an 808 that clearly sits on the other home note, wins over the genre.
- **Drums:** distortion bleeds into the drum stem, so for distorted tracks the drum pattern is marked as one to check by ear.
- **The recipe** gets a section on how that style is usually made, and lists your tutorials that mention it.

Run `utopia genres` for the list. You can type any other genre too: it's saved with the track but doesn't change the analysis.

## Vital presets

[Vital](https://vital.audio) is a free wavetable synth, and its presets are plain-text JSON under the hood. That means utopia.lab can write one.

Every analysis writes these into the track's `Vital/` folder. Double-click one to open it in Vital:

| Preset | What it's built from |
|---|---|
| `<song> 808` | the 808 rebuilt: its overtones (distortion and all), pitch drop, glide and fade, with the real hit's first moment (its click and drop) layered on top in Vital's sampler |
| `<song> 808 hit` | the 808's first clean hit (its cleanest, when another synth shares the 808's stem), in Vital's sampler, playable on every key |
| `<song> lead` | the melody: its own overtones, tilted to its brightness; mono and legato, with the attack and release read after the rests |
| `<song> pluck` | in place of the lead when the melody's notes fade away by themselves: how fast they fade and how much darker they get |
| `<song> supersaw lead` | in place of the lead when its voices are detuned wide: 7 voices, tuned as far apart as the song's |
| `<song> pad` | the chords: their swell, hold, fade, overtone tilt, brightness and width |
| `<song> supersaw` | in place of the pad when the chords' voices are detuned wide |
| `<song> super synth` | in place of the lead and pad when several synths play the melody stacked in octaves: one sound, with a solid middle, a top as wide as the song's and a sub when the song has one; a stack played low is read from the bass stem, where the splitter puts it |
| `<song> held` | with the super synth: a note held under the melody for seconds, with the swoop up into each note measured from the song |
| `<song> intro synth` | with the super synth: the intro's own lead, when the song opens on a different synth |

Each one is built from a single moment of its stem: the melody's first clear note, the first chord and the 808's first clean hit (a super synth uses the first clear note of the song's main sound, where it plays longest). A whole stem mixes different notes and sounds together, and one note keeps the sound you actually hear. The preset's description says which note it came from, like "D4 at 0:00.0". Each one is then checked by playing it through Vital and measuring it again. Vital's filter, envelopes, reverb and unison detune were all measured so a number from the song turns into the right setting. Tested on the whole of ETHANOL's lead, the brightness read 1130 Hz in the song and 1107 Hz from the preset, and the detune read 34.5 cents and 34.7. On the example's bells, the pluck fades 45.3 dB a second in the song and 45.1 from its preset.

They're starting points, not exact copies, and getting from "close" to "yours" is the point. A new analysis remakes them; presets you cut yourself with `utopia sample` are never touched.

## Learning mode

The breakdown is written to teach, not just to report:
- Each finding explains what it is, why it matters and how to try it yourself
- "Try this" exercises: rebuild the drum pattern, recreate the 808 slide, match the mix balance
- Glossary links for terms like LUFS, sidechain, detune or swing
- Side-by-side comparison of your version with the reference to see how close you're getting

## How accurate is it?

utopia.lab is tested against tracks whose every note and hit is known: the example track, made at several tempos and in several keys, as WAV and MP3, clean and with heavy distortion. Run the tests with `.venv/bin/pip install -e ".[dev]"` and `.venv/bin/pytest` (the full run takes a few minutes; `pytest -m "not slow"` is the quick version). On the example tracks, from 92 to 174 BPM, with stems:

| | Result |
|---|---|
| Tempo and key | right every time; bar 1 within 2 ms |
| 808 line | 46–53 of 56 notes right (82–95%, fewest at the fastest tempos), each within 25 cents |
| Drums | every kick and snare, and 137–142 of 142 hi-hats |
| Chords | right in every bar |
| Melody | 81–85 of 88 notes |
| MP3 | the same results as WAV, lined up to the millisecond |

Real songs are harder. Known limits today:

- **4/4 and one steady tempo.** Tempo changes, swung triplet feels and other time signatures aren't handled yet.
- **Heavy distortion.** Distorted 808s and synths bleed into the drum stem: their notes start with clicks that read as drum hits and can hide real snares. Tag the track as distorted and the report says so.
- **Rims and some percussion read as snares**, and hats under a snare or clap can be missed.
- **Two bass parts playing at once** (say an 808 and a sub bass) come out merged into one line.
- **Very fast slides** can be read as two notes.
- **Without stems** (`--no-stems`) it's much faster but rough: kicks show up in the 808 line and synth attacks in the drums.
- **Chords:** major and minor triads only. When a track is built from single-note lines, the chords are the ones those lines outline, and the report says so.

## Roadmap

FUNCTIONALITY first, then PERSONALITY: the engine has to work before the apps and extras give it character.

### Phase I: Analysis engine (functionality)
- [x] Command-line tool: drop in a track, get a text report
- [x] Stem separation, each stem from the model that splits it best
- [x] Tempo, beat grid and key detection
- [x] Drums split into kick, snare, toms, hats and cymbals, with one MIDI lane each
- [x] 808/bass note line and MIDI export
- [x] Mix measurements (loudness, balance, width)
- [x] Each MIDI file read from its own stem, with the best reader for it (Transkun for piano, RMVPE for vocals)
- [x] Recipes, tutorials and genre-aware analysis
- [x] Rebuild an analyzed track as a REAPER project (`utopia reaper`)
- [x] A drag-in folder and guide for FL Studio (`utopia fl`)
- [x] Claude connection: the utopia.lab skill reads a breakdown and coaches you through it
- [x] [YourMT3+](https://github.com/mimbres/YourMT3) for synth chords and pads
- [x] Vital presets: 808, lead, pluck, pad and supersaw, plus `utopia sample` to load a real hit into Vital's sampler
- [x] A layered sampler: the song's real hit on top of a rebuilt body
- [x] The Vital presets loaded into `utopia reaper` and `utopia fl` projects
- [ ] Tempo changes and other time signatures

### Phase II: Apps and extras (personality)
- [ ] Standalone Mac app, downloadable online. The `utopia` command keeps working for anyone who prefers the terminal
- [ ] utopia.lab window inside REAPER
- [ ] Mac App Store release
- [ ] Learning mode and "try this" exercises
- [ ] Similar-style recipes
- [ ] Tutorials on how to recreate a track

### Phase III: prezzy, our own model
Named after Lil President, who got utopia.wav into making music. prezzy combines every reader and keeps training.
- [ ] Training data: REAPER, FluidSynth and DawDreamer render songs whose notes are known; distortion and bleed are added so they sound like real mixes
- [ ] The rebuild loop: analyse a song, render the rebuild, train on it, and score how close the rebuild sounds to the original
- [ ] `utopia fix`: tell utopia.lab what it got wrong ("beat 4 is a clap", or exact note fixes), saved as training data
- [ ] A small model that learns which reader to trust, note by note; then fine-tuning YourMT3+ on synth chords
- [ ] A fixed set of test songs prezzy never trains on, so it can't get worse without us knowing
- [ ] [REA](https://github.com/morluto/rea) for file formats: FL Studio projects, Vital presets, Soundtrap projects

### Future
- [ ] iPhone and iPad: the same features as the Mac app, analysis on the device
- [ ] utopia.lab inside FL Studio

## Tech

| Part | Used |
|---|---|
| Analysis engine | Python 3.12+ |
| Stem separation | Each stem from the model that splits it best: drums, 808 and vocals from [Demucs](https://github.com/adefossez/demucs) (htdemucs); synths, guitar and piano from BS-Roformer SW. Both on the Mac's GPU |
| Drum pieces | MDX23C DrumSep by aufr33 and jarredou: the drum stem into kick, snare, toms, hats and cymbals |
| Tempo, bars, key, drums, 808 line | utopia.lab's own methods, on top of [librosa](https://librosa.org) |
| Synth, guitar, piano and vocal notes | utopia.lab's pitch reader for one-note-at-a-time parts (pYIN, from librosa); [YourMT3+](https://github.com/mimbres/YourMT3) for chords and pads, with [Basic Pitch](https://github.com/spotify/basic-pitch) (bundled and run with ONNX Runtime) as the checker and the fallback; [Transkun](https://github.com/Yujia-Yan/Transkun) for piano; [RMVPE](https://github.com/Dream-High/RMVPE) for the vocal tune |
| Terminal sounds and home-screen music | made in code by utopia.lab, played with macOS's `afplay` (`UTOPIA_SOUNDS=off` to mute) |
| Loudness | [pyloudnorm](https://github.com/csteinmetz1/pyloudnorm) (ITU-R BS.1770 / LUFS) |
| MIDI export | [mido](https://github.com/mido/mido) |
| REAPER window *(planned)* | ReaScript (Lua or Python) talking to the local engine |
| Apps *(planned)* | SwiftUI for Mac, iPhone and iPad, with Core ML versions of the models |
| Online help *(planned)* | Claude via the Anthropic API (optional) |

utopia.lab is GPL-3.0, because it includes YourMT3+'s code (GPL-3.0). Every other library it uses is MIT, BSD, ISC or Apache-2.0, which a GPL project can include. Two models are the exception: the weights of BS-Roformer SW and MDX23C DrumSep come from the community (via [audio-separator](https://github.com/nomadkaraoke/python-audio-separator)) with no written licence. They were picked because they separate best, and utopia.lab downloads them on first use rather than shipping them. Their network code (in `engine/utopialab/nets/`) is MIT. Until their licences are clear, a build for an app store would leave them out and use Demucs.

**Which model, and why:** on a test song with known parts, BS-Roformer SW beat Demucs on every stem (drums 21.4 vs 17.2 dB, 808 34.0 vs 31.3, music 15.8 vs 11.8). But on ETHANOL, a heavily distorted track, it put the kick in with the 808, so the drums and 808 come from Demucs. Demucs, though, leaves so much of ETHANOL's distorted 808 in its "other" stem that a note reader there hears the 808, not the synth; SW's synth stem holds the synth alone. So each stem comes from the model that's best at it. On beats built from Logic's drum kits, DrumSep split kick and hats far better than our own method, so it splits the drums.

## Project layout

```
utopia-lab/
├── engine/utopialab/   # the analysis engine and the `utopia` command
│   ├── nets/           # separation networks (BS-Roformer, MDX23C) and the code that runs them
│   ├── presets/        # the blank Vital preset the others are built on
│   └── vendor/         # bundled third-party code (Basic Pitch and YourMT3+, each with its licence)
├── tests/              # tests against tracks with known answers
├── reaper/             # (planned) REAPER scripts and the in-DAW window
└── app/                # (planned) standalone app
```

## Requirements

- macOS on Apple Silicon (Intel Macs and Windows later if possible)
- Python 3.12 or newer
- About 3 GB of free disk space (the engine's libraries and the models, which download the first time they're needed)
- [Vital](https://vital.audio) (the free version works) to open the presets
- Later: [REAPER](https://www.reaper.fm) for the in-DAW window

## FAQ

**Is it free?**
Yes. utopia.lab is open source under the GPL-3.0 licence: you can use, change and share it, and anything you share that's built on it has to stay open source too. The optional Claude connection uses your own Anthropic API key, which is billed by Anthropic.

**Does it upload my music?**
No. All audio processing happens on your computer. If you turn on the Claude connection, only text (the analysis results and your questions) is sent.

**Will it perfectly recreate a song?**
No, and that isn't the aim. Stem separation and transcription are estimates, and presets are starting points. utopia.lab shows you how something was likely made so you can learn the technique and make your own.

**Which genres does it work best with?**
It's tuned for synth-heavy, 808/bass-heavy styles, but tempo, key, drums and mix analysis work on most music. Tell it the genre (`utopia genres` lists them) and it reads the track with that in mind.

**Do I need REAPER?**
No. The standalone app will work on its own. REAPER is just the first DAW it plugs into.

## Contributing

utopia.lab is built in public and contributions are welcome once Phase I starts taking shape. Until then, the most useful things are:
- Ideas and feature requests: open an issue
- Sounds or techniques you'd want it to explain: open an issue with an example description
- Experience with audio analysis, ReaScript or Vital's preset format: say hi in an issue

## Credits

utopia.lab stands on these open-source projects:

- [Demucs](https://github.com/adefossez/demucs) by Alexandre Défossez and Meta AI (MIT) for stem separation
- BS-Roformer SW (by jarredou) and MDX23C DrumSep (by aufr33 and jarredou), with network code from [audio-separator](https://github.com/nomadkaraoke/python-audio-separator) (MIT), [lucidrains/BS-RoFormer](https://github.com/lucidrains/BS-RoFormer) (MIT) and [ZFTurbo's Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training) (MIT)
- [Transkun](https://github.com/Yujia-Yan/Transkun) by Yujia Yan and Zhiyao Duan (MIT) for piano notes, installed as a package with its weights.
- [RMVPE](https://github.com/Dream-High/RMVPE) by Haojie Wei and others, as packaged by [RVC](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI) (MIT) for the vocal tune: its network code is in `engine/utopialab/nets/rmvpe.py` with RVC's licence, and its weights (about 180 MB) download the first time a song has vocals.
- [YourMT3+](https://github.com/mimbres/YourMT3) by Sungkyun Chang, Emmanouil Benetos, Holger Kirchhoff and Simon Dixon (GPL-3.0) for chords and pads. Its model code is in `engine/utopialab/vendor/yourmt3` with its licence, and its weights (YPTF.MoE+Multi, about 560 MB) download the first time a song has chords.
- [Basic Pitch](https://github.com/spotify/basic-pitch) by Spotify (Apache-2.0) for note transcription. Its model and decoding code are bundled in `engine/utopialab/vendor/basic_pitch`, with its licence and notice, trimmed to run with ONNX Runtime
- [PyTorch Lightning](https://lightning.ai) and [Transformers](https://github.com/huggingface/transformers) (Apache-2.0), which YourMT3+ is built on
- [librosa](https://librosa.org) (ISC), [pyloudnorm](https://github.com/csteinmetz1/pyloudnorm) (MIT), [mido](https://github.com/mido/mido) (MIT), [ONNX Runtime](https://onnxruntime.ai) (MIT), [NumPy](https://numpy.org) and [SciPy](https://scipy.org) (BSD), [PyTorch](https://pytorch.org) (BSD) and [soundfile](https://github.com/bastibe/python-soundfile) (BSD)

## License

[GPL-3.0-or-later](LICENSE) © 2026 Taynazdev. Up to and including version 0.1.0 (December 2026), utopia.lab was MIT; it moved to GPL when YourMT3+ (GPL-3.0) became part of it.

Made by Taynazdev, the artist behind **utopia.wav**. UTOPIAN MUSIC.

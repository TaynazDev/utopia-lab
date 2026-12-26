# utopia.lab roadmap

> **FUNCTIONALITY. PERSONALITY.**
> Working first, then character, and the two go hand in hand.

This is the full plan for utopia.lab: what's built, what's next, why, how each step will be done, and how we'll know it's finished. The README has a short version of the roadmap. This file has everything.

Last updated: 19 December 2026.

**Status marks used below**

| Mark | Meaning |
|---|---|
| ✅ | Done and tested |
| 🔧 | Being worked on |
| ⏭️ | Next up |
| 📋 | Planned |
| 💭 | An idea, not yet planned |

---

## Contents

1. [The plan at a glance](#1-the-plan-at-a-glance)
2. [How utopia.lab works today](#2-how-utopialab-works-today)
3. [What's done](#3-whats-done)
4. [The scoreboard: which reader for which part](#4-the-scoreboard-which-reader-for-which-part)
5. [Loose ends](#5-loose-ends)
6. [Phase I: functionality](#6-phase-i-functionality)
7. [Phase II: personality](#7-phase-ii-personality)
8. [Phase III: prezzy, our own model](#8-phase-iii-prezzy-our-own-model)
9. [Future](#9-future)
10. [Decisions log](#10-decisions-log)
11. [Ideas parking lot](#11-ideas-parking-lot)
12. [Licences](#12-licences)
13. [Rules for the work](#13-rules-for-the-work)

---

## 1. The plan at a glance

utopia.lab is built in three phases:

- **Functionality:** the engine, meaning what utopia.lab can hear, read and rebuild.
- **Personality:** the apps and extras that make it a joy to use.
- **prezzy:** our own model, trained to push accuracy further than any single open model can.

| # | Step | Phase | Status | Rough size |
|---|---|---|---|---|
| — | Per-stem MIDI, Transkun, RMVPE, fixes | Functionality | ✅ Done | — |
| 1 | YourMT3+ for synth chords and pads | Functionality | ✅ Done (18 Dec 2026) | 3–4 hours |
| 2 | Vital presets, with a sampler option | Functionality | 🔧 808, lead, pluck, pad, supersaw, sampler and auto presets done | 1–2 sessions |
| 3 | Tempo changes and other time signatures | Functionality | 📋 | 1 session |
| 4 | Mac app (CLI stays) | Personality | 📋 | Several sessions |
| 5 | REAPER window | Personality | 📋 | 1–2 sessions |
| 6 | Mac App Store release | Personality | 📋 | Depends on Apple |
| 7 | Learning mode | Personality | 📋 | 1–2 sessions |
| 8 | Similar-style recipes | Personality | 📋 | 1–2 sessions |
| 9 | Recreation tutorials | Personality | 📋 | 1–2 sessions |
| 10 | prezzy: training data, `utopia fix`, the model | prezzy | 📋 After MVP, after the holidays | Ongoing |
| — | iPhone, iPad, FL Studio plugin | Future | 💭 | — |

**MVP** means steps 1–4: the engine reads every part well, rebuilds the sounds in Vital, and works as a Mac app as well as from the terminal.

---

## 2. How utopia.lab works today

When you run `utopia analyze song.mp3`, this happens:

### 2.1 Split the song into stems

Each stem comes from the model that's best at that stem, chosen by test (see the [decisions log](#10-decisions-log)):

| Stem | Model | Why this one |
|---|---|---|
| Drums | Demucs htdemucs, 4 passes averaged | On ETHANOL, BS-Roformer SW put the kick in with the 808 |
| 808 / bass | Demucs htdemucs | Same reason |
| Vocals | Demucs htdemucs | Good enough, and already loaded |
| Synths ("other") | BS-Roformer SW | Demucs leaves so much distorted 808 in "other" that a note reader hears the 808, not the synth |
| Guitar | BS-Roformer SW | Demucs has no guitar stem |
| Piano | BS-Roformer SW | Demucs has no piano stem |

Then the drum stem is split again into pieces by **MDX23C DrumSep**: kick, snare, toms, hi-hats, ride and crash.

### 2.2 Read the song's facts

- **Tempo, beat grid and bar one.** utopia.lab's own method, on top of librosa.
- **Key and scale.** utopia.lab's own method.
- **Genre.** Optional (`--genre`, `--sub-genre`, `--style`). It nudges the tempo and key readings and shapes the recipe.

### 2.3 Read the notes, each from its own stem

Every MIDI file comes from the stem it describes, read by the reader that scored best on that kind of part:

| MIDI file | Read from | Reader |
|---|---|---|
| `808.mid` | 808 stem | utopia.lab's own 808 tracer: overlapping notes, slides, pitch drops |
| `drums.mid` | drum pieces | utopia.lab's own hit finder, one lane per drum |
| `melody.mid` (FL: "synth lead") | synth stem | utopia.lab's own line reader, with repeated notes split; Basic Pitch if the part is chords |
| `chords.mid`, `keys.mid` | synth stem and others | YourMT3+, read twice and joined (Basic Pitch if it isn't there), with the 808's overtones filtered out |
| `piano.mid` | piano stem | Transkun |
| `vocals.mid` | vocal stem | RMVPE pitch, then utopia.lab's line reader |
| `guitar.mid` | guitar stem | utopia.lab's own line reader |

Two checks keep it honest:

- **One line or chords?** If a synth part plays one note at a time, the line reader reads it, because Basic Pitch turns a lead's overtones into stacks of fake notes. If it's chords, Basic Pitch reads it. The check counts how much of what Basic Pitch hears sits inside the line's notes, at their pitch or an overtone. 0.52 or more means one line.
- **Grid snap.** When a song was clearly made in a DAW, notes snap to the grid.

### 2.4 Measure the sound and the mix

- Loudness (LUFS), low/mid/high balance and stereo width.
- The 808's character: layering, sub width and pitch drop.

### 2.5 Write the results

Results go to `~/Music/utopia.lab/<song>/`:

- `report.json`: everything, for code.
- A text report in the terminal, in utopia.lab's colours, with its own sounds.
- `recipe.md`: how to make a beat like it, step by step, written for beginners.
- The stems, the drum pieces and every MIDI file.

### 2.6 Commands

| Command | What it does |
|---|---|
| `utopia analyze <song>` | Takes a track apart: tempo, key, 808, drums, chords, melody, sound and mix |
| `utopia notes <song>` | Shows every note of a part, bar by bar |
| `utopia recipe <song>` | Shows how to make a beat like it |
| `utopia reaper <song>` | Rebuilds it as a REAPER project (`--open` opens it) |
| `utopia fl <song>` | Makes a drag-in folder for FL Studio |
| `utopia claude <song>` | Writes a breakdown to give to Claude |
| `utopia skill` | Makes the utopia.lab skill to add to Claude |
| `utopia tutorials` | Guides for beginners |
| `utopia genres` | Lists the genres and styles it knows |
| `utopia example` | Makes the example track to try it on |

### 2.7 Models on disk

They download once, then everything works offline.

| Model | Size | Used for |
|---|---|---|
| Demucs htdemucs | about 80 MB | drums, 808, vocals |
| BS-Roformer SW | 699 MB | synths, guitar, piano |
| MDX23C DrumSep | 438 MB | drum pieces |
| RMVPE | 181 MB | vocal pitch |
| Transkun 2.0 | comes with its Python package | piano notes |
| Basic Pitch | bundled in the code | chords |
| YourMT3+ | about 560 MB | synth chords, pads and guitar |

---

## 3. What's done

### 3.1 History

| PR | What it added |
|---|---|
| #1 | The analysis engine: tempo, key, 808, drums, chords, melody, mix, the CLI |
| #2 | `utopia reaper`; drum fixes (clicks read as percussion, steady hats keep one name) |
| #3 | `utopia fl` and the Get started guide |
| #4 | The terminal's look |
| #5 | The utopia.lab breakdown format and the Claude skill |
| #6 | An instrument on every MIDI part in the REAPER project |
| #7 | Drums split into pieces, BS-Roformer SW, beginner recipes |
| next | The batch in section 3.2 |

### 3.2 This batch (15 December 2026)

**Stems and MIDI**
- Synths come from BS-Roformer SW.
- Each MIDI file is read from its own stem.
- New readers, picked by a test on every part (section 4): Transkun for piano, RMVPE for vocals.
- Repeated notes: the line reader now splits one pitch struck twice into two notes. On leads, notes right with correct length rose from 0.80 to 0.85, and missed repeats fell from 11 out of 14 to 3.

**Drums**
- Rules for jumps, bleed and timing frames.
- A snare on beats 2 and 4 under 8th-note hats is no longer thrown out as leakage.
- Running a song a second time now gives exactly the same drum hits as the first.

**Chords**
- The chord reader hears every note, not the tidied ones. A chord's root and fifth sit on the 808's overtones, so tidying had removed real chord notes.
- The "one line or chords?" check was too loose. Chords next to an 808 fooled it, so the lead reader followed a low pad instead of the melody. It now only counts notes that sit inside a line note. On the test track, melody notes right went from 3–16 out of 88 to passing.

**FL Studio and the CLI**
- FL: a MIDI file for every drum the song has, toms and cymbals included.
- The sections list says "synths" instead of "melody".
- utopia.lab's own sounds in the terminal for four events. `UTOPIA_SOUNDS=off` mutes them.
- Grid snap for DAW-made songs.

---

## 4. The scoreboard: which reader for which part

### How we tested

- **Test parts:** each kind of part was rendered with known notes, two or three versions each. Most come from the GeneralUser GS SoundFont; the supersaws were made in code. Drum and 808 bleed was added at −24 dB, like a real stem.
- **Test files:** each part's audio and its true notes are saved in `~/Music/utopia.lab/models-test/parts/`.
- **Scoring:** mir_eval, the scorer research papers use. A note counts as right if it starts within 50 ms at the right pitch. The second number also needs the length within 20%.
- **Score scale:** 1.00 is perfect.

### Results

Scores are notes right / notes right with length. Bold marks the reader we use.

| Part | utopia.lab's own | Basic Pitch | RMVPE | Transkun | YourMT3+ |
|---|---|---|---|---|---|
| 808 | **0.82 / 0.78** | — | 0.07 | — | 0.29 |
| Synth lead | **0.89 / 0.85** | 0.77 | 0.80 | — | 0.08 |
| Piano | — | 0.67 / 0.24 | — | **0.99 / 0.47** | 0.92 / 0.62 |
| Vocals | 0.74 / 0.71 | 0.46 | **0.81 / 0.74** | — | 0.32 |
| Pads | — | 0.19 | — | 0.28 | **0.54 / 0.35** (two runs) |
| Supersaw chords | — | 0.20 | — | 0.17 | **0.57 / 0.35** (two runs) |
| Guitar | 0.78 / 0.77 | 0.85 (0.07 with length) | — | 0.86 | **0.79 / 0.75** (two runs) |
| Pluck | **0.69 / 0.62** | 0.87 / 0.28 | 0.78 / 0.65 | — | 0.63 |

YourMT3+ took over pads, supersaws and guitar on 18 December 2026 (section 6.1).

### What it tells us

- **One note at a time** (808, leads, vocals): pitch tracking beats transcription models. Our own reader and RMVPE win.
- **Piano:** Transkun is close to perfect on where notes start.
- **Pads and synth chords** are the weak spot for every reader. YourMT3+ is the best of them, at about three times Basic Pitch's score once it reads each stem twice.
- **Guitar:** all the readers find about the same notes; YourMT3+ gets the lengths right, so it reads guitar chords now.
- **Plucks:** Basic Pitch finds more starts (0.87) but gets lengths badly wrong (0.28). RMVPE is slightly better than ours on lengths, so it's worth trying on plucks later.

---

## 5. Loose ends

### 5.1 ETHANOL, beat 4 ✅ (no snare)

- **What we see:** something plays on beat 4 every two bars: bars 5, 7, 9 … 31, first around 0:13.5, again around 0:29.5. It's detected as a kick, and also as a hi-hat at velocity 120–124. Four of the eight hits look like the song's kick; four don't.
- **What we know:** ETHANOL was made in Soundtrap at 120 BPM:
  - an Attitude kit plays kicks on beats 1–3 and 8th-note hats from bar 7;
  - a Factory kit plays a metronome click on every beat;
  - there's no snare.
- **Answer (18 Dec 2026):** utopia.wav thinks it's a snare: very bass-heavy, very rattly and very processed. That fits: its low end reads as a kick and its rattle as a loud hat.
- **Settled (19 Dec 2026), no snare:** utopia.wav exported the drum track alone from Soundtrap. Every bar is a kick on beats 1, 2 and 3 (a rattly, processed kick) and a hat on every 8th note; beat 4 is a hat alone, with the beat-3 kick still ringing under it. The "snare" was the kick's rattle.
- **What utopia.lab gets wrong:** the distorted kick and the 808 land together, so stem splitting puts most kicks into the 808 stem (93 kicks found where there should be about 3 a bar). utopia.wav is fine with the kick being rebuilt as part of the 808, so this stays open, not urgent. The export is a ground truth for a later kick fix: line it up with the song and score the kicks.

### 5.2 One line or chords, on distorted parts 📋

- **What we see:** the cut-off is 0.52. A distorted supersaw (chords) scored 0.48 and ETHANOL's distorted lead 0.56, so a heavily distorted chord part could be read as one line.
- **Plan:**
  1. Make more distorted test parts, chords and leads, at several drive levels.
  2. Score them.
  3. Move the cut-off, or add a second signal such as how many notes sound at once.
- **Done when:** no test chord part scores above the cut-off and no lead below it, with room to spare.

### 5.3 Guitar 💭

- All readers scored within 0.02 of each other. Revisit with more guitar test parts (strummed chords, single-note riffs) to pick a clear winner.

### 5.4 Plucks 💭

- Try RMVPE on plucks (0.78 / 0.65 against our 0.69 / 0.62).

### 5.5 Timing in the README 📋

- Add how long a 5-minute song takes from start to finish. Measured 18 Dec 2026: about 13 minutes on an Apple Silicon Mac, stems split fresh (section 6.1).

---

## 6. Phase I: functionality

### 6.1 YourMT3+ for synth chords and pads ✅

**Goal:** read synth chords and pads about twice as well as Basic Pitch.

**Done so far (18 December 2026), in five segments so it can stop at any point:**
1. ✅ **Set up.** The code and its 560 MB checkpoint were still on the Mac. It reads ETHANOL's whole synth stem in 26 seconds.
2. ✅ **Head to head.** On the test parts (notes right / lengths right):

   | Part | Basic Pitch | YourMT3+, one run | YourMT3+, two runs joined |
   |---|---|---|---|
   | Pads | 0.19 / 0.02 | 0.49 / 0.35 | 0.54 / 0.35 |
   | Supersaws | 0.20 / 0.00 | 0.40 / 0.17 | 0.57 / 0.35 |
   | Guitar | 0.85 / 0.07 | 0.86 / 0.79 | 0.79 / 0.75 |
   | Plucks | 0.87 / 0.28 | 0.63 / 0.44 | 0.83 / 0.53 |

   - **Held notes:** utopia.wav heard that YourMT3+ didn't hold notes. It listens in 2.048 s chunks and often loses a note that runs past the end of one. Reading each stem twice, the second time with the chunks 1.024 s later, and joining the two fixed it (notes right 0.60 to 0.72, lengths 0.44 to 0.49 across the parts).
   - **Tried and dropped:** stretching each note while its pitch still rang in the stem. It stretched pads into their reverb and joined repeated chords (lengths 0.44 to 0.35).
   - **Limit:** on a heavily distorted song like ETHANOL, a long-held supersaw can still come out as one short note. utopia.wav: it doesn't need to be perfect on a song that distorted.
3. ✅ **Plugged in:**
   - `nets/yourmt3.py` runs it as a program of its own, so its 2 GB of memory is given back when it's done. Its model code is in `vendor/yourmt3` with its GPL-3.0 licence.
   - It reads a stem only where the "one line or chords?" check says chords. Leads, 808, piano and vocals keep their readers.
   - Basic Pitch is the fallback if it isn't downloaded, fails, or `UTOPIA_YOURMT3=off`. Chord names are still worked out from Basic Pitch's notes for now.
   - utopia.lab moved from MIT to GPL-3.0 to include it (utopia.wav's choice).
4. ✅ **The vote:** a YourMT3+ note stays only if Basic Pitch heard it too (same pitch, starting within 80 ms or already ringing), but only on a stem where Basic Pitch agrees on at least 70% of the notes. On a soft pad it hears almost nothing (15%), and then it has no say. Notes right 0.71 to 0.74, lengths 0.49 to 0.51; guitar 0.85 to 0.96. (40–60% scored 0.75, but it took 29 of ETHANOL's 77 notes, and utopia.wav heard ETHANOL as better without the vote.)
   - **Tried and dropped:** snapping YourMT3+'s starts to Basic Pitch's (no change: its timing is already good on these parts), and adding notes only Basic Pitch heard (worse: they're mostly overtones).
   - **The tune on top** stays Basic Pitch's: on a test song with a lead over chords, YourMT3+'s top line got 32 of 88 notes right against 78+.
   - **Chord names** stay on Basic Pitch's notes: all four test songs already name every chord right, so a switch couldn't show a gain. Parked until there are harder chord test songs (section 11).
5. ✅ **Finish:**
   - **ETHANOL was read as one line** (0.54, just over the 0.52 cut-off), so YourMT3+ didn't touch it at first. utopia.wav compared clips: YourMT3+ (clip 4) best, the lead reader (clip 6) a little better at holding the saw after the intro, and keys.mid with Basic Pitch's notes under the lead (clip 7) had bad notes underneath.
   - **So:** under a lead, `keys.mid` gets YourMT3+'s notes instead of Basic Pitch's (ETHANOL: 5 instead of 60). A close call (one line by less than 0.6) gets YourMT3+'s notes whole in `keys.mid`, and keeps the lead reader for `melody.mid`. ETHANOL's keys.mid went from 186 notes to 77.
   - ETHANOL's whole breakdown, stems saved: 54 seconds.
   - ✅ Full suite: 131 passed, 1 expected failure (38 minutes).
   - ✅ A fresh 5½-minute song (ETHANOL looped four times, stems split from scratch): 12 minutes 52 seconds, inside the 15-minute budget. It read the loop at 180 BPM instead of 120, most likely from the jumps where the copies join; the real ETHANOL reads 120.

### 6.2 Vital presets 🔧

**Goal:** for each synth part, a Vital preset that sounds like the song's sound, ready to load.

**Why:** the MIDI tells you what was played. The preset gives you the sound it was played with. Together they rebuild the track.

**What Vital offers:**
- Three wavetable oscillators, one sample oscillator (SMP), a noise source, two filters, effects, LFOs and envelopes.
- **Sample oscillator:** one sample per preset. It can keytrack (change pitch with the note played) and loop. There are no key zones, so it isn't a multi-sample sampler.
- **Audio to wavetable:** drop audio onto a wavetable oscillator and Vital turns it into a playable wavetable.

**Plan:**
1. **Learn the format.** `.vital` presets are JSON. Map the settings we need: oscillators, wavetable, unison, filter, envelope, effects, and the sample slot. REA could help here (section 8.8).
2. **Measure the sound** from each stem:
   - brightness and the shape of the overtones, which give a wavetable or basic shape;
   - attack and release, which give the envelope;
   - unison detune and stereo width;
   - distortion;
   - filter movement.
   `sound.py` already measures some of these for the 808.
3. **Build presets from templates:** 808, lead, pad, pluck and supersaw, with the measured values filled in.
4. **Sampler option.** As well as the synthesised version, offer a version that uses Vital's sample oscillator with a real hit cut from the stem:
   - **808:** one clean 808 hit from the bass stem, keytracked so it plays every note;
   - **Lead:** a short real attack layered over a rebuilt wavetable body;
   - **Drums:** not in Vital. They stay as the separated drum pieces in the DAW's own sampler.
5. **Choose clean hits automatically:** the loudest note with the least overlap from other parts, trimmed at the next note.
6. **Hook into the rebuilds:** `utopia reaper` and `utopia fl` load or point to the presets. ✅ REAPER opens each part in Vital with its preset inside (written the way REAPER saves Vital; checked in REAPER 7.86: Vital reports the preset's name, and the render matches Vital's own); the FL folder brings the presets and says which goes where.
7. **Test:** render the MIDI through each preset and compare it with the stem (brightness, envelope, loudness).

**Progress (19 Dec 2026), on the `vital` branch:**
- ✅ Format learned (`vital.py`): presets are JSON, and a sample is stored inside the preset, so it carries its own sound. Vital's Audio Unit renders a preset from code (pedalboard), for checks by ear and by numbers.
- ✅ 808, synthesised (overtones, fade, pitch drop, glide) and sampled (the cleanest hit, chosen automatically).
- ✅ Pad, from the chord part's attack, sustain, release, overtone tilt, brightness and width. Cutoff and reverb length come from tables measured in Vital: ETHANOL's synth stem reads 1168 Hz and the pad renders at 1161 Hz.
- ✅ `utopia sample`: a floating sampler window to cut any hit by ear (`--page` for the browser, `--text` for the terminal).
- ✅ Lead, mono and legato: its wavetable from the overtones the stem's notes really have, tilted to the stem's brightness inside the melody (ETHANOL: 1130 Hz, renders at 1107 Hz). Its envelope comes from notes after a rest; a line that never rests (ETHANOL: 97 of 133 notes touch the next) gets a quick, clean default, since the reading there is the chords ringing underneath.
- ✅ Pluck: `sound.pluck` reads how fast each note fades while held and how much darker it gets, after taking away whatever was already sounding (a pad under it). A melody that fades 15 dB a second or more gets a pluck instead of a lead: two wavetable frames (a note's first 60 ms and its faded sound) with an envelope sweeping between them, polyphonic. The example's bells: fade 45.3 dB/s and darkening 0.21 octave; the pluck renders at 45.1 and 0.22. ETHANOL's melody reads as not fading (-12.7), so it keeps its lead. The report's "Shape:" line now says what was measured, not a guess from note length.
- ✅ Supersaw: `sound.detune` reads how far apart a synth's unison voices are tuned, from how wide each overtone is smeared (a long window, the hiss and the window's own smear taken away, skipping overtones near another note's; a wide spread is read again from the low overtones, which have room for it). Made-up saw chords read within 1.5 cents up to a spread of 53. Vital's detune setting was measured against it (7 voices: about 1.05 cents of spread per point, 2 and 3 voices wider). A spread of 12 cents or more is a supersaw: the chord part gets `<song> supersaw` instead of the pad and the melody `<song> supersaw lead`, with 7 voices at the matching setting; under that, 3 voices or 1. ETHANOL: lead 34.5 cents, renders at 34.7; chords 21.0, renders at 21.7 (read from only 6 to 8 overtones, since the chords sit under the lead). The example's 2-voice pad (true 7) reads 9.8, so it stays a pad. The report gets a "Detune:" line.
- ✅ Every analysis writes `<song> 808`, `<song> 808 hit`, `<song> lead` (or `<song> supersaw lead` or `<song> pluck`) and `<song> pad` (or `<song> supersaw`) into `Vital/`. A part that changes kind takes the old starting preset's place. Hand-cut presets are named "(sampled)" and never written over.
- ✅ `utopia guide`: the plain-words handbook, with these steps.
- ✅ Layered sampler: the 808 preset plays the real hit's first moment (1.5 times its pitch drop, 50-150 ms) in Vital's sampler, handing over to the rebuilt body; balanced from the two sounds (ETHANOL: attack brightness 299 Hz against the real 368, 115 before; first 60 ms within 1.5 dB of the real hit, 3.7 before).

**Done when:** for the test track and ETHANOL, each synth part has a preset, plus a sampler version where it makes sense, and the rendered result is measurably close to the stem.

**To check first:** whether a `.vital` file stores its sample inside the preset, so a preset carries its own sound.

**Licence:** Vital is GPL-3.0. The preset files are our own output.

### 6.3 Tempo changes and other time signatures 📋

**Goal:** read songs that speed up or slow down, and songs not in 4/4 (3/4, 6/8, 7/8).

**Plan:**
1. Detect tempo drift across the song.
2. Detect bar length.
3. Write tempo and time-signature changes into the MIDI, REAPER and FL output.
4. Add test songs with known changes.

**Done when:** test songs with tempo changes and 3/4 and 6/8 are read correctly, and the rebuilds line up.

---

## 7. Phase II: personality

### 7.1 Mac app 📋

**Goal:** a proper Mac app you can download from the website, so nobody has to touch the terminal.

**Rules:**
- **The CLI stays.** The app is a front end on the same engine. `utopia` in the terminal keeps working for anyone who prefers it, and both give the same results.
- Everything works offline after the models are downloaded.

**What it should do:**
- Drag a song in and watch the analysis happen, with progress and utopia.lab's sounds.
- The breakdown on screen: tempo, key, the 808 line, drums, chords, melody, sound and mix.
- Play the song with each stem soloed or muted, and see the notes move along a piano roll.
- Drag stems and MIDI straight out into a DAW.
- One click to rebuild in REAPER or FL Studio, or send the breakdown to Claude.

**Look:**
- Graphite MIDI hardware by default, with a sparing purple glow.
- Other themes available.
- Shared fonts with the website.

**How:**
- SwiftUI for the app.
- The Python engine bundled inside it, or installed alongside and called by the app.
- Signed and notarised so macOS opens it without warnings.

**Done when:** someone who has never used a terminal can download it, analyse a song and rebuild it.

### 7.1b Windows app 🔨

**Goal:** utopia.lab on the user's Windows PC: the three.js device (apps/windows/device, was prototypes/device-3d) as a real app, doing what the Mac app does.

**Decided (23 Dec):** Electron as the shell (built from the Mac, testable on the Mac too). The engine sets itself up on first run: the installer stays small, and the app downloads Python and the engine's parts with a progress bar.

**Segments.** Each one is merged on its own, so work can pause after any of them:
- [x] **W1 Shell:** `apps/windows`, an Electron app that opens the device in its own window, on this Mac first.
- [x] **W2 Engine bridge:** the app runs the real engine (`python -m utopialab.appdata`, the same JSON the Mac app reads) instead of the simulated analysis.
- [x] **W3 Tapes:** the real songs folder: drag a song in, slot a tape, the example tape, delete to the Recycle Bin.
- [x] **W4 Screens:** every screen the Mac app has (library, overview, learn, rebuilds, notes, stems, mix, sounds, recipe, sample, guide, tutorials, genres, example, skill, options), checked against the Mac app one by one.
- [x] **W5 Models:** the same Blender scripts also write `.glb` files, and the device uses them.
- [x] **W6 First-run setup:** the device's screen asks, then downloads Python, the engine's packages (locked, with checksums) and the AI models into the app's own folder; stops and carries on; works offline afterwards. Proven end to end on the Mac, and the Windows packages all resolve and unpack. PyTorch is the processor-only one for now: NVIDIA support is for W8.
- [x] **W7 Installer:** `npm run installer` makes it on the Mac (126 MB, not signed). It refuses to build if any music would get in.
- [ ] **W8 On the PC:** install and test on the user's Windows PC; fix what breaks. Waits until the user has the PC again (not before the holidays end); W1-W7 run on the Mac.

### 7.2 REAPER window 📋

**Goal:** utopia.lab inside REAPER, so you can analyse a track and drop its stems and MIDI into your project without leaving REAPER.

**How:**
- A ReaScript (Lua or Python) window that talks to the local engine.
- It builds on `utopia reaper`, which already rebuilds a whole project.

### 7.3 Mac App Store 📋

**Goal:** utopia.lab on the Mac App Store.

**Catch:** Apple's rules may block it:
- some models have licences that don't allow it;
- some have no written licence;
- the app sandbox limits how the Python engine and its downloads run.

If it's blocked, the downloadable app stays the main way to get utopia.lab. A store version could use only the models that are allowed, such as Demucs.

### 7.4 Learning mode 📋

**Goal:** turn a breakdown into lessons.

- "Try this" exercises: program the 808 line yourself, then compare with the real one.
- Explanations at your level, from beginner to advanced.
- Play-along: the notes scroll while the song plays.

### 7.5 Similar-style recipes 📋

**Goal:** from one analysed song, show what makes its style and how to make something new in that style, not a copy.

- Which features define the style: tempo range, drum pattern, 808 behaviour, chord habits, sound choices.
- Producers and tracks with a similar sound.
- Ties in with the genre data in `genres.py`.

### 7.6 Recreation tutorials 📋

**Goal:** step-by-step tutorials on how to recreate a track, written from its analysis, after the rest of the personality work.

- For each DAW: REAPER, FL Studio, and others later.
- Written for beginners, in the same plain style as the recipes.

---

## 8. Phase III: prezzy, our own model

prezzy is named after **Lil President**, the friend who got utopia.wav into making music.

### 8.1 What prezzy is

prezzy is a mashup of every reader. Instead of picking one reader per part by hand, prezzy learns:

- which reader to trust, note by note;
- how to fix their mistakes.

It keeps training as more songs and corrections come in.

It comes **after MVP**: the engine and apps work first, and then prezzy makes them more accurate.

### 8.2 Why it's worth it

- Every open model was trained on someone else's music: classical piano, rock bands, clean MIDI renders. None was trained on distorted 808s, Soundtrap beats and supersaws. prezzy will be.
- We already have what training usually lacks: correct answers. utopia.lab can make songs whose every note is known, and it can rebuild real songs and render the rebuild.
- The weakest parts, synth chords and distorted sounds, are where training on the right kind of music helps most.

### 8.3 Where it trains

utopia.wav's home PC:
- **GPU:** AMD Radeon RX 9070 XT, 16 GB. That's enough to fine-tune every model we use.
- **CPU:** AMD Ryzen 7 9700X, for preparing audio.
- **When:** after the holidays.

**AMD setup:**
- AI tools are built for NVIDIA first. AMD cards run PyTorch through **ROCm**.
- ROCm supports the RX 9070 series and works best on **Linux**. Windows support is rougher.
- Plan: a Linux install, dual boot or a spare drive. Check the current ROCm version and PyTorch support for the 9070 XT before starting.
- The small first model (8.6) trains fine on the Mac, so work can start before the PC is set up.

### 8.4 How prezzy learns

prezzy learns from four sources of data.

**1. Made-up songs with known notes**
- Generate MIDI: drum patterns, 808 lines, chords and melodies in many styles, or take them from the Lakh MIDI dataset.
- Render them through many sounds:
  - REAPER (scriptable);
  - FluidSynth with SoundFonts;
  - DawDreamer, which plays real plugins like Vital from code.
- Rough them up so they sound like real mixes: distortion, compression, reverb, bleed between parts, MP3 encoding. Pedalboard and audiomentations do this.
- Every song comes with its exact notes.

**2. The rebuild loop**
1. Analyse a real song.
2. Render the rebuild utopia.lab made of it: the MIDI through the Vital presets.
3. Train on the rebuild. Its notes are known, because we wrote them, and it sounds like real music because it came from real music.
4. Compare the rebuild with the original. The closer it sounds, the better the analysis was, and the gaps show where it went wrong.

This is called **analysis by synthesis**. It fits utopia.lab because rebuilding is already the point.

**3. Corrections with `utopia fix`**
- Real songs, with answers checked by a person. This is the most valuable data (8.5).

**4. Its own answers, carefully**
- prezzy can train on its own readings of real songs, but only the notes where several readers agree. Otherwise it learns its own mistakes and grows more confident in them. This method is called self-training.

### 8.5 `utopia fix`: telling it what it got wrong

CLI only. It's for prezzy, so it's built as part of the prezzy work.

**Two kinds of correction:**

```bash
# A quick written note, no music theory needed
utopia fix ETHANOL "the kick on beat 4 is actually a clap"
utopia fix ETHANOL --part melody "an octave too low in the chorus"

# Exact fixes
utopia fix ETHANOL --part drums --at 5.4.1 --is clap        # rename a hit
utopia fix ETHANOL --part melody --at 9.1.1 --pitch C5      # fix a note's pitch
utopia fix ETHANOL --part 808 --delete 12.3.1               # remove a note
utopia fix ETHANOL --part melody --add 9.2.1 --pitch E5 --beats 1   # add a note

# See and undo
utopia fix ETHANOL --list
utopia fix ETHANOL --undo
```

The commands above are a proposed design. The exact form is decided when it's built.

**Where corrections go:** `corrections.json` next to the song's report. Each entry records:
- the part;
- where (bar.beat.tick and seconds);
- what utopia.lab said and what's right;
- the written note, if any;
- when it was made.

**What uses them:**
1. **prezzy's training:** trusted answers from real songs.
2. **The next analysis of that song:** your fixes are kept and not overwritten.
3. **The Claude skill:** explanations take your corrections into account.

### 8.6 Building prezzy, step by step

1. **The training data generator.** Scripts that make thousands of labelled songs (8.4, source 1). They're kept separate from the app.
2. **`utopia fix`** (8.5).
3. **The test set.** A fixed set of songs prezzy **never** trains on: test parts, generated songs and corrected real songs. Every version of prezzy is scored on it. If a new version scores worse, it isn't used. Without this, prezzy could get better at its training songs and worse at real ones without anyone noticing.
4. **First model: which reader to trust.**
   - A small, fast model: LightGBM or scikit-learn.
   - It looks at what every reader says about each moment of a stem, for example:
     - which readers heard a note there, and at what pitch;
     - how confident each one was;
     - how loud the stem is;
     - whether the part looks like one line or chords.
   - It decides which note is real.
   - It trains in minutes, even on the Mac. This is prezzy's first version.
5. **Second model: fine-tune YourMT3+** on synth chords and pads, using the generated songs and the rebuild loop, on the 9070 XT.
6. **Then the others, where the test set shows room:**
   - the drum piece splitter, on distorted kits;
   - the line reader, on distorted leads.
7. **Keep training.** As corrections and new songs come in, retrain, score on the test set, and keep the new version only if it's better.

**Done when, for the first version:** prezzy beats the hand-picked reader for each part on the test set, without being worse on any part.

### 8.7 Tools

| Job | Tools |
|---|---|
| Training | PyTorch (ROCm on the 9070 XT), Lightning, Hugging Face (transformers, datasets, accelerate) |
| Tuning settings automatically | Optuna (also for cut-offs like the 0.52 one) |
| The "which reader" model | LightGBM, XGBoost, scikit-learn |
| Watching training | TensorBoard or MLflow, both offline |
| Scoring | mir_eval |
| Rendering audio | REAPER, FluidSynth, DawDreamer |
| Roughing up audio | Pedalboard, audiomentations |
| Labelling lots of audio by hand | Label Studio |

### 8.8 Data

| Dataset | What's in it | Use |
|---|---|---|
| Slakh2100 | About 2,000 songs rendered from MIDI, with stems and exact notes | Training and testing note readers |
| Lakh MIDI | About 170,000 MIDI files | Rendering through our own sounds |
| Groove, E-GMD | Real drum performances with exact hits | Drum reading |
| MoisesDB, MUSDB18 | Real songs split into stems | Stem splitting and testing |
| MAESTRO | Piano performances with exact notes | Piano |
| Our test parts | The comparison parts in `models-test/` | The test set |
| Corrections | Songs fixed with `utopia fix` | Real-song training and testing |

### 8.9 REA: Reverse Engineer Anything

[morluto/rea](https://github.com/morluto/rea) (MIT) is a toolkit that lets a coding agent look inside software without its source code: apps, games, websites, native programs. It's for programs, not audio, and it doesn't train models. The models we use are already open source, so there's nothing hidden in them for REA to find.

**Where it helps:**

| Use | What we'd get |
|---|---|
| **FL Studio projects (.flp)** | Write real FL projects instead of a drag-in folder |
| **Vital presets (.vital)** | Exactly how samples and wavetables are stored, for the sampler option |
| **Soundtrap projects** | Read the notes straight from a project. That gives true notes for songs like ETHANOL, which means real test data |
| **Plugins** | How a synth builds a sound, for deeper "how it was made" explanations |
| **Look and feel** | How polished music apps handle waveforms, meters and animation, for the Mac app |

**The line:** we learn how things work and build our own, in utopia.lab's own style. We don't copy another product's code, models or design into utopia.lab. It's only used on software we're allowed to inspect.

---

## 9. Future

### 9.1 iPhone and iPad 💭
- The same features as the Mac app: add a track, breakdown, notes, play-along, rebuild steps.
- Fewer customisation options than on the Mac.
- Analysis runs on the device, with Core ML versions of the models.

### 9.2 FL Studio plugin 💭
- utopia.lab inside FL Studio, like the REAPER window.
- The drag-in folder (`utopia fl`) already exists.

### 9.3 Intel Macs 💭
- If possible, later. Windows moved up to 7.1b.

---

## 10. Decisions log

| Date | Decision | Why |
|---|---|---|
| 12 Dec 2026 | Don't use madmom or Essentia | madmom's models are non-commercial and unmaintained; Essentia is AGPL. (Both decided before licences stopped mattering, see 15 Dec.) |
| 15 Dec 2026 | A better model is OK even if it rules out the App Store, as long as it works offline | Separation quality matters more than the App Store |
| 15 Dec 2026 | Split drums into pieces with MDX23C DrumSep | Far better than our own method on Logic kits |
| 15 Dec 2026 | Drums, 808 and vocals from Demucs; synths, guitar and piano from BS-Roformer SW | Each model is best at different stems (section 2.1) |
| 15 Dec 2026 | Every MIDI file from its own stem | The notes were wrong when read from the mix |
| 15 Dec 2026 | Pick each reader by test (section 4) | Transkun for piano, RMVPE for vocals, ours for 808, leads and guitar; YourMT3+ next for chords and pads |
| 15 Dec 2026 | Snap notes to the grid for DAW-made songs | utopia.wav's answer when asked |
| 15 Dec 2026 | utopia.lab's own sounds in the CLI, all four events | utopia.wav's answer when asked |
| 15 Dec 2026 | The apps and extras count as personality; the engine is functionality | utopia.wav's split |
| 15 Dec 2026 | Order: YourMT3+, Vital, then the Mac app | utopia.wav's order |
| 15 Dec 2026 | The CLI stays when the Mac app arrives | Some people prefer the terminal |
| 15 Dec 2026 | Vital gets a sampler option | Real hits from the stem can sound closer than a rebuild |
| 15 Dec 2026 | Our own model is called prezzy, after Lil President, and comes after MVP | Get it working first; train once the weak spots are known |
| 15 Dec 2026 | `utopia fix` is CLI only and part of prezzy | It's for training data |
| 15 Dec 2026 | Licences don't block a tool any more | utopia.lab is a non-commercial side project |
| 15 Dec 2026 | REA goes on the roadmap | For file formats and look-and-feel research |
| 18 Dec 2026 | YourMT3+ reads chords, pads and guitar; Basic Pitch is the checker and fallback | Two to three times Basic Pitch's score on pads and supersaws (section 6.1) |
| 18 Dec 2026 | Read each stem with YourMT3+ twice, chunks offset, and join | It lost held notes at its 2-second chunk edges |
| 18 Dec 2026 | utopia.lab moves from MIT to GPL-3.0 | YourMT3+'s code is GPL-3.0; utopia.wav chose to switch over keeping it separate |
| 18 Dec 2026 | Build YourMT3+ in segments, each a safe place to stop | utopia.wav may need to leave mid-session |
| 23 Dec 2026 | Windows app: Electron around the three.js device; the engine sets itself up on first run | The device is already JavaScript, Electron builds Windows from a Mac, and the installer stays small |
| 26 Dec 2026 | The Windows engine is installed by uv from a locked list with checksums | The same versions the tests run on, every time; it fetches its own Python, so nothing else on the PC changes |
| 26 Dec 2026 | Processor-only PyTorch on Windows for now | It works on every PC. Graphics card speed needs the real PC (W8) |
| 26 Dec 2026 | Leave out `ncls` on Windows | It has no ready-made package, and Transkun only uses it for training |
| 26 Dec 2026 | Both apps have a random-button test | It found four bugs in the Windows app and a freeze in the Mac app that the planned tests missed |

---

## 11. Ideas parking lot

Ideas that aren't planned yet but are worth keeping:

- **Rebuild score as a feature:** show how close the rebuild sounds to the original, as a percentage. This comes free with the rebuild loop (8.4).
- **RMVPE for plucks:** it scored slightly better on lengths (section 5.4).
- **Chord names from YourMT3+'s notes:** make test songs with harder chords (sevenths, inversions, distorted stacks) first, then compare with Basic Pitch's (section 6.1).
- **More stems:** strings, brass, FX and risers.
- **Sample detection:** spot when a part is a known sample or loop.
- **Arrangement maps:** a picture of the whole song's sections, with energy over time.
- **Mix match:** compare your own beat's mix with the analysed song's.
- **Training on corrected songs only:** a "gold" set made only from songs corrected with `utopia fix`.

---

## 12. Licences

utopia.lab is a non-commercial side project that happens to be on GitHub and downloadable. Its code is GPL-3.0 since 18 December 2026, because it includes YourMT3+ (GPL-3.0); before that it was MIT. Licences don't stop us using a tool, but every part is credited with its licence. Anyone reusing utopia.lab has to keep what they share open source (GPL), and should know that some model weights have no written licence.

| Part | Licence |
|---|---|
| utopia.lab's own code | GPL-3.0-or-later (MIT up to 0.1.0) |
| Demucs | MIT |
| BS-Roformer SW, MDX23C DrumSep weights | No written licence (community weights); network code MIT |
| Basic Pitch | Apache-2.0 |
| Transkun | MIT |
| RMVPE | Code from RVC (MIT; the official repo is Apache-2.0); weights from lj1995/VoiceConversionWebUI |
| YourMT3+ | GPL-3.0 (code in `vendor/yourmt3`); weights from the YourMT3 Hugging Face space |
| librosa | ISC |
| mido, pyloudnorm | MIT |
| Vital *(planned)* | GPL-3.0 (presets are our own output) |
| DawDreamer, Pedalboard *(prezzy, planned)* | GPL-3.0 |
| REA *(planned)* | MIT |
| GeneralUser GS SoundFont | Used for test data only |
| Training datasets *(prezzy, planned)* | Vary; some are non-commercial (e.g. MAESTRO) |

---

## 13. Rules for the work

- **Offline:** everything works offline after the first download of each model.
- **Time:** up to 15 minutes of analysis for a song under 5 minutes. Accuracy comes before speed.
- **Chosen by test:** every reader and model is picked on parts with known notes, and the scores are written down here.
- **Thorough tests:** the whole suite runs before every merge.
- **Each MIDI from its own stem.**
- **Ask before downloading** a new model.
- **Batches:** each one goes branch, commit, push, pull request, merge.
- **FUNCTIONALITY. PERSONALITY.** Working first, then character, and the two go hand in hand.

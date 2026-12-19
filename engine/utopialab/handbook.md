# The utopia.lab guide

## 1. What it does (start)

utopia.lab takes a song apart, like taking a toy apart to see how it works.

You give it a song. It pulls the song into pieces: the drums, the 808, the synths and the voice. Then it listens to each piece and writes down every note, so you can play it again yourself.

Each piece is called a **stem**. Each written-down part is a **MIDI file**: notes your music program can play.

## 2. Turn it on (on)

Open the **Terminal** app. Type this and press Enter:

    `source ~/utopia-lab/.venv/bin/activate`

Do it once every time you open a new Terminal window. Now type:

    `utopia`

You see every command. That means it's on.

## 3. Take a song apart (analyze)

1. Type `utopia analyze ` (with a space at the end).
2. Drag your song from Finder into the Terminal window. Its name appears.
3. Press Enter.
4. It asks what kind of music it is. Pick a number, or just press Enter to skip.
5. Wait. A 5-minute song takes a few minutes. You'll see each step tick off.

When it's done it prints what it found: how fast the song is (**BPM**), what key it's in, the 808 notes, the drums and more.

Try it first on the practice song:

    `utopia example`
    `utopia analyze example_track.wav`

## 4. What it does by itself (auto)

When you run `utopia analyze`, it does all of this for you, with no clicking:

- **Splits the song** into stems: drums, 808, synths and vocals (and guitar and piano if they're there). The drums get split again: kick, snare, hats, toms and cymbals.
- **Writes the notes** of each part as MIDI: `808.mid`, `drums.mid`, `melody.mid`, `keys.mid` and `chords.mid`.
- **Writes a report** of everything it found (`report.txt`) and a **recipe**: how to make a beat like it, step by step (`recipe.md`).
- **Saves it all** in one folder: `~/Music/utopia.lab/` and then the song's name. In Finder, that's your Music folder, then utopia.lab.
- **Makes starting sounds for Vital**, in the song's **Vital** folder:
  - `ETHANOL 808.vital`: an 808 rebuilt to sound like the song's (same tone, same pitch drop, same fade). Its very start is the song's real 808 hit, so it has the same punch.
  - `ETHANOL 808 hit.vital`: the song's own 808, using its cleanest hit, so you can play it on every key.
  - `ETHANOL lead.vital`: a sound for the melody, with the same buzz and brightness as the song's.
    If the melody's notes fade away by themselves, like a bell or a plucked string, you get `ETHANOL pluck.vital` instead: it fades and gets darker just like the song's.
  - `ETHANOL pad.vital`: a sound for the chords, with the same swell, fade, brightness and width.

  A **supersaw** is lots of copies of one sound (called voices), each tuned a tiny bit differently, so it sounds huge. utopia.lab listens for how far apart the copies are. If the chords are a supersaw, you get `ETHANOL supersaw.vital` instead of the pad; if the melody is, you get `ETHANOL supersaw lead.vital` instead of the lead. Both get 7 voices, tuned just as far apart as the song's.

  Some songs stack several synths on the same notes, an octave apart, to sound thick. Then you get one **super synth** (`ETHANOL super synth.vital`) instead of a lead and a pad: a solid middle, a wide top, and a low octave if the song has one, all in one sound, so you don't have to layer it yourself. A long note held underneath for seconds gets its own `ETHANOL held.vital`, which swoops up into each note just like the song. If the song starts on a different synth before the main one comes in, that one gets `ETHANOL intro synth.vital`. If the song fades it in or out, draw that fade on the track in your DAW.

  (They're named after your song, so yours say your song's name, not ETHANOL.) Double-click one to open it in Vital.

These are **starting points**. The computer picked them for you. If you want a different sound, pick it yourself, by ear, with `utopia sample`. That's the next chapter.

## 5. Make a Vital sound (sample)

This cuts one sound out of the song, like an 808 hit, and turns it into a **Vital preset**: a sound you can play on every key, in tune.

Take the song apart first (chapter 3). Then:

1. Type `utopia sample` and the song's name, like `utopia sample ETHANOL`. Press Enter.
2. A small window floats up. It shows the song as a wave.
3. Pick what to cut from, at the top: **808**, **synths** or **full** (the whole song).
4. Scroll (or drag) to slide the song under the glowing box. Whatever is in the box is your sound.
5. The little **dots** under the song mark clean hits. They're good places to start.
6. Press **space** to listen. Move it a bit and listen again until it sounds right.
7. Make it longer or shorter with the slider, or the **↑ ↓** keys.
8. Press **Keep** (or Enter). Done!

Your sound is saved in the song's folder, inside **Vital**, with a name like `ETHANOL 808 (sampled).vital`. Double-click it to open it in Vital, or drag it onto Vital.

## 6. Change your sound (change)

Don't like a sound? Easy:

- **Swap the starting 808.** Don't like `ETHANOL 808 hit.vital`? Make your own with `utopia sample ETHANOL` (chapter 5) and use that one instead. The starting sounds stay, and yours sit next to them with **(sampled)** in the name.
- **Your sounds are safe.** Taking the song apart again remakes the starting sounds, but it never touches the ones with **(sampled)** in the name.

- **Try a different moment.** Run `utopia sample ETHANOL` again and keep a new one. It replaces your old one, so there's only ever one `ETHANOL 808 (sampled).vital`. Want to keep the old one too? Rename it in Finder first.
- **Throw one away.** Open the song's **Vital** folder in Finder and drag the one you don't want to the Bin.
- **Use a different part.** Click **808**, **synths** or **full** at the top of the window. Or start with it chosen: `utopia sample ETHANOL --from synths`
- **Cut an exact moment.** If you know the time, type it and it saves straight away. This cuts 1.2 seconds starting at 54.6 seconds in:

    `utopia sample ETHANOL --from 808 --at 0:54.6 --length 1.2`

- **Drums or vocals.** These are picked in the Terminal instead of the window: `utopia sample ETHANOL --text`. Pick a number to hear a hit, then follow what it says.
- **Use your web browser** instead of the floating window: `utopia sample ETHANOL --page`

## 7. Keys in the sampler window (keys)

- **scroll** or **drag**: move through the song
- **← →**: nudge it a tiny bit. Hold **shift** to nudge more.
- **↑ ↓**: longer or shorter
- **space**: play or stop
- **Enter**: keep it as a Vital preset
- **⌘ +** and **⌘ −**, or drag the corner: make the window bigger or smaller
- **⌖**: keep the window on top of everything else
- **…**: show these keys in the window
- **esc** or **✕**: close it

## 8. Rebuild it in your music program (daw)

    `utopia reaper ETHANOL.mp3 --open`

makes a **REAPER** project with everything lined up: the stems, the MIDI, and sounds that already play. If you have Vital, the 808, melody and chords open in Vital with the presets utopia.lab built from the song.

    `utopia fl ETHANOL.mp3 --open`

makes a folder for **FL Studio**. Drag the files in. A guide inside tells you each step, including which Vital preset goes on which part.

## 9. Ask Claude how it was made (claude)

1. Once: `utopia skill`, then add the file it makes in the Claude app (Settings, then Capabilities, then Skills).
2. Then: `utopia claude ETHANOL.mp3` writes a **breakdown** of the song.
3. Drag the breakdown into a Claude chat and ask, "How was this made?"

## 10. More commands (more)

- `utopia notes ETHANOL.mp3`: every 808 note, bar by bar. Add `--part melody` for the melody.
- `utopia recipe ETHANOL.mp3`: the recipe again
- `utopia tutorials`: your own how-to files
- `utopia genres`: the kinds of music it knows
- `utopia accent mint`: change its colour (`utopia accent` shows them all)
- `utopia example`: make the practice song
- `utopia guide`: this guide
- Any command with `--help` after it shows everything it can do, like `utopia sample --help`

## 11. If something goes wrong (help)

- **"no results for this track yet"**: take the song apart first, with `utopia analyze`.
- **"utopia: command not found"**: turn it on first (chapter 2).
- **The sampler window doesn't show up**: use `utopia sample ETHANOL --page` to open it in your browser.
- **Too noisy?** Type `export UTOPIA_SOUNDS=off` to turn off its sounds in this Terminal window.
- **Stuck?** Press **control** and **C** together to stop whatever is running.

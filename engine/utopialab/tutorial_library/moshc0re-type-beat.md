# moshc0re type beat (in the style of "Synthetic")

Fits: Rage, Trap, melodic, atmospheric

Where it's from: the YouTube video "Who the f*ck is moshc0re!?" by Quinton (@quintonbobbitt),
https://www.youtube.com/watch?v=FuR9njEvdwg, written from its transcript. He rebuilds moshc0re's
"Synthetic" in FL Studio, shows a vocal chain, then makes his own track in the style. Exact notes
and knob positions were only shown on screen, so they aren't written here: fill them in by ear,
from the video, or from the free FL Studio project linked in its description.

**How to read this:** each step says what to do, why, and how to check it. Lines marked
*(general how-to)* are standard ways to do something in any DAW; they aren't from the video.
Words in *italics* are explained in the glossary at the end.

## The idea in one minute
- **One sweeping synth carries everything.** Every note dives from high to its real pitch. "It
  catches the listener off guard."
- **The parts are simple.** The melody is a 4-bar loop, the bass is a few notes with bounce, and
  the "chords" are just the bass note plus a fifth or a seventh.
- **Swing is the secret.** Notes and hi-hats pushed slightly *off the grid* made his version
  sound "so much better".
- **The vocals are wet and processed:** a tight chain, a "demon" layer, a big stereo delay.

## Before you start
- **A *DAW*:** the video uses FL Studio. Any DAW works.
- **Synth:** Serum. Vital (free) can do the same sweep with an *LFO* on pitch.
- **Effects:** reverb, a *chorus*/dimension effect, a ping-pong delay, an EQ, a stereo widener.
- **Vocal chain:** the video uses TVB Rack (the creator's own plugin). Any EQ, *de-esser*,
  compressors, chorus, limiter, delay and reverb do the same job (see step 6).
- **Reference song:** moshc0re, "Synthetic".

## 1. Set up the project
- **Tempo:** his own track ends up at **123 BPM** (he lowered it while doing the drums). For
  "Synthetic" itself the BPM isn't said: run it through `utopia analyze` to get it.
- **Key:** he finds a root note by ear, then sets the scale to **natural minor** (his track is
  in A minor). The vocal preset for "Synthetic" was set to B major.

**Check:** with just the metronome, the tempo should sit relaxed and bouncy, not rushed.

## 2. The sweeping synth (the hook)
**Why:** this sound is the whole identity of the beat.

1. **Pattern:** a very simple **4-bar pattern that repeats**.
2. **The sweep:** in Serum, route an **LFO to the main pitch** (the master tune) in the mod
   *matrix*. The LFO's curve starts high and falls, so each note starts sharp and drops down a
   little. Shape the curve by ear until it sounds right: he keeps it to a short, small dive.
   Turn the LFO off to compare: without it, "it sounds terrible".
3. **Effects, in order:** reverb, then a dimension/chorus effect (he uses Hyper/Dimension), then
   a **ping-pong delay** at **1/8 and 1/4**.

**Check:** solo it. Every note should swoop down into place, and the delay should bounce left and
right.

## 3. The bassline
1. **Sound:** **two saw waves, one an octave up, plus a sine wave** underneath.
2. **Pattern:** a few notes, kept simple, with "a great bounce".

**Check:** the bass should bounce under the synth without getting in its way.

## 4. The "chords" (fifths and sevenths)
**Why:** it's not a real progression. It's the bassline with one note on top, which makes it
sound like there are chords.

1. Copy the bassline into a chord sound. These low notes follow the bass and make it sound fat.
2. On top of each bass note, add one note: the **fifth** on the first, the **seventh** on the
   second, and then it repeats. Add a few *filler notes* in between.
3. It's also a 4-bar pattern that repeats.
4. **Fix the clash with the bass:** send it to a mixer channel and **EQ out the low end**.
5. **Make it bigger and wider:** add a stereo widener (he uses Fruity Stereo Shaper) and bring up
   its delay.

**Check:** with everything playing, the chords should feel wide and loud on the sides, and the
bass should stay clear in the middle.

## 5. Your own beat: swing, drums and arrangement
1. **Swing the melody:** his first notes sat "straight on the line". He accented some and **moved
   them slightly off the grid**, and it "sounds so much better".
2. **Redo the bass** with the same swing.
3. **Chords:** paste the new bassline into the chord sound, **take out the filler notes,
   quantise**, and add the fifths and sevenths again.
4. **Drums (123 BPM):**
   - **Hi-hats:** an off-grid pattern. Use **two hi-hat sounds**, clone the pattern, **pan one
     left and one right**, then slowly drag them off the grid.
   - **A big bass** (an *808*-style low end).
   - **A kick:** he tried one last and kept it "for now".
5. **Arrange:** he lays out the sections quickly. The order isn't said; follow the reference
   song.

**Check:** the groove should feel loose and swinging. If it sounds stiff, nudge the hats further
off the grid.

## 6. Vocals: the moshc0re chain
**Why:** "Synthetic" is wet and up-front, with a dark "demon" layer. In the chain below, each
plugin is named after the classic hardware it copies. Any similar plugin works.

1. **Key:** set the pitch-correction key to the song's key ("Synthetic": B major; his track: A
   minor).
2. **EQ:** a gentle **cut around 70 Hz**, a **dip around 380 Hz** (removes mud), and a **small
   boost around 10 kHz** (air).
3. ***De-esser*.**
4. **1176-style compressor:** attack knob at **1**, release at **7**. It grabs each word fast.
5. **Pultec EQP-1A-style EQ:** a boost in the lows and a little in the highs (body).
6. **CL 1B-style compressor**, with a faster attack. It pushes the vocal "in front of your face".
7. **Air** (a high boost).
8. **Demon effect:** a low, dark layer under the voice. *(general how-to)* A copy pitched down
   about an octave, with *formant* shift, mixed quietly under the dry vocal.
9. **Chorus,** with the mix kept low.
10. **Limiter** to make it loud.
11. **SSL 4000E-style EQ:** a small boost in the high mids.
12. **Delay (on a bus):** **1/4 note, synced to the BPM, feedback about 57%**, with a **doubler
    on the delay bus** to push the echoes out wide.
13. **Reverb** on its own bus.

**Check:** play your vocal next to his (5:43 in the video). Yours should have the same wet
quarter-note echoes and the dark layer underneath.

## Still to fill in
- "Synthetic"'s BPM and the exact melody, bass and chord notes (from the free FLP or by ear).
- The LFO curve and the effect amounts (shown on screen only).
- His arrangement order.

He also says his own version "sounds more like Yeat than moshc0re", so match the reference song
as you go, not just these steps.

## Glossary
- **DAW:** the music app you make beats in (FL Studio, REAPER, Ableton, Logic, Soundtrap…).
- **LFO:** a control that moves a setting by itself, here the pitch, on every note.
- **Matrix:** Serum's list of what moves what (the LFO → the pitch).
- **Chorus / dimension:** effects that copy a sound slightly out of tune, so it sounds wider.
- **Ping-pong delay:** echoes that bounce between the left and right speakers.
- **Fifth / seventh:** notes 5 and 7 steps up the scale from the bass note. Fifths sound open,
  sevenths sound moody.
- **Filler notes:** short in-between notes that keep a pattern moving.
- **Off the grid:** a note placed slightly before or after the beat lines.
- **Quantise:** snap notes exactly onto the grid.
- **808:** a deep, booming bass drum sound that also plays notes.
- **De-esser:** turns down harsh "s" sounds.
- **Formant:** the "shape" of a voice that makes it sound big or small, separate from its pitch.
- **Bus:** a mixer channel several sounds are sent to, so they share one effect.

# The utopia.lab breakdown format (version 1)

A breakdown is one Markdown file named `<track> (utopia.lab breakdown).md`. It's made by `utopia claude TRACK` after `utopia analyze TRACK`.

## Header

```yaml
---
format: utopia.lab breakdown   # always this; how to recognise the file
format_version: 1
made_with: utopia.lab 0.1.0
track: "ETHANOL.mp3"           # the analysed file
length: "1:22"
tempo_bpm: 120
time_signature: 4/4
key: "C♯ minor"
camelot: 12A                   # Camelot wheel code, for mixing in key
genre: "distorted"             # what the user picked, or "not given"
---
```

## Sections, in order

Any section can be missing when the track has no such part (no melody, no drums).

| Section | What it holds |
|---|---|
| At a glance | Tempo (and the half- and double-time readings), where bar 1 starts in the audio, the key with its relative key and confidence (strong, fair or weak), length, how the energy splits across the drums, bass, other and vocals stems, and the genre the user gave. |
| Sections | The arrangement: bar ranges, a name (intro, full beat, breakdown, outro...) and which parts play. |
| 808 / bass line | Count of notes and slides, then a note sheet of every note, then tips on how to play it. |
| Drums | Hit counts per drum, swing, hat rolls, cautions, then a 16-step grid for every bar that has hits. |
| Chords | The main progression with Roman numerals and how often it loops, whether the chords are outlined, then a table of every chord with where it starts. |
| Melody | A note sheet of every melody note. |
| Sound | What was measured about the 808 and the melody synth: tone, distortion, width, pitch drop, tail, glide, brightness. |
| Mix | Loudness (LUFS), true peak (dBTP), loudness range (LU), energy per frequency band, and notes. |
| How sure it is | How tightly the hits fit the grid, the runner-up key, how the stems were split, and known limits. |
| utopia.lab's recipe | The tool's own step-by-step recipe for making a beat like it. Its headings are one level down. |

## Note sheets

```
  bar  play on   note   hold for              then
  5    beat 1    G♯1    ½ beat (⅛ bar)
       beat 4    F1     1¼ beats (5/16 bar)   slide down to E1 on bar 6 beat 1
```

- `bar` appears on the first note of each bar.
- `same as bar N`: this bar plays exactly the notes of bar N, at the same beats.
- `play on`: the beat the note starts on, in quarters of a beat: 1, 1¼, 1½, 1¾, 2, ...
- `note`: the pitch, with ♯ or ♭ to match the key. C4 is middle C.
- `hold for`: how long it rings, in beats and as a share of a bar.
- `then`: a slide (glide) into another pitch, and where it lands. On an 808 that means mono mode with glide (portamento) on, and overlapping notes in the MIDI.

## Drum grids

```
bar         1 . . . 2 . . . 3 . . . 4 . . .
7    kick   X . . . x . . . x . . . . . . .
     hat    x . x . x . x . x . x . x . x .
```

Rows are `kick`, `snare` (snares and claps), `hat` (closed and open, `o` = open) and `perc` (rims, clicks, toms, anything else). 16 steps per bar of 4/4: each beat is `x . . .`, so the third column of a beat is its off-beat 8th.

## Trust

The measurements are good on clean, modern productions: tempo and bar 1 are usually exact, 808 notes are right about 8 or 9 times in 10 in our tests, and drum hits on clean stems are near perfect. Treat these with more care:

- Heavy distortion: clicks from distorted synths can read as drum hits (filed as `perc`) and can hide real snares.
- Key marked "fair" or "weak": check the runner-up key against the 808's home note.
- Outlined chords: the harmony is implied by single-note lines, so the "chord" is a best fit.
- Very fast slides and very low notes: listen to confirm.

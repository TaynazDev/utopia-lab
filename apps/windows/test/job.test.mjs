// SPDX-License-Identifier: GPL-3.0-or-later
import test from 'node:test'; import assert from 'node:assert'
import { createJob, STEPS } from '../device/job.js'

test('the bar follows the engine’s lines, only ever forwards, and stops short of done', () => {
  let now = 0; const j = createJob(() => now), seen = []; const go = (secs, line) => { for (let i = 0; i < 10; i++) { now += secs / 10; seen.push(j.pct()) } if (line) j.feed(line) }
  j.feed('reading example_track.wav'); go(1, 'splitting stems with Demucs (htdemucs, 4 passes)')
  for (let pass = 0; pass < 4; pass++) for (const p of ['0', '50', '100', '100']) go(0.5, p + '%|████ | 5.85/35.1 [00:00<00:03]')
  assert.ok(Math.abs(j.pct() - 9 / 80) < 0.03, 'four passes done: ' + j.pct())
  go(1, 'splitting the synths out cleanly with bs-roformer-sw'); go(23, 'stems done in 32 s'); go(1, 'tracing the 808 line'); assert.equal(j.step, 1)
  go(1, 'reading the tempo and bars'); go(1, 'finding the key'); go(1, 'finding the drum hits'); go(10, 'splitting the drums into kick, snare, toms, hats and cymbals'); assert.equal(STEPS[j.step].name, 'DRUMS')
  go(5, 'reading the synth notes'); go(26, 'reading the vocal melody'); go(1, 'measuring the mix and the sounds'); go(2, 'making the Vital presets'); go(600)
  assert.equal(STEPS[j.step].name, 'VITAL'); assert.ok(j.pct() > 0.9 && j.pct() <= 0.99)
  assert.ok(seen.every((v, i) => !i || v >= seen[i - 1]))
})
test('downloads are named, so a long wait explains itself', () => {
  const j = createJob(() => 0); j.feed('downloading drumsep first (about 400 MB, once)'); assert.match(j.note, /downloading/); j.feed('finding the key'); assert.equal(j.note, '')
})
test('progress bars don’t fill up the log', () => { const j = createJob(() => 0); for (let i = 0; i < 50; i++) j.feed(i + '%|██| 1/2'); assert.equal(j.lines.length, 0) })

// SPDX-License-Identifier: GPL-3.0-or-later
// Turns the lines `utopia analyze` prints into steps, how far along it is, and a rough time left.

// secs: how long each step took on a 30-second song, so the bar moves at an even pace
export const STEPS = [
  { name: 'STEMS', secs: 33, match: /^(splitting (stems|the synths)|stems done)/i, lines: ['pulling the drums out of the mix…', 'asking the vocals to step aside…', 'separating the 808 from its friends…'] },
  { name: '808', secs: 1, match: /^tracing the 808/i, lines: ['untangling the 808…', 'following the slide down…'] },
  { name: 'TEMPO', secs: 0.5, match: /^reading the tempo/i, lines: ['counting to four, very carefully…', 'tapping a foot under the desk…'] },
  { name: 'KEY', secs: 0.5, match: /^finding the key/i, lines: ['humming until it sounds like home…'] },
  { name: 'DRUMS', secs: 11, match: /^(finding the drum|splitting the drums)/i, lines: ['asking the hi-hats nicely…', 'finding where the kick lands…'] },
  { name: 'NOTES', secs: 26, match: /^reading the .*notes/i, lines: ['stacking the chords back up…', 'listening under the lead…', 'writing the hook down…'] },
  { name: 'VOCALS', secs: 1, match: /^reading the vocal/i, lines: ['following the singer…'] },
  { name: 'MIX', secs: 1, match: /^measuring the mix/i, lines: ['checking who is loudest…', 'measuring how wide it gets…'] },
  { name: 'VITAL', secs: 6, match: /^making the vital/i, lines: ['turning knobs in Vital…', 'cutting the cleanest 808 hit…'] },
];
const TOTAL = STEPS.reduce((a, s) => a + s.secs, 0);
const before = (i) => STEPS.slice(0, i).reduce((a, s) => a + s.secs, 0);
const BAR = /^(\d+)%\|/; // the stem splitter's own progress bar, once per pass
const SPLIT = 9 / 33; // how much of STEMS the bars cover; the rest is the clean synth split, which has no bar

/** seconds() is the clock, passed in so tests can turn it. */
export function createJob(seconds = () => performance.now() / 1000) {
  const t0 = seconds();
  let step = 0, since = t0, bars = 0, last = -1, passes = 4, split = 0, note = '', shown = 0, whole = null; const lines = [];
  function feed(line) {
    const bar = BAR.exec(line);
    if (bar) { const p = +bar[1] / 100; if (p < last) bars++; last = p; split = Math.max(split, Math.min(1, (bars + p) / passes)); if (split === 1) whole ??= seconds(); return; }
    lines.push(line); if (lines.length > 400) lines.shift();
    const n = /(\d+) pass(es)?\)/.exec(line); if (n) passes = +n[1];
    if (/^splitting the synths/i.test(line)) { split = 1; whole = seconds(); }
    note = /^downloading/i.test(line) || /Downloading the model/.test(line) ? 'downloading a model, only this once' : '';
    const i = STEPS.findIndex((s) => s.match.test(line));
    if (i > step) { step = i; since = seconds(); }
  }
  function pct() { // whole steps done, plus a guess inside this one that never quite reaches its end
    const now = seconds(), done = before(step), s = STEPS[step];
    const pace = done > 0 ? Math.max(0.2, (since - t0) / done) : 1; // how much slower than the measured song this one is
    const ease = (secs, from = since) => 0.95 * (1 - Math.exp(-(now - from) / Math.max(0.5, secs * pace)));
    const f = step === 0 ? Math.max(split * SPLIT, split >= 1 ? SPLIT + (1 - SPLIT) * ease(24 * Math.max(1, (whole - t0) / 9), whole) : 0) : ease(s.secs);
    shown = Math.max(shown, Math.min(0.99, (done + s.secs * f) / TOTAL)); return shown;
  }
  function left() { // in minutes, once there's enough to go on
    const p = pct(), gone = seconds() - t0; return p < 0.08 || gone < 5 ? null : Math.max(1, Math.round(gone * (1 - p) / p / 60));
  }
  return { feed, pct, left, get step() { return step; }, get note() { return note; }, get last() { return lines.at(-1) || ''; }, lines };
}

// NOTES data: loading a tape's notes, bars and note names, the LCD's small piano roll, and MIDI export.
// Note files come from tools/notes_json.py: [start s, end s, pitch, slide-to pitch or null], seconds from the audio's start.

export const PARTS = [['808', '808'], ['chords', 'CHORDS'], ['melody', 'MELODY']];
export const SPEEDS = [[0.5, '½'], [0.75, '¾'], [1, '1×']];
const NAMES = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B'];
const BLACK = new Set([1, 3, 6, 8, 10]);
const FLATS = ['C', 'D♭', 'D', 'E♭', 'E', 'F', 'G♭', 'G', 'A♭', 'A', 'B♭', 'B'];
const FLAT_KEYS = new Set(['F major', 'B♭ major', 'E♭ major', 'A♭ major', 'D♭ major', 'G♭ major', 'D minor', 'G minor', 'C minor', 'F minor', 'B♭ minor', 'E♭ minor']);
export const usesFlats = (meta = '') => { const m = meta.match(/([A-G][♯♭]?) (major|minor)/); return !!m && FLAT_KEYS.has(m[0]); }; // F minor says D♭, C♯ minor says C♯
export const noteName = (p, flats = false) => (flats ? FLATS : NAMES)[p % 12] + (Math.floor(p / 12) - 1);

export function loadNotes(song) { // cached on the song: undefined = not asked yet, null = none
  if (song.notesData !== undefined || song.notesLoading) return song.notesLoading || Promise.resolve(song.notesData);
  if (!song.notes && !song.load) { song.notesData = null; return Promise.resolve(null); }
  const key = song.key; // if the song is read again meanwhile, this answer is out of date
  const p = (song.load ? song.load() : fetch(song.notes).then((r) => (r.ok ? r.json() : null))).catch((e) => { console.error(e.message); return null; })
    .then((d) => { if (song.key !== key) return loadNotes(song); song.notesData = d; song.notesLoading = null; return d; });
  return (song.notesLoading = p);
}

export const barLen = (d) => (60 / d.bpm) * (d.beatsPerBar || 4);
export const barOf = (d, t) => Math.floor((t - d.barOne) / barLen(d) + 0.04) + 1; // a note played a hair early still counts as its bar
const EARLY = 0.04; // so pages start just before the bar line and show those notes
export const barStart = (d, t) => d.barOne + (barOf(d, t) - 1 - EARLY) * barLen(d);
export const sounding = (notes, t) => (t == null ? [] : notes.filter((n) => n[0] <= t && t < n[1]));
export const firstNote = (d, part) => (d.parts[part]?.notes[0] || [d.barOne])[0];

function range(notes) {
  let lo = 127, hi = 0;
  for (const n of notes) for (const p of [n[2], n[3]]) if (p != null) { lo = Math.min(lo, p); hi = Math.max(hi, p); }
  return lo > hi ? [48, 72] : [lo - 2, hi + 2];
}

// one piano roll: keys on the left (lit while their note plays), bar numbers on top, a playhead
export function drawRoll(g, box, d, part, o) {
  const notes = d.parts[part]?.notes || [], [lo, hi] = range(notes);
  const top = o.numbers ? o.numbers : 0, kw = o.keys || 0;
  const rx = box.x + kw, rw = box.w - kw, ry = box.y + top, rh = (box.h - top) / (hi - lo + 1);
  const px = (t) => rx + ((t - o.t0) / o.secs) * rw, py = (p) => ry + (hi - p) * rh;
  const lit = new Set(sounding(notes, o.now ?? o.cursor).map((n) => n[2]));
  for (let p = lo; p <= hi; p++) {
    g.fillStyle = BLACK.has(p % 12) ? '#101015' : '#17161e'; g.fillRect(rx, py(p), rw, rh + 0.5);
    if (p % 12 === 0) { g.fillStyle = '#2a2935'; g.fillRect(rx, py(p) + rh - 1, rw, 1); }
  }
  const beat = 60 / d.bpm, bpb = d.beatsPerBar || 4;
  g.font = Math.round(top * 0.85) + 'px VT323'; g.textBaseline = 'alphabetic';
  for (let k = Math.ceil((o.t0 - d.barOne) / beat); ; k++) {
    const x = px(d.barOne + k * beat); if (x > rx + rw) break;
    const isBar = ((k % bpb) + bpb) % bpb === 0;
    g.fillStyle = isBar ? '#3a3850' : '#211f2a'; g.fillRect(Math.round(x), ry, 1, box.h - top);
    if (isBar && top && k >= 0) { g.fillStyle = '#8a86a3'; g.fillText(String(k / bpb + 1), x + 4, box.y + top * 0.8); }
  }
  g.save(); g.beginPath(); g.rect(rx, ry, rw, box.h - top); g.clip();
  for (const n of notes) {
    if (n[1] < o.t0 || n[0] > o.t0 + o.secs) continue;
    const on = lit.has(n[2]) && n[0] <= (o.now ?? o.cursor) && (o.now ?? o.cursor) < n[1];
    const x0 = px(n[0]), x1 = Math.max(x0 + 3, px(n[1]) - 1), y = py(n[2]);
    g.fillStyle = on ? '#ffffff' : o.acc; g.beginPath(); g.roundRect(x0, y + 1, x1 - x0, Math.max(2, rh - 2), Math.min(4, rh / 3)); g.fill();
    if (n[3] != null) { // a slide: a line into the next pitch
      g.strokeStyle = o.accHi; g.lineWidth = Math.max(1.5, rh / 6); g.beginPath();
      g.moveTo(x1 - 2, y + rh / 2); g.lineTo(x1 + Math.max(6, rh * 0.8), py(n[3]) + rh / 2); g.stroke();
    }
  }
  if (o.now != null || o.cursor != null) {
    const x = px(o.now ?? o.cursor); g.fillStyle = o.now != null ? '#ffffff' : 'rgba(255,255,255,.45)'; g.fillRect(x - 1, ry, 2, box.h - top);
  }
  g.restore();
  if (!kw) return;
  for (let p = lo; p <= hi; p++) {
    const y = py(p), black = BLACK.has(p % 12), on = lit.has(p);
    g.fillStyle = on ? o.acc : black ? '#1b1b20' : '#d9d7d1'; g.fillRect(box.x, y, black ? kw * 0.62 : kw - 2, rh - 1);
    if (p % 12 === 0 && rh >= 9) { g.fillStyle = on ? '#ffffff' : '#45444d'; g.font = Math.min(18, rh + 2) + 'px VT323'; g.fillText(noteName(p), box.x + kw * 0.66, y + rh - 2); }
  }
}

// a type-0 MIDI file of one part, bar 1 at the start; slides overlap the next note so a mono synth glides
export function midiFile(d, part, name) {
  const tpq = 480, beat = 60 / d.bpm, ev = [];
  const tick = (t) => Math.max(0, Math.round(((t - d.barOne) / beat) * tpq));
  for (const [s, e, p, slide] of d.parts[part].notes) { ev.push([tick(s), 0x90, p, 100]); ev.push([tick(slide != null ? e + 0.03 : e), 0x80, p, 0]); }
  ev.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const vlq = (n) => { const out = [n & 0x7f]; while ((n >>= 7)) out.unshift((n & 0x7f) | 0x80); return out; };
  const us = Math.round(beat * 1e6), title = [...new TextEncoder().encode(name)];
  const body = [0, 0xff, 0x51, 3, us >> 16, (us >> 8) & 255, us & 255, 0, 0xff, 0x03, ...vlq(title.length), ...title];
  let last = 0;
  for (const [t, kind, p, v] of ev) { body.push(...vlq(t - last), kind, p, v); last = t; }
  body.push(0, 0xff, 0x2f, 0);
  const n = body.length, head = [0x4d, 0x54, 0x68, 0x64, 0, 0, 0, 6, 0, 0, 0, 1, tpq >> 8, tpq & 255, 0x4d, 0x54, 0x72, 0x6b, n >>> 24, (n >> 16) & 255, (n >> 8) & 255, n & 255];
  return new Blob([new Uint8Array([...head, ...body])], { type: 'audio/midi' });
}

// SPDX-License-Identifier: GPL-3.0-or-later
// The app's side of the device: the real songs and the real engine, through window.utopia (preload.js).
// In a plain browser there is none, and the device runs as a demo with its own tapes.
export const host = window.utopia ? { ...window.utopia } : null;

export const fileUrl = (path) => '/@file/' + encodeURIComponent(path);
export const songUrl = (folder) => '/@full/' + encodeURIComponent(folder);

export const time = (s) => (Number.isFinite(s) ? Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0') : '-:--');
export const metaLine = (s) => [s.bpm && Math.round(s.bpm) + ' BPM', s.key, s.length && time(Math.round(s.length))].filter(Boolean).join(' · ');

/** The engine's song data (utopialab.appdata) in the shape the device's screens read. */
export function fromEngine(d, v = '') { // v: added to the addresses, so a song that's read again isn't played from memory
  const url = (stem) => (d.stems[stem] ? fileUrl(d.stems[stem]) + v : null);
  return {
    title: d.title, folder: d.folder, bpm: d.bpm || 120, barOne: d.barOne, beatsPerBar: d.beatsPerBar, parts: d.parts, hits: d.hits, steps: d.steps, rebuilds: d.rebuilds, midi: d.midi,
    stems: { 808: url('bass'), chords: url('other'), melody: url('other') },
    mix: Object.keys(d.stems).length ? Object.fromEntries(Object.keys(d.stems).map((k) => [k, url(k)])) : null,
    overview: { length: d.length, key: d.key, camelot: d.camelot, relative: d.relative, genre: d.genre, lufs: d.lufs, sections: d.sections, progression: d.progression },
    master: Object.keys(d.mix || {}).length ? d.mix : null, sounds: { ...d.sounds, presets: d.presets || {} },
  };
}

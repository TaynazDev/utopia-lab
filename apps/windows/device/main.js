// SPDX-License-Identifier: GPL-3.0-or-later
// utopia.lab's home device, in real 3D. In the app (apps/windows) it runs the real engine on your own songs, through
// host.js; opened in a plain browser it's a demo with its own tapes. Offline: three.js and the fonts are in this folder.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { PARTS, loadNotes, drawRoll, barOf, barStart, barLen, firstNote, sounding, noteName, usesFlats } from './notes.js';
import { createKeyboard, KB, slab, copyFinish, topPlate } from './keyboard.js';
import { createMixer } from './mixer.js';
import { createOverview } from './overview.js';
import { createMixView } from './mixdown.js';
import { createSounds } from './sounds.js';
import { createRebuild } from './rebuild.js';
import { createImp } from './imp.js';
import { createSampler, clock } from './sampler.js';
import { STEPS, createJob } from './job.js';
import { host, fileUrl, songUrl, metaLine, fromEngine } from './host.js';

const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');

// ---------------------------------------------------------------- state
const S = {
  accent: '#8b5cff', light: 0, tones: {}, body: 'graphite', glowDark: false, underglow: true, art: false, glow: 1, eggs: 'often', sounds: true, saveDir: '~/Music/utopia.lab', askSave: true, saveFor: null, saveCursor: 0, part: '808', speed: 1, solo: false, keys: false, sampler: false,
  musicOn: true, view: 'home', cursor: 0, cmd: null, optCursor: 0, setCursor: 0, panel: null, doneId: null,
  opts: { analyze: { genre: null, sub: null, styles: [], model: 'htdemucs', passes: 4, stems: true, fresh: false, gpu: true, notify: true }, reaper: { open: true }, fl: { open: true } },
  job: null, run: null, nextId: 1, dancer: null, beat: 0, selected: null, playing: null,
};
const MENU = [
  ['library', 'every tape you own'], ['overview', 'the whole song at a glance'], ['learn', 'lessons built from your songs'], ['rebuilds', 'your remakes next to the real thing'],
  ['notes', 'every note, bar by bar'], ['stems', 'every stem on its own fader'], ['mix', 'how loud, how wide, where the bass sits'], ['sounds', 'the 808 and synths, knob by knob'], ['recipe', 'rebuild it step by step, ticking each off'], ['sample', 'cut a hit into a Vital sampler'], ['guide', 'how to use it, chapter by chapter'],
  ['tutorials', 'your own tutorials'], ['genres', 'the styles that tune the analysis'], ['example', 'make a 30-second test track'], ['skill', 'teach Claude to read breakdowns'],
  ['options', 'body, lights and sounds'],
];
// light colours: each one has a darker and a lighter end, turned with the + dial. Violet's ends are the CLI's own.
const LIGHTS = [
  { name: 'violet', mid: '#8b5cff', dark: ['ultraviolet', '#7048ff'], light: ['orchid', '#d670e6'] },
  { name: 'magenta', mid: '#ec48c4', dark: ['plum', '#a01f8c'], light: ['lavender', '#f6b2ea'] },
  { name: 'pink', mid: '#ff4fa3', dark: ['raspberry', '#c8186e'], light: ['bubblegum', '#ffa3cf'] },
  { name: 'red', mid: '#ff3b3b', dark: ['crimson', '#b8141e'], light: ['coral', '#ff8a80'] },
  { name: 'amber', mid: '#ffb02e', dark: ['rust', '#d0600c'], light: ['lemon', '#ffe27a'] },
  { name: 'mint', mid: '#40d6a8', dark: ['emerald', '#12965a'], light: ['seafoam', '#a6f2d6'] },
  { name: 'cyan', mid: '#22d3ee', dark: ['teal', '#0b8fa6'], light: ['ice', '#a6f0fb'] },
  { name: 'blue', mid: '#528cff', dark: ['cobalt', '#1c4fd6'], light: ['sky', '#9cc4ff'] },
  { name: 'white', mid: '#f4f1ff', dark: ['warm', '#ffd9a8'], light: ['cold', '#cfe0ff'] },
];
const CLI_ACCENTS = { '#7048ff': 'ultraviolet', '#d670e6': 'orchid', '#ec48c4': 'magenta', '#528cff': 'blue', '#40d6a8': 'mint', '#ffb02e': 'amber', '#9d6cff': 'violet' }; // engine/utopialab/style.py
const EGGS = ['often', 'normal', 'off'];
// the OPTIONS screen. dial: how one click of the + dial changes the value; OK steps forward (or resets a slider)
const OPT_ROWS = [
  { k: 'body', label: 'body', help: 'turn + or press OK' },
  { k: 'light', label: 'light', help: 'turn + or press OK' },
  { k: 'tone', label: 'tone', range: [-1, 1], step: 0.1, help: '' },
  { k: 'glow', label: 'glow', range: [0.3, 1.8], step: 0.1, help: 'turn + · OK resets' },
  { k: 'glowDark', label: 'dark keys glow', help: 'OK switches it' },
  { k: 'underglow', label: 'under-glow', help: 'OK switches it' },
  { k: 'eggs', label: 'easter eggs', help: 'how often the dancer and the imp show up' },
  { k: 'sounds', label: 'sounds', help: 'the thunks and clicks' },
  { k: 'askSave', label: 'ask where to save', help: 'show the folder before saving' },
  { k: 'saveDir', label: 'save to', go: () => openFolders('options'), help: 'OK picks another folder' },
  ...(host ? [{ k: 'terminal', label: 'colour the terminal', go: () => runCommand('ACCENT', 'accent', null, [CLI_ACCENTS[S.accent] || S.accent]), help: 'OK gives utopia this light colour' }] : []),
];
const OPTIONS = {
  analyze: [
    { k: 'pick', label: 'pick a track', run: true }, { k: 'genre', label: 'genre', link: true }, { k: 'sub', label: 'sub-genre', link: true },
    { k: 'styles', label: 'styles', link: true }, { k: 'model', label: 'stem model', cycle: ['htdemucs', 'htdemucs_ft', 'bs-roformer-sw'] },
    { k: 'passes', label: 'passes', cycle: [1, 2, 4, 6, 8] }, { k: 'stems', label: 'split stems' }, { k: 'fresh', label: 'split again' },
    { k: 'gpu', label: 'use the GPU' }, { k: 'notify', label: 'ping me when done' },
  ],
  reaper: [{ k: 'run', label: 'build the REAPER project', run: true }, { k: 'open', label: 'open REAPER when done' }],
  fl: [{ k: 'run', label: 'make the FL Studio folder', run: true }, { k: 'open', label: 'open the folder when done' }],
};
// the CLI's genres (utopia genres); its names match after dropping case, spaces and punctuation
const GENRES = [
  { name: 'Hip-hop/Rap', flag: 'hiphop', subs: [['Trap', '130–170'], ['Drill', '135–150'], ['Rage', '140–170'], ['Phonk', '120–160'], ['Boom bap', '80–100'], ['Lo-fi', '60–95'], ['Jersey club', '130–150']] },
  { name: 'Electronic', flag: 'electronic', subs: [['House', '115–130'], ['Techno', '120–150'], ['Dubstep', '135–150'], ['Drum & bass', '160–185'], ['UK garage', '125–140']] },
];
const STYLES = ['distorted', 'dark', 'melodic', 'bouncy', 'atmospheric', 'lo-fi', 'hard'];
const plain = (x) => x.toLowerCase().replace(/[^a-z0-9]/g, '');
function analyzeArgs() { // the options, as the engine takes them
  const o = S.opts.analyze, f = [], G = GENRES.find((x) => x.name === o.genre);
  if (G) f.push('--genre', G.flag);
  if (G && o.sub) f.push('--sub-genre', plain(o.sub));
  if (o.styles.length) f.push('--style', o.styles.join(','));
  if (o.model !== 'htdemucs') f.push('--model', o.model);
  if (o.passes !== 4) f.push('--passes', String(o.passes));
  if (!o.stems) f.push('--no-stems');
  if (o.fresh) f.push('--fresh');
  if (!o.gpu) f.push('--device', 'cpu');
  return f;
}
const analyzeFlags = (name = 'song') => [outFlag(name), ...analyzeArgs()].filter(Boolean).join(' ');
function cmdValue(o) {
  const v = S.opts[S.cmd], a = S.opts.analyze;
  if (o.run) return '›';
  if (o.k === 'genre') return (a.genre || 'none') + ' ›';
  if (o.k === 'sub') return (a.sub || 'any') + ' ›';
  if (o.k === 'styles') return (a.styles.length ? a.styles[0] + (a.styles.length > 1 ? ' +' + (a.styles.length - 1) : '') : 'none') + ' ›';
  if (o.cycle) return String(v[o.k]);
  return v[o.k] ? 'ON' : 'OFF';
}
function cmdLine() {
  if (S.cmd === 'analyze') return '$ utopia analyze song.mp3 ' + analyzeFlags();
  const t = tapes.find((o) => o.place === 'slot');
  const name = t ? t.song.title : 'TRACK';
  return '$ utopia ' + S.cmd + ' "' + name + '"' + (S.opts[S.cmd].open ? ' --open' : '') + (outFlag(name) ? ' ' + outFlag(name) : '');
}
// ---------------------------------------------------------------- where things are saved
const DEFAULT_DIR = '~/Music/utopia.lab', FOLDERS = [DEFAULT_DIR, '~/Desktop', '~/Documents', '~/Downloads'];
const outFlag = (name) => S.saveDir === DEFAULT_DIR ? '' : '--out "' + S.saveDir + '/' + name + '"';
function withSave(cmd, name, run, where = null) { // "this will be saved to…", unless they said not to show it again. where: a tape's own folder, which isn't up for changing
  if (!S.askSave) return run();
  S.saveFor = { cmd, name, run, where, back: ['command', 'sample'].includes(S.view) ? S.view : 'home' }; S.page = null; S.view = 'save'; S.saveCursor = 0; S.list = null;
}
const saveRows = () => ['save here', ...(S.saveFor?.where ? [] : ['change folder']), 'don’t show this again'];
function saveOk() {
  const f = S.saveFor; if (!f) return;
  const row = saveRows()[S.saveCursor];
  if (row === 'save here') { S.saveFor = null; S.view = f.back === 'sample' && !S.sampler ? 'home' : f.back; f.run(); }
  else if (row === 'change folder') openFolders();
  else { S.askSave = !S.askSave; saveOpts(); }
}
function openFolders(from = 'save') {
  const ix = FOLDERS.indexOf(S.saveDir), picked = (dir) => { S.saveDir = dir; saveOpts(); listBack(); if (host) syncLibrary(); refresh(); };
  S.view = 'list'; S.list = {
    title: 'FOLDER', from, cursor: ix < 0 ? FOLDERS.length : ix, hint: 'each song gets its own folder inside',
    rows: () => [...FOLDERS.map((d) => ({ label: d, chosen: d === S.saveDir })), { label: ix < 0 ? S.saveDir : 'another folder…', chosen: ix < 0, right: '›' }],
    ok: async (i) => {
      if (FOLDERS[i]) return picked(FOLDERS[i]);
      if (host) { const dir = await host.pickFolder(); if (dir) picked(dir); return; }
      try { const h = await window.showDirectoryPicker({ mode: 'readwrite' }); picked('…/' + h.name); } catch {} // a browser only tells us the folder's name
    },
  };
}

// ---------------------------------------------------------------- on-screen lists: library, genre, sub-genre, styles
function listBack() { if (S.list?.back) { const b = S.list.back; S.list = null; return b(); } const from = S.list?.from; S.list = null; if (from === 'save' && S.saveFor) S.view = 'save'; else if (from === 'options') S.view = 'options'; else if (from === 'analyze') { S.view = 'command'; S.cmd = 'analyze'; } else { S.view = 'home'; S.cmd = null; } }
function openGenres(from) {
  const o = S.opts.analyze, ix = GENRES.findIndex((G) => G.name === o.genre);
  S.view = 'list'; S.list = {
    title: 'GENRE', from, cursor: ix < 0 ? GENRES.length : ix, hint: 'the genre tunes the analysis',
    rows: () => [...GENRES.map((G) => ({ label: G.name, chosen: G.name === o.genre })), { label: 'none', chosen: !o.genre }],
    ok: (i) => { const G = GENRES[i], name = G ? G.name : null; if (name !== o.genre) { o.genre = name; o.sub = null; } if (G) openSubs(from); else listBack(); },
  };
}
function openSubs(from) {
  const o = S.opts.analyze, G = GENRES.find((x) => x.name === o.genre);
  if (!G) return openGenres(from);
  const ix = G.subs.findIndex((x) => x[0] === o.sub);
  S.view = 'list'; S.list = {
    title: G.name.toUpperCase(), from, cursor: ix < 0 ? G.subs.length : ix, hint: 'the BPM it usually sits at',
    rows: () => [...G.subs.map(([n, bpm]) => ({ label: n, right: bpm + ' BPM', chosen: n === o.sub })), { label: 'any', chosen: !o.sub }],
    ok: (i) => { o.sub = G.subs[i] ? G.subs[i][0] : null; openStyles(from); },
  };
}
function openStyles(from) {
  const o = S.opts.analyze;
  S.view = 'list'; S.list = {
    title: 'STYLES', from, cursor: 0, hint: 'pick as many as fit',
    rows: () => [...STYLES.map((n) => ({ label: n, right: o.styles.includes(n) ? 'ON' : 'OFF', off: !o.styles.includes(n) })), { label: 'done', right: '›' }],
    ok: (i) => { const n = STYLES[i]; if (!n) return listBack(); o.styles = o.styles.includes(n) ? o.styles.filter((x) => x !== n) : STYLES.filter((x) => x === n || o.styles.includes(x)); },
  };
}
// ---------------------------------------------------------------- reading on the screen: the guide, your tutorials, rebuilds, the skill
const books = {};
const LIBRARY = { 'notes/guide.json': (l) => ({ chapters: l.guide, skill: l.skill }), 'audio/tutorials.json': (l) => l.tutorials }; // in the app both come from the engine
let library = null; const readLibrary = () => (library ||= host.library().catch((e) => { library = null; throw e; }));
const book = (url) => books[url] || (books[url] = (host ? readLibrary().then((l) => ({ ok: true, json: () => LIBRARY[url](l) })) : fetch(url)).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((d) => { if (d || !host) books[url] = { d }; else delete books[url]; return d; }));
const withBook = (url, fn) => { const b = books[url]; if (b && 'd' in b) fn(b.d); else book(url).then((d) => { fn(d); refresh(); }); }; // at once when it's loaded, so BACK lands on the list straight away
function openPage(title, body, back, ok = null, okLabel = '') { S.page = { title, body, back, ok, okLabel, head: S.list?.title || 'UTOPIA', scroll: 0, lines: null }; S.view = 'page'; S.list = null; }
function pageBack() { const b = S.page?.back; S.page = null; if (b) b(); else S.view = 'home'; }
function openGuide(cursor = 0) { withBook('notes/guide.json', (g) => {
  const ch = g?.chapters || [];
  S.view = 'list'; S.list = {
    title: 'GUIDE', from: 'home', cursor, hint: 'OK reads it', empty: host ? 'Can’t read the guide: the engine isn’t set up yet.' : 'the guide is missing: run tools/library_json.py',
    rows: () => ch.map((c) => ({ label: c.title, right: c.n })),
    ok: (i) => openPage(ch[i].n + '. ' + ch[i].title, ch[i].body, () => openGuide(i)),
  };
}); }
function openTutorials(cursor = 0) { withBook('audio/tutorials.json', (d) => {
  const all = d || [];
  S.view = 'list'; S.list = {
    title: 'TUTORIALS', from: 'home', cursor, hint: 'OK reads it', empty: 'No tutorials yet. Save them as .md files in ~/Music/utopia.lab/tutorials.',
    rows: () => all.map((t) => ({ label: t.title })),
    ok: (i) => openPage(all[i].title, all[i].body, () => openTutorials(i)),
  };
  if (host && !all.length) { S.list.rows = () => [{ label: 'none yet: show the folder', right: '›' }]; S.list.ok = () => host.openTutorials(); S.list.hint = 'save them there as .md files'; }
}); }
function openRebuilds(cursor = 0) {
  const ready = () => tapes.filter((t) => t.place !== 'bin' && t.song.status === 'ready').sort((a, b) => a.song.id - b.song.id);
  const made = (t) => t.song.rebuilds || t.song.notesData?.rebuilds; // the app reads them off the disk; the demo from its note files
  if (!host) for (const t of ready()) loadNotes(t.song).then(refresh);
  const has = (t) => { const rb = made(t); return rb ? [rb.reaper && 'REAPER', rb.fl && 'FL'].filter(Boolean).join(' · ') : ''; };
  S.view = 'list'; S.list = {
    title: 'REBUILDS', from: 'home', cursor, hint: 'OK says where it is', empty: 'No songs read yet. Press + to add one.',
    rows: () => ready().map((t) => ({ label: t.song.title, right: has(t) || 'none yet', off: !has(t), tint: TINTS[(t.song.id - 1) % 4] })),
    ok: (i) => {
      const t = ready()[i], rb = made(t) || {}, there = t.song.folder || S.saveDir + '/' + t.song.title;
      const body = rb.reaper || rb.fl ? [
        rb.reaper && `REAPER: ${rb.reaper}\nThe real song sits on top, muted, so you can flip between it and the rebuild. Then the stems, one MIDI track per part, and a marker on each section.`,
        rb.fl && `FL Studio: the "${rb.fl}" folder\nOpen "How to rebuild it in FL Studio.txt" in it and follow it step by step. The MIDI and the stems are next to it.`,
        `${rb.reaper && rb.fl ? 'Both are' : 'It’s'} in ${there}`,
      ].filter(Boolean).join('\n\n') : 'No rebuild yet.\n\nSlot the tape and press REAPER or FL on the device to make one.';
      const open = host && (rb.reaper || rb.fl) ? () => host.open(t.song.folder, rb.reaper || rb.fl).then((e) => { if (e) { popup('Can’t open it', rb.reaper ? 'Is REAPER installed? The project is in ' + there : e); refresh(); } }) : null;
      openPage(t.song.title, body, () => openRebuilds(i), open, rb.reaper ? 'OK opens it in REAPER' : 'OK opens the folder');
    },
  };
}
function openSkill() { withBook('notes/guide.json', (g) => {
  const steps = g?.skill || [];
  openPage('Teach Claude', 'This makes utopia-lab-skill.zip in ~/Music/utopia.lab. Add it to Claude once, and Claude can read every breakdown you give it.\n\n' + steps.map((x, i) => `${i + 1}. ${x}`).join('\n') + '\n\n`$ utopia skill`', null,
    host && (() => runCommand('SKILL', 'skill')), 'OK makes it');
}); }
function openExample() {
  const t = tapes.find((o) => /^example.track$/i.test(o.song.title));
  if (t && t.place !== 'bin') quietSelect(t);
  openPage('The example track', (t ? (t.place === 'bin' ? 'It’s in the basket: drag it back out. ' : t.place === 'slot' ? '' : 'It’s the tape lit up on the stack: ') : '') + 'a 30-second beat at 140 BPM in F minor, with an 808, drums, chords and a melody. Every answer is known, so it’s the safest thing to try a feature on.\n\n' + (t ? (t.place === 'slot' ? 'It’s in the slot now.' : 'Drag it onto the device to load it.') : 'It’s made in code, then read like any song.') + '\n\n`$ utopia example`', null,
    !t ? (host ? makeExample : null) : t.song.status === 'ready' && !['slot', 'bin'].includes(t.place) ? () => { S.page = null; S.view = 'home'; loadTape(t); } : null, t ? 'OK slots it in' : 'OK makes it');
}
// LEARN: a lesson per part. Hear it in the song, on its own, then as just the notes the breakdown wrote,
// and compare by ear: where they differ is where to listen harder. Then read how to make it.
const LESSONS = [['808', 'the 808', /808/i], ['chords', 'the chords', /chord/i], ['melody', 'the melody', /melody/i]];
let noteVoices = [];
function stopNotes() { for (const v of noteVoices) try { v.o.stop(); } catch {} noteVoices = []; if (S.learnPlay) S.learnPlay = null; }
function playNotes(d, part, from, bars = 8) { // the part's own notes, on a soft synth, from its first note for a few bars
  const a = audio(), end = from + bars * barLen(d), t0 = a.currentTime + 0.05;
  for (const [st, en, p] of d.parts[part].notes) {
    if (st < from - 0.01 || st >= end) continue;
    const t = t0 + st - from, len = Math.max(0.08, Math.min(en, end) - st), o = a.createOscillator(), f = a.createBiquadFilter(), g = a.createGain();
    o.type = part === '808' ? 'sine' : 'triangle'; o.frequency.value = 440 * Math.pow(2, (p - 69) / 12); f.type = 'lowpass'; f.frequency.value = 2400;
    const peak = (part === '808' ? 0.5 : part === 'chords' ? 0.12 : 0.22) * player.volume;
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(Math.max(0.0002, peak), t + 0.012); g.gain.setValueAtTime(Math.max(0.0002, peak * 0.8), t + len); g.gain.exponentialRampToValueAtTime(0.0001, t + len + 0.12);
    o.connect(f).connect(g).connect(a.destination); o.start(t); o.stop(t + len + 0.15); noteVoices.push({ o });
  }
  const done = noteVoices.at(-1); if (done) done.o.onended = () => { if (S.learnPlay?.how === 'notes') { S.learnPlay = null; refresh(); } };
}
function openLearn(cursor = 0) {
  const t = slottedTape();
  if (!t || t.song.status !== 'ready') { S.view = 'panel'; S.panel = { title: 'utopia learn', text: 'Slot a tape first: its lessons come from that song.', cmd: '', hint: 'BACK home' }; return; }
  const d = t.song.notesData;
  if (d === undefined) { S.view = 'panel'; S.panel = { title: 'utopia learn', text: 'reading the notes…', cmd: '', hint: '' }; const p = S.panel; loadNotes(t.song).then(() => { if (S.view === 'panel' && S.panel === p) { openLearn(cursor); refresh(); } }); return; }
  const parts = d ? LESSONS.filter(([k]) => d.parts[k]?.notes.length) : [];
  S.view = 'list'; S.list = {
    title: 'LEARN', from: 'home', cursor, hint: 'OK opens the lesson', empty: 'This tape has no notes to learn from yet.',
    rows: () => parts.map(([k, name]) => ({ label: name, right: d.parts[k].notes.length + ' notes' })),
    ok: (i) => openLesson(t, d, parts[i], i),
  };
}
function openLesson(t, d, [part, name, match], back) {
  const from = Math.max(0, firstNote(d, part) - 0.3), stem = d.stems?.[part], step = (d.steps || []).find((x) => match.test(x.title)) || (d.steps || []).find((x) => part !== '808' && /chord|melody/i.test(x.title));
  const playing = (how) => S.learnPlay?.part === part && S.learnPlay.how === how;
  const go = (how) => {
    const was = playing(how); stopPlay(); if (was) return;
    if (how === 'notes') { playNotes(d, part, firstNote(d, part)); S.learnPlay = { part, how }; S.playing = null; return; }
    if (startPlay(t, { src: how === 'stem' ? stem : null, at: from, view: null })) S.learnPlay = { part, how };
  };
  const rows = [
    { label: 'in the song', how: 'song' }, stem && { label: part === '808' ? 'on its own' : 'synths alone', how: 'stem' }, { label: 'just the notes', how: 'notes' },
    step && { label: 'how to make it', page: true },
  ].filter(Boolean);
  S.view = 'list'; S.list = {
    title: name.replace('the ', '').toUpperCase(), from: 'learn', back: () => { stopPlay(); openLearn(back); }, cursor: 0, hint: 'hear all three, then compare',
    rows: () => rows.map((r) => ({ label: r.label, right: r.page ? '›' : playing(r.how) ? '■ stop' : '▶' })),
    ok: (i) => { const r = rows[i]; if (r.page) { stopPlay(); openPage(step.title, step.body, () => openLesson(t, d, [part, name, match], back)); } else go(r.how); },
  };
}
function quietSelect(t) { S.selected = t || null; for (const o of tapes) o.outline.visible = o === t; }
function shortMeta(s) {
  if (s.status !== 'ready') return metaOf(s).replace('not read yet', 'waiting');
  const bpm = (s.meta.match(/(\d+) BPM/) || [])[1]; return bpm ? bpm + ' BPM' : '';
}
function openLibrary() {
  const all = () => tapes.filter((t) => t.place !== 'bin').sort((a, b) => a.song.id - b.song.id);
  S.view = 'list'; S.list = {
    title: 'LIBRARY', from: 'home', cursor: Math.max(0, all().findIndex((t) => t.place === 'slot')), hint: 'OK loads it · PLAY hears it', empty: 'no tapes yet · press +',
    rows: () => all().map((t) => ({ label: t.song.title, right: t.place === 'slot' ? 'in slot' : shortMeta(t.song), tint: TINTS[(t.song.id - 1) % 4], chosen: t.place === 'slot', tape: t })),
    move: (r) => quietSelect(r?.tape),
    ok: (i, r) => {
      const t = r.tape;
      if (t.song.status === 'ready') { if (t.place !== 'slot') loadTape(t); listBack(); }
      else if (S.job && S.job.id === t.song.id) { S.list = null; S.view = 'analyzing'; }
      else { S.list = null; S.view = 'home'; startWaiting(t); }
    },
  };
  S.list.move(S.list.rows()[S.list.cursor]);
}

const BODIES = {
  graphite: { albedo: '#2c2d31', side: '#2a2b2f', rough: 0.42, metal: 0.6, sheen: true, ink: '#a5a6ad', well: '#19191c', logo: '#e9e7f0', engrave: '#4d4e54' },
  light: { albedo: '#d3d4d7', side: '#c9cacd', rough: 0.4, metal: 0.55, sheen: true, ink: '#3c3d42', well: '#b2b3b8', logo: '#1e1e22', engrave: '#9c9da2' },
  silver: { albedo: '#cfd2d5', side: '#c6c9cc', rough: 0.32, metal: 1.0, sheen: true, ink: '#2f3135', well: '#9fa2a7', logo: '#1c1d20', engrave: '#8c8f94', brushed: true },
  starlight: { albedo: '#e2d9c8', side: '#d9cfbc', rough: 0.34, metal: 0.92, sheen: true, ink: '#4a4337', well: '#bfb4a0', logo: '#2a251d', engrave: '#a69c89', grain: true }, // the MacBook Air's warm champagne
  'space grey': { albedo: '#606267', side: '#5a5c61', rough: 0.38, metal: 0.9, sheen: true, ink: '#dcdde0', well: '#3c3e42', logo: '#f2f2f4', engrave: '#45474b', grain: true },
  midnight: { albedo: '#2a2346', side: '#251f3f', rough: 0.58, metal: 0.12, ink: '#b9b0dc', well: '#18142b', logo: '#efeaff', engrave: '#4a4170' },
  cherry: { albedo: '#a3262c', side: '#981f26', rough: 0.5, metal: 0.08, ink: '#ffd9d6', well: '#6d1419', logo: '#fff2ef', engrave: '#c4474c' },
  sage: { albedo: '#8fa68e', side: '#879e86', rough: 0.6, metal: 0.04, ink: '#27322a', well: '#6c8270', logo: '#1d261f', engrave: '#a9bda8' },
  cream: { albedo: '#e8dfcc', side: '#ded4bf', rough: 0.6, metal: 0.03, ink: '#4a4135', well: '#c9bea6', logo: '#2b251c', engrave: '#b8ad95' },
  cobalt: { albedo: '#2546a8', side: '#203f9b', rough: 0.36, metal: 0.75, sheen: true, ink: '#d6e0ff', well: '#162c6e', logo: '#f1f4ff', engrave: '#4b68c4', grain: true },
};

// ---------------------------------------------------------------- helpers
const mix = (a, b, t) => { const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); const A = p(a), B = p(b); return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join(''); };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const jit = (id, amp, salt = 0) => ((((id * 37 + salt * 11) % 13) / 12) - 0.5) * 2 * amp;
const easeOut = (t) => 1 - Math.pow(1 - t, 3);
const easeIn = (t) => t * t * t;
// ---------------------------------------------------------------- options: the light colour, stepping values, saving
const toneOf = () => S.tones[LIGHTS[S.light].name] || 0;
let impColour = null, impBodyWas = null; // the imp's colours, while he's on the device, and the body he swapped out
function accentNow() {
  if (impColour) return impColour;
  const L = LIGHTS[S.light], t = toneOf();
  return t < 0 ? mix(L.mid, L.dark[1], -t) : mix(L.mid, L.light[1], t);
}
function optValue(row) {
  const L = LIGHTS[S.light], t = toneOf();
  switch (row.k) {
    case 'body': return S.body;
    case 'light': return L.name;
    case 'tone': return t === 0 ? 'middle' : (t < 0 ? L.dark[0] : L.light[0]) + ' ' + Math.round(Math.abs(t) * 100) + '%';
    case 'glow': return Math.round(S.glow * 100) + '%';
    case 'eggs': return S.eggs;
    case 'saveDir': return S.saveDir;
    case 'terminal': return CLI_ACCENTS[S.accent] || S.accent;
    default: return S[row.k] ? 'ON' : 'OFF';
  }
}
function optStep(row, dir) { // one click of the dial, or OK (dir 0 = OK)
  if (row.go) { if (!dir) row.go(); return; }
  const cycle = (list, v) => list[(list.indexOf(v) + (dir || 1) + list.length) % list.length];
  if (row.k === 'body') { S.body = cycle(Object.keys(BODIES), S.body); impBodyWas = null; drawPlate(); } // your pick beats the imp's
  else if (row.k === 'light') S.light = (S.light + (dir || 1) + LIGHTS.length) % LIGHTS.length;
  else if (row.k === 'tone') { const n = LIGHTS[S.light].name; S.tones[n] = dir ? clamp(Math.round((toneOf() + dir * row.step) * 10) / 10, -1, 1) : 0; }
  else if (row.k === 'glow') S.glow = dir ? clamp(Math.round((S.glow + dir * row.step) * 10) / 10, 0.3, 1.8) : 1;
  else if (row.k === 'eggs') { S.eggs = cycle(EGGS, S.eggs); later(); imp.later(); }
  else S[row.k] = !S[row.k];
  applyAccent(); saveOpts();
}
const optFrac = (row) => row.k === 'tone' ? (toneOf() + 1) / 2 : row.k === 'glow' ? (S.glow - 0.3) / 1.5 : null;
let booted = false; // true once the tapes are in: timers start before that
const SAVED = ['body', 'light', 'tones', 'glow', 'glowDark', 'underglow', 'eggs', 'sounds', 'saveDir', 'askSave', 'musicOn', 'opts'];
function saveOpts() { try { const o = Object.fromEntries(SAVED.map((k) => [k, S[k]])); if (impBodyWas) o.body = impBodyWas; localStorage.setItem('utopia-device', JSON.stringify(o)); } catch {} } // never the imp's body
function loadOpts() {
  try {
    const o = JSON.parse(localStorage.getItem('utopia-device') || '{}');
    for (const k of SAVED) if (k in o && k !== 'opts') S[k] = o[k];
    for (const c of Object.keys(S.opts)) for (const k of Object.keys(S.opts[c])) if (o.opts?.[c] && k in o.opts[c]) S.opts[c][k] = o.opts[c][k]; // only options that still exist
    S.opts.analyze.fresh = false; // 'split again' is for one song, not for ever
    if (!BODIES[S.body]) S.body = 'graphite';
    S.light = clamp(S.light | 0, 0, LIGHTS.length - 1);
  } catch {}
  S.accent = accentNow();
}
function applyAccent() {
  const c = accentNow(); if (c === S.accent) return;
  S.accent = c; outlineMat.color.set(c); tapes.forEach(paintTape);
}
function canvasTex(w, h, srgb = true) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'); const tex = new THREE.CanvasTexture(c);
  if (srgb) tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return { c, g, tex };
}

// ---------------------------------------------------------------- sound (placeholder until real samples arrive)
let ac = null, noiseBuf = null;
// ---------------------------------------------------------------- the home screen's music: the CLI's own (homeloop.py)
// The bells once round, then the pad slowing down, then slow rounds of the pad picked at random (never the same
// twice running), and now and then a far-off screech. It plays on the home menu and fades out the moment you open
// anything else, like the CLI stopping when a command runs; back home the pad fades in again. tools/home_music.py
// copies the engine's sound files into audio/home/.
const homeMusic = (() => {
  const VOL = 0.45, SCREECH_EVERY = [30, 60], MAX = 30 * 60; // afplay's volume in the CLI; its safety net
  let buf = null, loading = null, out = null, srcs = [], last = null, nextAt = 0, nextScreech = 0, since = 0, heard = 0, retry = 0, introDone = false, on = false;
  const rand = (a, b) => a + Math.random() * (b - a);
  const load = () => loading || (loading = (host ? host.homeSounds() : Promise.resolve()).then(() => fetch('audio/home/home.json')).then((r) => (r.ok ? r.json() : null)).then(async (m) => {
    if (!m) return;
    const a = audio(), get = (f) => fetch('audio/home/' + f).then((r) => r.arrayBuffer()).then((b) => a.decodeAudioData(b));
    const [intro, slowing] = await Promise.all([get(m.intro), get(m.slowing)]);
    const b = { intro, slowing, loops: [], screeches: [] };
    for (const [n, f] of Object.entries(m.cli || {})) get(f).then((x) => { files[n] = x; }).catch(() => {});
    Promise.all(m.loops.map(get)).then((l) => { b.loops = l; }).catch(() => {});
    Promise.all(m.screeches.map(get)).then((x) => { b.screeches = x; }).catch(() => {});
    buf = b;
  }).catch(() => { loading = null; retry = performance.now() + 15000; })); // the engine may not be set up yet: try again later
  function play(b, when) {
    const s = audio().createBufferSource(); s.buffer = b; s.connect(out); s.start(when); srcs.push(s);
    s.onended = () => { srcs = srcs.filter((x) => x !== s); };
  }
  function start() {
    const a = audio(), now = a.currentTime; on = true; since = now;
    out = a.createGain(); out.connect(a.destination);
    if (!introDone) { out.gain.value = VOL; introDone = true; play(buf.intro, now + 0.05); last = buf.intro; nextAt = now + 0.05 + buf.intro.duration; }
    else { out.gain.setValueAtTime(0.0001, now); out.gain.exponentialRampToValueAtTime(VOL, now + 3); last = null; nextAt = now + 0.05; } // back home: the pad swells in
    nextScreech = nextAt + rand(...SCREECH_EVERY);
  }
  function stop() {
    on = false; heard += audio().currentTime - since;
    const g = out, old = srcs, now = audio().currentTime; srcs = []; out = null;
    g.gain.cancelScheduledValues(now); g.gain.setValueAtTime(g.gain.value, now); g.gain.linearRampToValueAtTime(0.0001, now + 0.6);
    setTimeout(() => { for (const s of old) try { s.stop(); } catch {} g.disconnect(); }, 700);
  }
  function tick() {
    const big = S.keys || S.mixer || S.overview || S.mixview || S.sounds3d || S.rebuild || S.sampler;
    const want = S.musicOn && S.view === 'home' && !S.playing && !big && !document.hidden && (host || navigator.userActivation?.hasBeenActive !== false) && heard < MAX;
    if (want && !on) { if (buf) start(); else if (performance.now() > retry) load(); }
    else if (!want && on) stop();
    if (!on) return;
    const now = audio().currentTime;
    if (now - since + heard > MAX) return stop();
    if (now >= nextAt - 0.5) { // the next piece, lined up to start right as this one ends
      const pool = last === buf.intro ? [buf.slowing] : buf.loops.length ? buf.loops : [buf.slowing];
      const next = pool.length > 1 ? (pool.filter((x) => x !== last)[Math.floor(Math.random() * (pool.length - 1))]) : pool[0];
      play(next, Math.max(nextAt, now + 0.02)); last = next; nextAt = Math.max(nextAt, now + 0.02) + next.duration;
    }
    if (buf.screeches.length && now >= nextScreech) { play(buf.screeches[Math.floor(Math.random() * buf.screeches.length)], now + 0.05); nextScreech = now + rand(...SCREECH_EVERY); }
  }
  return { tick, load, info: () => ({ on, loaded: !!buf, loops: buf?.loops.length, last: last === buf?.intro ? 'intro' : last === buf?.slowing ? 'slowing' : buf?.loops.indexOf(last), nextAt }) };
})();
function audio() {
  if (!ac) { ac = new (window.AudioContext || window.webkitAudioContext)(); setTimeout(loadFiles); const n = ac.sampleRate * 0.3 | 0; noiseBuf = ac.createBuffer(1, n, ac.sampleRate); const d = noiseBuf.getChannelData(0); for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1; }
  if (ac.state === 'suspended') ac.resume();
  return ac;
}
function thud(level, delay = 0, low = false) {
  if (!S.sounds) return;
  const a = audio(), t = a.currentTime + delay + 0.01;
  const o = a.createOscillator(), og = a.createGain();
  o.frequency.setValueAtTime(low ? 120 : 170, t); o.frequency.exponentialRampToValueAtTime(low ? 48 : 70, t + 0.09);
  og.gain.setValueAtTime(0.0001, t); og.gain.exponentialRampToValueAtTime(0.6 * level, t + 0.004); og.gain.exponentialRampToValueAtTime(0.0001, t + (low ? 0.22 : 0.12));
  o.connect(og).connect(a.destination); o.start(t); o.stop(t + 0.26);
  const n = a.createBufferSource(), f = a.createBiquadFilter(), ng = a.createGain();
  n.buffer = noiseBuf; f.type = 'lowpass'; f.frequency.value = low ? 600 : 1100;
  ng.gain.setValueAtTime(1.0 * level, t); ng.gain.exponentialRampToValueAtTime(0.0001, t + (low ? 0.09 : 0.05));
  n.connect(f).connect(ng).connect(a.destination); n.start(t); n.stop(t + 0.12);
  const c = a.createBufferSource(), cf = a.createBiquadFilter(), cg = a.createGain();
  c.buffer = noiseBuf; cf.type = 'highpass'; cf.frequency.value = 2500;
  cg.gain.setValueAtTime(0.35 * level, t); cg.gain.exponentialRampToValueAtTime(0.0001, t + 0.015);
  c.connect(cf).connect(cg).connect(a.destination); c.start(t); c.stop(t + 0.03);
}
let verb = null;
// your own recordings, if they're there: audio/snap.wav and audio/unsnap.wav (audio/ stays out of git)
const files = {};
function playFile(name) {
  const b = files[name]; if (!b) return false;
  const a = audio(), src = a.createBufferSource(); src.buffer = b; src.connect(a.destination); src.start(); return true;
}
function loadFiles() {
  for (const name of ['snap', 'unsnap']) fetch('audio/' + name + '.wav').then((r) => (r.ok ? r.arrayBuffer() : null)).then((raw) => raw && audio().decodeAudioData(raw)).then((b) => { if (b) files[name] = b; }).catch(() => {});
}
function reverb() { // a small room, made once: half a second of fading noise, a little darker at the top
  if (verb) return verb;
  const a = audio(), sr = a.sampleRate, len = Math.floor(sr * 0.5), ir = a.createBuffer(2, len, sr);
  for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 4) * Math.min(1, i / (sr * 0.004)); }
  const conv = a.createConvolver(), tone = a.createBiquadFilter(), wet = a.createGain();
  conv.buffer = ir; tone.type = 'lowpass'; tone.frequency.value = 7000; wet.gain.value = 0.6;
  conv.connect(tone).connect(wet).connect(a.destination);
  return (verb = conv);
}
function burst(type, freq, level, len, delay = 0, send = 0, q = null) { // a short filtered noise hit; send = how much goes into the reverb
  const a = audio(), t = a.currentTime + delay + 0.005, n = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain();
  n.buffer = noiseBuf; n.playbackRate.value = 0.9 + Math.random() * 0.2; f.type = type; f.frequency.value = freq; f.Q.value = q ?? (type === 'bandpass' ? 1.4 : 0.7);
  g.gain.setValueAtTime(level, t); g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  n.connect(f).connect(g).connect(a.destination); n.start(t); n.stop(t + len + 0.02);
  if (send) { const sg = a.createGain(); sg.gain.value = send; g.connect(sg).connect(reverb()); }
}
const sound = {
  key: () => thud(0.45), big: () => thud(0.9, 0, true),
  load: () => { thud(0.7); thud(1, 0.085, true); },
  snap: () => { // magnets catching: a tight, dry click-clack with a short thunk under it. A recording in audio/snap.wav wins.
    if (!S.sounds || playFile('snap')) return;
    burst('highpass', 6000, 1.2, 0.003, 0, 0.3); // the edges meeting
    burst('bandpass', 3200, 1.7, 0.012, 0.001, 0.35, 1.3); // the snap
    burst('lowpass', 380, 3.0, 0.04, 0.002, 0.25, 2.2); // the thunk
    burst('bandpass', 2200, 0.9, 0.008, 0.024, 0.3, 1.5); // the magnet seating a moment later: the clack
    burst('lowpass', 260, 1.6, 0.03, 0.025, 0.2, 2);
  },
  unsnap: () => { if (!S.sounds || playFile('unsnap')) return; burst('highpass', 3000, 0.7, 0.006, 0, 0.25); burst('bandpass', 1400, 0.6, 0.03, 0.008, 0.2); burst('lowpass', 320, 1.2, 0.035, 0.01, 0.15, 2); },
  tick: () => { if (S.sounds) burst('highpass', 4200, 0.1, 0.004); },
  cli: (name) => { if (S.sounds && !playFile(name)) thud(0.9, 0, true); }, // the CLI's own done, error and tick
};

// ---------------------------------------------------------------- renderer, scene, camera, light
const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0;
app.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color('#141317');
const lightRoom = () => { scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture; };
lightRoom();
// the graphics driver can restart (sleep, a driver update): three.js sends its own things again, but not what was painted on the card
renderer.domElement.addEventListener('webglcontextrestored', () => setTimeout(() => { lightRoom(); makeComposer(); fit(); refresh(); }));
scene.environmentIntensity = 0.5;

const camera = new THREE.PerspectiveCamera(30, 1, 1, 500);
const LOOK = new THREE.Vector3(-5, 0, 2), VIEW_DIR = new THREE.Vector3(0, 0.9, 0.44).normalize();
// two framings: the desk with the device, and close on the keyboard. camBlend glides between them.
const VIEWS = [{ look: LOOK, v: 54, h: 74 }, { look: new THREE.Vector3(7, 0, 1), v: 40, h: 72 }, { look: new THREE.Vector3(7, 0, 9), v: 64, h: 62 }];
let camBlend = 0, camSample = 0; // to the keyboard (or mixer); to the sampler
const KB_VIEW = VIEWS[1];
function frameCamera() {
  const t = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)), [a, b, c] = VIEWS, f = camBlend, s = camSample;
  const look = a.look.clone().lerp(b.look, f).lerp(c.look, s), v = (a.v + (b.v - a.v) * f) * (1 - s) + c.v * s, hz = (a.h + (b.h - a.h) * f) * (1 - s) + c.h * s;
  const dist = Math.max(v / 2 / t, hz / camera.aspect / 2 / t);
  camera.position.copy(look).addScaledVector(VIEW_DIR, dist); camera.lookAt(look); camera.updateProjectionMatrix();
}
function fit() {
  const w = innerWidth, h = innerHeight; renderer.setSize(w, h); camera.aspect = w / h; frameCamera();
  if (composer) { composer.setSize(w, h); bloom.resolution.set(w, h); }
}
addEventListener('resize', fit);
// only things brighter than daylight bloom: the LEDs and the light through lit rubber
let composer = null, bloom = null;
function makeComposer() {
  composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.85, 0.55, 2.6);
  composer.addPass(bloom); composer.addPass(new OutputPass());
}

scene.add(new THREE.HemisphereLight('#d8d4ff', '#1a1820', 0.45));
const sun = new THREE.DirectionalLight('#fff3e4', 2.0);
sun.position.set(-34, 70, 40); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -50, right: 50, top: 40, bottom: -40, near: 10, far: 200 });
sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.02; sun.shadow.radius = 5;
scene.add(sun);
const rim = new THREE.DirectionalLight('#b8b0ff', 0.6); rim.position.set(45, 30, -45); scene.add(rim);

const desk = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ color: '#1e1d22', roughness: 0.94 }));
desk.rotation.x = -Math.PI / 2; desk.receiveShadow = true; scene.add(desk);

// ---------------------------------------------------------------- the device
const DW = 40, DD = 34, DH = 3.6, FOOT = 0.7, TOP = FOOT + DH;
const PW = DW - 0.2, PD = DD - 0.2, PX = 40; // printed top plate, px per unit
const dev = new THREE.Group(); dev.position.set(7, 0, -1); dev.rotation.x = 0.05; scene.add(dev);

const bodyMat = new THREE.MeshPhysicalMaterial({ clearcoat: 0.25, clearcoatRoughness: 0.6 });
const beadTex = (() => { // bead-blast: a fine speckle in the roughness, so metal catches light unevenly like the real thing
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'), im = g.createImageData(256, 256);
  for (let i = 0; i < im.data.length; i += 4) { const v = 215 + Math.random() * 40; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; }
  g.putImageData(im, 0, 0); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(0.5, 0.5); return t;
})();
const body = new THREE.Mesh(made.deviceCase() || slab(DW, DH, DD, 1.4), bodyMat);
body.position.y = FOOT + DH / 2; body.castShadow = true; body.receiveShadow = true; dev.add(body);
const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
for (const [x, z] of [[-16.5, -13.5], [16.5, -13.5], [-16.5, 13.5], [16.5, 13.5]]) {
  const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); f.castShadow = true; dev.add(f);
}

const plate = canvasTex(PW * PX, PD * PX);
const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6 });
const plateMesh = new THREE.Mesh(topPlate(PW, PD, 1.3), plateMat);
plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; dev.add(plateMesh);
const P = (x, z) => [(x + PW / 2) * PX, (z + PD / 2) * PX];

const frontLogo = canvasTex(512, 64);
const frontMesh = new THREE.Mesh(new THREE.PlaneGeometry(8, 1), new THREE.MeshPhysicalMaterial({ map: frontLogo.tex, transparent: true, roughness: 0.5 }));
frontMesh.position.set(0, FOOT + DH / 2, DD / 2 + 0.01); dev.add(frontMesh);
{ // where the sampler snaps on: two magnet pads with pins, on the front edge
  const pad = new THREE.MeshStandardMaterial({ color: '#0c0c0e', roughness: 0.5 }), gold = new THREE.MeshStandardMaterial({ color: '#d6b46c', roughness: 0.3, metalness: 1 });
  for (const x of [-12, 12]) {
    const m = new THREE.Mesh(new RoundedBoxGeometry(5, 0.9, 0.1, 2, 0.04), pad); m.position.set(x, FOOT + DH / 2, DD / 2 + 0.02); dev.add(m);
    for (let i = 0; i < 4; i++) { const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.06, 12), gold); pin.rotation.x = Math.PI / 2; pin.position.set(x - 1.35 + i * 0.9, FOOT + DH / 2, DD / 2 + 0.08); dev.add(pin); }
  }
}

// LCD: an unlit canvas behind a faint glass
const LCD_W = 17, LCD_D = 17, LCD_X = -9.3, LCD_Z = -3.4;
const lcd = canvasTex(840, 840);
const lcdMesh = new THREE.Mesh(new THREE.PlaneGeometry(LCD_W, LCD_D), new THREE.MeshBasicMaterial({ map: lcd.tex, toneMapped: false }));
lcdMesh.rotation.x = -Math.PI / 2; lcdMesh.position.set(LCD_X, TOP + 0.01, LCD_Z); dev.add(lcdMesh);
const glass = new THREE.Mesh(new THREE.PlaneGeometry(LCD_W, LCD_D), new THREE.MeshPhysicalMaterial({ color: '#ffffff', roughness: 0.04, transparent: true, opacity: 0.02, clearcoat: 1 }));
glass.rotation.x = -Math.PI / 2; glass.position.set(LCD_X, TOP + 0.05, LCD_Z); dev.add(glass);

{ // the raised frames that sink the screens, and the tape slot's housing
  const f = made.frames(), t = made.throat();
  if (f) { const m = new THREE.Mesh(f, bodyMat); m.position.y = TOP; m.castShadow = m.receiveShadow = true; dev.add(m); }
  if (t) { const m = new THREE.Mesh(t, new THREE.MeshStandardMaterial({ color: '#030304', roughness: 0.9 })); m.position.y = TOP; dev.add(m); }
}
const led = new THREE.Mesh(new THREE.SphereGeometry(0.28, 20, 12), new THREE.MeshBasicMaterial({ toneMapped: false }));
led.position.set(17.4, TOP + 0.1, -13.4); dev.add(led);

const SLOT = { x: 9.6, z: -13.4, w: 11 };

// the readout column from the mockup: BPM, KEY, LUFS on their own little screen
const RO = { x: 14.4, z: 10.2, w: 6.4, d: 9.0 };
const ro = canvasTex(384, 540);
const roMesh = new THREE.Mesh(new THREE.PlaneGeometry(RO.w, RO.d), new THREE.MeshBasicMaterial({ map: ro.tex, toneMapped: false }));
roMesh.rotation.x = -Math.PI / 2; roMesh.position.set(RO.x, TOP + 0.01, RO.z); dev.add(roMesh);
// the progress ring around +, lit as an analysis runs
const ringMat = new THREE.MeshBasicMaterial({ toneMapped: false, side: THREE.DoubleSide });
const ring = new THREE.Mesh(new THREE.RingGeometry(3.05, 3.35, 96, 1, Math.PI / 2, 0.0001), ringMat);
ring.rotation.x = -Math.PI / 2; ring.position.set(0, TOP + 0.03, 8.6); dev.add(ring);
let ringPct = -1;
function setRing(pct) {
  if (Math.abs(pct - ringPct) < 0.004) return; ringPct = pct;
  ring.geometry.dispose(); ring.geometry = new THREE.RingGeometry(3.05, 3.35, 96, 1, Math.PI / 2, -Math.max(0.0001, pct) * Math.PI * 2);
  ring.visible = pct > 0;
}

// under-glow: an LED strip under the front lip, lighting the desk
const glowMat = new THREE.MeshBasicMaterial({ toneMapped: false });
const strip = new THREE.Mesh(new THREE.BoxGeometry(DW - 5, 0.16, 0.16), glowMat);
strip.position.set(0, FOOT - 0.05, DD / 2 - 0.9); dev.add(strip);
const deskGlow = new THREE.Mesh(new THREE.PlaneGeometry(DW + 16, DD + 12), new THREE.MeshBasicMaterial({ transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.4 }));
deskGlow.rotation.x = -Math.PI / 2; deskGlow.position.set(dev.position.x, 0.04, dev.position.z + 3); deskGlow.renderOrder = 1; scene.add(deskGlow);

// ---------------------------------------------------------------- keys
const KEYS = [
  { id: 'eject', kind: 'dark', x: 2.0, z: -13.4, w: 2.4, d: 1.6, icon: 'eject', label: '' },
  { id: 'tidy', kind: 'dark', x: -3.6, z: -13.4, w: 4.2, d: 1.5, text: 'TIDY', label: '' },
  // the four commands, stacked under the slot
  { id: 'analyze', kind: 'white', x: 9.75, z: -9.9, w: 16.2, d: 2.7, icon: 'analyze', label: 'ANALYZE' },
  { id: 'recipe', kind: 'white', x: 9.75, z: -5.9, w: 16.2, d: 2.7, icon: 'recipe', label: 'RECIPE' },
  { id: 'reaper', kind: 'white', x: 9.75, z: -1.9, w: 16.2, d: 2.7, icon: 'reaper', label: 'REAPER' },
  { id: 'fl', kind: 'white', x: 9.75, z: 2.1, w: 16.2, d: 2.7, icon: 'fl', label: 'FL STUDIO' },
  // bottom left: the arrows, with BACK and OK beside them like B and A
  { id: 'up', kind: 'dark', x: -15.2, z: 7.6, w: 2.6, d: 2.3, icon: 'up', label: '' },
  { id: 'down', kind: 'dark', x: -15.2, z: 10.8, w: 2.6, d: 2.3, icon: 'down', label: '' },
  { id: 'back', kind: 'dark', shape: 'round', x: -10.8, z: 10.4, r: 1.65, text: 'BACK', label: 'HOME' },
  { id: 'ok', kind: 'white', shape: 'round', x: -6.6, z: 8.0, r: 1.65, text: 'OK', label: 'SELECT' },
  // bottom middle
  { id: 'plus', kind: 'plus', x: 0, z: 8.6, r: 2.5, label: '' },
  { id: 'play', kind: 'dark', shape: 'pill', x: -2.7, z: 13.7, w: 3.2, d: 1.1, label: 'PLAY', dot: true },
  { id: 'music', kind: 'dark', shape: 'pill', x: 2.7, z: 13.7, w: 3.2, d: 1.1, label: 'MUSIC', dot: true },
  // bottom right, beside the readouts
  { id: 'art', kind: 'white', x: 7.6, z: 7.4, w: 3.0, d: 1.7, text: 'ART', label: '' },
  { id: 'ask', kind: 'white', x: 7.6, z: 10.6, w: 3.0, d: 1.7, text: 'ASK', label: 'CLAUDE' },
];
const isRound = (k) => k.kind === 'plus' || k.shape === 'round';
const ICONS = {
  analyze: 'M2 10h3M8 5v10M12 2v16M16 7v6M20 3v14M24 6v8M28 9v2M31 10h1', recipe: 'M8 4h14M8 11h14M8 18h10M2.5 4h.5M2.5 11h.5M2.5 18h.5',
  reaper: 'M2 5h22M2 11h22M2 17h22M6 3v4M15 9v4M10 15v4', fl: 'M2 4h8l3 3h11v12H2z', up: 'M2 8l6-6 6 6', down: 'M2 2l6 6 6-6',
  eject: 'M9 2l7 8H2zM2 14h14', play: 'M4 2l10 6-10 6z', music: 'M7 16V3l9-2v13M4.5 13.5a2.5 2.5 0 1 0 .01 0M13.5 11.5a2.5 2.5 0 1 0 .01 0',
};
const ICON_BOX = { analyze: [34, 20], recipe: [24, 22], reaper: [26, 22], fl: [26, 22], up: [16, 10], down: [16, 10], eject: [18, 16], music: [18, 20], play: [16, 16] };
const TALL = new Set(['play', 'music', 'eject', 'tidy']); // the tall ones; every other key sits low and flat
for (const k of KEYS) k.h = TALL.has(k.id) ? 0.95 : 0.55;
const haloTex = (() => { const { g, tex } = canvasTex(128, 128); const r = g.createRadialGradient(64, 64, 10, 64, 64, 64); r.addColorStop(0, 'rgba(255,255,255,.85)'); r.addColorStop(0.55, 'rgba(255,255,255,.35)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); tex.needsUpdate = true; return tex; })();

function keyTop(k) {
  const round = isRound(k), w = round ? k.r * 2 : k.w, d = round ? k.r * 2 : k.d, s = 64;
  const top = canvasTex(Math.round(w * s), Math.round(d * s));
  const g = top.g, W = top.c.width, H = top.c.height;
  const dark = k.kind === 'dark';
  const rg = g.createRadialGradient(W / 2, H * 0.44, 2, W / 2, H / 2, Math.max(W, H) * 0.62);
  if (dark) { rg.addColorStop(0, '#3e3f44'); rg.addColorStop(0.6, '#2d2e32'); rg.addColorStop(1, '#1c1d20'); }
  else { rg.addColorStop(0, '#f5f4f0'); rg.addColorStop(0.6, '#e4e2dc'); rg.addColorStop(1, '#bcb9b1'); }
  g.fillStyle = rg; g.fillRect(0, 0, W, H);
  for (let i = 0; i < W * H / 60; i++) { g.fillStyle = dark ? 'rgba(255,255,255,.035)' : 'rgba(0,0,0,.035)'; g.fillRect(Math.random() * W, Math.random() * H, 1.5, 1.5); } // matte grain
  g.strokeStyle = g.fillStyle = dark ? '#c6c7cc' : '#2a2a2e';
  if (k.icon) {
    const [iw, ih] = ICON_BOX[k.icon], sc = Math.min(W * 0.5 / iw, H * 0.42 / ih, 3.4);
    g.save(); g.translate(W / 2 - iw * sc / 2, H / 2 - ih * sc / 2); g.scale(sc, sc);
    g.lineWidth = 2.2; g.lineCap = 'round'; g.lineJoin = 'round'; g.stroke(new Path2D(ICONS[k.icon])); g.restore();
  } else {
    const plus = k.kind === 'plus', label = plus ? '+' : k.text || '';
    g.font = plus ? '300 150px system-ui, sans-serif' : `600 ${label.length > 2 ? 36 : 50}px Cinzel`; g.textAlign = 'center'; g.textBaseline = 'middle';
    if (!plus) g.letterSpacing = '4px';
    g.fillText(label, W / 2, H / 2 + (plus ? -8 : 2));
  }
  top.tex.needsUpdate = true;
  // emissive map: dim in the middle, bright at the edges (light through silicone)
  const em = canvasTex(128, 128);
  const eg = em.g.createRadialGradient(64, 64, 6, 64, 64, 70); eg.addColorStop(0, '#2a2a2a'); eg.addColorStop(0.55, '#6a6a6a'); eg.addColorStop(1, '#ffffff');
  em.g.fillStyle = eg; em.g.fillRect(0, 0, 128, 128); em.tex.needsUpdate = true;
  if (round) for (const t of [top.tex, em.tex]) { t.center.set(0.5, 0.5); t.rotation = Math.PI / 2; } // a cylinder cap's UVs run sideways
  return { map: top.tex, emissiveMap: em.tex };
}

const keyMeshes = [];
const offLed = new THREE.Color('#141417');
for (const k of KEYS) {
  const round = isRound(k), dark = k.kind === 'dark';
  const tex = keyTop(k);
  const rubber = { roughness: dark ? 0.82 : 0.78, metalness: 0, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color(dark ? '#55565c' : '#ffffff') };
  const topMat = new THREE.MeshPhysicalMaterial({ ...rubber, map: tex.map, emissiveMap: tex.emissiveMap, emissive: '#000000' });
  const sideMat = new THREE.MeshPhysicalMaterial({ ...rubber, color: dark ? '#232428' : '#d8d6d0', emissive: '#000000' });
  let geo, mats, ring;
  if (round) { geo = made.keyCap(k.id, k.h, true) || new THREE.CylinderGeometry(k.r, k.r * 1.04, k.h, 64, 1); mats = [sideMat, topMat, sideMat]; ring = new THREE.CylinderGeometry(k.r + 0.24, k.r + 0.24, 0.12, 64); }
  else {
    geo = made.keyCap(k.id, k.h, false) || new RoundedBoxGeometry(k.w, k.h, k.d, 4, k.shape === 'pill' ? k.d / 2 - 0.02 : Math.min(0.32, k.h / 2 - 0.02)); mats = [sideMat, sideMat, topMat, sideMat, sideMat, sideMat];
    ring = new RoundedBoxGeometry(k.w + 0.48, 0.12, k.d + 0.48, 2, k.shape === 'pill' ? (k.d + 0.48) / 2 - 0.02 : 0.5);
  }
  const mesh = new THREE.Mesh(geo, mats); mesh.position.set(k.x, TOP + k.h / 2, k.z); mesh.castShadow = true; mesh.receiveShadow = true;
  mesh.userData.key = k; dev.add(mesh);
  // an LED strip around the base of every key that can light up, showing in the gap
  const ledMat = new THREE.MeshBasicMaterial({ color: offLed, toneMapped: false });
  const strip = new THREE.Mesh(ring, ledMat); strip.position.set(k.x, TOP + 0.06, k.z); dev.add(strip); k.strip = strip;
  let dot = null;
  if (k.dot) { dot = new THREE.Mesh(new THREE.SphereGeometry(0.2, 16, 10), new THREE.MeshBasicMaterial({ color: offLed, toneMapped: false })); dot.position.set(k.x + (k.x < 0 ? -1 : 1) * (k.w / 2 + 0.75), TOP + 0.08, k.z); dev.add(dot); }
  const hw = (round ? k.r * 2 : k.w) + 3.6, hd = (round ? k.r * 2 : k.d) + (k.label ? 2.2 : 3.6); // shorter, and nudged back, where a label is printed below
  const halo = new THREE.Mesh(new THREE.PlaneGeometry(hw, hd), new THREE.MeshBasicMaterial({ map: haloTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0 }));
  halo.rotation.x = -Math.PI / 2; halo.position.set(k.x, TOP + 0.02, k.z - (k.label ? 0.5 : 0)); dev.add(halo);
  Object.assign(k, { mesh, topMat, sideMat, halo, ledMat, dot, p: 0, v: 0, down: false });
  keyMeshes.push(mesh);
}

function drawPlate() {
  const b = BODIES[S.body], g = plate.g, W = plate.c.width, H = plate.c.height;
  g.fillStyle = b.albedo; g.fillRect(0, 0, W, H);
  if (b.brushed) for (let y = 0; y < H; y += 1) { g.fillStyle = `rgba(${Math.random() < 0.5 ? '255,255,255' : '0,0,0'},${(Math.random() * 0.07).toFixed(3)})`; g.fillRect(0, y, W, 1); }
  if (b.grain) for (let i = 0; i < W * H / 25; i++) { g.fillStyle = `rgba(255,255,255,${(Math.random() * 0.05).toFixed(3)})`; g.fillRect(Math.random() * W, Math.random() * H, 1.4, 1.4); }
  const well = (x, z, w, d, r) => {
    const [px, py] = P(x - w / 2, z - d / 2);
    g.save(); g.fillStyle = b.well; g.beginPath(); g.roundRect(px, py, w * PX, d * PX, r * PX); g.fill();
    g.clip(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 16; g.shadowOffsetY = 6; g.lineWidth = 12; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke(); g.restore();
  };
  well(LCD_X, LCD_Z, LCD_W + 1, LCD_D + 1, 0.7);
  well(RO.x, RO.z, RO.w + 0.8, RO.d + 0.8, 0.6);
  well(0, 8.6, 7.1, 7.1, 3.55);
  for (const k of KEYS) isRound(k) ? well(k.x, k.z, k.r * 2 + 0.7, k.r * 2 + 0.7, k.r + 0.35) : well(k.x, k.z, k.w + 0.6, k.d + 0.6, k.shape === 'pill' ? (k.d + 0.6) / 2 : 0.6);
  // slot: a well with a black slit
  well(SLOT.x, SLOT.z, SLOT.w + 1.6, 2.2, 0.6);
  { const [px, py] = P(SLOT.x - SLOT.w / 2, SLOT.z - 0.28); g.fillStyle = '#030304'; g.beginPath(); g.roundRect(px, py, SLOT.w * PX, 0.56 * PX, 0.28 * PX); g.fill(); }
  // logo and printed labels
  g.fillStyle = b.logo; g.font = 'italic 500 46px "Cormorant Garamond"'; g.textBaseline = 'middle'; g.textAlign = 'left'; g.letterSpacing = '0px';
  g.fillText('utopia.lab', ...P(-17.6, -13.4));
  g.fillStyle = b.ink; g.font = '600 15px Cinzel'; g.letterSpacing = '4px'; g.textAlign = 'center';
  for (const k of KEYS) {
    if (!k.label) continue;
    const zl = k.lz ?? (isRound(k) ? k.z + k.r + 0.85 : k.z + k.d / 2 + 0.85);
    g.fillText(k.label, ...P(k.lx ?? k.x, zl));
  }
  plate.tex.needsUpdate = true;
  // the underside lip shows a small engraved logo
  const fg = frontLogo.g; fg.clearRect(0, 0, 512, 64); fg.font = 'italic 500 40px "Cormorant Garamond"'; fg.textAlign = 'center'; fg.textBaseline = 'middle';
  fg.fillStyle = 'rgba(255,255,255,.12)'; fg.fillText('utopia.lab', 256, 33); fg.fillStyle = b.engrave; fg.fillText('utopia.lab', 256, 31); frontLogo.tex.needsUpdate = true;
  bodyMat.color.set(b.side); bodyMat.roughness = b.rough; bodyMat.metalness = b.metal;
  // anodised metal: fine bead-blast grain, brighter reflections and a thin glossy coat; the painted colours stay satin
  bodyMat.roughnessMap = b.sheen ? beadTex : null; bodyMat.envMapIntensity = b.sheen ? 1.9 : 1;
  bodyMat.clearcoat = b.sheen ? 0.45 : 0.25; bodyMat.clearcoatRoughness = b.sheen ? 0.28 : 0.6; bodyMat.needsUpdate = true;
  copyFinish(plateMat, bodyMat);
  kbd.restyle(); smp.restyle(); mxr.restyle(); ovw.restyle(); mvw.restyle(); snd.restyle(); rcp.restyle();
}

function paintKeys() {
  const accent = new THREE.Color(S.accent), bright = accent.clone().multiplyScalar(14);
  led.material.color.copy(bright); ringMat.color.copy(bright);
  glowMat.color.copy(S.underglow ? bright : offLed); deskGlow.material.color.copy(accent); deskGlow.material.opacity = S.underglow ? 0.3 : 0; if (deskGlow.material.map !== haloTex) { deskGlow.material.map = haloTex; deskGlow.material.needsUpdate = true; }
  const lit = {
    analyze: (S.cmd === 'analyze' && S.view === 'command') || S.view === 'analyzing' || (S.view === 'list' && S.list?.from === 'analyze'), recipe: false,
    reaper: S.cmd === 'reaper' && S.view !== 'home', fl: S.cmd === 'fl' && S.view !== 'home', plus: true,
    ok: ['done', 'command', 'setup', 'options', 'list', 'save'].includes(S.view) || (S.view === 'page' && !!S.page?.ok) || (S.view === 'sample' && !!smp.info().buffer) || (S.view === 'notes' && !!slottedTape()?.song.notesData), music: S.musicOn, play: !!S.playing || smp.playing(), art: !!S.art && S.view === 'home', ask: (S.view === 'page' && S.page?.title === 'Ask Claude') || (S.view === 'run' && S.run?.title === 'ASK CLAUDE'),
  };
  for (const k of KEYS) {
    const on = !!lit[k.id];
    if (k.dot) { k.dot.material.color.copy(on ? bright : offLed); continue; } // PLAY and MUSIC: dark keys with an indicator LED
    const glowDark = k.kind === 'dark' && S.glowDark, white = k.kind !== 'dark';
    const level = (white && on ? 1 : glowDark ? 0.3 : 0) * S.glow;
    k.topMat.emissive.copy(level ? accent : new THREE.Color(0)); k.topMat.emissiveIntensity = 2.4 * level;
    k.sideMat.emissive.copy(level ? accent : new THREE.Color(0)); k.sideMat.emissiveIntensity = 5 * level;
    k.ledMat.color.copy(level ? accent.clone().multiplyScalar(14 * level) : offLed);
    k.halo.material.color.copy(accent); k.halo.material.opacity = 0.45 * level;
  }
}

// ---------------------------------------------------------------- the LCD
const SPRITES = {
  dance: [
    ['...###...', '...###...', '....#....', '..#####..', '.#.###.#.', '.#.###.#.', '...###...', '...#.#...', '...#.#...', '..##.##..'],
    ['.#.###.#.', '.#.###.#.', '..#.#.#..', '...###...', '...###...', '...###...', '...###...', '...#.#...', '..#...#..', '.##...##.'],
    ['..###....', '..###....', '#..#.....', '.#####...', '...###.#.', '...###..#', '...###...', '...#.#...', '..#..#...', '.##..##..'],
    ['....###..', '....###..', '#....#...', '.#.#####.', '...###...', '...###...', '...###...', '...#.#...', '...#..#..', '..##..##.'],
    ['.........', '.........', '...###...', '...###...', '.#..#..#.', '..#####..', '...###...', '..##.##..', '.#.....#.', '##.....##'],
    ['#..###..#', '.#.###.#.', '..#.#.#..', '...###...', '...###...', '...###...', '..#...#..', '.#.....#.', '.........', '.........'],
  ],
  seq: [[0, 0], [1, 0], [0, 0], [1, 0], [2, 0], [3, 0], [2, 0], [3, 0], [4, 1], [5, -3], [4, 1], [5, -3], [1, 0], [0, 0]],
};
function drawReadouts() {
  const g = ro.g, W = ro.c.width, H = ro.c.height, acc = mix(S.accent, '#ffffff', 0.45);
  g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H);
  const job = S.job, slotted = tapes.find((t) => t.place === 'slot');
  const song = job && S.view === 'analyzing' ? tapes.find((t) => t.song.id === job.id)?.song : slotted?.song;
  const live = job && song && song.id === job.id;
  const meta = song?.meta || '', bpm = (meta.match(/(\d+) BPM/) || [])[1], key = (meta.match(/· (\S+) (minor|major)/) || []);
  const keyTxt = key[1] ? key[1] + (key[2] === 'minor' ? 'm' : '') : null;
  const spin = (n) => String(Math.floor(Math.random() * n));
  const rows = [
    ['BPM', live ? spin(200) : bpm || '--', live],
    ['KEY', live ? 'ABCDEFG'[Math.floor(Math.random() * 7)] + (Math.random() < 0.5 ? '♯' : '') : keyTxt || '--', live],
    ['LUFS', live ? '-' + spin(14) + '.' + spin(10) : song?.lufs || '--', live],
  ];
  rows.forEach(([name, val, rolling], i) => {
    const y = i * (H / 3), rh = H / 3;
    if (i) { g.fillStyle = '#25242f'; g.fillRect(24, y, W - 48, 2); }
    g.font = '40px VT323'; g.fillStyle = '#8a86a3'; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; g.fillText(name, 26, y + rh * 0.3);
    g.font = '100px VT323'; g.fillStyle = rolling ? '#5d5a72' : val === '--' ? '#3a3850' : acc; g.textAlign = 'right'; g.fillText(val, W - 26, y + rh * 0.88);
  });
  g.textAlign = 'left'; ro.tex.needsUpdate = true;
  const dialF = S.view === 'options' ? optFrac(OPT_ROWS[S.setCursor]) : null; // on a slider row, the ring shows where the + dial is
  setRing(dialF !== null ? Math.max(0.012, dialF) : job ? job.run.pct() : 0);
}

function drawArt(g, W, H, y0) { // art mode: MUSIC IS ART over drifting lines
  const t = performance.now() / 1000 * (reduceMotion.matches ? 0 : 1);
  for (let k = 0; k < 9; k++) {
    g.beginPath();
    for (let x = 0; x <= W; x += 6) {
      const y = y0 + 60 + k * 64 + Math.sin(x / 70 + t * (0.6 + k * 0.13) + k) * (18 + k * 3) + Math.sin(x / 23 - t * 1.3) * 4;
      x ? g.lineTo(x, y) : g.moveTo(x, y);
    }
    g.strokeStyle = k % 3 === 1 ? S.accent : `rgba(170,166,196,${0.18 + k * 0.03})`; g.lineWidth = k % 3 === 1 ? 3 : 2; g.stroke();
  }
  g.fillStyle = 'rgba(13,14,18,.82)'; g.fillRect(28, H / 2 - 60, W - 56, 120);
  g.font = '84px VT323'; g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.fillText('MUSIC IS ART', W / 2, H / 2 + 26); g.textAlign = 'left';
}

function drawLCD() {
  drawReadouts();
  const g = lcd.g, W = lcd.c.width, H = lcd.c.height;
  const text = '#aaa6c4', hi = '#ffffff', dim = '#8a86a3', acc = mix(S.accent, '#ffffff', 0.45);
  g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H);
  g.textBaseline = 'alphabetic'; g.letterSpacing = '0px';
  const job = S.job, pct = job ? job.run.pct() : 0, pc = Math.round(pct * 100);
  const slotted = tapes.find((t) => t.place === 'slot');
  const heads = { home: 'HOME', command: (S.cmd || '').toUpperCase(), analyzing: 'ANALYSING', done: 'DONE', panel: 'UTOPIA', preview: 'PREVIEW', options: 'OPTIONS', list: S.list?.title, save: 'SAVE', notes: 'NOTES', sample: 'SAMPLE', page: S.page?.head, run: S.run?.title, setup: 'SETUP' };
  const L = 28, R = W - 28, MW = R - L;
  const wrap = (str, x, y, lh, max = MW) => { // word-wrap, returns the y after the last line
    let line = '';
    for (const w of String(str).split(' ')) {
      if (line && g.measureText(line + ' ' + w).width > max) { g.fillText(line, x, y); y += lh; line = w; } else line = line ? line + ' ' + w : w;
    }
    if (line) { g.fillText(line, x, y); y += lh; }
    return y;
  };
  const fitText = (str, max) => { str = String(str); if (g.measureText(str).width <= max) return str; while (str && g.measureText(str + '…').width > max) str = str.slice(0, -1); return str + '…'; };
  // a scrolling list: ▸ on the chosen row, values on the right, a tape glyph for library rows
  const drawRows = (rows, cursor, y0, lh, size, vis) => {
    const n = rows.length, start = clamp(cursor - Math.floor(vis / 2), 0, Math.max(0, n - vis));
    g.font = size + 'px VT323';
    for (let j = 0; j < Math.min(vis, n); j++) {
      const i = start + j, r = rows[i], y = y0 + j * lh, on = i === cursor;
      g.fillStyle = hi; if (on) g.fillText('▸', L, y);
      let x = L + size * 0.85;
      if (r.tint) {
        const h = size * 0.5, w = h * 1.55, ty = y - h - size * 0.08;
        g.fillStyle = '#1d1d21'; g.beginPath(); g.roundRect(x, ty, w, h, 4); g.fill();
        g.fillStyle = r.tint; g.fillRect(x + 3, ty + 3, w - 6, h * 0.42);
        g.fillStyle = '#d6d0c2'; for (const cx of [0.33, 0.67]) { g.beginPath(); g.arc(x + w * cx, ty + h * 0.72, h * 0.13, 0, 7); g.fill(); }
        x += w + 14;
      }
      let rw = 0;
      if (r.right) { g.textAlign = 'right'; g.fillStyle = r.off ? dim : on ? hi : acc; g.fillText(r.right, R - 8, y); rw = g.measureText(r.right).width + 24; g.textAlign = 'left'; }
      g.fillStyle = on ? hi : r.chosen ? acc : text; g.fillText(fitText(r.label, R - 8 - rw - x), x, y);
    }
    if (n > vis) { // scrollbar
      const top = y0 - lh * 0.75, th = vis * lh;
      g.fillStyle = '#1c1b25'; g.fillRect(W - 14, top, 4, th);
      g.fillStyle = dim; g.fillRect(W - 14, top + th * start / n, 4, th * vis / n);
    }
  };
  const equalizer = () => { // it's working
    const f = reduceMotion.matches ? 3 : S.beat, cols = 20, cw = MW / cols;
    for (let c = 0; c < cols; c++) {
      const h = clamp(Math.round(5 + 3 * Math.sin(f * 0.55 + c * 0.8) + 1.8 * Math.sin(f * 0.21 + c * 2.3)), 1, 10);
      for (let r = 0; r < 10; r++) { g.fillStyle = r < h ? (r === h - 1 ? '#f3efff' : S.accent) : '#1c1b25'; g.fillRect(L + c * cw, 316 - r * 18 - 14, cw - 6, 14); }
    }
  };
  const right = [];
  if (job && S.view !== 'analyzing') right.push('reading ' + pc + '%');
  if (S.setup?.running && S.view !== 'setup') right.push('setting up ' + Math.floor(S.setup.pct * 100) + '%');
  if (S.musicOn) right.push('♪');
  g.font = '50px VT323'; g.textAlign = 'left'; g.fillStyle = acc; g.fillText(heads[S.view] || 'HOME', L, 52);
  g.textAlign = 'right'; g.fillStyle = dim; g.fillText(right.join(' · '), R, 48); g.textAlign = 'left';
  const tape = slotted ? slotted.song.title + (slotted.song.meta.includes('BPM') ? ' · ' + slotted.song.meta : '') : 'no tape';
  g.font = '40px VT323'; g.fillStyle = dim;
  g.fillText(fitText(S.playing && S.view !== 'preview' ? '▶ ' + S.playing.song.title : tape, MW), L, 96);
  g.fillStyle = '#25242f'; g.fillRect(L, 114, MW, 2);
  if (S.art && S.view === 'home') {
    drawArt(g, W, H, 104);
  } else if (S.view === 'preview' && S.playing) {
    const t = S.playing.song, fmt = (x) => isFinite(x) ? Math.floor(x / 60) + ':' + String(Math.floor(x % 60)).padStart(2, '0') : '-:--';
    g.font = '56px VT323'; g.fillStyle = hi; const y = wrap('▶ ' + t.title, L, 170, 56);
    g.font = '40px VT323'; g.fillStyle = dim; g.fillText(fmt(player.currentTime) + ' / ' + fmt(player.duration), L, y + 4);
    if (analyser) analyser.getByteFrequencyData(levels);
    const cols = 20, cw = MW / cols, rows = 14;
    for (let c = 0; c < cols; c++) {
      const v = levels[Math.floor(c * levels.length / cols)] / 255, h = Math.max(1, Math.round(v * rows));
      for (let r = 0; r < rows; r++) { g.fillStyle = r < h ? (r === h - 1 ? '#f3efff' : S.accent) : '#1c1b25'; g.fillRect(L + c * cw, 690 - r * 26 - 20, cw - 6, 20); }
    }
    g.font = '30px VT323'; g.fillStyle = dim; g.fillText('PLAY stops', L, H - 62); g.fillText('drag the tape onto the device to load it', L, H - 26);
  } else if (S.view === 'home') {
    MENU.forEach(([name], i) => {
      const y = 160 + i * 35, on = i === S.cursor;
      g.font = '48px VT323'; g.fillStyle = on ? hi : text; g.fillText((on ? '▸ ' : '  ') + name, L, y);
    });
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2);
    g.font = '46px VT323'; g.fillStyle = dim; wrap(MENU[S.cursor][1], L, H - 60, 44);
  } else if (S.view === 'options') {
    const L0 = LIGHTS[S.light], bx = L + 190, bw = 230;
    OPT_ROWS.forEach((row, i) => {
      const y = 168 + i * 53, on = i === S.setCursor, val = optValue(row);
      g.font = '48px VT323'; g.fillStyle = on ? hi : text; const lx = (on ? '▸ ' : '  ') + row.label; g.fillText(lx, L, y);
      g.textAlign = 'right'; g.fillStyle = val === 'OFF' ? dim : on ? hi : acc; g.fillText(fitText(val, MW - g.measureText(lx).width - 30), R, y); g.textAlign = 'left';
      if (row.k === 'light') { const vw = g.measureText(val).width; g.fillStyle = S.accent; g.beginPath(); g.roundRect(R - vw - 46, y - 32, 30, 30, 6); g.fill(); }
      if (row.range) { // a little slider: tone shows its colours, glow fills up
        const by = y - 22, f = optFrac(row);
        if (row.k === 'tone') { const gr = g.createLinearGradient(bx, 0, bx + bw, 0); gr.addColorStop(0, L0.dark[1]); gr.addColorStop(0.5, L0.mid); gr.addColorStop(1, L0.light[1]); g.fillStyle = gr; }
        else g.fillStyle = '#23222d';
        g.beginPath(); g.roundRect(bx, by, bw, 12, 6); g.fill();
        if (row.k === 'glow') { g.fillStyle = S.accent; g.beginPath(); g.roundRect(bx, by, Math.max(12, bw * f), 12, 6); g.fill(); }
        g.fillStyle = on ? '#ffffff' : '#c9c5dc'; g.fillRect(bx + bw * f - 3, by - 7, 6, 26);
      }
    });
    const row = OPT_ROWS[S.setCursor];
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2);
    g.font = '46px VT323'; g.fillStyle = dim;
    g.fillText(row.k === 'tone' ? 'turn +  ' + L0.dark[0] + ' ◂ ▸ ' + L0.light[0] : row.help, L, H - 66);
    g.font = '22px Menlo, Consolas, monospace'; g.fillStyle = acc;
    g.fillText(row.k === 'light' || row.k === 'tone' ? '$ utopia accent ' + (CLI_ACCENTS[S.accent] || S.accent) : '', L, H - 24);
  } else if (S.view === 'command' && OPTIONS[S.cmd]) {
    drawRows(OPTIONS[S.cmd].map((o) => { const v = cmdValue(o); return { label: o.label, right: v, off: v === 'OFF' }; }), S.optCursor, 182, 58, 50, 8);
    g.fillStyle = '#25242f'; g.fillRect(L, H - 168, MW, 2);
    g.font = '21px Menlo, Consolas, monospace'; g.fillStyle = acc; wrap(cmdLine(), L, H - 132, 28);
    g.font = '34px VT323'; g.fillStyle = dim; g.fillText('▲▼ move · OK select · BACK home', L, H - 22);
  } else if (S.view === 'notes') {
    const t = slottedTape(), d = t?.song.notesData;
    let x = L; g.font = '36px VT323';
    for (const [k, label] of PARTS) { // the part chips
      const w = g.measureText(label).width + 30, on = k === S.part;
      g.beginPath(); g.roundRect(x, 132, w, 46, 8);
      if (on) { g.fillStyle = S.accent; g.fill(); g.fillStyle = '#120a26'; } else { g.strokeStyle = '#3a3850'; g.lineWidth = 2; g.stroke(); g.fillStyle = text; }
      g.fillText(label, x + 15, 166); x += w + 12;
    }
    if (!t || d === null) { g.font = '46px VT323'; g.fillStyle = dim; wrap(t ? 'No notes for this tape yet: analyze it first.' : 'Slot a tape first.', L, 260, 48); }
    else if (!d) { g.font = '46px VT323'; g.fillStyle = dim; g.fillText('reading the notes…', L, 260); }
    else {
      const now = S.playing === t ? player.currentTime : null, bars = 4, secs = bars * 240 / d.bpm;
      const base = barStart(d, firstNote(d, S.part)), t0 = now != null && now > base ? base + Math.floor((now - base) / secs) * secs : base; // turns a page every 4 bars
      drawRoll(g, { x: L, y: 196, w: MW, h: 450 }, d, S.part, { t0, secs, now, numbers: 30, acc: S.accent, accHi: acc });
      const on = sounding(d.parts[S.part]?.notes || [], now ?? firstNote(d, S.part)).map((n) => noteName(n[2], usesFlats(t.song.meta)));
      g.font = '42px VT323'; g.fillStyle = text; g.fillText('bar ' + Math.max(1, barOf(d, now ?? firstNote(d, S.part))) + (on.length ? '  ' + [...new Set(on)].join(' ') : ''), L, 700);
    }
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2);
    g.font = '46px VT323'; g.fillStyle = dim; g.fillText(d ? 'OK opens it big · ▲▼ part' : '▲▼ part · BACK home', L, H - 60);
  } else if (S.view === 'sample') {
    const info = smp.info(), t = slottedTape();
    if (!t || !info.buffer) { g.font = '46px VT323'; g.fillStyle = dim; wrap(!t ? 'Slot a tape: drag one onto the device.' : info.loading || 'reading the tape…', L, 200, 48); }
    else {
      g.font = '56px VT323'; g.fillStyle = hi; g.fillText({ 808: '808 stem', synths: 'synths stem', full: 'full song' }[info.source], L, 176);
      const cols = Math.floor(MW / 6), ov = smp.overview(cols), top = 214, h = 230, mid = top + h / 2;
      const a = info.start / info.seconds, b = (info.start + info.length) / info.seconds;
      for (let c = 0; c < cols; c++) { const hh = Math.max(2, Math.pow(ov[c], 0.7) * h * 0.9); g.fillStyle = (c + 1) / cols > a && c / cols < b ? S.accent : '#4a4953'; g.fillRect(L + c * 6, mid - hh / 2, 4, hh); }
      const x0 = L + a * MW, x1 = Math.max(x0 + 4, L + b * MW); g.strokeStyle = '#ffffff'; g.lineWidth = 3; g.strokeRect(x0 - 4, top - 8, x1 - x0 + 8, h + 16);
      g.fillStyle = acc; for (const hit of info.hits) { g.beginPath(); g.arc(L + (hit.start / info.seconds) * MW, top + h + 22, 5, 0, 7); g.fill(); }
      g.font = '30px VT323'; g.fillStyle = dim; g.fillText('0:00', L, top + h + 60); g.textAlign = 'right'; g.fillText(clock(info.seconds, 0), R, top + h + 60); g.textAlign = 'left';
      if (info.saved && performance.now() < info.saved.until) { g.font = '42px VT323'; g.fillStyle = acc; const y = wrap('saved ' + info.saved.file, L, 520, 44); g.fillStyle = dim; wrap('in ' + S.saveDir + '/' + info.saved.folder, L, y, 44); }
      else { g.font = '40px VT323'; g.fillStyle = dim; g.fillText('pull the sampler off to go home', L, 590); }
    }
    g.fillStyle = '#25242f'; g.fillRect(L, H - 168, MW, 2);
    const cmd = smp.command(); g.font = '21px Menlo, Consolas, monospace'; g.fillStyle = acc; wrap(cmd ? cmd + (outFlag(t?.song.title) ? ' ' + outFlag(t.song.title) : '') : '$ utopia sample TRACK', L, H - 132, 28);
    g.font = '34px VT323'; g.fillStyle = dim; g.fillText('◂▸ move · ▲▼ length · OK keep · BACK home', L, H - 22);
  } else if (S.view === 'save' && S.saveFor) {
    g.font = '46px VT323'; g.fillStyle = text; g.fillText('This will be saved to', L, 186);
    g.font = '54px VT323'; g.fillStyle = acc; wrap(S.saveFor.where || S.saveDir + '/' + S.saveFor.name, L, 246, 54);
    drawRows(saveRows().map((label) => { const last = label.startsWith('don'); return { label, right: !last ? '›' : S.askSave ? 'OFF' : 'ON', off: last && S.askSave }; }), S.saveCursor, 470, 62, 52, 3);
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2);
    g.font = '46px VT323'; g.fillStyle = dim; g.fillText(S.saveCursor === saveRows().length - 1 ? 'turn it back on in options' : 'BACK cancels', L, H - 60);
  } else if (S.view === 'list' && S.list) {
    const rows = S.list.rows(); S.list.cursor = clamp(S.list.cursor, 0, Math.max(0, rows.length - 1));
    if (rows.length) drawRows(rows, S.list.cursor, 180, 62, 52, 9);
    else { g.font = '46px VT323'; g.fillStyle = dim; wrap(S.list.empty || '', L, 200, 48); }
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2);
    g.font = '46px VT323'; g.fillStyle = dim; g.fillText(S.list.hint || '', L, H - 60);
  } else if (S.view === 'page' && S.page) {
    const P = S.page;
    g.font = '56px VT323'; g.fillStyle = hi; const top = wrap(P.title, L, 196, 54) + 6;
    if (!P.lines || P.top !== top) { // wrapped once: bullets indent, `commands` in the accent colour
      g.font = '40px VT323'; P.lines = []; P.top = top;
      for (const raw of P.body.split('\n')) {
        let t = raw.trim().replace(/^[-*] /, '• ').replace(/^#+ /, ''); const cmd = /^`[^`]+`$/.test(t); t = t.replace(/`/g, '');
        if (!t) { P.lines.push({ t: '', gap: true }); continue; }
        const ind = /^(• |\d+\. )/.test(t) ? 26 : 0; let line = '', first = true;
        for (const w of t.split(' ')) {
          if (line && g.measureText(line + ' ' + w).width > MW - (first ? 0 : ind)) { P.lines.push({ t: line, x: first ? 0 : ind, cmd }); line = w; first = false; } else line = line ? line + ' ' + w : w;
        }
        P.lines.push({ t: line, x: first ? 0 : ind, cmd, head: /^#/.test(raw.trim()) });
      }
      while (P.lines.at(-1)?.gap) P.lines.pop();
    }
    const lh = 42, vis = Math.floor((H - 130 - top) / lh), max = Math.max(0, P.lines.length - vis); P.scroll = clamp(P.scroll, 0, max);
    g.font = '40px VT323';
    P.lines.slice(P.scroll, P.scroll + vis).forEach((l, i) => { g.fillStyle = l.cmd ? acc : l.head ? hi : text; g.fillText(l.t, L + (l.x || 0), top + 20 + i * lh); });
    if (max) { const tr = vis * lh, bar = Math.max(30, tr * vis / P.lines.length); g.fillStyle = '#25242f'; g.fillRect(R - 6, top - 10, 6, tr); g.fillStyle = S.accent; g.fillRect(R - 6, top - 10 + (tr - bar) * P.scroll / max, 6, bar); }
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2);
    g.font = '46px VT323'; g.fillStyle = dim; g.fillText(fitText([P.ok && P.okLabel, max && '▲▼ scroll', !P.ok && 'BACK'].filter(Boolean).join(' · '), MW), L, H - 60);
  } else if (S.view === 'analyzing' && job) {
    const stepIx = job.run.step, step = STEPS[stepIx], left = job.run.left();
    equalizer();
    const song = tapes.find((t) => t.song.id === job.id)?.song;
    g.font = '54px VT323'; g.fillStyle = hi; let y = wrap(song ? song.title : '', L, 376, 52);
    g.font = '38px VT323'; g.fillStyle = acc; y = wrap(job.run.note || step.lines[Math.floor(S.beat / 16) % step.lines.length], L, y, 38);
    g.fillStyle = '#23222d'; g.beginPath(); g.roundRect(L, y, MW, 12, 6); g.fill();
    g.fillStyle = S.accent; g.beginPath(); g.roundRect(L, y, Math.max(12, MW * pct), 12, 6); g.fill();
    g.font = '32px VT323'; g.fillStyle = dim; g.fillText(pc + '%' + (left ? ' · about ' + left + ' min left' : ''), L, y + 52);
    let x = L, cy = y + 78;
    g.font = '28px VT323';
    STEPS.forEach((st, i) => {
      const w = g.measureText(st.name).width + 22, done = i < stepIx, now = i === stepIx;
      if (x + w > R) { x = L; cy += 44; }
      g.beginPath(); g.roundRect(x, cy, w, 34, 6);
      if (done) { g.fillStyle = S.accent; g.fill(); g.fillStyle = '#120a26'; }
      else { g.strokeStyle = now && (S.beat % 4 < 2 || reduceMotion.matches) ? S.accent : '#3a3850'; g.lineWidth = 2; g.stroke(); g.fillStyle = now ? hi : dim; }
      g.fillText(st.name, x + 11, cy + 26); x += w + 10;
    });
    g.font = '18px Menlo, Consolas, monospace'; g.fillStyle = dim;
    g.fillText(fitText('$ utopia analyze "' + (song ? song.title : '') + '" ' + (song?.flags || ''), MW), L, H - 50); g.fillText(fitText('› ' + (job.run.last || 'starting the engine'), MW), L, H - 24);
  } else if (S.view === 'setup' && S.setup) { // the first start: the engine and its models come down
    const u = S.setup, first = u.kind !== 'update';
    if (u.running) equalizer();
    g.font = '58px VT323'; g.fillStyle = hi; let y = wrap(u.running ? 'Setting up' : u.why ? 'Not finished yet' : first ? 'One thing first' : 'New parts to fetch', L, u.running ? 376 : 200, 56);
    g.font = '42px VT323'; g.fillStyle = text;
    if (u.running) {
      y = wrap('Getting ' + u.step + '.', L, y, 44); g.fillStyle = '#23222d'; g.beginPath(); g.roundRect(L, y, MW, 12, 6); g.fill(); g.fillStyle = S.accent; g.beginPath(); g.roundRect(L, y, Math.max(12, MW * u.pct), 12, 6); g.fill();
      g.font = '32px VT323'; g.fillStyle = dim; g.fillText(Math.floor(u.pct * 100) + '%', L, y + 52); g.font = '40px VT323'; g.fillStyle = text; wrap('Look around while it works. Your songs can go on the pile already.', L, y + 116, 42);
    } else wrap(u.why || (first ? 'utopia.lab needs its engine: the part that listens to songs. It downloads once, about 2.5 GB, and then works without the internet.' : 'This version of the app needs some new parts. They download once.'), L, y + 12, 44);
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2); g.font = '46px VT323'; g.fillStyle = dim; g.fillText(u.running ? 'OK stops · BACK home' : (u.why ? 'OK tries again' : 'OK gets it') + ' · BACK home', L, H - 60);
  } else if (S.view === 'run' && S.run) { // what a command prints, as it prints it
    const u = S.run; g.font = '24px Menlo, Consolas, monospace'; g.fillStyle = acc; let y = wrap(u.cmd, L, 170, 32) + 14;
    g.font = '38px VT323'; const room = Math.floor((H - 130 - y) / 40), out = [];
    for (const l of u.lines) { let line = ''; for (const w of l.split(' ')) { if (line && g.measureText(line + ' ' + w).width > MW) { out.push(line); line = w; } else line = line ? line + ' ' + w : w; } out.push(fitText(line, MW)); }
    g.fillStyle = text; for (const l of out.slice(-room)) { g.fillText(l, L, y + 20); y += 40; }
    if (u.running) { g.fillStyle = S.accent; const n = 3 + S.beat % 3; g.fillText('■'.repeat(n), L, y + 20); }
    g.fillStyle = '#25242f'; g.fillRect(L, H - 112, MW, 2); g.font = '46px VT323'; g.fillStyle = dim;
    g.fillText(u.running ? 'working…' : u.ok ? fitText(u.hint || 'done · BACK home', MW) : 'that didn’t work · BACK', L, H - 60);
  } else {
    let p = S.panel || { title: '', text: '', cmd: '', hint: '' };
    if (S.view === 'done') { const d = tapes.find((t) => t.song.id === S.doneId)?.song; const w = tapes.filter((t) => t.song.status === 'waiting').length; p = { title: (d ? d.title : '') + ' is ready', text: [d ? d.meta : '', w ? w + (w === 1 ? ' tape waits' : ' tapes wait') + ' on the pile.' : ''].filter(Boolean).join('. '), cmd: '', hint: 'OK slots it in' }; }
    if (S.view === 'analyzing' && !job) p = { title: 'Nothing analysing', text: 'Press + or drop a song on the window.', cmd: '', hint: '' };
    g.font = '62px VT323'; g.fillStyle = hi; let y = wrap(p.title, L, 200, 60);
    g.font = '42px VT323'; g.fillStyle = text; y = wrap(p.text, L, y + 16, 44);
    g.font = '22px Menlo, Consolas, monospace'; g.fillStyle = acc; wrap(p.cmd, L, y + 20, 30);
    g.font = '34px VT323'; g.fillStyle = dim; g.fillText(p.hint, L, H - 26);
  }
  if (S.popup && performance.now() < S.popup.until) {
    const x = L + 10, w = MW - 20; g.font = '40px VT323';
    const lines = []; let line = '';
    for (const word of S.popup.text.split(' ')) { if (line && g.measureText(line + ' ' + word).width > w - 48) { lines.push(line); line = word; } else line = line ? line + ' ' + word : word; }
    if (line) lines.push(line);
    const h = 104 + lines.length * 40, y = H - 150 - h;
    g.fillStyle = 'rgba(13,14,18,.94)'; g.beginPath(); g.roundRect(x, y, w, h, 14); g.fill();
    g.strokeStyle = S.accent; g.lineWidth = 3; g.stroke();
    g.font = '52px VT323'; g.fillStyle = hi; g.fillText(S.popup.title, x + 24, y + 58);
    g.font = '40px VT323'; g.fillStyle = text; lines.forEach((l, i) => g.fillText(l, x + 24, y + 104 + i * 40));
  } else if (S.popup) S.popup = null;
  if (S.dancer) {
    const st = SPRITES.seq[clamp(S.beat - S.dancer.start, 0, SPRITES.seq.length - 1)];
    const pose = SPRITES.dance[reduceMotion.matches ? 0 : st[0]], px = 9, ox = S.dancer.x, oy = H - 112 - (reduceMotion.matches ? 0 : st[1]) * px;
    for (const pass of [0, 1]) pose.forEach((row, y) => [...row].forEach((ch, x) => {
      if (ch !== '#') return;
      g.fillStyle = pass ? '#050507' : 'rgba(225,215,255,.75)';
      const e = pass ? 0 : 2; g.fillRect(ox + x * px - e, oy + y * px - e, px + e * 2, px + e * 2);
    }));
  }
  lcd.tex.needsUpdate = true;
}

// ---------------------------------------------------------------- tapes
const TW = 10, TT = 1.0, TH = 6.4, LIFT = 8;
const TINTS = ['#efe9dc', '#e4dff2', '#dfe5e8', '#f0e3cf'];
const tapeGeo = new RoundedBoxGeometry(TW, TT, TH, 3, 0.2);
const cassette = made.cassette(); // the Blender tape, with a paper label and a strip on its spine; or a box with both painted on
const shellMat = new THREE.MeshPhysicalMaterial({ color: '#1d1d21', roughness: 0.45, clearcoat: 0.4 });
const labelGeo = new THREE.PlaneGeometry(TW, TH), stripGeo = new THREE.PlaneGeometry(TW, TT);
const tapes = [];
const outlineMat = new THREE.MeshBasicMaterial({ color: '#8b5cff', side: THREE.BackSide, toneMapped: false });
function metaOf(song) {
  const pc = S.job ? Math.round(S.job.run.pct() * 100) : 0;
  return song.status === 'analyzing' ? 'reading ' + pc + '%' : song.status === 'waiting' ? 'not read yet' : song.meta;
}
function paintTape(t) {
  const s = t.song, tint = TINTS[(s.id - 1) % 4], meta = metaOf(s); let size;
  // face: shell, crooked paper label, window with reels
  let g = t.face.g, W = t.face.c.width, H = t.face.c.height;
  if (cassette) g.clearRect(0, 0, W, H);
  else {
  g.fillStyle = '#1d1d21'; g.fillRect(0, 0, W, H);
  g.fillStyle = 'rgba(255,255,255,.05)'; g.fillRect(0, 0, W, 6);
  for (const [x, y] of [[22, 22], [W - 22, 22], [22, H - 22], [W - 22, H - 22]]) { g.fillStyle = '#0b0b0d'; g.beginPath(); g.arc(x, y, 7, 0, 7); g.fill(); }
  }
  g.save(); g.translate(W / 2, 128); g.rotate(jit(s.id, 0.03, 4));
  g.fillStyle = tint; g.shadowColor = 'rgba(0,0,0,.4)'; g.shadowBlur = 4; g.fillRect(-280, -96, 560, 200); g.shadowBlur = 0;
  g.strokeStyle = 'rgba(0,0,0,.12)'; g.lineWidth = 2; for (let i = 0; i < 3; i++) { g.beginPath(); g.moveTo(-250, 10 + i * 30); g.lineTo(250, 10 + i * 30); g.stroke(); }
  g.fillStyle = '#25242a'; g.textAlign = 'left'; g.textBaseline = 'alphabetic';
  for (size = 76; size > 30; size -= 4) { g.font = `600 ${size}px Caveat`; if (g.measureText(s.title).width < 500) break; } // a long name is written smaller
  g.fillText(s.title, -250 + jit(s.id, 12, 6), -10, 510);
  g.font = '22px Menlo, Consolas, monospace'; g.fillStyle = '#4a4950'; g.fillText(meta, -248, 62, 500);
  if (s.status === 'analyzing') { g.fillStyle = S.accent; g.fillRect(-280, 98, 560 * (parseInt(meta.replace(/\D/g, ''), 10) || 0) / 100, 6); }
  g.restore();
  if (!cassette) { g.fillStyle = '#0c0c0f'; g.beginPath(); g.roundRect(170, 262, 300, 100, 50); g.fill(); }
  for (const x of cassette ? [] : [235, 405]) { g.strokeStyle = '#d6d0c2'; g.lineWidth = 7; g.setLineDash([6, 6]); g.beginPath(); g.arc(x, 312, 26, 0, 7); g.stroke(); g.setLineDash([]); g.fillStyle = '#5b3a24'; g.beginPath(); g.arc(x, 312, 16, 0, 7); g.fill(); }
  t.face.tex.needsUpdate = true;
  // spine: dark plastic, a strip of paper stuck on crooked
  g = t.spine.g; W = t.spine.c.width; H = t.spine.c.height;
  if (cassette) g.clearRect(0, 0, W, H); else { g.fillStyle = '#18181c'; g.fillRect(0, 0, W, H); }
  g.save(); g.translate(W / 2 + jit(s.id, 30, 3), H / 2); g.rotate(jit(s.id, 0.04, 5));
  g.fillStyle = tint; g.fillRect(-230, -20, 460, 40); g.fillStyle = '#25242a'; g.font = '600 40px Caveat'; g.textAlign = 'left'; g.textBaseline = 'middle';
  g.fillText(s.title, -214, 2, s.status === 'ready' ? 425 : 300); g.font = '15px Menlo, Consolas, monospace'; g.fillStyle = '#4a4950'; g.textAlign = 'right'; g.fillText(s.status === 'ready' ? '' : meta, 216, 4);
  g.restore(); t.spine.tex.needsUpdate = true;
}
function makeTape(song, place, pose) {
  const face = canvasTex(640, 410), spine = canvasTex(640, 64);
  spine.tex.center.set(0.5, 0.5); spine.tex.rotation = Math.PI; // the spine faces up, so its label reads the right way round
  const faceMat = new THREE.MeshPhysicalMaterial({ map: face.tex, roughness: 0.55, clearcoat: 0.3 });
  const spineMat = new THREE.MeshPhysicalMaterial({ map: spine.tex, roughness: 0.6 });
  const mesh = cassette ? new THREE.Mesh(cassette.geo, cassette.materials) : new THREE.Mesh(tapeGeo, [shellMat, shellMat, faceMat, shellMat, shellMat, spineMat]);
  if (cassette) { // paper, stuck on
    faceMat.transparent = spineMat.transparent = true; faceMat.clearcoat = 0;
    const f = new THREE.Mesh(labelGeo, faceMat), s = new THREE.Mesh(stripGeo, spineMat); f.position.y = TT / 2 + 0.006; f.rotation.x = -Math.PI / 2; s.position.z = -TH / 2 - 0.006; s.rotation.y = Math.PI; f.receiveShadow = true; mesh.add(f, s);
  }
  mesh.castShadow = true; mesh.receiveShadow = true; scene.add(mesh);
  const t = { song, place, mesh, face, spine, anim: null };
  const outline = new THREE.Mesh(tapeGeo, outlineMat); outline.scale.setScalar(1.07); outline.visible = false; mesh.add(outline); t.outline = outline;
  mesh.userData.tape = t; tapes.push(t); paintTape(t);
  if (pose) { mesh.position.copy(pose.p); mesh.quaternion.copy(pose.q); }
  return t;
}
const Q = (x, y, z) => new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'));
const ROW = 12; // tapes in a row before the next row starts beside it, so the pile never reaches the basket
function stackPose(k, id) {
  const all = tapes.filter((t) => t.place === 'stack').length, row = Math.floor(k / ROW), n = Math.min(ROW, all - row * ROW), step = Math.min(1.75, 14 / Math.max(1, n - 1));
  const lean = 0.24 + jit(id, 0.025, 1), a = Math.PI / 2 - lean;
  return { p: new THREE.Vector3(-27 - row * 11.4 + jit(id, 0.7, 3), TT / 2 * Math.sin(lean) + TH / 2 * Math.cos(lean), -8 + (k % ROW) * step), q: Q(a, jit(id, 0.03, 2), 0) };
}
function slotPose(depth = 1.7) {
  const p = dev.localToWorld(new THREE.Vector3(SLOT.x, TOP + depth - TH / 2, SLOT.z));
  return { p, q: dev.quaternion.clone().multiply(Q(Math.PI / 2, 0, 0)) };
}
const deskPose = (x, z, yaw) => ({ p: new THREE.Vector3(x, TT / 2, z), q: Q(0, yaw, 0) });
function restack(skip) {
  const inStack = tapes.filter((t) => t.place === 'stack').sort((a, b) => a.song.id - b.song.id);
  inStack.forEach((t, k) => {
    if (t === skip) return; const pose = stackPose(k, t.song.id);
    if (t.anim) { if (t.anim.pile) t.anim.to = pose; return; } // still on its way: it heads for its new place
    const dist = t.mesh.position.distanceTo(pose.p); if (dist > 0.01) { animate(t, pose, dist > 12 ? 0.55 : 0.35, dist > 12 ? 7 : 0.6); t.anim.pile = true; }
  });
}
const anims = [];
function animate(t, to, dur, arc = 0, ease = easeOut, onDone) {
  const a = { t, p0: t.mesh.position.clone(), q0: t.mesh.quaternion.clone(), to, dur: reduceMotion.matches ? Math.min(dur, 0.12) : dur, arc, ease, onDone, time: 0 };
  t.anim = a; anims.push(a);
}
function loadTape(t) {
  for (const o of tapes) if (o.place === 'slot' && o !== t) { o.place = 'stack'; }
  t.place = 'slot'; if (host && t.song.src) fetch(t.song.src, { headers: { Range: 'bytes=0-0' } }).catch(() => {}); // the whole song gets put together now, so PLAY is instant
  loadNotes(t.song);
  const above = slotPose(TH + 1.5);
  animate(t, above, 0.38, 2.5, easeOut, () => animate(t, slotPose(), 0.12, 0, easeIn, () => { sound.load(); drawLCD(); }));
  restack(t);
}
function ejectTape() {
  const t = tapes.find((o) => o.place === 'slot'); if (!t) return;
  sound.key(); t.place = 'held'; // in the air until it lands
  if (S.playing === t) stopPlay();
  let spot;
  for (let i = 0; i < 30; i++) { // anywhere on the desk, but not the pile, the basket or the device
    spot = clearSpot(-40 + Math.random() * 74, -12 + Math.random() * 38);
    if (!(spot.x < -20 && spot.z < 6) && spot.x > -42 && spot.x < 36 && spot.z > -14 && spot.z < 27) break;
  }
  const pop = slotPose(TH + 3.5);
  animate(t, pop, 0.1, 0, easeOut, () => {
    const pose = deskPose(spot.x, spot.z, Math.random() * Math.PI * 2);
    pose.p.y = deskHeight(t, spot.x, spot.z);
    const dist = Math.hypot(spot.x - t.mesh.position.x, spot.z - t.mesh.position.z);
    animate(t, pose, 0.35 + dist * 0.012, 6 + dist * 0.12, (x) => x, () => { t.place = 'desk'; thud(0.35); });
  });
  drawLCD();
}
function tidy() {
  sound.key();
  tapes.filter((t) => t.place === 'desk').sort((a, b) => a.song.id - b.song.id).forEach((t, i) => setTimeout(() => {
    if (t.place !== 'desk') return; t.place = 'stack'; t.anim = null; sound.key(); restack();
  }, 420 * (i + 1)));
}

// ---------------------------------------------------------------- trash basket, selection, preview
const BIN = { x: -26, z: 13, r: 3.6, h: 6.5 };
{
  const grid = canvasTex(128, 128, false); grid.g.fillStyle = '#000'; grid.g.fillRect(0, 0, 128, 128); grid.g.fillStyle = '#fff';
  grid.g.fillRect(0, 0, 128, 22); grid.g.fillRect(0, 0, 22, 128); grid.tex.wrapS = grid.tex.wrapT = THREE.RepeatWrapping; grid.tex.repeat.set(26, 9); grid.tex.needsUpdate = true;
  const metal = { color: '#3b3b42', metalness: 0.75, roughness: 0.38 };
  const wire = made.basket(BIN.r, BIN.h);
  if (wire) { const m = new THREE.Mesh(wire, new THREE.MeshStandardMaterial(metal)); m.position.set(BIN.x, 0, BIN.z); m.castShadow = m.receiveShadow = true; scene.add(m); }
  else {
  const wall = new THREE.Mesh(new THREE.CylinderGeometry(BIN.r, BIN.r * 0.8, BIN.h, 64, 1, true), new THREE.MeshStandardMaterial({ ...metal, alphaMap: grid.tex, alphaTest: 0.5, side: THREE.DoubleSide }));
  wall.position.set(BIN.x, BIN.h / 2, BIN.z); wall.castShadow = true; scene.add(wall);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(BIN.r, 0.16, 12, 64), new THREE.MeshStandardMaterial(metal));
  lip.rotation.x = Math.PI / 2; lip.position.set(BIN.x, BIN.h, BIN.z); lip.castShadow = true; scene.add(lip);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(BIN.r * 0.8, 48), new THREE.MeshStandardMaterial(metal));
  floor.rotation.x = -Math.PI / 2; floor.position.set(BIN.x, 0.05, BIN.z); scene.add(floor);
  }
}
// keep tapes out of the device and the basket, and pile them up where they overlap
function clearSpot(x, z) {
  const zone = smp.zone(), mx = zone ? 8 : 5.5, dx0 = dev.position.x - DW / 2 - mx, dx1 = dev.position.x + DW / 2 + mx, dz0 = dev.position.z - DD / 2 - 3.8, dz1 = zone ? zone.z1 + 3.8 : dev.position.z + DD / 2 + 3.8;
  if (x > dx0 && x < dx1 && z > dz0 && z < dz1) {
    const opts = [[dx0, z, x - dx0], [dx1, z, dx1 - x], [x, dz0, z - dz0], [x, dz1, dz1 - z]].sort((a, b) => a[2] - b[2]);
    [x, z] = opts[0];
  }
  const bd = Math.hypot(x - BIN.x, z - BIN.z), keep = BIN.r + 5.5;
  if (bd < keep) { const a = Math.atan2(z - BIN.z, x - BIN.x); x = BIN.x + Math.cos(a) * keep; z = BIN.z + Math.sin(a) * keep; }
  return { x, z };
}
function deskHeight(self, x, z) {
  const under = tapes.filter((o) => o !== self && o.place === 'desk' && Math.hypot(o.mesh.position.x - x, o.mesh.position.z - z) < 7.5);
  return under.length ? Math.max(...under.map((o) => o.mesh.position.y)) + TT : TT / 2;
}
const inBin = (p) => Math.hypot(p.x - BIN.x, p.z - BIN.z) < BIN.r + 0.6;
function select(t) {
  S.selected = t; outlineMat.color.set(S.accent);
  for (const o of tapes) o.outline.visible = o === t;
  thud(0.2); drawLCD();
}
const confirmEl = document.getElementById('confirm');
function trash(t) {
  t.place = 'bin';
  const yaw = jit(t.song.id, 0.6, 7);
  animate(t, { p: new THREE.Vector3(BIN.x, BIN.h + 4, BIN.z), q: Q(1.1, yaw, 0.3) }, 0.32, 2, easeOut, () =>
    animate(t, { p: new THREE.Vector3(BIN.x + 0.4, 3.0, BIN.z - 0.3), q: Q(1.25, yaw, 0.35) }, 0.18, 0, easeIn, () => {
      thud(0.9, 0, true);
      confirmEl.querySelector('#confirmText').textContent = t.song.status !== 'ready' && !t.song.made ? `Take “${t.song.title}” off the pile? Your track stays where it is.` : `Throw away “${t.song.title}”? Its breakdown goes too${host ? (host.isWindows ? ', to the Recycle Bin' : ', to the Trash') : ''}.`;
      confirmEl.classList.add('open'); confirmEl.querySelector('#keep').focus();
      confirmEl.onclick = (e) => {
        const b = e.target.closest('button'); if (!b) return;
        confirmEl.classList.remove('open');
        if (b.id === 'keep') { thud(0.4); animate(t, { p: new THREE.Vector3(BIN.x, BIN.h + 5, BIN.z), q: Q(Math.PI / 2, 0, 0) }, 0.3, 0, easeOut, () => { t.place = 'stack'; restack(); }); }
        else throwAway(t);
      };
    }));
}
async function throwAway(t) { // the results folder goes to the Recycle Bin first; if it can't, the tape stays
  const reading = S.job && S.job.id === t.song.id;
  if (host && reading) { S.job = null; if (S.view === 'analyzing') S.view = 'home'; await host.stop('job').catch(() => {}); }
  if (host && t.song.made) {
    if (S.playing === t) stopPlay();
    try { await host.trash(t.song.folder); }
    catch (e) { if (reading) t.song.status = 'ready'; t.place = 'stack'; restack(); popup('It’s still here', 'Couldn’t throw it away: ' + e.message); refresh(); return; }
  }
  removeTape(t); saveWaiting();
}
function removeTape(t) {
  thud(0.6, 0, true);
  if (S.playing === t) stopPlay();
  if (S.selected === t) S.selected = null;
  if (S.job && S.job.id === t.song.id) {
    S.job = null; if (S.view === 'analyzing') S.view = 'home';
  }
  if (t.song.url) URL.revokeObjectURL(t.song.url);
  t.anim = null; scene.remove(t.mesh); t.face.tex.dispose(); t.spine.tex.dispose();
  t.place = 'gone'; const at = tapes.indexOf(t); if (at >= 0) tapes.splice(at, 1); restack(); refresh();
}
addEventListener('keydown', (e) => { if (e.key === 'Escape' && confirmEl.classList.contains('open')) confirmEl.querySelector('#keep').click(); });

const player = new Audio(); let analyser = null; const levels = new Uint8Array(32);
player.crossOrigin = 'anonymous';
player.onended = () => { stopPlay(); refresh(); };
player.onerror = () => { if (!S.playing) return; const t = S.playing; stopPlay(); popup('No sound', t.song.title + (host ? ' was read without its stems, and its track has moved.' : ' has no audio here.')); refresh(); };
let plays = 0; // counts starts and stops, so a start that was waiting for its file to load doesn't fire after a stop
function stopPlay() { plays++; player.pause(); stopNotes(); S.playing = null; if (S.view === 'preview') S.view = 'home'; }

// ---------------------------------------------------------------- NOTES: small on the LCD, then the device turns into a keyboard
const slottedTape = () => tapes.find((o) => o.place === 'slot');
const accentHi = () => mix(S.accent, '#ffffff', 0.45);
// the device's half of the morph: keys sink, the tape drops in, the screens go dark, the body stretches
const morphHide = () => [lcdMesh, glass, roMesh, led, ring, strip, ...KEYS.flatMap((k) => [k.strip, k.halo, k.dot].filter(Boolean))];
const devFeet = dev.children.filter((o) => o.geometry?.type === 'CylinderGeometry' && o.material === footMat);
function morph(sink, stretch, cam, to = KB) { // to: the size it turns into (the keyboard, or the mixer)
  for (const k of KEYS) k.sink = sink;
  const dark = 1 - sink; lcdMesh.material.color.setScalar(dark); roMesh.material.color.setScalar(dark);
  for (const o of morphHide()) if (o !== lcdMesh && o !== roMesh) o.visible = sink < 0.35 && (o !== ring || ringPct > 0);
  lcdMesh.visible = roMesh.visible = glass.visible = stretch === 0;
  for (const k of KEYS) k.mesh.visible = stretch === 0;
  const t = slottedTape();
  if (t && !t.anim && t.place === 'slot') { const pose = slotPose(1.7 - sink * 2.2); t.mesh.position.copy(pose.p); t.mesh.visible = stretch === 0; }
  const sx = 1 + (to.W / DW - 1) * stretch, sz = 1 + (to.D / DD - 1) * stretch;
  body.scale.set(sx, 1, sz);
  for (const f of devFeet) { f.position.x = Math.sign(f.position.x) * 16.5 * (1 + (to.FX / 16.5 - 1) * stretch); f.position.z = Math.sign(f.position.z) * 13.5 * (1 + (to.FZ / 13.5 - 1) * stretch); }
  plateMat.transparent = stretch > 0; plateMat.opacity = 1 - Math.min(1, stretch * 1.6); plateMesh.visible = stretch < 0.65;
  dev.visible = stretch < 1;
  deskGlow.scale.set(1 + ((to.W + 16) / (DW + 16) - 1) * stretch, 1 + ((to.D + 12) / (DD + 12) - 1) * stretch, 1);
  const view = to.view || KB_VIEW; if (VIEWS[1] !== view) { VIEWS[1] = view; camBlend = -1; }
  if (cam !== camBlend) { camBlend = cam; frameCamera(); }
}
function tone(p, mod = 0) { // a soft note when a key is clicked; returns the voice, so the wheels can bend and shake it
  if (!S.sounds) return null;
  const a = audio(), t = a.currentTime + 0.005, o = a.createOscillator(), f = a.createBiquadFilter(), g = a.createGain();
  o.type = 'triangle'; o.frequency.value = 440 * Math.pow(2, (p - 69) / 12); f.type = 'lowpass'; f.frequency.value = 2400;
  const lfo = a.createOscillator(), depth = a.createGain(); lfo.frequency.value = 5.5; depth.gain.value = mod * 45; lfo.connect(depth).connect(o.detune);
  const peak = Math.max(0.0002, 0.35 * player.volume);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
  o.connect(f).connect(g).connect(a.destination); o.start(t); o.stop(t + 1); lfo.start(t); lfo.stop(t + 1);
  return { o, depth, end: t + 1 };
}
const kbd = createKeyboard({
  S, scene, dev, bodyMat, glowMat, TOP, FOOT, DH, player, tape: slottedTape, body: () => BODIES[S.body],
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, morph, tone, saveOpts,
  click: () => { audio(); sound.key(); },
  play: (t, o) => startPlay(t, { ...o, view: null }), stop: () => { stopPlay(); refresh(); },
  closed: () => refresh(),
  midi: host && ((t, part) => { const f = t.song.notesData?.parts[part]?.midi; if (f) host.reveal(t.song.folder, f); return !!f; }), // the engine's own file, shown in its folder to drag from
});
const mxr = createMixer({
  S, scene, dev, bodyMat, glowMat, TOP, FOOT, DH, player, tape: slottedTape, body: () => BODIES[S.body],
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, morph, audio,
  click: () => { audio(); sound.key(); }, askSave: () => S.askSave, folder: (t) => (t.song.folder ? t.song.folder + (host.isWindows ? '\\' : '/') + 'stems' : S.saveDir + '/' + t.song.title + '/Stems'),
  save: host && ((t, name, bytes) => host.saveWav(t.song.folder, name, bytes).then((f) => { host.reveal(t.song.folder, f); return f; })),
  stopOthers: () => { if (S.playing) stopPlay(); }, changed: () => refresh(), closed: () => refresh(),
});
const ovw = createOverview({
  S, scene, dev, bodyMat, glowMat, TOP, FOOT, DH, player, tape: slottedTape, body: () => BODIES[S.body],
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, morph, tone,
  click: () => { audio(); sound.key(); },
  play: (t, o) => startPlay(t, { ...o, view: null }), stop: () => { stopPlay(); refresh(); }, closed: () => refresh(),
});
function openOverview() {
  const t = slottedTape();
  if (!t) { S.view = 'panel'; S.panel = { title: 'utopia overview', text: 'Slot a tape first: its sections, key and chords come up here.', cmd: '', hint: 'BACK home' }; return; }
  if (t.song.status !== 'ready') return;
  if (S.sampler) smp.close();
  ovw.open();
}
const mvw = createMixView({
  S, scene, dev, bodyMat, glowMat, TOP, FOOT, DH, player, tape: slottedTape, body: () => BODIES[S.body],
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, morph, audio, tap: () => analyser,
  click: () => { audio(); sound.key(); },
  play: (t, o) => startPlay(t, { ...o, view: null }), stop: () => { stopPlay(); refresh(); }, closed: () => refresh(),
});
const snd = createSounds({
  S, scene, dev, bodyMat, glowMat, TOP, FOOT, DH, player, tape: slottedTape, body: () => BODIES[S.body],
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, morph,
  click: () => { audio(); sound.key(); },
  play: (t, o) => startPlay(t, { ...o, view: null }), stop: () => { stopPlay(); refresh(); }, closed: () => refresh(),
});
const rcp = createRebuild({
  S, scene, dev, bodyMat, glowMat, TOP, FOOT, DH, player, tape: slottedTape, body: () => BODIES[S.body],
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, morph,
  click: () => { audio(); sound.key(); }, closed: () => refresh(),
});
const imp = createImp({
  dev, TOP, DW, DD, S, audio, reduce: () => reduceMotion.matches,
  busy: () => !!(S.keys || S.mixer || S.overview || S.mixview || S.sounds3d || S.rebuild || S.sampler),
  colour: (c) => { // his trick repaints the whole device: the light and the body; null puts yours back
    impColour = c;
    if (c) { if (!impBodyWas) impBodyWas = S.body; const others = Object.keys(BODIES).filter((b) => b !== S.body && b !== impBodyWas); S.body = others[Math.floor(Math.random() * others.length)]; }
    else if (impBodyWas) { S.body = impBodyWas; impBodyWas = null; }
    drawPlate(); applyAccent(); refresh();
  },
  scene, inBin: (p) => inBin(p) && p.y < BIN.h + 2, poof: () => { burst('bandpass', 900, 0.8, 0.05, 0, 0.4, 0.8); burst('lowpass', 300, 0.9, 0.12, 0.01, 0.3); },
  music: () => { S.musicOn = !S.musicOn; refresh(); },
  cursor: () => { if (S.view === 'home') { S.cursor = Math.floor(Math.random() * MENU.length); refresh(); } },
  hop: () => thud(0.18),
});
function openRecipe() {
  const t = slottedTape();
  if (!t) { S.view = 'panel'; S.panel = { title: 'utopia recipe', text: 'Slot a tape first: its recipe comes up one step at a time.', cmd: '', hint: 'BACK home' }; return; }
  if (t.song.status !== 'ready') return;
  if (S.sampler) smp.close();
  if (S.playing) stopPlay();
  rcp.open();
}
function openSounds() {
  const t = slottedTape();
  if (!t) { S.view = 'panel'; S.panel = { title: 'utopia sounds', text: 'Slot a tape first: its 808 and synths come up knob by knob.', cmd: '', hint: 'BACK home' }; return; }
  if (t.song.status !== 'ready') return;
  if (S.sampler) smp.close();
  snd.open();
}
function openMix() {
  const t = slottedTape();
  if (!t) { S.view = 'panel'; S.panel = { title: 'utopia mix', text: 'Slot a tape first: how loud and wide it is comes up here.', cmd: '', hint: 'BACK home' }; return; }
  if (t.song.status !== 'ready') return;
  if (S.sampler) smp.close();
  mvw.open();
}
function openStems() {
  const t = slottedTape();
  if (!t) { S.view = 'panel'; S.panel = { title: 'utopia stems', text: 'Slot a tape first: its stems come up on their own faders.', cmd: '', hint: 'BACK home' }; return; }
  if (t.song.status !== 'ready') return;
  if (S.sampler) smp.close();
  mxr.open();
}
const smp = createSampler({
  S, scene, dev, bodyMat, glowMat, TOP, DD, halo: haloTex, player, tape: slottedTape, body: () => BODIES[S.body], camera3: camera,
  accent: () => S.accent, accentHi, reduce: () => reduceMotion.matches, audio,
  click: () => { audio(); sound.key(); }, tick: sound.tick, snap: sound.snap, unsnap: sound.unsnap,
  stopTape: () => { if (S.playing) { stopPlay(); refresh(); } }, saved: () => refresh(),
  save: (cmd, name, run) => withSave(cmd, name, run, host ? slottedTape()?.song.folder : null),
  keep: host && (async (t, cut) => { // the engine cuts it and builds the preset, the same as `utopia sample`
    const seen = S.run; S.run = { title: 'SAMPLE', lines: [], running: true, cmd: '' }; const u = S.run;
    try { const code = await host.run('sample', t.song.folder, ['--from', cut.source, '--at', cut.start.toFixed(3), '--length', cut.length.toFixed(3)]); if (code) throw new Error(u.lines.at(-1) || 'it didn’t work'); return (u.lines.find((l) => /\.vital$/.test(l)) || '').split(/[\\/]/).pop(); }
    finally { S.run = seen; }
  }),
  camera: (f) => { if (f !== camSample) { camSample = f; frameCamera(); } },
  closing: () => { if (S.view === 'sample' || (S.view === 'save' && S.saveFor?.back === 'sample')) { S.view = 'home'; S.saveFor = null; } refresh(); },
});
function openSampler() { // the sampler slides up and snaps on; desk tapes in its way get pushed aside
  S.view = 'sample'; S.cmd = null; smp.open();
  setTimeout(() => {
    const z = smp.zone(); if (!z) return;
    for (const t of tapes) {
      const p = t.mesh.position; if (t.place !== 'desk' || t.anim || p.x < z.x0 - 5.5 || p.x > z.x1 + 5.5 || p.z < z.z0 - 3.8 || p.z > z.z1 + 3.8) continue;
      const spot = clearSpot(p.x, p.z), pose = deskPose(spot.x, spot.z, new THREE.Euler().setFromQuaternion(t.mesh.quaternion, 'YXZ').y + 0.4); pose.p.y = deskHeight(t, spot.x, spot.z);
      animate(t, pose, 0.4, 2.5, easeOut, () => thud(0.3));
    }
  }, reduceMotion.matches ? 0 : 330);
}
function openNotes() {
  const t = slottedTape();
  if (!t) { S.view = 'panel'; S.panel = { title: 'utopia notes', text: 'Slot a tape first: its notes show up here.', cmd: '$ utopia notes TRACK', hint: 'BACK home' }; return; }
  S.view = 'notes'; loadNotes(t.song).then(() => refresh());
}
function notesKey(id) {
  const t = slottedTape(), d = t?.song.notesData, i = PARTS.findIndex((p) => p[0] === S.part);
  if (id === 'up' || id === 'down') S.part = PARTS[(i + (id === 'up' ? -1 : 1) + PARTS.length) % PARTS.length][0];
  else if (id === 'ok' && d) kbd.open();
  else if (id === 'play' && t) { if (S.playing === t) stopPlay(); else startPlay(t, { view: null }); }
  refresh();
}
// play a tape (or one of its stems) from `at` seconds, at the NOTES speed; view null keeps the screen as it is
function startPlay(t, { src = null, at = 0, view = 'preview' } = {}) {
  src = src || t.song.url || t.song.src; if (!src) return false;
  const a = audio();
  if (!analyser) { const node = a.createMediaElementSource(player); analyser = a.createAnalyser(); analyser.fftSize = 64; analyser.smoothingTimeConstant = 0.7; node.connect(analyser); analyser.connect(a.destination); }
  if (!player.src.endsWith(src)) player.src = src;
  const rate = view ? 1 : S.speed; // the NOTES speed only counts in NOTES
  const turn = ++plays, go = () => { if (turn !== plays) return; player.currentTime = at; player.playbackRate = player.defaultPlaybackRate = rate; player.play().catch(() => {}); };
  if (player.readyState >= 1) go(); else player.addEventListener('loadedmetadata', go, { once: true });
  S.playing = t; if (view) S.view = view; refresh(); return true;
}
function playToggle() {
  const t = S.selected || tapes.find((o) => o.place === 'slot');
  if (S.playing) { const was = S.playing; stopPlay(); if (was === t || !t) { refresh(); return; } }
  if (!t) { S.view = 'panel'; S.panel = { title: 'Nothing selected', text: 'Click a tape to pick it, then press PLAY.', cmd: '', hint: 'BACK home' }; refresh(); return; }
  if (!startPlay(t)) { S.view = 'panel'; S.panel = { title: t.song.title, text: 'This demo tape has no audio.', cmd: '', hint: 'drop a real song on the window to hear it' }; refresh(); }
}

// ---------------------------------------------------------------- reading tracks
const fresh = () => ({ p: new THREE.Vector3(-27, 14, 14), q: Q(Math.PI / 2 - 0.25, 0, 0) }); // a new tape drops onto the pile from above
function newSong(title, more = {}) { const id = S.nextId++; return { id, key: id + ':0', rev: 0, title, meta: '', status: 'waiting', ...more }; }
function addTape(song) { const t = makeTape(song, 'stack', fresh()); restack(); return t; }
function read(t) { // the tape's turn: the engine takes the track apart
  if (needsEngine()) { saveWaiting(); return; } // it waits on the pile
  const run = createJob(), song = t.song;
  S.job = { id: song.id, run }; song.status = 'analyzing'; S.view = 'analyzing'; S.cmd = null; S.list = null; paintTape(t); sound.big(); saveWaiting(); refresh();
  if (host) host.analyze(song.path, S.saveDir, analyzeArgs()).then((r) => done(t, r.ok, r.folder)).catch((e) => { run.feed(e.message); done(t, false); });
  else { // the demo: each step says its line, one every 2.6 seconds
    const says = ['splitting stems (htdemucs, 4 passes)', 'tracing the 808 line', 'reading the tempo and bars', 'finding the key', 'finding the drum hits', 'reading the synth notes', 'reading the vocal melody', 'measuring the mix and the sounds', 'making the Vital presets'];
    says.forEach((x, i) => setTimeout(() => run.feed(x), i * 2600)); setTimeout(() => done(t, true), says.length * 2600);
  }
}
async function done(t, ok, folder) {
  if (S.job?.id !== t.song.id) return; // it was thrown away while it was being read
  const last = S.job.run.last, watching = S.view === 'analyzing' || (S.view === 'home' && !big()); S.job = null;
  if (ok) {
    if (host) { t.song.folder = folder; t.song.made = 0; t.song.status = 'ready'; await syncLibrary(); } else Object.assign(t.song, { status: 'ready', meta: 'ready to open' });
  } else t.song.status = t.song.made ? 'ready' : 'waiting';
  if (t.place !== 'gone') paintTape(t);
  saveWaiting(); sound.cli(ok ? 'done' : 'error');
  if (!ok) {
    if (watching) { S.view = 'panel'; S.panel = { title: 'Couldn’t read it', text: last || 'The engine stopped.', cmd: '', hint: t.song.made ? 'the last reading is still there' : 'OK on the tape tries again · BACK home' }; }
    else popup('Couldn’t read ' + t.song.title, last);
  } else if (watching) { S.doneId = t.song.id; S.view = 'done'; }
  else popup(t.song.title + ' is ready', 'It’s on the pile.');
  if (host && S.opts.analyze.notify) host.notify(ok ? t.song.title + ' is ready' : 'Couldn’t read ' + t.song.title, ok ? t.song.meta : last);
  refresh();
}
const big = () => S.keys || S.mixer || S.overview || S.mixview || S.sounds3d || S.rebuild || S.sampler;
// + (or a drop). While something is being read there's no queue, just a fresh tape on the side. Otherwise it asks where it saves first.
async function newTape(track = null) {
  if (!host) { const name = track ? track.name : newName(); if (S.job) { addTape(newSong(name, { url: track?.url })); waits(name); } else withSave('analyze', name, () => read(addTape(newSong(name, { url: track?.url, flags: analyzeFlags(name) })))); refresh(); return; }
  track = track || (await host.pickTrack()); if (!track) return;
  const folder = await host.resultsFolder(track.path, S.saveDir), name = folder.split(/[\\/]/).pop();
  let t = tapes.find((o) => o.song.folder === folder);
  if (S.job) {
    if (t) popup('One at a time', S.job.id === t.song.id ? 'It’s already being read.' : t.song.title + ' is on the pile: start it when this one is done.');
    else { addTape(newSong(name, { folder, path: track.path, src: fileUrl(track.path) })); saveWaiting(); waits(name); }
    refresh(); return;
  }
  if (big() && !S.sampler) return; // a big view is open: its screen is in the way of the question
  if (S.sampler) smp.close();
  withSave('analyze', name, () => {
    if (!t || t.place === 'gone') t = addTape(newSong(name, { folder }));
    Object.assign(t.song, { path: track.path, flags: analyzeFlags(name) }); if (!t.song.src) t.song.src = fileUrl(track.path);
    read(t);
  });
  refresh();
}
function waits(name) { popup(name + ' is on the pile', 'One at a time. Start it when this one is done: drag it onto the device.'); sound.key(); }
function startWaiting(t) { // a tape from the pile gets its turn when you give it one
  if (S.job) { const busy = tapes.find((o) => o.song.id === S.job.id); popup('One at a time', (busy ? busy.song.title : 'Another tape') + ' is still being read.'); refresh(); return; }
  withSave('analyze', t.song.title, () => { t.song.flags = analyzeFlags(t.song.title); read(t); });
  refresh();
}

// ---------------------------------------------------------------- your real songs (the app only)
const store = { get: (k) => { try { return JSON.parse(localStorage.getItem('utopia-' + k)); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem('utopia-' + k, JSON.stringify(v)); } catch { /* full, or private */ } } };
function saveWaiting() { if (host) store.set('waiting', tapes.filter((t) => t.song.path && !t.song.made && ['waiting', 'analyzing'].includes(t.song.status)).map((t) => t.song.path)); }
function freshen(t) { const s = t.song; s.key = s.id + ':' + ++s.rev; s.notesData = undefined; s.notesLoading = null; } // every screen reads it again
function fill(t, s) { // what's on disk now
  const song = t.song, v = '?v=' + Math.round(s.made), rebuilt = song.rebuilds && (song.rebuilds.reaper !== s.reaper || song.rebuilds.fl !== s.fl);
  if (song.made === s.made && !rebuilt) return;
  Object.assign(song, { title: s.title, folder: s.folder, made: s.made, status: 'ready', meta: metaLine(s), lufs: s.lufs != null ? s.lufs.toFixed(1) : null, rebuilds: { reaper: s.reaper, fl: s.fl }, src: songUrl(s.folder) + v, load: () => host.song(s.folder).then((d) => fromEngine(d, v)) });
  freshen(t); paintTape(t);
}
let syncing = null;
function syncLibrary() { // matches the tapes to the songs on disk: the terminal can add and remove them too
  return (syncing ||= host.scan(S.saveDir).then((songs) => {
    for (const s of songs) {
      let t = tapes.find((o) => o.song.folder === s.folder);
      if (t && t.song.status === 'analyzing') continue;
      if (!t) t = addTape(newSong(s.title, { folder: s.folder }));
      fill(t, s);
    }
    const there = new Set(songs.map((s) => s.folder));
    for (const t of [...tapes]) if (t.song.made && t.song.status === 'ready' && t.place !== 'bin' && !there.has(t.song.folder)) removeTape(t);
    return songs;
  }).catch((e) => { popup('Can’t read your songs', e.message); }).finally(() => { syncing = null; }));
}
function runCommand(title, cmd, t = null, flags = [], hint = '') { // one of the engine's other commands, its lines on the screen as they come
  if (!host) { S.view = 'panel'; S.panel = { title, text: 'This is the demo: the app runs it.', cmd: '$ utopia ' + cmd, hint: 'BACK home' }; return refresh(); }
  if (S.run?.running) { popup('One at a time', S.run.title + ' is still running.'); return refresh(); }
  if (needsEngine()) return;
  const u = S.run = { title, cmd: ['$ utopia', cmd, t && '"' + t.song.title + '"', ...flags].filter(Boolean).join(' '), lines: [], running: true, ok: false, hint };
  S.view = 'run'; S.list = S.page = null; refresh();
  return host.run(cmd, t?.song.folder || null, flags).then((code) => { u.ok = code === 0; }, (e) => { u.lines.push(e.message); }).then(async () => {
    u.running = false; sound.cli(u.ok ? 'done' : 'error'); if (t) await syncLibrary();
    if (S.view !== 'run') popup(title, u.ok ? 'Done.' : u.lines.at(-1) || 'It didn’t work.');
    refresh(); return u.ok;
  });
}
// the engine isn't on this computer yet: anything that needs it asks for the setup first
function needsEngine() {
  if (!host || S.ready) return false;
  if (S.setup) { S.view = 'setup'; S.cmd = null; S.list = S.page = null; }
  else { S.view = 'panel'; S.panel = { title: 'No engine here', text: 'This copy of the app came without its engine. Download utopia.lab again, or follow the README.', cmd: '', hint: 'BACK home' }; }
  refresh(); return true;
}
function setupOk() {
  const u = S.setup; if (u.running) { host.stop('setup'); return; }
  Object.assign(u, { running: true, pct: 0, step: 'Python', why: '' }); refresh();
  return host.setup().catch((e) => ({ ok: false, why: e.message })).then(async (r) => {
    u.running = false; u.why = r.why === 'stopped' ? 'You stopped it. It carries on where it was.' : r.why; const first = !S.ready; S.ready ||= !!r.ready;
    if (S.ready && first) { library = null; for (const t of tapes) if (t.song.made) freshen(t); await syncLibrary(); const t = slottedTape(); if (t) loadNotes(t.song).then(refresh); }
    if (r.ok) { S.setup = null; if (S.view === 'setup') S.view = 'home'; popup('All set', 'It works without the internet now.'); if (!host.testing) { host.notify('utopia.lab is ready', 'Drop a song on it.'); giveExample(); } }
    sound.cli(r.ok ? 'done' : 'error'); refresh(); return r;
  });
}
function giveExample() { // the free tape: an original, made in code, so there's one to try everything on
  if (!store.get('gave-example') && !tapes.some((t) => /^example/i.test(t.song.title))) { store.set('gave-example', true); setTimeout(makeExample, 1500); }
}
async function makeExample() {
  if (needsEngine()) return;
  if (S.run?.running) { popup('One at a time', S.run.title + ' is still running.'); return refresh(); }
  const u = S.run = { title: 'EXAMPLE', cmd: '$ utopia example', lines: [], running: true, ok: false }; S.view = 'run'; S.page = S.list = null; refresh();
  const track = await host.makeExample().catch((e) => { u.lines.push(e.message); return null; }); u.running = false; u.ok = !!track;
  if (!track) { sound.cli('error'); return refresh(); }
  if (S.view === 'run') S.view = 'home';
  const folder = await host.resultsFolder(track.path, S.saveDir), t = tapes.find((o) => o.song.folder === folder) || addTape(newSong(track.name, { folder }));
  Object.assign(t.song, { path: track.path, src: t.song.src || fileUrl(track.path) });
  if (S.job) { saveWaiting(); waits(track.name); refresh(); } else read(t); // it goes where the example always goes: nothing to ask
}
function popup(title, text) { S.popup = { title, text, until: performance.now() + 3600 }; }
const newName = () => { const n = tapes.filter((t) => t.song.title.startsWith('untitled')).length + 1; return n === 1 ? 'untitled track' : 'untitled track ' + n; };
function press(id) {
  const s = S;
  if (s.keys) { kbd.key(id); refresh(); return; }
  if (s.mixer) { mxr.key(id); refresh(); return; }
  if (s.overview) { ovw.key(id); refresh(); return; }
  if (s.mixview) { mvw.key(id); refresh(); return; }
  if (s.sounds3d) { snd.key(id); refresh(); return; }
  if (s.rebuild) { rcp.key(id); refresh(); return; }
  if (s.sampler && s.view === 'sample' && ['up', 'down', 'ok', 'play', 'back'].includes(id)) { smp.key(id); refresh(); return; }
  if (s.sampler && ['analyze', 'recipe', 'reaper', 'fl', 'plus', 'art', 'ask'].includes(id)) smp.close(); // another job puts the sampler away
  if (s.view === 'notes' && ['up', 'down', 'ok', 'play'].includes(id)) return notesKey(id);
  if (id === 'recipe') { s.cmd = null; s.list = null; s.page = null; s.saveFor = null; if (['command', 'list', 'page', 'save', 'options'].includes(s.view)) s.view = 'home'; openRecipe(); refresh(); return; }
  if (['analyze', 'reaper', 'fl'].includes(id)) {
    if (id === 'analyze' && s.job && s.view !== 'analyzing') { s.view = 'analyzing'; s.cmd = null; }
    else if (s.cmd === id && s.view === 'command') { s.view = 'home'; s.cmd = null; }
    else { s.view = 'command'; s.cmd = id; s.optCursor = 0; s.list = null; s.page = null; }
  } else if (id === 'up' || id === 'down') {
    const d = id === 'up' ? -1 : 1;
    if (s.view === 'home') s.cursor = (s.cursor + d + MENU.length) % MENU.length;
    if (s.view === 'command') { const n = OPTIONS[s.cmd].length; s.optCursor = (s.optCursor + d + n) % n; }
    if (s.view === 'options') s.setCursor = (s.setCursor + d + OPT_ROWS.length) % OPT_ROWS.length;
    if (s.view === 'save') { const n = saveRows().length; s.saveCursor = (s.saveCursor + d + n) % n; }
    if (s.view === 'page' && s.page) s.page.scroll = Math.max(0, s.page.scroll + d * 4);
    if (s.view === 'list' && s.list) { const rows = s.list.rows(), n = rows.length; if (n) { s.list.cursor = (s.list.cursor + d + n) % n; s.list.move?.(rows[s.list.cursor]); } }
  } else if (id === 'back') { if (s.view === 'page') pageBack(); else if (s.view === 'list' && s.list) listBack(); else if (s.view === 'save' && s.saveFor) { s.view = s.saveFor.back; s.saveFor = null; if (s.view === 'home') s.cmd = null; } else { s.view = 'home'; s.cmd = null; s.list = null; } }
  else if (id === 'plus') newTape();
  else if (id === 'eject') { ejectTape(); return; }
  else if (id === 'tidy') { tidy(); return; }
  else if (id === 'music') s.musicOn = !s.musicOn;
  else if (id === 'art') { s.art = !s.art; if (s.art) { s.view = 'home'; s.cmd = null; } }
  else if (id === 'ask') {
    const t = slottedTape(); s.cmd = null; s.list = null;
    if (t?.song.status === 'ready') openPage('Ask Claude', 'Writes a breakdown of ' + t.song.title + ': every note, the drums bar by bar, the chords, the sound, the mix and the recipe, in one file.\n\nDrag it into a chat in the Claude app and ask how it was made. Add the skill once (on the home menu) so Claude knows the format.\n\n`$ utopia claude "' + t.song.title + '"`', null, () => runCommand('ASK CLAUDE', 'claude', t, [], 'the file is in its folder'), 'OK writes it');
    else { s.view = 'panel'; s.panel = { title: 'Ask Claude', text: 'Slot a tape first, so Claude has a breakdown to read.', cmd: '', hint: 'BACK home' }; }
  }
  else if (id === 'play') { playToggle(); return; }
  else if (id === 'ok') {
    const item = s.view === 'home' ? MENU[s.cursor][0] : null;
    if (item === 'options') { s.view = 'options'; s.setCursor = 0; }
    else if (item === 'library') openLibrary();
    else if (item === 'genres') openGenres('home');
    else if (item === 'notes') openNotes();
    else if (item === 'stems') openStems();
    else if (item === 'overview') openOverview();
    else if (item === 'mix') openMix();
    else if (item === 'sounds') openSounds();
    else if (item === 'recipe') openRecipe();
    else if (item === 'learn') openLearn();
    else if (item === 'guide') openGuide();
    else if (item === 'tutorials') openTutorials();
    else if (item === 'rebuilds') openRebuilds();
    else if (item === 'skill') openSkill();
    else if (item === 'example') openExample();
    else if (item === 'sample') openSampler();
    else if (s.view === 'list' && s.list) { const rows = s.list.rows(), r = rows[s.list.cursor]; if (r) s.list.ok(s.list.cursor, r); }
    else if (s.view === 'options') optStep(OPT_ROWS[s.setCursor], 0);
    else if (s.view === 'save') saveOk();
    else if (s.view === 'setup') setupOk();
    else if (s.view === 'page') s.page?.ok?.();
    else if (s.view === 'home') { const m = MENU[s.cursor]; s.view = 'panel'; s.panel = { title: 'utopia ' + m[0], text: m[0] === 'guide' ? 'Click a tape to pick it, PLAY to hear it. Click it again or drag it onto the device to load it. Throw it in the basket to delete it.' : m[1] + '.', cmd: '$ utopia ' + m[0], hint: 'opens as its own screen · BACK home' }; }
    else if (s.view === 'done') { const t = tapes.find((o) => o.song.id === s.doneId); s.view = 'home'; if (t) loadTape(t); }
    else if (s.view === 'command') {
      const row = OPTIONS[s.cmd][s.optCursor], v = s.opts[s.cmd];
      if (row.k === 'genre') openGenres('analyze');
      else if (row.k === 'sub') openSubs('analyze');
      else if (row.k === 'styles') openStyles('analyze');
      else if (row.cycle) v[row.k] = row.cycle[(row.cycle.indexOf(v[row.k]) + 1) % row.cycle.length];
      else if (!row.run) v[row.k] = !v[row.k];
      else if (s.cmd === 'analyze') newTape();
      else {
        const t = tapes.find((o) => o.place === 'slot'), cmd = s.cmd;
        const show = () => { s.view = 'panel'; s.panel = { title: t.song.title, text: { reaper: 'Building the REAPER project.', fl: 'Making the FL Studio folder.' }[cmd], cmd: cmdLine(), hint: 'the app runs the same engine as the terminal · BACK home' }; };
        if (!t) { s.view = 'panel'; s.panel = { title: 'No tape in the slot', text: 'Drag one from the pile onto the device.', cmd: '', hint: 'BACK home' }; }
        else if (t.song.status !== 'ready') { popup(t.song.title, 'It isn’t read yet.'); }
        else if (host) runCommand(cmd === 'fl' ? 'FL STUDIO' : 'REAPER', cmd, t, v.open ? ['--open'] : [], 'saved next to its stems');
        else withSave(cmd, t.song.title, show);
      }
    } else { s.view = 'home'; s.cmd = null; }
  }
  refresh();
}
function refresh() { paintKeys(); drawLCD(); }

setInterval(() => {
  S.beat++;
  if (S.dancer && S.beat - S.dancer.start >= SPRITES.seq.length) { S.dancer = null; later(); }
  if (S.job && S.beat % 6 === 0) { const t = tapes.find((o) => o.song.id === S.job.id); if (t) paintTape(t); }
  if (host && booted) { const f = slottedTape()?.song.folder || null; if (f !== S.slotSaved) { S.slotSaved = f; store.set('slot', f); } }
  drawLCD();
}, 250);

let danceTimer = 0;
function later() {
  clearTimeout(danceTimer);
  const r = { often: [8, 25], normal: [40, 240] }[S.eggs]; if (!r) return;
  danceTimer = setTimeout(() => { S.dancer = { start: S.beat, x: 40 + Math.random() * 620 }; }, (r[0] + Math.random() * (r[1] - r[0])) * 1000);
}

// ---------------------------------------------------------------- pointer: keys, tapes, swinging
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
const liftPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -LIFT);
let held = null, dial = null;
const DETENT = 0.3; // radians of turn per click of the dial
const plusKey = KEYS.find((k) => k.id === 'plus');
function plusAngle(e) {
  const c = dev.localToWorld(new THREE.Vector3(plusKey.x, TOP + plusKey.h / 2, plusKey.z)).project(camera);
  return Math.atan2(e.clientY - (1 - c.y) / 2 * innerHeight, e.clientX - (c.x + 1) / 2 * innerWidth);
}
function turnDial(dir) { optStep(OPT_ROWS[S.setCursor], dir); thud(0.12); refresh(); }
function cast(e) { ndc.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1); ray.setFromCamera(ndc, camera); }
function liftPoint() { const v = new THREE.Vector3(); return ray.ray.intersectPlane(liftPlane, v) ? v : null; }

renderer.domElement.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  audio(); cast(e);
  if (S.keys) { if (kbd.pointerDown(ray, e)) renderer.domElement.setPointerCapture(e.pointerId); return; } // the keyboard is out
  if (S.mixer) { if (mxr.pointerDown(ray)) renderer.domElement.setPointerCapture(e.pointerId); return; } // so is the mixer
  if (S.overview) { ovw.pointerDown(ray); return; } // and the arranger
  if (S.mixview) { mvw.pointerDown(ray); return; } // and the meter
  if (S.sounds3d) { snd.pointerDown(ray); return; } // and the synth modules
  if (S.rebuild) { rcp.pointerDown(ray); return; } // and the checklist
  if (smp.active() && smp.pointerDown(ray, e)) { renderer.domElement.setPointerCapture(e.pointerId); refresh(); return; }
  if (imp.pointerDown(ray)) { renderer.domElement.setPointerCapture(e.pointerId); return; } // the imp, if he's about
  const hit = ray.intersectObjects([...keyMeshes, ...tapes.map((t) => t.mesh)], false)[0];
  if (!hit) return;
  const k = hit.object.userData.key, t = hit.object.userData.tape;
  if (k && k.id === 'plus' && S.view === 'options') { dial = { a: plusAngle(e), acc: 0 }; renderer.domElement.setPointerCapture(e.pointerId); return; }
  if (k) { k.down = true; sound.key(); press(k.id); renderer.domElement.setPointerCapture(e.pointerId); return; }
  if (t) {
    renderer.domElement.setPointerCapture(e.pointerId);
    const local = t.mesh.worldToLocal(hit.point.clone()); local.y = 0;
    local.x = clamp(local.x, -TW / 2 + 0.3, TW / 2 - 0.3); local.z = clamp(local.z, -TH / 2 + 0.3, TH / 2 - 0.3);
    const yaw0 = new THREE.Euler().setFromQuaternion(t.mesh.quaternion, 'YXZ').y;
    held = { t, local, x0: e.clientX, y0: e.clientY, moved: false, cursor: liftPoint() || hit.point.clone(), vel: new THREE.Vector3(), last: performance.now(),
      theta: 0, om: 0, roll: 0, pitch: 0, blend: 0, q0: t.mesh.quaternion.clone(), yaw0 };
  }
});
addEventListener('pointermove', (e) => {
  if (dial) {
    const a = plusAngle(e); let d = a - dial.a; d = Math.atan2(Math.sin(d), Math.cos(d)); dial.a = a;
    dial.acc += d; plusKey.spin = (plusKey.spin || 0) - d; plusKey.spinTo = null;
    while (dial.acc >= DETENT) { dial.acc -= DETENT; turnDial(1); }
    while (dial.acc <= -DETENT) { dial.acc += DETENT; turnDial(-1); }
    return;
  }
  if (S.keys && kbd.drag(e)) return; // turning a knob or a wheel
  if (S.mixer) { cast(e); if (!mxr.drag(ray)) renderer.domElement.style.cursor = mxr.hovering(ray); return; }
  if (S.overview) { cast(e); renderer.domElement.style.cursor = ovw.hovering(ray); return; }
  if (S.mixview) { cast(e); renderer.domElement.style.cursor = mvw.hovering(ray); return; }
  if (S.sounds3d) { cast(e); renderer.domElement.style.cursor = snd.hovering(ray); return; }
  if (S.rebuild) { cast(e); renderer.domElement.style.cursor = rcp.hovering(ray); return; }
  if (smp.dragging()) { if (!smp.jogTurn(e)) { cast(e); smp.drag(ray); } renderer.domElement.style.cursor = smp.hovering(ray) || 'default'; return; }
  cast(e);
  if (imp.held()) { imp.drag(liftPoint()); renderer.domElement.style.cursor = 'grabbing'; return; }
  if (S.keys) { renderer.domElement.style.cursor = kbd.hovering(ray); return; }
  if (!held) {
    const impOver = imp.hovering(ray); if (impOver) { renderer.domElement.style.cursor = impOver; return; }
    const over = smp.hovering(ray); if (over) { renderer.domElement.style.cursor = over; return; }
    const hit = ray.intersectObjects([...keyMeshes, ...tapes.map((t) => t.mesh)], false)[0];
    renderer.domElement.style.cursor = hit ? (hit.object.userData.tape ? 'grab' : 'pointer') : 'default';
    return;
  }
  const p = liftPoint(); if (!p) return;
  const now = performance.now(), dt = Math.max(1, now - held.last) / 1000;
  held.vel.lerp(p.clone().sub(held.cursor).divideScalar(dt), 0.5);
  held.cursor.copy(p); held.last = now;
  if (!held.moved && Math.hypot(e.clientX - held.x0, e.clientY - held.y0) > 5) {
    held.moved = true; renderer.domElement.style.cursor = 'grabbing';
    const t = held.t; t.anim = null; const wasSlot = t.place === 'slot'; t.place = 'held';
    if (wasSlot) drawLCD();
    restack();
  }
});
addEventListener('pointerup', (e) => {
  for (const k of KEYS) k.down = false;
  kbd.pointerUp(); smp.pointerUp(); mxr.pointerUp(); ovw.pointerUp(); mvw.pointerUp(); snd.pointerUp(); rcp.pointerUp();
  if (imp.pointerUp()) return;
  if (dial) { dial = null; plusKey.spinTo = Math.round(plusKey.spin / (Math.PI / 2)) * (Math.PI / 2); return; } // a + looks the same every quarter turn
  if (!held) return;
  const h = held; held = null; renderer.domElement.style.cursor = 'default';
  const t = h.t;
  if (!h.moved) {
    // first click selects (PLAY previews it); clicking the selected tape again loads or ejects it
    if (S.selected === t) { if (t.place === 'slot') ejectTape(); else if (t.song.status === 'ready') loadTape(t); else if (t.song.status === 'waiting') startWaiting(t); else { S.view = 'analyzing'; refresh(); } }
    select(t); return;
  }
  cast(e);
  const speed = Math.hypot(h.vel.x, h.vel.z);
  const fling = speed > 28 ? h.cursor.clone().addScaledVector(h.vel, 0.22) : null;
  if (fling) { fling.x = clamp(fling.x, -40, 32); fling.z = clamp(fling.z, -22, 24); }
  const land = fling || h.cursor;
  if (inBin(land) || inBin(h.cursor)) { select(t); trash(t); return; }
  const onDevice = !fling && ray.intersectObjects([body, plateMesh, lcdMesh, ...keyMeshes, ...(smp.active() ? smp.meshes : [])], false).length > 0;
  if (onDevice && t.song.status === 'ready') { loadTape(t); select(t); drawLCD(); return; }
  if (onDevice && t.song.status === 'waiting') { t.place = 'stack'; restack(); startWaiting(t); return; }
  if ((!fling && h.cursor.x < -20 && h.cursor.z < 6) || (onDevice && t.song.status !== 'ready')) { t.place = 'stack'; restack(); return; }
  t.place = 'desk';
  const yaw = h.yaw0 + h.theta, off = h.local.clone().applyQuaternion(Q(0, yaw, 0));
  const spot = clearSpot(land.x - off.x, land.z - off.z);
  const pose = deskPose(spot.x, spot.z, yaw); pose.p.y = deskHeight(t, spot.x, spot.z);
  if (fling) animate(t, pose, 0.45, 4, easeOut, () => thud(0.45));
  else animate(t, pose, 0.28, 0, easeIn, () => thud(0.35));
});

// the computer keyboard presses the device's own keys: ↑ ↓, Enter = OK, Delete = BACK; ← → turn the + dial
const KEYMAP = { ArrowUp: 'up', ArrowDown: 'down', Enter: 'ok', Backspace: 'back', Delete: 'back' };
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || confirmEl.classList.contains('open')) return;
  if (S.keys) { // on the keyboard: space plays, ← → jump a bar, Escape goes back
    if (e.key === ' ') { e.preventDefault(); if (!e.repeat) press('play'); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); kbd.seekBars(e.key === 'ArrowRight' ? 1 : -1); return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if (S.rebuild) { // on the checklist: ← → change step, ↑ ↓ scroll, Enter ticks it off, Escape goes back
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); audio(); rcp.step(e.key === 'ArrowRight' ? 1 : -1); return; }
    if (e.key === ' ') { e.preventDefault(); return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if (S.sounds3d) { // on the synth modules: ← → pick one, space auditions it, Escape goes back
    if (e.key === ' ') { e.preventDefault(); if (!e.repeat) press('play'); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); audio(); snd.select(e.key === 'ArrowRight' ? 1 : -1); return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if (S.mixview) { // on the meter: space plays, Escape goes back
    if (e.key === ' ') { e.preventDefault(); if (!e.repeat) press('play'); return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if (S.overview) { // on the arranger: ← → pick a section, space plays, Escape goes back
    if (e.key === ' ') { e.preventDefault(); if (!e.repeat) press('play'); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); audio(); ovw.select(e.key === 'ArrowRight' ? 1 : -1); return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if (S.mixer) { // on the mixer: ← → pick a strip, M mutes it, space plays, Escape goes back
    if (e.key === ' ') { e.preventDefault(); if (!e.repeat) press('play'); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); mxr.select(e.key === 'ArrowRight' ? 1 : -1); return; }
    if (e.key === 'm' || e.key === 'M') { mxr.mute(); return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if (S.sampler && S.view === 'sample') { // ← → nudge 10 ms (100 with shift), space plays, Escape puts it away
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); audio(); smp.nudge((e.key === 'ArrowRight' ? 1 : -1) * (e.shiftKey ? 0.1 : 0.01)); return; }
    if (e.key === ' ') { e.preventDefault(); if (!e.repeat) { audio(); press('play'); } return; }
    if (e.key === 'Escape') { press('back'); return; }
  }
  if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && S.view === 'options') {
    e.preventDefault(); audio(); const dir = e.key === 'ArrowRight' ? 1 : -1;
    plusKey.spinTo = (plusKey.spinTo ?? plusKey.spin ?? 0) - dir * Math.PI / 2; turnDial(dir); return;
  }
  const id = KEYMAP[e.key]; if (!id) return;
  e.preventDefault();
  if (e.repeat && (id === 'ok' || id === 'back')) return; // holding ▲▼ scrolls, holding OK doesn't repeat
  const k = KEYS.find((x) => x.id === id); audio(); k.down = true; sound.key(); press(id);
});
addEventListener('keyup', (e) => { const id = KEYMAP[e.key]; if (id) KEYS.find((x) => x.id === id).down = false; });
let wheelAcc = 0;
renderer.domElement.addEventListener('wheel', (e) => { // scrolling over + turns it too
  if (S.keys) { cast(e); if (kbd.wheel(ray, e)) e.preventDefault(); return; }
  if (S.mixer) { cast(e); if (mxr.wheel(ray, e)) e.preventDefault(); return; }
  if (S.rebuild) { cast(e); if (rcp.wheel(ray, e)) e.preventDefault(); return; }
  if (smp.active()) { cast(e); if (smp.wheel(ray, e)) { e.preventDefault(); return; } }
  if (S.view !== 'options') return;
  cast(e); if (ray.intersectObject(plusKey.mesh, false).length === 0) return;
  e.preventDefault(); wheelAcc += e.deltaY;
  while (Math.abs(wheelAcc) >= 50) { const dir = Math.sign(wheelAcc); wheelAcc -= dir * 50; plusKey.spinTo = (plusKey.spinTo ?? plusKey.spin ?? 0) - dir * Math.PI / 2; turnDial(dir); }
}, { passive: false });
addEventListener('dragover', (e) => e.preventDefault());
addEventListener('drop', async (e) => {
  e.preventDefault(); const f = e.dataTransfer?.files?.[0]; if (!f) return;
  if (!host) { newTape({ name: f.name.replace(/\.[^.]+$/, ''), url: URL.createObjectURL(f) }); return; }
  const track = await host.track(host.pathOf(f)).catch(() => null);
  if (track) newTape(track); else { popup('Can’t read that', 'Drop a song: MP3, WAV, FLAC, AIFF, OGG or M4A.'); refresh(); }
});

// ---------------------------------------------------------------- frame loop
let lastT = performance.now();
function frame() {
  const nowT = performance.now(), dt = Math.min(0.05, (nowT - lastT) / 1000); lastT = nowT;
  // rubber keys: a spring that overshoots, so a press squashes and wobbles back
  for (const k of KEYS) {
    const target = k.down ? 1 : 0;
    if (reduceMotion.matches) { k.p = target; k.v = 0; } else { k.v += (900 * (target - k.p) - 22 * k.v) * dt; k.p += k.v * dt; }
    const sink = k.sink || 0; // sinking into the body as the device turns into the keyboard
    k.mesh.scale.set(1 + 0.06 * k.p, Math.max(0.35, 1 - 0.42 * k.p) * (1 - 0.8 * sink), 1 + 0.06 * k.p);
    k.mesh.position.y = TOP + k.h / 2 - k.h * 0.21 * k.p - k.h * 0.9 * sink;
  }
  if (plusKey.spinTo != null) { plusKey.spin += (plusKey.spinTo - plusKey.spin) * Math.min(1, dt * (reduceMotion.matches ? 60 : 14)); if (Math.abs(plusKey.spinTo - plusKey.spin) < 0.001) { plusKey.spin = plusKey.spinTo; plusKey.spinTo = null; } }
  plusKey.mesh.rotation.y = plusKey.spin || 0;
  for (let i = anims.length - 1; i >= 0; i--) {
    const a = anims[i];
    if (a.t.anim !== a) { anims.splice(i, 1); continue; }
    a.time += dt; const u = Math.min(1, a.time / a.dur), e = a.ease(u);
    a.t.mesh.position.lerpVectors(a.p0, a.to.p, e); a.t.mesh.position.y += a.arc * Math.sin(Math.PI * u);
    a.t.mesh.quaternion.slerpQuaternions(a.q0, a.to.q, e);
    if (u >= 1) { anims.splice(i, 1); a.t.anim = null; a.onDone && a.onDone(); }
  }
  if (held && held.moved) {
    const h = held, t = h.t;
    h.vel.multiplyScalar(Math.exp(-7 * dt));
    const yaw = h.yaw0 + h.theta;
    const d = h.local.clone().applyQuaternion(Q(0, yaw, 0)).negate(), len = Math.hypot(d.x, d.z) || 1;
    // the tape hangs from where it was grabbed and trails behind the motion
    const torque = (d.x * h.vel.z - d.z * h.vel.x) / len;
    if (reduceMotion.matches) { h.theta = 0; h.om = 0; } else { h.om += (0.55 * torque - 30 * h.theta - 4.5 * h.om) * dt; h.theta = clamp(h.theta + h.om * dt, -1.3, 1.3); }
    h.roll += (clamp(-h.vel.x * 0.008, -0.45, 0.45) - h.roll) * Math.min(1, dt * 10);
    h.pitch += (clamp(h.vel.z * 0.008, -0.45, 0.45) - h.pitch) * Math.min(1, dt * 10);
    h.blend = Math.min(1, h.blend + dt / 0.16);
    const qh = Q(h.pitch, h.yaw0 + h.theta, h.roll);
    t.mesh.quaternion.slerpQuaternions(h.q0, qh, easeOut(h.blend));
    t.mesh.position.copy(h.cursor).sub(h.local.clone().applyQuaternion(t.mesh.quaternion));
  }
  led.scale.setScalar(1 + 0.08 * Math.sin(performance.now() / 600));
  if ((S.playing && (S.view === 'preview' || S.view === 'notes')) || (S.art && S.view === 'home') || S.view === 'sample') drawLCD();
  kbd.update(dt); smp.update(dt); mxr.update(dt); ovw.update(dt); mvw.update(dt); snd.update(dt); rcp.update(dt); imp.update(dt); homeMusic.tick();
  if (S.sampler) paintKeys(); // PLAY and OK follow the sampler
  composer.render();
  requestAnimationFrame(frame);
}

// ---------------------------------------------------------------- start
await Promise.all(['600 40px Caveat', '40px VT323', '600 20px Cinzel', 'italic 500 40px "Cormorant Garamond"'].map((f) => document.fonts.load(f)));
loadOpts(); outlineMat.color.set(S.accent);
makeComposer(); fit();
for (const k of KEYS) { const tex = keyTop(k); k.topMat.map = tex.map; k.topMat.emissiveMap = tex.emissiveMap; k.topMat.needsUpdate = true; }
drawPlate();
dev.updateMatrixWorld(true);
const place = (t, where) => { const pose = where === 'slot' ? slotPose() : where === 'desk' ? deskPose(-9, 23, 0.35) : stackPose(0, t.song.id); t.place = where; t.anim = null; t.mesh.position.copy(pose.p); t.mesh.quaternion.copy(pose.q); };
if (host) {
  host.on((e) => { if (e.kind === 'job') S.job?.run.feed(e.line); else if (e.kind === 'setup') { if (S.setup) Object.assign(S.setup, { pct: e.pct, step: e.step }); } else S.run?.lines.push(e.line); });
  const info = await host.info(); host.isWindows = info.platform === 'win32'; S.ready = info.ready; host.testing = info.testing;
  if (['new', 'update'].includes(info.setup)) { S.setup = { kind: info.setup, running: false, pct: 0, step: '', why: '' }; S.view = 'setup'; }
  await syncLibrary();
  for (const path of store.get('waiting') || []) { // tracks still waiting their turn from last time
    const track = await host.track(path).catch(() => null); if (!track) continue;
    const folder = await host.resultsFolder(path, S.saveDir); if (!tapes.some((t) => t.song.folder === folder)) addTape(newSong(track.name, { folder, path, src: fileUrl(path) }));
  }
  for (const t of tapes) place(t, 'stack');
  const was = tapes.find((t) => t.song.status === 'ready' && t.song.folder === store.get('slot')); if (was) place(was, 'slot');
  addEventListener('focus', () => { if (!S.job) syncLibrary().then(refresh); });
  if (S.ready && !info.testing) giveExample();
} else for (const [more, where] of [
  [{ title: 'ETHANOL', meta: '120 BPM · C♯ minor', lufs: '-8.4', status: 'ready', src: 'audio/ETHANOL.mp3', notes: 'audio/ETHANOL.notes.json' }, 'slot'],
  [{ title: 'example track', meta: '140 BPM · F minor', lufs: '-10.1', status: 'ready', src: 'audio/example_track.wav', notes: 'notes/example_track.json' }, 'stack'],
  [{ title: 'late night idea', meta: 'ready to open', status: 'ready' }, 'stack'],
  [{ title: 'type beat (ref)', meta: 'ready to open', status: 'ready' }, 'desk'],
]) place(makeTape(newSong(more.title, more), where), where);
restack();
for (const a of anims) { a.dur = 0.001; }
booted = true;
refresh(); later();
frame();
if (host) window.device = { quiet: () => { S.eggs = 'off'; S.musicOn = S.sounds = S.askSave = false; later(); imp.later(); }, S, tapes, press, refresh, sync: syncLibrary, newTape, throwAway, views: () => ({ kbd, mxr, ovw, mvw, snd, rcp, smp }), loadTape, slotted: slottedTape, player }; // for the self-test

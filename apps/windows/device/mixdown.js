// MIX: the device morphs into a mastering meter. A big backlit loudness dial with a real needle (it rests on the
// song's measured LUFS, and swings with the music while it plays), six lit columns for how the energy splits from
// sub to highs, a width light under each, displays for true peak, loudness range and punch, and a screen that
// steps through the breakdown's mix notes in plain words.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { canvasTex, edgeGlow, rubberFace, slab, copyFinish, topPlate } from './keyboard.js';
import { loadNotes } from './notes.js';

export const MV = { W: 50, D: 30, FX: 22, FZ: 11.5, view: { look: new THREE.Vector3(7, 0, 0.5), v: 40, h: 62 } };
const PL = { w: MV.W - 0.2, d: MV.D - 0.2 }, PX = 40;
const DIAL = { x: -12, z: -6.4, w: 20, d: 12 }, DIAL_PX = [1200, 720], PIVOT = { x: -12, z: -1.3 }, NEEDLE = 9.2;
const LUFS = [-24, 0], SWEEP = 1.05; // the dial's range, and half its swing in radians
const READS = [{ id: 'tp', x: 5.6, label: 'TRUE PEAK' }, { id: 'lra', x: 13.3, label: 'RANGE' }, { id: 'plr', x: 21.0, label: 'PUNCH' }];
const READ = { z: -10.9, w: 6.9, d: 3.8 }, READ_PX = [414, 228];
const BANDS = [['sub', 'SUB', 20, 60], ['bass', 'BASS', 60, 250], ['low mids', 'LO MID', 250, 500], ['mids', 'MID', 500, 2000], ['upper mids', 'HI MID', 2000, 6000], ['highs', 'HIGH', 6000, 20000]];
const COL = { x0: 3.2, dx: 3.86, top: -6.9, bottom: 3.6, segs: 12 }, WIDTH_Z = 7.3;
const NOTES = { x: -13, z: 7.3, w: 18, d: 6.8 }, NOTES_PX = [1080, 408];
const OFF = new THREE.Color('#141417');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), clamp01 = (v) => clamp(v, 0, 1);
const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
const signed = (v, d = 1) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);

export function createMixView(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const mv = new THREE.Group(); mv.position.copy(ctx.dev.position); mv.rotation.x = ctx.dev.rotation.x; mv.visible = false; ctx.scene.add(mv);
  const parts = new THREE.Group(); mv.add(parts);
  const st = { m: 0, lastM: 0, dir: 0, open: false, tapeId: undefined, loading: '', master: null, note: 0, needle: LUFS[0], live: null, liveBands: null, an: null, hist: [] };
  const pick = [];

  // ---- the body
  const plate = canvasTex(PL.w * PX, PL.d * PX);
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(slab(MV.W, DH, MV.D, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; mv.add(body);
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.3), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; mv.add(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-MV.FX, -MV.FZ], [MV.FX, -MV.FZ], [-MV.FX, MV.FZ], [MV.FX, MV.FZ]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); mv.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(MV.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, MV.D / 2 - 0.9); mv.add(strip);
  const ledGeo = new THREE.SphereGeometry(0.16, 12, 8);
  const pwr = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); pwr.position.set(22.4, TOP + 0.06, 12.8); parts.add(pwr);

  // ---- the loudness dial: a backlit cream face under glass, and a real needle
  const dial = canvasTex(...DIAL_PX), dialMat = new THREE.MeshBasicMaterial({ map: dial.tex, toneMapped: false });
  const dialMesh = new THREE.Mesh(new THREE.PlaneGeometry(DIAL.w, DIAL.d), dialMat); dialMesh.rotation.x = -Math.PI / 2; dialMesh.position.set(DIAL.x, TOP + 0.01, DIAL.z); mv.add(dialMesh);
  const dialGlass = new THREE.Mesh(new THREE.PlaneGeometry(DIAL.w, DIAL.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.06, clearcoat: 1 }));
  dialGlass.rotation.x = -Math.PI / 2; dialGlass.position.set(DIAL.x, TOP + 0.4, DIAL.z); mv.add(dialGlass);
  const needle = new THREE.Group(); needle.position.set(PIVOT.x, TOP + 0.12, PIVOT.z); parts.add(needle);
  const needleMat = new THREE.MeshStandardMaterial({ color: '#16161a', roughness: 0.5 });
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.05, NEEDLE), needleMat); arm.position.z = -NEEDLE / 2; arm.castShadow = true; needle.add(arm);
  const hub = new THREE.Mesh(made.hub() || new THREE.CylinderGeometry(0.55, 0.6, 0.3, 32), new THREE.MeshStandardMaterial({ color: '#202024', roughness: 0.4, metalness: 0.6 })); hub.position.y = 0.05; needle.add(hub);
  const angleOf = (lufs) => -(((clamp(lufs, LUFS[0], LUFS[1]) - LUFS[0]) / (LUFS[1] - LUFS[0])) * 2 - 1) * SWEEP; // turning it about y: left is quiet, right is loud

  // ---- the small displays and the notes screen
  for (const r of READS) {
    r.scr = canvasTex(...READ_PX); r.mat = new THREE.MeshBasicMaterial({ map: r.scr.tex, toneMapped: false });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(READ.w, READ.d), r.mat); m.rotation.x = -Math.PI / 2; m.position.set(r.x, TOP + 0.01, READ.z); mv.add(m);
  }
  const notesScr = canvasTex(...NOTES_PX), notesMat = new THREE.MeshBasicMaterial({ map: notesScr.tex, toneMapped: false });
  const notesMesh = new THREE.Mesh(new THREE.PlaneGeometry(NOTES.w, NOTES.d), notesMat); notesMesh.rotation.x = -Math.PI / 2; notesMesh.position.set(NOTES.x, TOP + 0.01, NOTES.z);
  notesMesh.userData.mv = { type: 'notes' }; mv.add(notesMesh); pick.push(notesMesh);
  for (const s of [...READS.map((r) => ({ x: r.x, z: READ.z, w: READ.w, d: READ.d })), NOTES]) {
    const gl = new THREE.Mesh(new THREE.PlaneGeometry(s.w, s.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 }));
    gl.rotation.x = -Math.PI / 2; gl.position.set(s.x, TOP + 0.05, s.z); mv.add(gl);
  }

  // ---- band columns: how much of the energy sits in each band, and a width light under each
  const segGeo = new THREE.BoxGeometry(1.7, 0.08, 0.58), dotGeo = new THREE.BoxGeometry(0.42, 0.08, 0.42);
  const cols = BANDS.map(([id, name], i) => {
    const x = COL.x0 + i * COL.dx, segs = [], dots = [];
    for (let k = 0; k < COL.segs; k++) { const m = new THREE.Mesh(segGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); m.position.set(x, TOP + 0.04, COL.bottom - k * (COL.bottom - COL.top) / (COL.segs - 1)); parts.add(m); segs.push(m); }
    for (let k = -2; k <= 2; k++) { const m = new THREE.Mesh(dotGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); m.position.set(x + k * 0.56, TOP + 0.04, WIDTH_Z); parts.add(m); dots.push({ m, k }); }
    return { id, name, x, segs, dots, live: 0 };
  });

  // ---- rubber keys: ▲ ▼ step through the notes, PLAY
  const rubberGlow = edgeGlow(64, 256), CTL = [
    { id: 'up', text: '▲', x: -1.3, z: 5.4, w: 2.2, d: 2.0 }, { id: 'down', text: '▼', x: -1.3, z: 9.2, w: 2.2, d: 2.0 },
    { id: 'play', text: 'PLAY', x: 18.8, z: 11.4, w: 4.4, d: 2.3, tall: true },
  ];
  for (const c of CTL) {
    const t = canvasTex(Math.round(c.w * 64), Math.round(c.d * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, true);
    g.fillStyle = '#2a2a2e'; g.font = `600 ${c.text.length > 1 ? 38 : 44}px Cinzel`; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(c.text, t.c.width / 2, t.c.height / 2 + 2); t.tex.needsUpdate = true;
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color('#ffffff'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: '#d8d6d0' });
    c.h = c.tall ? 0.95 : 0.55;
    const mesh = new THREE.Mesh(made.pad(c.w, c.h, c.d) || new RoundedBoxGeometry(c.w, c.h, c.d, 4, Math.min(0.32, c.h / 2 - 0.02)), [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.mv = { type: 'ctl', c }; parts.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, p: 0, v: 0, down: false });
  }

  // ---- the printed top
  function drawPlate() {
    copyFinish(plateMat, ctx.bodyMat);
    const b = ctx.body(), g = plate.g, W = plate.c.width, H = plate.c.height, m = st.master;
    const P = (x, z) => [(x + PL.w / 2) * PX, (z + PL.d / 2) * PX];
    g.fillStyle = b.albedo; g.fillRect(0, 0, W, H);
    if (b.brushed) for (let y = 0; y < H; y++) { g.fillStyle = `rgba(${(y * 7919) % 2 ? '255,255,255' : '0,0,0'},${(((y * 104729) % 70) / 1000).toFixed(3)})`; g.fillRect(0, y, W, 1); }
    const well = (x, z, w, d, r, deep) => {
      const [px, py] = P(x - w / 2, z - d / 2);
      g.save(); g.fillStyle = deep ? '#0b0b0d' : b.well; g.beginPath(); g.roundRect(px, py, w * PX, d * PX, r * PX); g.fill();
      g.clip(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 16; g.shadowOffsetY = 6; g.lineWidth = 12; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke(); g.restore();
    };
    well(DIAL.x, DIAL.z, DIAL.w + 1.2, DIAL.d + 1.2, 0.9);
    for (const r of READS) well(r.x, READ.z, READ.w + 0.8, READ.d + 0.8, 0.5);
    well(NOTES.x, NOTES.z, NOTES.w + 0.9, NOTES.d + 0.9, 0.6);
    for (const c of CTL) well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
    for (const c of cols) { well(c.x, (COL.top + COL.bottom) / 2, 2.2, COL.bottom - COL.top + 1.0, 0.3, true); well(c.x, WIDTH_Z, 3.1, 0.9, 0.3, true); }
    g.fillStyle = b.ink; g.font = '600 16px Cinzel'; g.letterSpacing = '3px'; g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const c of cols) {
      g.fillText(c.name, ...P(c.x, COL.bottom + 1.15));
      const share = m?.balance?.[c.id]; if (share != null) { g.font = '600 15px Cinzel'; g.fillText(Math.round(share * 100) + '%', ...P(c.x, COL.bottom + 2.0)); g.font = '600 16px Cinzel'; }
    }
    g.textAlign = 'left'; g.fillText('ENERGY', ...P(COL.x0 - 1.1, COL.top - 1.3)); g.fillText('WIDTH', ...P(COL.x0 - 1.1, WIDTH_Z + 1.15));
    g.textAlign = 'right'; g.fillText('MONO · WIDE', ...P(COL.x0 + 5 * COL.dx + 1.5, WIDTH_Z + 1.15));
    g.fillStyle = b.logo; g.font = 'italic 500 54px "Cormorant Garamond"'; g.letterSpacing = '0px'; g.textAlign = 'left';
    g.fillText('utopia.lab', ...P(2.0, 12.2));
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.fillText('MIX', ...P(9.4, 12.25));
    plate.tex.needsUpdate = true;
  }

  // ---- the dial face: printed scale, zones, and a mark where the song sits
  function drawDial(lightUp) {
    const g = dial.g, [W, H] = DIAL_PX, m = st.master, acc = ctx.accent();
    const cx = ((PIVOT.x - (DIAL.x - DIAL.w / 2)) / DIAL.w) * W, cy = ((PIVOT.z - (DIAL.z - DIAL.d / 2)) / DIAL.d) * H, R = (NEEDLE / DIAL.d) * H;
    const bg = g.createRadialGradient(cx, cy, 20, cx, cy, R * 1.25); bg.addColorStop(0, '#fbf6e9'); bg.addColorStop(1, '#e7dcc2'); g.fillStyle = bg; g.fillRect(0, 0, W, H);
    const at = (lufs, r) => { const a = -angleOf(lufs); return [cx + Math.sin(a) * r, cy - Math.cos(a) * r]; };
    g.lineCap = 'butt';
    const band = (a, b, r, w, color) => { g.beginPath(); g.lineWidth = w; g.strokeStyle = color; g.arc(cx, cy, r, -Math.PI / 2 + -angleOf(a), -Math.PI / 2 + -angleOf(b)); g.stroke(); };
    band(LUFS[0], LUFS[1], R * 0.86, 4, '#2b251c');
    band(-9, -6, R * 0.9, 26, acc); // where most trap and drill sits
    band(-6, 0, R * 0.9, 26, '#c9503f'); // louder than that: red, like a real meter
    for (let v = LUFS[0]; v <= LUFS[1]; v++) {
      const major = [-24, -18, -14, -9, -6, 0].includes(v), [x0, y0] = at(v, R * 0.86), [x1, y1] = at(v, R * (major ? 0.74 : 0.8));
      g.beginPath(); g.lineWidth = major ? 4 : 2; g.strokeStyle = '#2b251c'; g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
      if (major) { const [tx, ty] = at(v, R * 0.66); g.fillStyle = '#2b251c'; g.font = '600 38px Cinzel'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(String(v).replace('-', '−'), tx, ty); }
    }
    { const [tx, ty] = at(-14, R * 1.0); g.font = '600 24px Cinzel'; g.letterSpacing = '3px'; g.fillStyle = '#2b251c'; g.fillText('STREAMING', tx, ty - 14); }
    { const [tx, ty] = at(-7.5, R * 1.0); g.fillText('TRAP · DRILL', tx - 30, ty - 20); }
    g.letterSpacing = '4px'; g.font = '600 40px Cinzel'; g.fillStyle = '#2b251c'; g.textAlign = 'left'; g.fillText('LUFS', 44, H - 92);
    g.font = '500 26px Cinzel'; g.fillStyle = '#6b604c';
    g.fillText(st.live != null ? 'LIVE · ROUGH' : m?.lufs != null ? 'THE WHOLE SONG' : st.loading || 'NO MIX DATA', 44, H - 50);
    if (m?.lufs != null) { g.textAlign = 'right'; g.font = '600 40px Cinzel'; g.fillStyle = '#2b251c'; g.fillText(String(m.lufs.toFixed(1)).replace('-', '−'), W - 44, H - 92); g.font = '500 26px Cinzel'; g.fillStyle = '#6b604c'; g.fillText('MEASURED', W - 44, H - 50); }
    if (m?.lufs != null) { // a small mark at the measured value, so the live needle has something to come back to
      const [x0, y0] = at(m.lufs, R * 0.93), [x1, y1] = at(m.lufs, R * 1.04); g.beginPath(); g.lineWidth = 8; g.strokeStyle = acc; g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
    }
    g.letterSpacing = '0px'; g.textAlign = 'left';
    dial.tex.needsUpdate = true; dialMat.color.setScalar(0.25 + 0.75 * lightUp);
  }
  function drawReads() {
    const m = st.master, acc = ctx.accentHi();
    for (const r of READS) {
      const g = r.scr.g, [W, H] = READ_PX;
      g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.letterSpacing = '0px';
      g.font = '36px VT323'; g.fillStyle = '#8a86a3'; g.textAlign = 'left'; g.fillText(r.label, 20, 46);
      let big = '--', unit = '', warn = false;
      if (m) {
        if (r.id === 'tp' && m.true_peak_db != null) { big = signed(m.true_peak_db); unit = 'dBTP'; warn = m.true_peak_db > -1; }
        if (r.id === 'lra' && m.loudness_range_lu != null) { big = m.loudness_range_lu.toFixed(1); unit = 'LU'; }
        if (r.id === 'plr' && m.peak_to_loudness_db != null) { big = m.peak_to_loudness_db.toFixed(1); unit = 'dB'; }
      }
      g.textAlign = 'right'; g.font = '104px VT323'; g.fillStyle = warn ? '#ff8a78' : m ? acc : '#3a3850'; g.fillText(big, W - 20, 168);
      g.font = '34px VT323'; g.fillStyle = '#6d6a84'; g.fillText(warn ? unit + ' · over −1' : unit, W - 20, 212); g.textAlign = 'left';
      r.scr.tex.needsUpdate = true;
    }
  }
  function drawNotes() {
    const g = notesScr.g, [W, H] = NOTES_PX, notes = st.master?.notes || [];
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.letterSpacing = '0px';
    g.font = '38px VT323'; g.fillStyle = '#8a86a3'; g.fillText(notes.length ? 'WHAT THE MIX DOES · ' + (st.note + 1) + '/' + notes.length : 'WHAT THE MIX DOES', 26, 52);
    g.font = '48px VT323'; g.fillStyle = '#e9e7f0';
    let y = 112, line = '';
    for (const w of String(notes[st.note] || st.loading || 'No mix notes for this tape.').split(' ')) {
      if (line && g.measureText(line + ' ' + w).width > W - 52) { g.fillText(line, 26, y); y += 50; line = w; } else line = line ? line + ' ' + w : w;
    }
    if (line) g.fillText(line, 26, y);
    g.font = '30px VT323'; g.fillStyle = '#6d6a84'; g.fillText('▲▼ next note · PLAY to hear it · BACK home', 26, H - 22);
    notesScr.tex.needsUpdate = true;
  }

  // ---- the song
  const tape = () => ctx.tape();
  async function watchTape() {
    const t = tape(), id = t ? t.song.key : null;
    if (id === st.tapeId) return;
    st.tapeId = id; st.resume = 0; st.master = null; st.note = 0; st.loading = t ? 'reading…' : 'Slot a tape';
    if (!t) { drawPlate(); return; }
    const d = await loadNotes(t.song);
    if (tape() !== t) return;
    st.master = d?.master?.lufs != null ? d.master : null; st.loading = st.master ? '' : 'No mix data for this tape.';
    drawPlate();
  }
  const playing = () => !!S.playing && S.playing === tape() && !ctx.player.paused;
  function toggle() {
    const t = tape(); if (!t) return;
    if (playing()) { st.resume = ctx.player.currentTime; ctx.stop(); } else ctx.play(t, { at: st.resume || 0 });
  }
  function listen(dt) { // a rough short-term loudness and band split from what's playing
    if (!playing()) { st.live = null; st.hist = []; for (const c of cols) c.live = 0; return; }
    const tap = ctx.tap(); if (!tap) return;
    const a = ctx.audio();
    if (!st.an || st.anFrom !== tap) { st.an = a.createAnalyser(); st.an.fftSize = 4096; st.an.smoothingTimeConstant = 0.6; tap.connect(st.an); st.anFrom = tap; }
    const td = new Float32Array(st.an.fftSize); st.an.getFloatTimeDomainData(td);
    let sum = 0; for (const v of td) sum += v * v; st.hist.push(sum / td.length); if (st.hist.length > Math.round(3 / Math.max(dt, 0.016))) st.hist.shift();
    const ms = st.hist.reduce((x, y) => x + y, 0) / st.hist.length; st.live = ms > 0 ? 10 * Math.log10(ms) - 0.7 : LUFS[0];
    const fd = new Float32Array(st.an.frequencyBinCount); st.an.getFloatFrequencyData(fd);
    const hz = a.sampleRate / st.an.fftSize, power = BANDS.map(([, , lo, hi]) => { let p = 0; for (let i = Math.ceil(lo / hz); i < Math.min(fd.length, hi / hz); i++) p += Math.pow(10, fd[i] / 10); return p; });
    const total = power.reduce((x, y) => x + y, 0) || 1;
    cols.forEach((c, i) => { c.live += (power[i] / total - c.live) * Math.min(1, dt * 8); });
  }

  // ---- open and close
  function open() { if (st.dir > 0 || st.m === 1) return; S.mixview = true; st.dir = 1; watchTape(); drawPlate(); ctx.click(); }
  function close() { if (st.dir < 0 || st.m === 0) return; if (playing()) ctx.stop(); st.dir = -1; st.open = false; ctx.click(); }

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.mixview = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m), MV); st.lastM = m; }
    mv.visible = m >= 0.5;
    if (!mv.visible) return;
    if (S.mixview && st.dir >= 0) watchTape();
    const appear = (m - 0.5) / 0.5, accent = new THREE.Color(ctx.accent()), glow = S.glow;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const rise = smooth((appear - 0.25) / 0.5); parts.position.y = -1.3 * (1 - rise); parts.visible = rise > 0;
    const lightUp = smooth((appear - 0.6) / 0.3);
    for (const r of READS) r.mat.color.setScalar(lightUp); notesMat.color.setScalar(lightUp);
    pwr.material.color.copy(accent.clone().multiplyScalar(4 * glow * lightUp));
    listen(dt);
    // the needle: a damped spring towards the live level, or the song's measured level when stopped; it starts at rest
    const target = !st.open ? LUFS[0] : st.live != null ? st.live : st.master?.lufs ?? LUFS[0];
    st.nv = (st.nv || 0) + ((target - st.needle) * 60 - (st.nv || 0) * 11) * Math.min(dt, 0.03); st.needle += st.nv * Math.min(dt, 0.03);
    needle.rotation.y = angleOf(st.needle);
    // the columns: the song's split, lit softly; while playing, a bright light rides at the live level
    const shares = BANDS.map(([id]) => st.master?.balance?.[id] ?? 0), top = Math.sqrt(Math.max(...shares, 1e-6));
    cols.forEach((c, i) => {
      const n = st.master ? Math.max(1, Math.round((Math.sqrt(shares[i]) / top) * COL.segs)) : 0, live = playing() ? Math.round(Math.sqrt(c.live) / top * COL.segs) : -1;
      c.segs.forEach((s, k) => s.material.color.copy(k === live - 1 ? new THREE.Color('#ffffff').multiplyScalar(Math.min(2.2, 1.9 * glow) * lightUp) : k < n ? accent.clone().multiplyScalar((2.2 + k * 0.35) * glow * lightUp) : OFF));
      const w = st.master?.width?.[c.id] ?? 0, spread = st.master ? (w < 0.02 ? 0 : w < 0.1 ? 1 : 2) : -1; // mono lights the middle; wider lights out to the sides
      c.dots.forEach(({ m: d, k }) => d.material.color.copy(Math.abs(k) <= spread ? accent.clone().multiplyScalar((k === 0 ? 6 : 3.5) * glow * lightUp) : OFF));
    });
    for (const c of CTL) {
      const level = (c.id === 'play' && playing() ? 1 : 0) * glow * lightUp;
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.4 * level; c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 5 * level;
      c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * Math.min(dt, 0.03); c.p += c.v * Math.min(dt, 0.03); c.mesh.position.y = TOP + c.h / 2 - Math.max(-0.05, c.p) * 0.28;
    }
    drawDial(lightUp); drawReads(); drawNotes();
  }

  function step(d) { const n = st.master?.notes?.length || 0; if (n) { st.note = (st.note + d + n) % n; ctx.click(); } }
  function pointerDown(ray) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.mv; if (!u) return false;
    if (u.type === 'ctl') { u.c.down = true; if (u.c.id === 'play') { ctx.click(); toggle(); } else step(u.c.id === 'up' ? -1 : 1); return true; }
    if (u.type === 'notes') { step(1); return true; }
    return false;
  }
  function pointerUp() { for (const c of CTL) c.down = false; }
  function key(id) {
    if (id === 'back') return close();
    if (id === 'play') { ctx.click(); return toggle(); }
    if (id === 'up' || id === 'down' || id === 'ok') step(id === 'up' ? -1 : 1);
  }
  const hovering = (ray) => (st.open && ray.intersectObjects(pick, false).length ? 'pointer' : 'default');
  const info = () => ({ open: st.open, loading: st.loading, lufs: st.master?.lufs, needle: +st.needle.toFixed(2), note: st.note, notes: st.master?.notes?.length || 0, live: st.live });
  return { open, close, update, pointerDown, pointerUp, key, step, hovering, info, restyle: drawPlate, active: () => st.m > 0 };
}

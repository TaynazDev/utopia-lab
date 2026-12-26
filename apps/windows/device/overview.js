// OVERVIEW: the device morphs into an arranger. One backlit pad per section, as long as its bars, with LED rows
// under it showing which parts play in each bar, a row of bar lights that follows the song, big displays for
// BPM, KEY and LENGTH, and the first four chords on keycaps you can press to hear.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { canvasTex, edgeGlow, rubberFace, slab, copyFinish, topPlate } from './keyboard.js';
import { loadNotes } from './notes.js';

export const OV = { W: 60, D: 30, FX: 27, FZ: 11.5, view: { look: new THREE.Vector3(7, 0, 0.5), v: 42, h: 72 } };
const PL = { w: OV.W - 0.2, d: OV.D - 0.2 }, PX = 40;
const DISPLAYS = [{ id: 'bpm', x: -17, label: 'BPM' }, { id: 'key', x: -1.5, label: 'KEY' }, { id: 'len', x: 14, label: 'LENGTH' }];
const DISP = { z: -10.2, w: 13.6, d: 5.2 }, DISP_PX = [816, 312];
const TL = { x0: -22.5, x1: 27.4 }, BAR_Z = -5.4, PAD = { z: -2.6, d: 3.0 }; // the timeline, left to right
const ROWS = [['drums', 'DRUMS'], ['808', '808'], ['synths', 'SYNTHS'], ['vocals', 'VOCALS']], ROW_Z0 = 1.3, ROW_DZ = 1.25;
const CHORD = { x0: -18.5, dx: 7.4, z: 10.2, w: 6.6, d: 3.2 }, PLAY = { x: 15.6, z: 10.2 };
const OFF = new THREE.Color('#141417');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), clamp01 = (v) => clamp(v, 0, 1);
const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
const fmt = (t) => { t = Math.max(0, t || 0); const m = Math.floor(t / 60), s = t - m * 60; return m + ':' + s.toFixed(1).padStart(4, '0'); };
const shortKey = (k = '') => k.replace(' minor', 'm').replace(' major', '');

export function createOverview(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const ov = new THREE.Group(); ov.position.copy(ctx.dev.position); ov.rotation.x = ctx.dev.rotation.x; ov.visible = false; ctx.scene.add(ov);
  const parts = new THREE.Group(); ov.add(parts); // everything that rises out of the top as it opens
  const song = new THREE.Group(); parts.add(song); // the pads and lights made for this song
  const st = { m: 0, lastM: 0, dir: 0, open: false, tapeId: undefined, loading: '', d: null, o: null, bars: 0, sel: 0, pos: 0, pads: [], leds: [], rows: [], chords: [], flash: [] };
  const pick = [];

  // ---- the body
  const plate = canvasTex(PL.w * PX, PL.d * PX);
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(slab(OV.W, DH, OV.D, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; ov.add(body);
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.3), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; ov.add(plateMesh);
  plateMesh.userData.ov = { type: 'top' }; pick.push(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-OV.FX, -OV.FZ], [OV.FX, -OV.FZ], [-OV.FX, OV.FZ], [OV.FX, OV.FZ]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); ov.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(OV.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, OV.D / 2 - 0.9); ov.add(strip);
  const ledGeo = new THREE.SphereGeometry(0.16, 12, 8);
  const pwr = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); pwr.position.set(26.2, TOP + 0.06, -12.4); parts.add(pwr);

  // ---- the three displays
  for (const d of DISPLAYS) {
    d.scr = canvasTex(...DISP_PX); d.mat = new THREE.MeshBasicMaterial({ map: d.scr.tex, toneMapped: false });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(DISP.w, DISP.d), d.mat); m.rotation.x = -Math.PI / 2; m.position.set(d.x, TOP + 0.01, DISP.z); ov.add(m);
    const gl = new THREE.Mesh(new THREE.PlaneGeometry(DISP.w, DISP.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 }));
    gl.rotation.x = -Math.PI / 2; gl.position.set(d.x, TOP + 0.05, DISP.z); ov.add(gl);
  }

  // ---- rubber keys, the same rubber as everywhere else
  const rubberGlow = edgeGlow(64, 256);
  function rubberKey(c, draw) {
    const t = canvasTex(Math.max(16, Math.round(c.w * 64)), Math.round(c.d * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, c.white !== false);
    g.fillStyle = c.white !== false ? '#2a2a2e' : '#c6c7cc'; g.textAlign = 'center'; g.textBaseline = 'middle'; draw(g, t.c.width, t.c.height); t.tex.needsUpdate = true;
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color('#ffffff'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: '#d8d6d0' });
    c.h = c.tall ? 0.95 : 0.55;
    const mesh = new THREE.Mesh(made.pad(c.w, c.h, c.d) || new RoundedBoxGeometry(c.w, c.h, c.d, 4, Math.min(0.32, c.h / 2 - 0.02, c.w / 2 - 0.02)), [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.ov = { type: c.type, c };
    Object.assign(c, { mesh, topMat, sideMat, tex: t.tex, p: 0, v: 0, down: false });
    return mesh;
  }
  const play = { type: 'play', x: PLAY.x, z: PLAY.z, w: 4.2, d: 2.4, tall: true };
  parts.add(rubberKey(play, (g, w, h) => { g.font = '600 38px Cinzel'; g.letterSpacing = '4px'; g.fillText('PLAY', w / 2, h / 2 + 2); })); pick.push(play.mesh);

  // ---- this song: section pads, bar lights, part rows and chord keycaps
  const barLen = () => (60 / st.d.bpm) * (st.d.beatsPerBar || 4);
  const barTime = (b) => st.d.barOne + (b - 1) * barLen(); // bar b (from 1) starts here
  const barW = () => (TL.x1 - TL.x0) / st.bars;
  const barX = (b) => TL.x0 + (b - 0.5) * barW(); // the centre of bar b
  function clearSong() {
    for (const o of [...song.children]) { song.remove(o); o.geometry?.dispose(); for (const m of [].concat(o.material || [])) { m.map?.dispose(); m.dispose(); } }
    for (const c of st.pads.concat(st.chords)) c.tex?.dispose();
    pick.length = 0; pick.push(plateMesh, play.mesh);
    Object.assign(st, { pads: [], leds: [], rows: [], chords: [] });
  }
  function buildSong() {
    clearSong();
    const o = st.o, segGeo = new THREE.BoxGeometry(Math.min(0.95, barW() * 0.7), 0.08, 0.46);
    st.pads = o.sections.map((s, i) => {
      const n = s.bars[1] - s.bars[0] + 1, c = { type: 'pad', i, s, x: TL.x0 + (s.bars[0] - 1 + n / 2) * barW(), z: PAD.z, w: n * barW() - 0.3, d: PAD.d };
      song.add(rubberKey(c, (g, w, h) => {
        const name = s.name.toUpperCase(), big = w > 250;
        g.font = `600 ${big ? 46 : 32}px Cinzel`; g.letterSpacing = big ? '4px' : '1px';
        g.fillText(w > 120 ? name : name[0], w / 2, h / 2 - (w > 160 ? 18 : 0));
        if (w > 160) { g.font = '500 30px Cinzel'; g.letterSpacing = '2px'; g.fillStyle = '#6b6a70'; g.fillText(s.bars[0] === s.bars[1] ? 'BAR ' + s.bars[0] : s.bars[0] + '–' + s.bars[1], w / 2, h / 2 + 32); }
      }));
      pick.push(c.mesh); return c;
    });
    for (let b = 1; b <= st.bars; b++) { // the bar lights: the one playing is lit
      const m = new THREE.Mesh(segGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); m.position.set(barX(b), TOP + 0.04, BAR_Z); song.add(m); st.leds.push(m);
    }
    st.rows = ROWS.map(([id], r) => { // which parts play: one light per bar per part
      const lights = [];
      for (let b = 1; b <= st.bars; b++) {
        const sec = o.sections.find((s) => s.bars[0] <= b && b <= s.bars[1]), on = !!sec && sec.parts.includes(id);
        const m = new THREE.Mesh(segGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); m.position.set(barX(b), TOP + 0.04, ROW_Z0 + r * ROW_DZ); song.add(m);
        m.userData.ov = { type: 'bar', b }; lights.push({ m, on });
      }
      return lights;
    });
    const hit = new THREE.Mesh(new THREE.PlaneGeometry(TL.x1 - TL.x0, ROW_DZ * 4 + 1.6), new THREE.MeshBasicMaterial({ visible: false })); // click the rows to jump to a bar
    hit.rotation.x = -Math.PI / 2; hit.position.set((TL.x0 + TL.x1) / 2, TOP + 0.05, ROW_Z0 + ROW_DZ * 1.5 - 0.4); hit.userData.ov = { type: 'rows' }; song.add(hit); pick.push(hit);
    st.chords = o.progression.slice(0, 4).map((ch, i) => {
      const c = { type: 'chord', i, ch, x: CHORD.x0 + i * CHORD.dx, z: CHORD.z, w: CHORD.w, d: CHORD.d };
      song.add(rubberKey(c, (g, w, h) => {
        const name = ch.name.replace(/ \/ /g, '/'); g.font = `600 ${name.length > 5 ? 46 : 60}px Cinzel`; g.letterSpacing = '2px'; g.fillText(name, w / 2, h / 2 - (ch.roman ? 14 : 0));
        if (ch.roman) { g.font = '500 28px Cinzel'; g.fillStyle = '#6b6a70'; g.fillText(ch.roman.replace(/ \/ /g, '/'), w / 2, h / 2 + 40); }
      }));
      pick.push(c.mesh); return c;
    });
    drawPlate();
  }

  // ---- the printed top
  function drawPlate() {
    copyFinish(plateMat, ctx.bodyMat);
    const b = ctx.body(), g = plate.g, W = plate.c.width, H = plate.c.height;
    const P = (x, z) => [(x + PL.w / 2) * PX, (z + PL.d / 2) * PX];
    g.fillStyle = b.albedo; g.fillRect(0, 0, W, H);
    if (b.brushed) for (let y = 0; y < H; y++) { g.fillStyle = `rgba(${(y * 7919) % 2 ? '255,255,255' : '0,0,0'},${(((y * 104729) % 70) / 1000).toFixed(3)})`; g.fillRect(0, y, W, 1); }
    const well = (x, z, w, d, r, deep) => {
      const [px, py] = P(x - w / 2, z - d / 2);
      g.save(); g.fillStyle = deep ? '#0b0b0d' : b.well; g.beginPath(); g.roundRect(px, py, w * PX, d * PX, r * PX); g.fill();
      g.clip(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 16; g.shadowOffsetY = 6; g.lineWidth = 12; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke(); g.restore();
    };
    for (const d of DISPLAYS) well(d.x, DISP.z, DISP.w + 0.9, DISP.d + 0.9, 0.6);
    well((TL.x0 + TL.x1) / 2, PAD.z, TL.x1 - TL.x0 + 0.6, PAD.d + 0.6, 0.6); // one long well the pads sit in
    well((TL.x0 + TL.x1) / 2, BAR_Z, TL.x1 - TL.x0 + 0.4, 0.9, 0.3, true);
    well((TL.x0 + TL.x1) / 2, ROW_Z0 + ROW_DZ * 1.5, TL.x1 - TL.x0 + 0.4, ROW_DZ * 4 + 0.2, 0.4, true);
    for (const c of st.chords) well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
    well(play.x, play.z, play.w + 0.6, play.d + 0.6, 0.6);
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.textBaseline = 'middle'; g.textAlign = 'right';
    ROWS.forEach(([, name], r) => g.fillText(name, ...P(TL.x0 - 0.8, ROW_Z0 + r * ROW_DZ)));
    g.fillText('BAR', ...P(TL.x0 - 0.8, BAR_Z)); g.fillText('SECTION', ...P(TL.x0 - 0.8, PAD.z));
    if (st.bars) { // bar numbers every 4 bars under the rows
      g.textAlign = 'center'; g.font = '600 13px Cinzel'; g.letterSpacing = '1px';
      for (let n = 1; n <= st.bars; n += st.bars > 24 ? 4 : 2) g.fillText(String(n), ...P(barX(n), ROW_Z0 + ROW_DZ * 3 + 1.05));
    }
    g.textAlign = 'left'; g.font = '600 17px Cinzel'; g.letterSpacing = '4px';
    if (st.chords.length) g.fillText('CHORDS · PRESS TO HEAR', ...P(CHORD.x0 - CHORD.w / 2, CHORD.z - CHORD.d / 2 - 0.85));
    g.fillStyle = b.logo; g.font = 'italic 500 54px "Cormorant Garamond"'; g.letterSpacing = '0px';
    g.fillText('utopia.lab', ...P(19.6, 13.4));
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.fillText('OVERVIEW', ...P(19.7, 11.75));
    plate.tex.needsUpdate = true;
  }

  // ---- the song: its note file has everything
  const tape = () => ctx.tape();
  async function watchTape() {
    const t = tape(), id = t ? t.song.key : null;
    if (id === st.tapeId) return;
    st.tapeId = id; st.d = st.o = null; st.bars = 0; st.pos = 0; st.sel = 0; clearSong(); drawPlate();
    if (!t) { st.loading = 'Slot a tape'; return; }
    st.loading = 'reading…';
    const d = await loadNotes(t.song);
    if (tape() !== t) return;
    if (!d?.overview?.sections?.length) { st.loading = 'No overview yet'; return; }
    st.d = d; st.o = d.overview;
    st.bars = Math.max(...st.o.sections.map((s) => s.bars[1]));
    st.loading = ''; buildSong();
  }
  const playing = () => !!S.playing && S.playing === tape() && !ctx.player.paused;
  const now = () => (playing() ? ctx.player.currentTime : st.pos);
  const barAt = (t) => (st.d ? clamp(Math.floor((t - st.d.barOne) / barLen()) + 1, 1, st.bars) : 0);
  const sectionAt = (b) => (st.o ? st.o.sections.findIndex((s) => s.bars[0] <= b && b <= s.bars[1]) : -1);
  function playFrom(t) {
    const tp = tape(); if (!tp) return;
    st.pos = clamp(t, 0, st.o?.length || t);
    if (!ctx.play(tp, { at: st.pos })) st.mute = performance.now(); // a demo tape with no audio
  }
  function toggle() { if (playing()) { st.pos = ctx.player.currentTime; ctx.stop(); } else playFrom(st.pos); }
  function chord(c) { // the chord's own notes from the breakdown, in the order they start in that bar
    const notes = st.d?.parts?.chords?.notes; c.flash = performance.now();
    if (!notes) return;
    const a = barTime(c.ch.bar), b = a + barLen();
    const inBar = notes.filter((n) => n[0] < b - 0.05 && n[1] > a + 0.05);
    const groups = [];
    for (const n of inBar.sort((x, y) => x[0] - y[0])) { const t = Math.max(a, n[0]), g = groups.find((x) => Math.abs(x.t - t) < 0.08); if (g) g.ps.add(n[2]); else groups.push({ t, ps: new Set([n[2]]) }); }
    groups.slice(0, 2).forEach((g, i) => setTimeout(() => { for (const p of g.ps) ctx.tone(p); }, i * 520));
  }

  // ---- the displays
  function drawDisplays() {
    const acc = ctx.accentHi(), o = st.o, d = st.d, t = now();
    for (const dsp of DISPLAYS) {
      const g = dsp.scr.g, [W, H] = DISP_PX;
      g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.letterSpacing = '0px';
      g.font = '46px VT323'; g.fillStyle = '#8a86a3'; g.textAlign = 'left';
      g.fillText(dsp.id === 'len' && playing() ? '▶ ' + fmt(t) : dsp.label, 28, 62);
      let big = '--', small = '';
      if (o && d) {
        if (dsp.id === 'bpm') { big = String(Math.round(d.bpm)); small = (d.beatsPerBar || 4) + '/4 · ' + st.bars + ' bars'; }
        if (dsp.id === 'key') { big = shortKey(o.key); small = [o.camelot, o.relative && 'relative ' + o.relative].filter(Boolean).join(' · '); }
        if (dsp.id === 'len') { big = fmt(Math.round(o.length)).replace(/\.\d$/, ''); small = st.mute && performance.now() - st.mute < 2500 ? 'no audio on this tape' : [o.lufs != null && o.lufs.toFixed(1) + ' LUFS', o.genre].filter(Boolean).join(' · ') || 'bar ' + barAt(t); }
      } else if (dsp.id === 'key') big = st.loading || '--';
      g.textAlign = 'right'; g.font = `${big.length > 7 ? 96 : 150}px VT323`; g.fillStyle = o ? acc : '#3a3850'; g.fillText(big, W - 28, 200);
      g.font = '42px VT323'; g.fillStyle = '#6d6a84'; g.fillText(small, W - 28, 278); g.textAlign = 'left';
      dsp.scr.tex.needsUpdate = true;
    }
  }

  // ---- open and close: the same morph as NOTES, to its own size
  function open() { if (st.dir > 0 || st.m === 1) return; S.overview = true; st.dir = 1; drawPlate(); watchTape(); ctx.click(); }
  function close() { if (st.dir < 0 || st.m === 0) return; if (playing()) ctx.stop(); st.dir = -1; st.open = false; ctx.click(); }

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.overview = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m), OV); st.lastM = m; }
    ov.visible = m >= 0.5;
    if (!ov.visible) return;
    if (S.overview && st.dir >= 0) watchTape();
    const appear = (m - 0.5) / 0.5, accent = new THREE.Color(ctx.accent()), glow = S.glow;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const rise = smooth((appear - 0.25) / 0.5); parts.position.y = -1.3 * (1 - rise); parts.visible = rise > 0;
    const lightUp = smooth((appear - 0.6) / 0.3);
    for (const d of DISPLAYS) d.mat.color.setScalar(lightUp);
    pwr.material.color.copy(accent.clone().multiplyScalar(4 * glow * lightUp));
    const t = now(), bar = barAt(t), cur = sectionAt(bar), on = playing();
    if (on) st.pos = t;
    const lit = (c, level) => {
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.4 * level;
      c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 5 * level;
      c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * Math.min(dt, 0.03); c.p += c.v * Math.min(dt, 0.03);
      c.mesh.position.y = TOP + c.h / 2 - Math.max(-0.05, c.p) * 0.28;
    };
    // the section playing is lit; the one picked from the keyboard glows softly while stopped
    st.pads.forEach((c, i) => lit(c, (i === cur && on ? 1 : i === st.sel && !on ? 0.45 : 0) * glow * lightUp));
    st.chords.forEach((c) => lit(c, (c.flash && performance.now() - c.flash < 900 ? 1 - (performance.now() - c.flash) / 900 : 0) * glow * lightUp));
    lit(play, (on ? 1 : 0) * glow * lightUp);
    st.leds.forEach((m, i) => m.material.color.copy(i + 1 === bar && (on || t > 0) ? accent.clone().multiplyScalar(14 * glow * lightUp) : OFF));
    st.rows.forEach((row) => row.forEach(({ m, on: plays }, i) => {
      const here = i + 1 === bar && on;
      m.material.color.copy(plays ? accent.clone().multiplyScalar((here ? 14 : 2.2) * glow * lightUp) : OFF);
    }));
    drawDisplays();
  }

  // ---- pointer and keys
  const plane = new THREE.Plane(), hitP = new THREE.Vector3();
  function localOnTop(ray) {
    ov.updateMatrixWorld(); plane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0).applyQuaternion(ov.quaternion), ov.localToWorld(new THREE.Vector3(0, TOP, 0)));
    return ray.ray.intersectPlane(plane, hitP) ? ov.worldToLocal(hitP.clone()) : null;
  }
  function pointerDown(ray) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.ov; if (!u) return false;
    if (u.type === 'pad') { u.c.down = true; ctx.click(); st.sel = u.c.i; playFrom(barTime(u.c.s.bars[0])); return true; }
    if (u.type === 'chord') { u.c.down = true; chord(u.c); return true; }
    if (u.type === 'play') { u.c.down = true; ctx.click(); toggle(); return true; }
    if (u.type === 'rows' && st.bars) { const p = localOnTop(ray); if (p) { const b = clamp(Math.floor((p.x - TL.x0) / barW()) + 1, 1, st.bars); st.sel = Math.max(0, sectionAt(b)); if (playing()) playFrom(barTime(b)); else st.pos = barTime(b); } return true; }
    return false;
  }
  function pointerUp() { for (const c of [...st.pads, ...st.chords, play]) c.down = false; }
  function select(d) { if (!st.pads.length) return; st.sel = (st.sel + d + st.pads.length) % st.pads.length; st.pos = barTime(st.pads[st.sel].s.bars[0]); if (playing()) playFrom(st.pos); ctx.click(); }
  function key(id) { // ▲▼ (and ← →) pick a section, OK plays from it, PLAY plays or stops, BACK goes home
    if (id === 'back') return close();
    if (id === 'play') { ctx.click(); return toggle(); }
    if (id === 'up' || id === 'down') return select(id === 'up' ? -1 : 1);
    if (id === 'ok' && st.pads[st.sel]) { ctx.click(); playFrom(barTime(st.pads[st.sel].s.bars[0])); }
  }
  const hovering = (ray) => (st.open && ray.intersectObjects(pick, false)[0]?.object.userData.ov?.type !== 'top' && ray.intersectObjects(pick, false).length ? 'pointer' : 'default');
  const info = () => ({ open: st.open, loading: st.loading, bars: st.bars, sel: st.sel, pos: st.pos, pads: st.pads.map((c) => c.s.name + ' ' + c.s.bars.join('-')), chords: st.chords.map((c) => c.ch.name), bar: barAt(now()), playing: playing() });
  return { open, close, update, pointerDown, pointerUp, key, select, hovering, info, chord: (i) => st.chords[i] && chord(st.chords[i]), restyle: drawPlate, active: () => st.m > 0 };
}

// STEMS: the device morphs into a small studio mixer, one channel strip per stem (drums, 808, synths, vocals).
// All four play in sync; the faders, SOLO and MUTE change the mix live, so you can hear what each part does.
// EXPORT saves what you hear: one stem if you solo it, or the mix without the ones you muted.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { canvasTex, edgeGlow, rubberFace, slab, copyFinish, topPlate } from './keyboard.js';
import { loadNotes } from './notes.js';
import { wavOf } from './wav.js';

export const MX = { W: 52, D: 34, FX: 23, FZ: 13.5, view: { look: new THREE.Vector3(7, 0, 0), v: 46, h: 64 } };
const PL = { w: MX.W - 0.2, d: MX.D - 0.2 }, PX = 40;
const SCR = { x: -4.5, z: -11.4, w: 39, d: 7.6 }, SCR_PX = [2340, 456];
const RO = { x: 20.2, z: -11.4, w: 8.6, d: 5.0 }, RO_PX = [516, 300];
const STEMS = [['drums', 'DRUMS'], ['bass', '808'], ['other', 'SYNTHS'], ['vocals', 'VOCALS']];
const XS = [-19.5, -10.5, -1.5, 7.5], MASTER_X = 16.4; // strip centres, left to right
const NAME_Z = -5.9, KEY_Z = -3.7, FAD = { z0: 11.8, z1: -0.6 }, TRACK_DX = -1.1, METER_DX = 2.2, SEGS = 14;
const UNITY = 0.8; // where 0 dB sits on a fader
const LABEL_W = 170, LANE_TOP = 18, LANE_H = 104; // the screen's lanes, in pixels
const OFF = new THREE.Color('#141417');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), clamp01 = (v) => clamp(v, 0, 1);
const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
const fmt = (t) => { t = Math.max(0, t); const m = Math.floor(t / 60), s = t - m * 60; return m + ':' + s.toFixed(1).padStart(4, '0'); };
const gainOf = (v) => (v <= 0.001 ? 0 : Math.pow(v / UNITY, 2));
const dbText = (v) => (v <= 0.001 ? '−∞ dB' : (v >= UNITY ? '+' : '') + (40 * Math.log10(v / UNITY)).toFixed(1).replace('-', '−') + ' dB');

export function createMixer(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const mx = new THREE.Group(); mx.position.copy(ctx.dev.position); mx.rotation.x = ctx.dev.rotation.x; mx.visible = false; ctx.scene.add(mx);
  const parts = new THREE.Group(); mx.add(parts); // keys, faders and meters: they rise out of the top as it opens
  const st = {
    m: 0, lastM: 0, dir: 0, open: false, tapeId: undefined, loading: '', len: 0, pos: 0, playing: false, t0: 0, from: 0,
    sel: 0, drag: null, pop: null, confirm: false, saved: null, master: UNITY,
  };
  const strips = STEMS.map(([id, name], i) => ({ id, name, i, x: XS[i], level: UNITY, solo: false, mute: false, buffer: null, peaks: null, lit: null, dim: null, node: null, gain: null, an: null, meter: 0 }));
  const pick = [];

  // ---- the body: the device's own finish, stretched into a desk mixer
  const plate = canvasTex(PL.w * PX, PL.d * PX);
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(slab(MX.W, DH, MX.D, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; mx.add(body);
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.3), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; mx.add(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-MX.FX, -MX.FZ], [MX.FX, -MX.FZ], [-MX.FX, MX.FZ], [MX.FX, MX.FZ]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); mx.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(MX.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, MX.D / 2 - 0.9); mx.add(strip);
  const ledGeo = new THREE.SphereGeometry(0.16, 12, 8);
  const pwr = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); pwr.position.set(24.2, TOP + 0.06, -6.4); parts.add(pwr);

  // ---- screens: four lanes, one per stem, with the playhead; the time on the right
  const scr = canvasTex(...SCR_PX), ro = canvasTex(...RO_PX);
  const screenMat = new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false }), roMat = new THREE.MeshBasicMaterial({ map: ro.tex, toneMapped: false });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), screenMat); screen.rotation.x = -Math.PI / 2; screen.position.set(SCR.x, TOP + 0.01, SCR.z);
  screen.userData.mx = { type: 'screen' }; mx.add(screen); pick.push(screen);
  const roMesh = new THREE.Mesh(new THREE.PlaneGeometry(RO.w, RO.d), roMat); roMesh.rotation.x = -Math.PI / 2; roMesh.position.set(RO.x, TOP + 0.01, RO.z); mx.add(roMesh);
  for (const s of [SCR, RO]) { const gl = new THREE.Mesh(new THREE.PlaneGeometry(s.w, s.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 })); gl.rotation.x = -Math.PI / 2; gl.position.set(s.x, TOP + 0.05, s.z); mx.add(gl); }

  // ---- rubber keys: SOLO (white) and MUTE (dark) on every strip, PLAY and EXPORT by the master
  const rubberGlow = edgeGlow(64, 256), CTL = [];
  for (const s of strips) {
    CTL.push({ id: 'solo', strip: s, text: 'SOLO', x: s.x - 1.75, z: KEY_Z, w: 3.0, d: 1.4, white: true });
    CTL.push({ id: 'mute', strip: s, text: 'MUTE', x: s.x + 1.75, z: KEY_Z, w: 3.0, d: 1.4, white: false });
  }
  CTL.push({ id: 'play', text: 'PLAY', x: 22.4, z: 1.6, w: 3.8, d: 2.2, white: true, tall: true });
  CTL.push({ id: 'export', text: 'EXPORT', x: 22.4, z: 5.8, w: 3.8, d: 1.8, white: true });
  for (const c of CTL) {
    const t = canvasTex(Math.round(c.w * 64), Math.round(c.d * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, c.white);
    g.fillStyle = c.white ? '#2a2a2e' : '#c6c7cc'; g.font = `600 ${c.text.length > 4 ? 28 : 34}px Cinzel`; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(c.text, t.c.width / 2, t.c.height / 2 + 2); t.tex.needsUpdate = true;
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color(c.white ? '#ffffff' : '#55565c'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: c.white ? '#d8d6d0' : '#232428' });
    c.h = c.tall ? 0.95 : 0.55;
    const mesh = new THREE.Mesh(made.pad(c.w, c.h, c.d) || new RoundedBoxGeometry(c.w, c.h, c.d, 4, Math.min(0.32, c.h / 2 - 0.02)), [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.mx = { type: 'ctl', c }; parts.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, p: 0, v: 0, down: false });
  }

  // ---- faders: a long throw per strip and one for the master, each with an LED ladder beside it
  const faderTop = canvasTex(140, 72); rubberFace(faderTop.g, 140, 72, false); faderTop.g.fillStyle = '#e9e7f0'; faderTop.g.fillRect(8, 32, 124, 8); faderTop.tex.needsUpdate = true;
  const capSide = new THREE.MeshPhysicalMaterial({ color: '#232428', roughness: 0.8, sheen: 0.5, sheenColor: new THREE.Color('#55565c') });
  const capTop = new THREE.MeshPhysicalMaterial({ map: faderTop.tex, roughness: 0.8, sheen: 0.5, sheenColor: new THREE.Color('#55565c') });
  const capGeo = made.fader() || new RoundedBoxGeometry(2.4, 1.0, 1.25, 3, 0.3), segGeo = new THREE.BoxGeometry(0.95, 0.08, 0.52);
  const faders = [...strips.map((s) => ({ s, x: s.x + TRACK_DX, mx: s.x + METER_DX })), { s: null, x: MASTER_X, mx: MASTER_X + 2.3 }];
  for (const f of faders) {
    f.cap = new THREE.Mesh(capGeo, [capSide, capSide, capTop, capSide, capSide, capSide]); f.cap.castShadow = true; f.cap.userData.mx = { type: 'fader', f }; parts.add(f.cap); pick.push(f.cap);
    const hit = new THREE.Mesh(new THREE.PlaneGeometry(2.6, FAD.z0 - FAD.z1 + 1.4), new THREE.MeshBasicMaterial({ visible: false })); // the whole track can be clicked
    hit.rotation.x = -Math.PI / 2; hit.position.set(f.x, TOP + 0.02, (FAD.z0 + FAD.z1) / 2); hit.userData.mx = { type: 'fader', f }; parts.add(hit); pick.push(hit);
    f.segs = [];
    for (let i = 0; i < SEGS; i++) {
      const m = new THREE.Mesh(segGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
      m.position.set(f.mx, TOP + 0.04, FAD.z0 - 0.2 - i * (FAD.z0 - FAD.z1 - 0.2) / (SEGS - 1)); parts.add(m); f.segs.push(m);
    }
    f.level = 0;
  }
  const selLeds = strips.map((s) => { const m = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); m.position.set(s.x - 3.3, TOP + 0.06, NAME_Z); parts.add(m); return m; });
  const levelOf = (f) => (f.s ? f.s.level : st.master);
  const setLevel = (f, v) => { v = clamp01(v); if (f.s) { if (!f.s.buffer) return; f.s.level = v; } else st.master = v; applyMix(); popUp(f.s ? f.s.name : 'MASTER', dbText(v)); };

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
    well(SCR.x, SCR.z, SCR.w + 1, SCR.d + 0.9, 0.6); well(RO.x, RO.z, RO.w + 0.9, RO.d + 0.9, 0.6);
    for (const c of CTL) well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
    g.strokeStyle = b.ink; g.lineWidth = 2.4;
    for (const f of faders) {
      well(f.x, (FAD.z0 + FAD.z1) / 2, 0.5, FAD.z0 - FAD.z1 + 0.8, 0.25, true); // the fader's track
      well(f.mx, (FAD.z0 + FAD.z1) / 2 - 0.1, 1.3, FAD.z0 - FAD.z1 + 0.6, 0.3, true); // the meter's window
      for (let i = 0; i <= 10; i++) { // ticks, with 0 dB a little longer
        const z = FAD.z0 - (FAD.z0 - FAD.z1) * i / 10, l = i === 8 ? 0.6 : i % 5 ? 0.25 : 0.42;
        g.beginPath(); g.moveTo(...P(f.x - 1.45, z)); g.lineTo(...P(f.x - 1.45 - l, z)); g.stroke();
      }
    }
    // the dividers between strips
    g.strokeStyle = b.engrave; g.lineWidth = 3;
    for (const x of [...XS.slice(1).map((x) => x - 4.5), MASTER_X - 3.6]) { g.beginPath(); g.moveTo(...P(x, -6.8)); g.lineTo(...P(x, 13.6)); g.stroke(); }
    g.fillStyle = b.ink; g.font = '600 19px Cinzel'; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const s of strips) g.fillText(s.name, ...P(s.x, NAME_Z));
    g.fillText('MASTER', ...P(MASTER_X + 1.1, NAME_Z));
    g.font = '600 13px Cinzel';
    for (const f of faders) { g.fillText('0', ...P(f.x - 2.5, FAD.z0 - (FAD.z0 - FAD.z1) * UNITY)); g.fillText('∞', ...P(f.x - 2.3, FAD.z0)); }
    g.fillStyle = b.logo; g.font = 'italic 500 54px "Cormorant Garamond"'; g.letterSpacing = '0px'; g.textAlign = 'left';
    g.fillText('utopia.lab', ...P(-24.4, 15.2));
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.fillText('STEMS', ...P(-17.2, 15.25));
    plate.tex.needsUpdate = true;
  }

  // ---- the song: four stems, decoded once per tape
  const tape = () => ctx.tape();
  const peaksOf = (buffer, n) => {
    const p = new Float32Array(n), step = buffer.length / n;
    for (let c = 0; c < buffer.numberOfChannels; c++) {
      const d = buffer.getChannelData(c);
      for (let i = 0; i < n; i++) { let m = p[i]; const a = Math.floor(i * step), e = Math.min(d.length, Math.floor((i + 1) * step)); for (let j = a; j < e; j += 4) { const v = d[j] < 0 ? -d[j] : d[j]; if (v > m) m = v; } p[i] = m; }
    }
    return p;
  };
  function laneImages(s, top) { // drawn once: the stem's waveform, lit and dim
    const w = SCR_PX[0] - LABEL_W - 30, h = LANE_H - 18, make = (color) => {
      const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.fillStyle = color;
      for (let x = 0; x < w; x += 3) { const v = Math.pow(s.peaks[x] / (top || 1), 0.55), hh = Math.max(3, v * h * 0.94); g.fillRect(x, (h - hh) / 2, 2, hh); }
      return c;
    };
    s.lit = make(ctx.accent()); s.dim = make('#67657a'); s.litFor = ctx.accent();
  }
  async function watchTape() {
    const t = tape(), id = t ? t.song.key : null;
    if (id === st.tapeId) return;
    st.tapeId = id; stop(); st.pos = 0; st.len = 0; st.saved = null; st.confirm = false;
    for (const s of strips) Object.assign(s, { buffer: null, peaks: null, lit: null, dim: null, solo: false, mute: false, level: UNITY });
    if (!t) { st.loading = 'Slot a tape to mix its stems.'; return; }
    st.loading = 'loading the stems…';
    await loadNotes(t.song);
    if (tape() !== t) return;
    const mix = t.song.notesData?.mix;
    if (!mix) { st.loading = 'This tape has no stems yet.'; return; }
    try {
      await Promise.all(strips.map(async (s) => {
        if (!mix[s.id]) return;
        const r = await fetch(mix[s.id]); if (!r.ok) throw new Error(r.status === 404 ? 'its stems aren’t in audio/' : 'error ' + r.status);
        s.buffer = await ctx.audio().decodeAudioData(await r.arrayBuffer());
        s.peaks = peaksOf(s.buffer, SCR_PX[0] - LABEL_W - 30);
      }));
    } catch (e) { if (tape() === t) st.loading = 'couldn’t load the stems: ' + e.message; return; }
    if (tape() !== t) return;
    let top = 0; for (const s of strips) if (s.peaks) for (const v of s.peaks) top = Math.max(top, v); // one scale for all four, so a quiet stem looks quiet
    for (const s of strips) if (s.peaks) laneImages(s, top);
    st.len = Math.max(...strips.map((s) => (s.buffer ? s.buffer.duration : 0)));
    st.sel = Math.max(0, strips.findIndex((s) => s.buffer)); st.loading = '';
  }

  // ---- playing: every stem starts on the same tick, through its own fader into the master
  const audible = (s) => !!s.buffer && !s.mute && (strips.some((o) => o.solo) ? s.solo : true);
  const now = () => (st.playing ? Math.min(st.len, st.from + (ctx.audio().currentTime - st.t0)) : st.pos);
  let master = null;
  function applyMix() {
    if (!master) return;
    const a = ctx.audio(), t = a.currentTime;
    master.gain.setTargetAtTime(ctx.player.volume * gainOf(st.master), t, 0.015);
    for (const s of strips) if (s.gain) s.gain.gain.setTargetAtTime(audible(s) ? gainOf(s.level) : 0, t, 0.015);
  }
  function play(at = st.pos) {
    stop(true); if (!strips.some((s) => s.buffer)) return;
    if (at >= st.len - 0.05) at = 0;
    const a = ctx.audio(); ctx.stopOthers();
    if (!master) { master = a.createGain(); master.connect(a.destination); }
    const t0 = a.currentTime + 0.05;
    for (const s of strips) {
      if (!s.buffer) continue;
      s.node = a.createBufferSource(); s.node.buffer = s.buffer; s.gain = a.createGain(); s.an = a.createAnalyser(); s.an.fftSize = 1024;
      s.node.connect(s.gain).connect(s.an).connect(master); s.node.start(t0, at);
    }
    Object.assign(st, { playing: true, t0, from: at }); applyMix();
  }
  function stop(keep) {
    if (st.playing) st.pos = now();
    for (const s of strips) { if (s.node) { try { s.node.stop(); } catch { /* already stopped */ } s.node.disconnect(); } s.node = null; s.gain = null; s.an = null; }
    st.playing = false; if (!keep) ctx.changed();
  }
  const toggle = () => { if (st.playing) stop(); else play(); ctx.changed(); };
  const seek = (t) => { t = clamp(t, 0, st.len); if (st.playing) play(t); else st.pos = t; };

  // ---- EXPORT: what you hear, saved through the save step
  function exportName() {
    const title = tape()?.song.title || 'track', have = strips.filter((s) => s.buffer), on = have.filter(audible), muted = have.filter((s) => !audible(s));
    if (on.length === 1) return title + ' ' + on[0].name.toLowerCase();
    if (!muted.length) return title + ' (stems mix)';
    if (strips.some((s) => s.solo)) return title + ' ' + on.map((s) => s.name.toLowerCase()).join(' + ');
    return title + ' without ' + muted.map((s) => s.name.toLowerCase()).join(' and ');
  }
  function exportMix() {
    if (!strips.some(audible)) { popUp('EXPORT', 'nothing to hear'); return; }
    if (ctx.askSave() && !st.confirm) { st.confirm = true; return; }
    const t = tape(); st.confirm = false;
    const name = exportName(), saved = () => { st.saved = { file: name + '.wav', folder: ctx.folder(t), until: performance.now() + 4500 }; };
    if (!ctx.save) return saved();
    popUp('EXPORT', 'mixing…', 60000);
    render().then((bytes) => ctx.save(t, name, bytes)).then(() => { st.pop = null; saved(); }).catch((e) => popUp('NOT SAVED', e.message, 4000));
  }
  async function render() { // the same faders, solos and mutes, worked out faster than real time
    const have = strips.filter((s) => s.buffer && audible(s)), rate = have[0].buffer.sampleRate, off = new OfflineAudioContext(2, Math.ceil(st.len * rate), rate);
    const out = off.createGain(); out.gain.value = gainOf(st.master); out.connect(off.destination);
    for (const s of have) { const n = off.createBufferSource(), g = off.createGain(); n.buffer = s.buffer; g.gain.value = gainOf(s.level); n.connect(g).connect(out); n.start(); }
    return wavOf(await off.startRendering());
  }
  const popUp = (label, value, ms = 1400) => { st.pop = { label, value, until: performance.now() + ms }; };

  // ---- drawing the screens
  function drawScreen() {
    const g = scr.g, [W, H] = SCR_PX, acc = ctx.accentHi(), t = tape();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'middle'; g.letterSpacing = '0px';
    if (st.loading || !st.len) { g.font = '64px VT323'; g.fillStyle = '#8a86a3'; g.fillText(st.loading || 'loading the stems…', 40, H / 2); scr.tex.needsUpdate = true; return; }
    if (st.confirm || (st.saved && performance.now() < st.saved.until)) {
      const s = st.saved && !st.confirm ? st.saved : { file: exportName() + '.wav', folder: ctx.folder(t) };
      g.font = '58px VT323'; g.fillStyle = '#ffffff'; g.fillText(st.confirm ? 'This will be saved to' : 'saved ' + s.file, 40, 92);
      g.fillStyle = acc; g.fillText(st.confirm ? s.folder + '/' + s.file : 'in ' + s.folder, 40, 176);
      g.font = '44px VT323'; g.fillStyle = '#8a86a3'; g.fillText(st.confirm ? 'EXPORT or OK saves · BACK cancels' : 'the mix exactly as you hear it', 40, H - 60);
      scr.tex.needsUpdate = true; return;
    }
    if (strips.some((s) => s.lit && s.litFor !== ctx.accent())) { let top = 0; for (const s of strips) if (s.peaks) for (const v of s.peaks) top = Math.max(top, v); for (const s of strips) if (s.peaks) laneImages(s, top); }
    const x0 = LABEL_W, ww = W - LABEL_W - 30, px = x0 + (now() / st.len) * ww;
    strips.forEach((s, i) => {
      const y = LANE_TOP + i * LANE_H, on = audible(s), sel = i === st.sel;
      if (sel) { g.fillStyle = '#1a1922'; g.fillRect(8, y + 2, W - 16, LANE_H - 6); g.fillStyle = ctx.accent(); g.fillRect(8, y + 2, 6, LANE_H - 6); }
      g.font = '46px VT323'; g.fillStyle = sel ? '#ffffff' : on ? '#aaa6c4' : '#56546a'; g.fillText(s.name, 30, y + LANE_H / 2 - 12);
      g.font = '30px VT323'; g.fillStyle = s.solo ? acc : '#6d6a84'; g.fillText(!s.buffer ? 'none' : s.solo ? 'SOLO' : s.mute ? 'MUTE' : dbText(s.level).replace(' dB', ''), 30, y + LANE_H / 2 + 24);
      if (!s.buffer) { g.font = '36px VT323'; g.fillStyle = '#3e3c4e'; g.fillText('no ' + s.name.toLowerCase() + ' in this song', x0 + 20, y + LANE_H / 2); return; }
      g.globalAlpha = on ? 1 : 0.28;
      g.drawImage(s.dim, x0, y + 9);
      const cut = Math.max(0, px - x0); if (cut > 0) g.drawImage(s.lit, 0, 0, cut, s.lit.height, x0, y + 9, cut, s.lit.height);
      g.globalAlpha = 1;
    });
    g.fillStyle = '#ffffff'; g.fillRect(px - 1.5, LANE_TOP - 6, 3, LANE_H * 4 + 4);
    scr.tex.needsUpdate = true;
  }
  function drawReadout() {
    const g = ro.g, [W, H] = RO_PX, acc = ctx.accentHi(), t = tape();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.letterSpacing = '0px';
    if (st.pop && performance.now() < st.pop.until) {
      g.font = '44px VT323'; g.fillStyle = '#8a86a3'; g.fillText(st.pop.label, 26, 70);
      g.font = '96px VT323'; g.fillStyle = acc; g.textAlign = 'right'; g.fillText(st.pop.value, W - 26, 196); g.textAlign = 'left';
    } else {
      g.font = '44px VT323'; g.fillStyle = '#8a86a3'; g.fillText(st.playing ? '▶ PLAYING' : 'TIME', 26, 70);
      g.font = '110px VT323'; g.fillStyle = acc; g.textAlign = 'right'; g.fillText(fmt(now()), W - 26, 190);
      g.font = '40px VT323'; g.fillStyle = '#6d6a84'; g.fillText('of ' + fmt(st.len) + (t?.song.notesData?.bpm ? ' · ' + Math.round(t.song.notesData.bpm) + ' BPM' : ''), W - 26, 262); g.textAlign = 'left';
    }
    ro.tex.needsUpdate = true;
  }

  // ---- open and close: the same morph as NOTES, to a different size
  function open() {
    if (st.dir > 0 || st.m === 1) return;
    S.mixer = true; st.dir = 1; drawPlate(); watchTape(); ctx.click();
  }
  function close() { if (st.dir < 0 || st.m === 0) return; stop(true); st.dir = -1; st.open = false; st.drag = null; st.confirm = false; ctx.click(); }
  const levelDb = (an) => { const d = new Float32Array(an.fftSize); an.getFloatTimeDomainData(d); let s = 0; for (const v of d) s += v * v; const rms = Math.sqrt(s / d.length); return rms > 0 ? 20 * Math.log10(rms) : -120; };

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.mixer = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m), MX); st.lastM = m; }
    mx.visible = m >= 0.5;
    if (!mx.visible) return;
    if (S.mixer && st.dir >= 0) watchTape();
    if (st.playing && now() >= st.len - 0.01) { stop(); st.pos = 0; }
    const appear = (m - 0.5) / 0.5, accent = new THREE.Color(ctx.accent()), glow = S.glow;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const rise = smooth((appear - 0.25) / 0.5); parts.position.y = -1.3 * (1 - rise); parts.visible = rise > 0;
    const lightUp = smooth((appear - 0.6) / 0.3);
    screenMat.color.setScalar(lightUp); roMat.color.setScalar(lightUp);
    pwr.material.color.copy(accent.clone().multiplyScalar(4 * glow * lightUp));
    // keys: white ones light when on (EXPORT always), MUTE glows round its edge when muted
    for (const c of CTL) {
      const on = c.id === 'solo' ? c.strip.solo : c.id === 'mute' ? c.strip.mute : c.id === 'play' ? st.playing : c.id === 'export' ? true : false;
      const usable = !c.strip || !!c.strip.buffer, level = (on && usable ? 1 : 0) * glow * lightUp;
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = (c.white ? 2.4 : 1.2) * level;
      c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 5 * level;
      c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * Math.min(dt, 0.03); c.p += c.v * Math.min(dt, 0.03);
      c.mesh.position.y = TOP + c.h / 2 - Math.max(-0.05, c.p) * 0.28;
    }
    strips.forEach((s, i) => selLeds[i].material.color.copy(i === st.sel && s.buffer ? accent.clone().multiplyScalar(10 * glow * lightUp) : OFF));
    // faders glide to their level; meters follow what each strip actually sends
    const k = 1 - Math.exp(-dt * 18);
    for (const f of faders) {
      const v = levelOf(f); f.cap.position.set(f.x, TOP + 0.5, FAD.z0 - (FAD.z0 - FAD.z1) * v);
      let db = -120;
      if (st.playing) {
        if (f.s) { if (f.s.an && audible(f.s)) db = levelDb(f.s.an); }
        else { let sum = 0; for (const s of strips) if (s.an && audible(s)) sum += Math.pow(10, levelDb(s.an) / 10); db = sum > 0 ? 10 * Math.log10(sum) + 40 * Math.log10(Math.max(0.001, st.master / UNITY)) : -120; }
      }
      const target = clamp01((db + 54) / 54);
      f.level = target > f.level ? f.level + (target - f.level) * k * 2 : f.level + (target - f.level) * k * 0.35; // fast up, slow fall
      const lit = Math.round(f.level * SEGS);
      f.segs.forEach((seg, i) => seg.material.color.copy(i < lit ? (i >= SEGS - 2 ? new THREE.Color('#ffffff').multiplyScalar(Math.min(2.2, 1.9 * glow)) : accent.clone().multiplyScalar((3 + i * 0.5) * glow)) : OFF));
    }
    drawScreen(); drawReadout();
  }

  // ---- pointer and keys
  const plane = new THREE.Plane(), hitP = new THREE.Vector3();
  function localOnTop(ray) { // where the pointer meets the top, in the mixer's own space
    mx.updateMatrixWorld(); plane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0).applyQuaternion(mx.quaternion), mx.localToWorld(new THREE.Vector3(0, TOP + 0.5, 0)));
    return ray.ray.intersectPlane(plane, hitP) ? mx.worldToLocal(hitP.clone()) : null;
  }
  function pressCtl(c) {
    ctx.click();
    if (c.id === 'play') return toggle();
    if (c.id === 'export') return exportMix();
    const s = c.strip; if (!s.buffer) return;
    st.sel = s.i; st.confirm = false;
    if (c.id === 'solo') s.solo = !s.solo; else s.mute = !s.mute;
    applyMix();
  }
  function pointerDown(ray) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.mx; if (!u) return false;
    if (u.type === 'ctl') { u.c.down = true; pressCtl(u.c); return true; }
    if (u.type === 'fader') { if (u.f.s) { if (!u.f.s.buffer) return true; st.sel = u.f.s.i; } st.drag = { f: u.f }; drag(ray); return true; }
    if (u.type === 'screen') { const p = localOnTop(ray); if (p && st.len) seek(((p.x - (SCR.x - SCR.w / 2)) / SCR.w * SCR_PX[0] - LABEL_W) / (SCR_PX[0] - LABEL_W - 30) * st.len); st.drag = { screen: true }; return true; }
    return false;
  }
  function drag(ray) {
    if (!st.drag) return false;
    const p = localOnTop(ray); if (!p) return true;
    if (st.drag.f) setLevel(st.drag.f, (FAD.z0 - p.z) / (FAD.z0 - FAD.z1));
    else if (st.drag.screen && st.len) seek(((p.x - (SCR.x - SCR.w / 2)) / SCR.w * SCR_PX[0] - LABEL_W) / (SCR_PX[0] - LABEL_W - 30) * st.len);
    return true;
  }
  function pointerUp() { st.drag = null; for (const c of CTL) c.down = false; }
  function wheel(ray, e) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.mx; if (!u) return false;
    if (u.type === 'fader') { setLevel(u.f, levelOf(u.f) - Math.sign(e.deltaY) * 0.025); return true; }
    if (u.type === 'screen') { seek(now() + Math.sign(e.deltaY) * 2); return true; }
    return false;
  }
  function select(d) { const n = strips.length; for (let k = 1; k <= n; k++) { const i = (st.sel + d * k + n * 4) % n; if (strips[i].buffer) { st.sel = i; break; } } ctx.click(); }
  function key(id) { // the device's keys, from the computer keyboard: ▲▼ move the picked fader, OK solos it
    const s = strips[st.sel];
    if (id === 'back') { if (st.confirm) st.confirm = false; else close(); return; }
    if (id === 'play') return toggle();
    if (id === 'ok') { if (st.confirm) return exportMix(); if (s.buffer) { s.solo = !s.solo; applyMix(); ctx.click(); } return; }
    if (id === 'up' || id === 'down') setLevel(faders[st.sel], s.level + (id === 'up' ? 0.05 : -0.05));
  }
  function mute() { const s = strips[st.sel]; if (s.buffer) { s.mute = !s.mute; applyMix(); ctx.click(); } }
  const hovering = (ray) => {
    if (!st.open) return 'default';
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.mx;
    return !u ? 'default' : u.type === 'fader' ? 'ns-resize' : 'pointer';
  };
  const info = () => ({ ...st, strips: strips.map((s) => ({ id: s.id, level: s.level, solo: s.solo, mute: s.mute, loaded: !!s.buffer, audible: audible(s) })), now: now(), name: exportName() });
  return { open, close, update, pointerDown, drag, pointerUp, wheel, key, select, mute, hovering, toggle, stop, applyMix, info, exportMix, restyle: drawPlate, active: () => st.m > 0, playing: () => st.playing };
}

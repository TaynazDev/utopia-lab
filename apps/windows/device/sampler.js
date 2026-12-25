// SAMPLE: the sampler is its own little device. It slides up to the front of the main one, the magnets pull it the
// last bit and it snaps on. It's the same sampler as `utopia sample`: the song scrolls under a lit window, whatever
// is in the window loops, and KEEP makes it a Vital sampler preset. Pull it off (or press BACK) to put it away.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { canvasTex, edgeGlow, rubberFace, ridges, slab, copyFinish, topPlate } from './keyboard.js';
import { loadNotes, noteName, usesFlats } from './notes.js';

export const SP = { W: 40, D: 18 };
const PL = { w: SP.W - 0.2, d: SP.D - 0.2 }, PX = 40; // the printed plate, and its pixels per unit
const SHORTEST = 0.05, LONGEST = 8, BIN = 64; // the CLI's limits (sampling.SHORTEST, LONGEST)
const SCR = { x: -4.6, z: -0.9, w: 26, d: 7.0 }, SCR_PX = [1560, 420];
const RO = { x: 14.2, z: -4.5, w: 7.8, d: 4.0 }, RO_PX = [468, 240];
const JOG = { x: 14.2, z: 0.95, r: 2.5, turn: 4 }; // one turn moves the cut by 4 of its own lengths
const FADER = { x0: -12.6, x1: 4.6, z: 5.2 };
const WIN = 0.2, LANE = [12, 52], WAVE = [76, 338], FRAME = [64, 360]; // the window's share of the screen; rows of the screen, in pixels
const AWAY = 46, NEAR = 2.4, BREAK = 2.6, CATCH = 1.6; // where it waits, off the desk; where the magnets take over; how far a pull breaks them; how close a held one gets caught
const SOURCES = [['808', '808'], ['synths', 'SYNTHS'], ['full', 'FULL']];
const PRESET = { 808: '808', synths: 'synth', full: 'hit' }; // what the preset is called (sampling.SOURCES)
const OFF = new THREE.Color('#141417');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), clamp01 = (v) => clamp(v, 0, 1);
// a spring, in small steps so a slow frame can't throw it off
const spring = (o, key, target, k, c, dt, lo = -Infinity) => { const n = Math.ceil(dt / 0.004), h = dt / n; for (let i = 0; i < n; i++) { o.v += (k * (target - o[key]) - c * o.v) * h; o[key] = Math.max(lo, o[key] + o.v * h); } };
const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); }, easeOut = (t) => 1 - Math.pow(1 - t, 3), easeIn = (t) => t * t * t;
export const clock = (t, digits = 3) => { const m = Math.floor(t / 60), s = t - m * 60; return `${m}:${s.toFixed(digits).padStart(digits ? 3 + digits : 2, '0')}`; };

function peaksOf(buffer) { // the loudest sample in every 64, scaled so the loudest is 1
  const n = Math.ceil(buffer.length / BIN), p = new Float32Array(n);
  for (let c = 0; c < buffer.numberOfChannels; c++) {
    const d = buffer.getChannelData(c);
    for (let i = 0; i < n; i++) { let m = p[i]; const end = Math.min(d.length, (i + 1) * BIN); for (let j = i * BIN; j < end; j++) { const v = d[j] < 0 ? -d[j] : d[j]; if (v > m) m = v; } p[i] = m; }
  }
  let top = 0; for (const v of p) if (v > top) top = v;
  if (top > 0) for (let i = 0; i < n; i++) p[i] /= top;
  return p;
}
function roundRect(w, h, r) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

export function createSampler(ctx) {
  const { S } = ctx;
  ctx.dev.updateMatrixWorld(true);
  // it sits flat on the desk; its top meets the device's front top edge, so the two read as one piece
  const edge = ctx.dev.localToWorld(new THREE.Vector3(0, ctx.TOP, ctx.DD / 2));
  const FOOT = 0.55, TOP = edge.y, H = TOP - FOOT, Z0 = edge.z + SP.D / 2 + 0.03;
  const sp = new THREE.Group(); sp.visible = false; ctx.scene.add(sp);
  const st = {
    phase: 'parked', off: AWAY, x: 0, v: 0, t: 0, from: AWAY, fromX: 0, cam: 0, pulse: 9, drag: null,
    tapeId: undefined, source: null, buffer: null, peaks: null, seconds: 0, notes: [], hits: [], start: 0, length: 1,
    listening: false, playing: false, node: null, t0: 0, loading: '', pop: null, saved: null, jog: 0, tick: 0,
  };
  const pick = [], cache = new Map();

  // ---- the body: the device's own finish, thinner, on short feet
  const body = new THREE.Mesh(slab(SP.W, H, SP.D, 1.2), ctx.bodyMat);
  body.position.y = FOOT + H / 2; body.castShadow = body.receiveShadow = true; body.userData.sp = { type: 'body' }; sp.add(body); pick.push(body);
  const plate = canvasTex(PL.w * PX, PL.d * PX);
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6 });
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.1), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; plateMesh.userData.sp = { type: 'body' }; sp.add(plateMesh); pick.push(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-16.5, -6.2], [16.5, -6.2], [-16.5, 6.2], [16.5, 6.2]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.0, 1.1, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); sp.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(SP.W - 5, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, SP.D / 2 - 0.9); sp.add(strip);
  const deskGlow = new THREE.Mesh(new THREE.PlaneGeometry(SP.W + 14, SP.D + 10), new THREE.MeshBasicMaterial({ map: ctx.halo, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0 }));
  deskGlow.rotation.x = -Math.PI / 2; deskGlow.position.set(0, 0.04, 2); deskGlow.renderOrder = 1; sp.add(deskGlow);
  const linkLed = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 8), new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
  linkLed.position.set(4.4, TOP + 0.06, -5.9); sp.add(linkLed);
  // the seam: a line of light runs along it when the magnets catch
  const seam = new THREE.Mesh(new THREE.BoxGeometry(SP.W - 3, 0.1, 0.3), new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
  seam.position.set(0, TOP + 0.03, -SP.D / 2 - 0.01); sp.add(seam);
  const seamGlow = new THREE.Mesh(new THREE.PlaneGeometry(SP.W + 2, 3.6), new THREE.MeshBasicMaterial({ map: ctx.halo, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  seamGlow.rotation.x = -Math.PI / 2; seamGlow.position.set(0, TOP + 0.12, -SP.D / 2); seamGlow.renderOrder = 2; sp.add(seamGlow);

  // ---- the screens: the song in the middle, the numbers top right
  const scr = canvasTex(...SCR_PX), ro = canvasTex(...RO_PX);
  const screenMat = new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false }), roMat = new THREE.MeshBasicMaterial({ map: ro.tex, toneMapped: false });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), screenMat); screen.rotation.x = -Math.PI / 2; screen.position.set(SCR.x, TOP + 0.01, SCR.z);
  screen.userData.sp = { type: 'screen' }; sp.add(screen); pick.push(screen);
  const roMesh = new THREE.Mesh(new THREE.PlaneGeometry(RO.w, RO.d), roMat); roMesh.rotation.x = -Math.PI / 2; roMesh.position.set(RO.x, TOP + 0.01, RO.z); sp.add(roMesh);
  for (const s of [SCR, RO]) { const gl = new THREE.Mesh(new THREE.PlaneGeometry(s.w, s.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 })); gl.rotation.x = -Math.PI / 2; gl.position.set(s.x, TOP + 0.05, s.z); sp.add(gl); }
  // the window: a lit frame in the glass, fixed in the middle while the song slides under it
  const fw = WIN * SCR.w, fd = ((FRAME[1] - FRAME[0]) / SCR_PX[1]) * SCR.d, fz = SCR.z - SCR.d / 2 + ((FRAME[0] + FRAME[1]) / 2 / SCR_PX[1]) * SCR.d;
  const frameShape = roundRect(fw + 0.12, fd + 0.12, 0.34); frameShape.holes.push(roundRect(fw - 0.06, fd - 0.06, 0.26));
  const frameMat = new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false });
  const frame = new THREE.Mesh(new THREE.ShapeGeometry(frameShape, 12), frameMat); frame.rotation.x = -Math.PI / 2; frame.position.set(SCR.x, TOP + 0.07, fz); sp.add(frame);

  // ---- rubber keys: the sources, length − and +, PLAY, and KEEP, which is always lit
  const rubberGlow = edgeGlow(64, 256);
  const CTL = [
    ...SOURCES.map(([id, text], j) => ({ id, text, x: -6.6 + j * 3.6, z: -5.9, w: 3.2, d: 1.5, white: true, src: true })),
    { id: 'shorter', text: '−', x: -14.6, z: FADER.z, w: 1.7, d: 1.7 }, { id: 'longer', text: '+', x: 6.6, z: FADER.z, w: 1.7, d: 1.7 },
    { id: 'play', text: 'PLAY', x: 11.7, z: 5.4, w: 3.0, d: 1.7, white: true, tall: true },
    { id: 'keep', text: 'KEEP', x: 16.0, z: 5.4, w: 4.2, d: 1.8, white: true },
  ];
  for (const c of CTL) {
    const t = canvasTex(Math.round(c.w * 64), Math.round(c.d * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, c.white);
    g.fillStyle = c.white ? '#2a2a2e' : '#c6c7cc'; g.font = `600 ${c.text.length > 4 ? 30 : c.text.length === 1 ? 64 : 38}px Cinzel`; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(c.text, t.c.width / 2, t.c.height / 2 + 2); t.tex.needsUpdate = true;
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color(c.white ? '#ffffff' : '#55565c'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: c.white ? '#d8d6d0' : '#232428' });
    c.h = c.tall ? 0.95 : 0.55;
    const mesh = new THREE.Mesh(made.pad(c.w, c.h, c.d) || new RoundedBoxGeometry(c.w, c.h, c.d, 4, Math.min(0.32, c.h / 2 - 0.02)), [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.sp = { type: 'ctl', id: c.id }; sp.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, p: 0, v: 0, down: false });
  }

  // ---- the jog wheel: spin it to move through the song a little at a time
  const jogTop = canvasTex(256, 256);
  { const g = jogTop.g, r = g.createRadialGradient(128, 112, 8, 128, 128, 128); r.addColorStop(0, '#3a3b40'); r.addColorStop(0.7, '#2a2b2f'); r.addColorStop(1, '#1b1c1f'); g.fillStyle = r; g.fillRect(0, 0, 256, 256);
    g.strokeStyle = 'rgba(255,255,255,.06)'; g.lineWidth = 2; for (let k = 1; k < 6; k++) { g.beginPath(); g.arc(128, 128, 22 * k, 0, 7); g.stroke(); }
    const d = g.createRadialGradient(128, 54, 2, 128, 50, 26); d.addColorStop(0, '#121215'); d.addColorStop(0.8, '#1d1e21'); d.addColorStop(1, '#34353a'); // a dip for a finger
    g.fillStyle = d; g.beginPath(); g.arc(128, 50, 24, 0, 7); g.fill(); jogTop.tex.needsUpdate = true; }
  const jogRim = new THREE.MeshStandardMaterial({ color: '#8d8f96', roughness: 0.35, metalness: 0.9 });
  const jog = new THREE.Group(); jog.position.set(JOG.x, TOP, JOG.z); sp.add(jog);
  const jogMesh = new THREE.Mesh(new THREE.CylinderGeometry(JOG.r, JOG.r * 1.02, 0.7, 64), [new THREE.MeshPhysicalMaterial({ map: ridges(), roughness: 0.8, sheen: 0.4, sheenColor: new THREE.Color('#55565c') }), new THREE.MeshPhysicalMaterial({ map: jogTop.tex, roughness: 0.75, sheen: 0.5, sheenColor: new THREE.Color('#55565c') }), jogRim]);
  jogMesh.position.y = 0.45; jogMesh.castShadow = true; jogMesh.userData.sp = { type: 'jog' }; jog.add(jogMesh); pick.push(jogMesh);
  const jogRing = new THREE.Mesh(new THREE.CylinderGeometry(JOG.r + 0.22, JOG.r + 0.22, 0.14, 64), jogRim); jogRing.position.y = 0.07; jog.add(jogRing);

  // ---- the LENGTH fader
  const faderTop = canvasTex(72, 140); rubberFace(faderTop.g, 72, 140, false); faderTop.g.fillStyle = '#e9e7f0'; faderTop.g.fillRect(8, 66, 56, 8); faderTop.tex.needsUpdate = true;
  const capSide = new THREE.MeshPhysicalMaterial({ color: '#232428', roughness: 0.8, sheen: 0.5, sheenColor: new THREE.Color('#55565c') });
  const capTop = new THREE.MeshPhysicalMaterial({ map: faderTop.tex, roughness: 0.8, sheen: 0.5, sheenColor: new THREE.Color('#55565c') });
  const fader = new THREE.Mesh(made.fader(true) || new RoundedBoxGeometry(1.2, 1.0, 2.3, 3, 0.3), [capSide, capSide, capTop, capSide, capSide, capSide]);
  fader.position.set(FADER.x0, TOP + 0.5, FADER.z); fader.castShadow = true; fader.userData.sp = { type: 'fader' }; sp.add(fader); pick.push(fader);
  const slotHit = new THREE.Mesh(new THREE.PlaneGeometry(FADER.x1 - FADER.x0 + 1.2, 2.4), new THREE.MeshBasicMaterial({ visible: false })); // the whole track can be clicked
  slotHit.rotation.x = -Math.PI / 2; slotHit.position.set((FADER.x0 + FADER.x1) / 2, TOP + 0.02, FADER.z); slotHit.userData.sp = { type: 'fader' }; sp.add(slotHit); pick.push(slotHit);

  // ---- the printed top
  function drawPlate() {
    copyFinish(plateMat, ctx.bodyMat);
    const b = ctx.body(), g = plate.g, W = plate.c.width, Hh = plate.c.height;
    const P = (x, z) => [(x + PL.w / 2) * PX, (z + PL.d / 2) * PX];
    g.fillStyle = b.albedo; g.fillRect(0, 0, W, Hh);
    if (b.brushed) for (let y = 0; y < Hh; y++) { g.fillStyle = `rgba(${(y * 7919) % 2 ? '255,255,255' : '0,0,0'},${(((y * 104729) % 70) / 1000).toFixed(3)})`; g.fillRect(0, y, W, 1); }
    const well = (x, z, w, d, r, deep) => {
      const [px, py] = P(x - w / 2, z - d / 2);
      g.save(); g.fillStyle = deep ? '#0b0b0d' : b.well; g.beginPath(); g.roundRect(px, py, w * PX, d * PX, r * PX); g.fill();
      g.clip(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 16; g.shadowOffsetY = 6; g.lineWidth = 12; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke(); g.restore();
    };
    well(SCR.x, SCR.z, SCR.w + 1, SCR.d + 0.9, 0.6); well(RO.x, RO.z, RO.w + 0.9, RO.d + 0.9, 0.6);
    well(JOG.x, JOG.z, JOG.r * 2 + 0.9, JOG.r * 2 + 0.9, JOG.r + 0.45);
    for (const c of CTL) well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
    well((FADER.x0 + FADER.x1) / 2, FADER.z, FADER.x1 - FADER.x0 + 0.7, 0.5, 0.25, true); // the fader's track
    g.strokeStyle = b.ink; g.lineWidth = 2.4; // ticks along it: SHORT on the left, LONG on the right
    for (let i = 0; i <= 10; i++) { const x = FADER.x0 + (FADER.x1 - FADER.x0) * i / 10, l = i % 5 ? 0.25 : 0.45; g.beginPath(); g.moveTo(...P(x, FADER.z - 1.35)); g.lineTo(...P(x, FADER.z - 1.35 + l)); g.stroke(); }
    g.fillStyle = b.logo; g.font = 'italic 500 50px "Cormorant Garamond"'; g.textBaseline = 'middle'; g.letterSpacing = '0px'; g.textAlign = 'left';
    g.fillText('utopia.lab', ...P(-17.6, -5.9));
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px';
    g.fillText('SAMPLER', ...P(-11.9, -5.85));
    g.textAlign = 'center'; g.fillText('LENGTH', ...P((FADER.x0 + FADER.x1) / 2, 6.75)); g.fillText('LINK', ...P(4.4, -6.95));
    g.font = '600 13px Cinzel'; g.fillText('50 MS', ...P(FADER.x0, 6.75)); g.fillText('8 S', ...P(FADER.x1, 6.75));
    plate.tex.needsUpdate = true;
  }

  // ---- the song: loading a source, the notes and hits to mark, listening
  const tape = () => ctx.tape();
  const urlFor = (t, source) => { // where each source's audio is: the stems from the note file, the song itself for FULL
    if (!t) return null;
    if (source === 'full') return t.song.url || t.song.src || null;
    const stems = t.song.notesData?.stems; return stems ? stems[source === 'synths' ? 'melody' : '808'] || null : null;
  };
  const has = (source) => !!urlFor(tape(), source);
  const fmtSource = (s) => (s === 'full' ? 'the song' : 'the ' + s + ' stem');
  function laneOf(t, source) { // the notes the breakdown found, along the top
    const d = t.song.notesData, part = source === '808' ? '808' : source === 'synths' ? 'melody' : null;
    if (!d || !part || !d.parts[part]) return [];
    const flats = usesFlats(t.song.meta);
    return d.parts[part].notes.map((n) => ({ start: n[0], end: n[1], note: noteName(n[2], flats) }));
  }
  function stopNode() {
    if (!st.node) return;
    const { src, gain } = st.node, a = gain.context, now = a.currentTime;
    gain.gain.cancelScheduledValues(now); gain.gain.setValueAtTime(gain.gain.value, now); gain.gain.linearRampToValueAtTime(0, now + 0.01); src.stop(now + 0.012);
    st.node = null;
  }
  let settle = 0;
  function replay() { // loop whatever is in the window
    if (!st.listening || !st.buffer) return;
    stopNode();
    const a = ctx.audio(), src = a.createBufferSource(), gain = a.createGain(), now = a.currentTime, level = ctx.player.volume;
    src.buffer = st.buffer; src.loop = true; src.loopStart = st.start; src.loopEnd = st.start + st.length;
    gain.gain.setValueAtTime(0, now); gain.gain.linearRampToValueAtTime(level, now + 0.005);
    src.connect(gain).connect(a.destination); src.start(now, st.start);
    st.node = { src, gain }; st.t0 = now; st.playing = true;
  }
  const later = (ms = 140) => { clearTimeout(settle); settle = setTimeout(replay, ms); };
  function wake() { if (st.listening || !st.buffer) return; st.listening = true; ctx.stopTape(); replay(); }
  function stop() { st.listening = false; st.playing = false; stopNode(); }
  function toggle() { if (!st.buffer) return; if (st.playing) stop(); else { st.listening = true; ctx.stopTape(); replay(); } }
  async function load(source) {
    const t = tape(); if (!t || !has(source) || (st.source === source && (st.buffer || st.loading))) return;
    stop(); st.source = source; st.buffer = null; st.loading = 'loading ' + fmtSource(source) + '…';
    const key = t.song.key + ':' + source;
    try {
      if (!cache.has(key)) {
        const r = await fetch(urlFor(t, source)); if (!r.ok) throw new Error(r.status === 404 ? 'its audio isn’t in audio/' : 'error ' + r.status);
        const buffer = await ctx.audio().decodeAudioData(await r.arrayBuffer());
        cache.set(key, { buffer, peaks: peaksOf(buffer) });
      }
      if (st.source !== source || tape() !== t) return; // another source or tape was picked while this one loaded
      const got = cache.get(key), hits = (t.song.notesData?.hits?.[source] || []).map(([start, length, note]) => ({ start, length, note }));
      Object.assign(st, { buffer: got.buffer, peaks: got.peaks, seconds: got.buffer.duration, notes: laneOf(t, source), hits, loading: '' });
      const first = hits[0]; st.length = clamp(first ? first.length : 1, SHORTEST, LONGEST); st.start = first ? first.start : 0;
      replay();
    } catch (e) { if (st.source === source) st.loading = 'couldn’t load ' + fmtSource(source) + ': ' + e.message; }
  }
  function watchTape() { // the slot can change while the sampler is on: follow it
    const t = tape(), id = t ? t.song.key : null;
    if (id === st.tapeId) return;
    st.tapeId = id; stop(); Object.assign(st, { buffer: null, peaks: null, source: null, loading: '', hits: [], notes: [] });
    if (!t) return;
    loadNotes(t.song).then(() => { if (tape() === t) { const s = SOURCES.map((x) => x[0]).find(has); if (s) load(s); } });
  }
  const lastStart = () => Math.max(0, st.seconds - st.length);
  function moveTo(t, ms) { if (!st.buffer) return; st.start = clamp(t, 0, lastStart()); later(ms); }
  function setLength(v) { if (!st.buffer) return; st.length = clamp(v, SHORTEST, LONGEST); st.start = clamp(st.start, 0, lastStart()); later(); }
  const faderF = () => Math.log(st.length / SHORTEST) / Math.log(LONGEST / SHORTEST);
  const noteAt = () => st.notes.find((n) => n.start - 0.03 <= st.start + 0.05 && st.start + 0.05 < n.end);
  const popUp = (label, value, ms = 1400) => { st.pop = { label, value, until: performance.now() + ms }; };
  function keep() {
    const t = tape(); if (!st.buffer || !t) return;
    const name = t.song.title, cut = { source: st.source, start: st.start, length: st.length };
    ctx.save('sample', name, async () => {
      if (ctx.keep) {
        popUp('KEEP', 'cutting…', 60000);
        try { st.saved = { file: await ctx.keep(t, cut), folder: name + '/Vital', until: performance.now() + 6000 }; popUp('SAVED', st.saved.file, 3200); }
        catch (e) { popUp('NOT SAVED', e.message, 4000); }
        ctx.saved(); return;
      }
      const file = `${name} ${PRESET[cut.source]} (sampled).vital`;
      st.saved = { file, folder: name + '/Vital', until: performance.now() + 6000 }; popUp('SAVED', file, 3200); ctx.saved();
    });
  }
  function control(id) {
    const c = CTL.find((x) => x.id === id);
    if (c?.src) { if (has(id)) load(id); else popUp(c.text, 'NOT HERE'); }
    else if (id === 'shorter' || id === 'longer') { wake(); setLength(st.length + (id === 'longer' ? 0.05 : -0.05)); }
    else if (id === 'play') toggle();
    else if (id === 'keep') keep();
  }

  // ---- on and off: sliding in, the magnets, pulling it away
  const attached = () => ['in', 'pull', 'on', 'grab', 'free', 'back'].includes(st.phase);
  function open() {
    if (attached()) return;
    st.from = st.off; st.fromX = st.x; st.t = 0; st.phase = 'in'; sp.visible = true; S.sampler = true;
    st.tapeId = undefined; drawPlate();
  }
  function close() { // pulled away or BACK: the magnets let go and it slides off the desk
    if (!attached()) return;
    if (st.phase === 'on' || st.phase === 'grab') ctx.unsnap();
    st.from = st.off; st.fromX = st.x; st.t = 0; st.phase = 'out'; st.drag = null; S.sampler = false;
    stop(); ctx.closing();
  }
  function snap() { st.phase = 'on'; st.off = 0; st.x = 0; st.v = -4.5; st.pulse = 0; ctx.snap(); }

  function update(dt) {
    const reduce = ctx.reduce();
    if (st.phase === 'parked') return;
    st.t += dt;
    if (st.phase === 'in' || st.phase === 'back') { // slid in by hand, slowing down as it gets close
      const u = clamp01(st.t / (reduce ? 0.12 : st.phase === 'in' ? 0.6 : 0.25)), e = easeOut(u);
      st.off = st.from + (NEAR - st.from) * e; st.x = st.fromX * (1 - e);
      if (u >= 1) { st.phase = 'pull'; st.t = 0; st.from = st.off; st.fromX = st.x; }
    } else if (st.phase === 'pull') { // then the magnets take it, faster and faster
      const u = clamp01(st.t / (reduce ? 0.02 : 0.085)); st.off = st.from * (1 - u * u); st.x = st.fromX * (1 - u * u);
      if (u >= 1) snap();
    } else if (st.phase === 'on') { // a little squash into the device, and back
      if (reduce) { st.off = 0; st.v = 0; } else spring(st, 'off', 0, 1400, 30, dt, -0.05);
    } else if (st.phase === 'out') {
      const u = clamp01(st.t / (reduce ? 0.12 : 0.6)), e = easeIn(u);
      st.off = st.from + (AWAY - st.from) * e; st.x = st.fromX * (1 - e) + st.fromX * 0.6 * e;
      if (u >= 1) { st.phase = 'parked'; sp.visible = false; st.off = AWAY; st.x = 0; ctx.camera(0); return; }
    }
    sp.position.set(ctx.dev.position.x + st.x, 0, Z0 + st.off);
    st.cam += ((attached() ? 1 : 0) - st.cam) * Math.min(1, dt * (reduce ? 60 : 3.2));
    ctx.camera(smooth(st.cam));
    if (attached()) watchTape();

    const accent = new THREE.Color(ctx.accent()), glow = S.glow;
    st.pulse += dt; // the seam lights up from the middle out, then fades
    const pu = st.pulse, lvl = Math.exp(-pu * 6); seam.visible = seamGlow.visible = pu < 0.7; seam.scale.x = seamGlow.scale.x = Math.max(0.001, smooth(pu / 0.1));
    seam.material.color.copy(accent).multiplyScalar(22 * glow * lvl); seamGlow.material.color.copy(accent).multiplyScalar(0.8 * glow * lvl);
    linkLed.material.color.copy(st.phase === 'on' || st.phase === 'grab' ? accent.clone().multiplyScalar(10 * glow) : OFF);
    frameMat.color.copy(st.buffer ? accent.clone().multiplyScalar((st.playing ? 5.5 : 3.2) * glow) : OFF);
    deskGlow.material.color.copy(accent); deskGlow.material.opacity = S.underglow ? 0.22 : 0;
    const lit = { 808: st.source === '808', synths: st.source === 'synths', full: st.source === 'full', play: st.playing, keep: !!st.buffer };
    for (const c of CTL) {
      if (reduce) c.p = c.down ? 1 : 0; else spring(c, 'p', c.down ? 1 : 0, 900, 22, dt);
      c.mesh.position.y = TOP + c.h / 2 - 0.21 * c.h * c.p; c.mesh.scale.y = Math.max(0.35, 1 - 0.42 * c.p);
      const avail = !c.src || has(c.id), level = (lit[c.id] ? (c.white ? 1 : 0.6) : 0) * glow * (avail ? 1 : 0);
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.4 * level; c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 5 * level;
      c.topMat.color.setScalar(avail ? 1 : 0.55);
    }
    jog.rotation.y += (-st.jog - jog.rotation.y) * Math.min(1, dt * 30);
    fader.position.x += (FADER.x0 + (FADER.x1 - FADER.x0) * (st.buffer ? faderF() : 0.5) - fader.position.x) * Math.min(1, dt * 24);
    drawScreen(); drawReadout();
  }

  // ---- what the screens show
  function drawScreen() {
    const g = scr.g, [W, Hh] = SCR_PX, acc = ctx.accent(), hi = ctx.accentHi();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, Hh);
    g.textBaseline = 'middle'; g.textAlign = 'center';
    const t = tape(), msg = !t ? 'Slot a tape: drag one onto the device' : st.loading || (!st.buffer ? (SOURCES.some(([s]) => has(s)) ? 'reading the tape…' : 'This tape has no audio. Drop a real song on the window.') : '');
    if (msg) { g.font = '44px VT323'; g.fillStyle = '#8a86a3'; g.fillText(msg, W / 2, Hh / 2); scr.tex.needsUpdate = true; return; }
    const ww = WIN * W, left = (W - ww) / 2, k = ww / st.length, t0 = st.start - left / k, x = (s) => (s - t0) * k, end = st.start + st.length;
    // the window's soft inside
    g.fillStyle = acc + '14'; g.beginPath(); g.roundRect(left, FRAME[0], ww, FRAME[1] - FRAME[0], 16); g.fill();
    // the notes the breakdown found, along the top
    g.font = '28px VT323'; g.textAlign = 'left';
    for (const n of st.notes) {
      const a = x(n.start), b = x(n.end); if (b < 0 || a > W) continue;
      const on = n.end > st.start && n.start < end;
      g.fillStyle = on ? acc + '66' : '#26262d'; g.beginPath(); g.roundRect(a + 1, LANE[0], Math.max(3, b - a - 2), LANE[1] - LANE[0], 7); g.fill();
      if (b - a > 44 && n.note) { g.fillStyle = on ? '#ffffff' : '#8a86a3'; g.fillText(n.note, Math.max(a, 0) + 8, (LANE[0] + LANE[1]) / 2 + 1); }
    }
    // the bars, on a grid fixed to the song so they don't shimmer as it moves
    const [top, bottom] = WAVE, mid = (top + bottom) / 2, half = (bottom - top) / 2, sr = st.buffer.sampleRate, BAR = 5, step = (BAR + 3) / k;
    g.fillStyle = '#25242f'; g.fillRect(0, mid, W, 2);
    for (let i = Math.floor(Math.max(t0, 0) / step); ; i++) {
      const s = i * step, px = x(s); if (px > W || s >= st.seconds) break;
      const a = Math.floor(s * sr / BIN), b = Math.max(a + 1, Math.floor((s + step) * sr / BIN));
      let m = 0; for (let j = a; j < b && j < st.peaks.length; j++) if (st.peaks[j] > m) m = st.peaks[j];
      const h = Math.max(3, Math.pow(m, 0.7) * half * 2 * 0.94);
      g.fillStyle = s + step > st.start && s < end ? acc : '#4a4953'; g.beginPath(); g.roundRect(px, mid - h / 2, BAR, h, 2); g.fill();
    }
    // clean hits worth sampling, as dots under the song
    g.fillStyle = hi;
    for (const h of st.hits) { const a = x(h.start); if (a < -10 || a > W + 10) continue; g.beginPath(); g.arc(a, FRAME[1] + 9, 5, 0, 7); g.fill(); }
    // the time along the bottom
    const every = [0.01, 0.02, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60].find((s) => s * k >= 150) || 60, digits = every < 0.1 ? 2 : every < 1 ? 1 : 0;
    g.fillStyle = '#5d5a72'; g.font = '30px VT323'; g.textAlign = 'center';
    for (let s = Math.ceil(Math.max(t0, 0) / every) * every; x(s) < W && s <= st.seconds; s += every) { g.fillRect(x(s) - 1, Hh - 38, 2, 7); g.fillText(clock(s, digits), x(s), Hh - 10); }
    // where the loop is playing
    if (st.playing && st.node) { const at = st.start + ((st.node.gain.context.currentTime - st.t0) % st.length); g.fillStyle = '#ffffff'; g.fillRect(x(at) - 1.5, top - 8, 3, bottom - top + 16); }
    scr.tex.needsUpdate = true;
  }
  function drawReadout() {
    const g = ro.g, [W, Hh] = RO_PX, acc = ctx.accentHi(), dim = '#8a86a3', t = tape();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, Hh); g.textBaseline = 'alphabetic'; g.textAlign = 'left';
    if (!t) { ro.tex.needsUpdate = true; return; }
    const meta = t.song.meta || '', bpm = (meta.match(/(\d+) BPM/) || [])[1], key = meta.match(/· (\S+) (minor|major)/);
    g.font = '38px VT323'; g.fillStyle = acc; g.fillText(t.song.title.toUpperCase().slice(0, 14), 18, 40);
    g.textAlign = 'right'; g.fillStyle = dim; g.fillText([bpm, key ? key[1] + (key[2] === 'minor' ? 'm' : '') : ''].filter(Boolean).join(' · '), W - 18, 40);
    g.fillStyle = '#25242f'; g.fillRect(18, 54, W - 36, 2); g.textAlign = 'left';
    const pop = st.pop && performance.now() < st.pop.until ? st.pop : null;
    if (pop) { g.font = '34px VT323'; g.fillStyle = dim; g.fillText(pop.label, 18, 98); g.font = pop.value.length > 16 ? '40px VT323' : '64px VT323'; g.fillStyle = '#ffffff'; g.fillText(pop.value, 18, 168); }
    else if (st.buffer) {
      const n = noteAt();
      g.font = '34px VT323'; g.fillStyle = dim; g.fillText('START', 18, 98); g.fillText('NOTE', 18, 214);
      g.textAlign = 'right'; g.fillText('LENGTH', W - 18, 98);
      g.font = '66px VT323'; g.fillStyle = '#ffffff'; g.textAlign = 'left'; g.fillText(clock(st.start), 18, 160);
      g.textAlign = 'right'; g.font = '50px VT323'; g.fillStyle = acc; g.fillText(st.length.toFixed(2) + ' s', W - 18, 214);
      g.textAlign = 'left'; g.fillStyle = n?.note ? '#ffffff' : '#3a3850'; g.fillText(n?.note || '--', 110, 214);
    }
    ro.tex.needsUpdate = true;
  }

  // ---- pointer and keys
  const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -(TOP + 0.4)), v3 = new THREE.Vector3();
  const local = (ray) => (ray.ray.intersectPlane(dragPlane, v3) ? sp.worldToLocal(v3.clone()) : null);
  const jogAngle = (e) => { const c = sp.localToWorld(new THREE.Vector3(JOG.x, TOP + 0.8, JOG.z)).project(ctx.camera3); return Math.atan2(e.clientY - (1 - c.y) / 2 * innerHeight, e.clientX - (c.x + 1) / 2 * innerWidth); };
  const winUnits = WIN * SCR.w;
  function fade(ray) { const p = local(ray); if (p) { wake(); setLength(SHORTEST * Math.pow(LONGEST / SHORTEST, clamp01((p.x - FADER.x0) / (FADER.x1 - FADER.x0)))); } }
  function pointerDown(ray, e) {
    if (!attached() || st.phase === 'out') return false;
    const hit = ray.intersectObjects(pick, false)[0]; if (!hit) return false;
    const u = hit.object.userData.sp;
    if (u.type === 'ctl') { const c = CTL.find((x) => x.id === u.id); c.down = true; ctx.click(); control(u.id); }
    else if (u.type === 'jog') { st.drag = { type: 'jog', a: jogAngle(e) }; wake(); }
    else if (u.type === 'fader') { st.drag = { type: 'fader' }; fade(ray); }
    else if (u.type === 'screen') { const p = local(ray); if (p && st.buffer) { st.drag = { type: 'screen', x: p.x, start: st.start }; wake(); } }
    else if (u.type === 'body') { // grabbing the sampler itself: pull it away to put it back
      const p = ray.ray.intersectPlane(dragPlane, v3) ? v3.clone() : null; if (!p) return true;
      st.drag = { type: 'body', z: p.z, x: p.x, off: st.off, sx: st.x };
      if (st.phase === 'on') st.phase = 'grab';
    }
    return true;
  }
  function drag(ray) {
    const d = st.drag; if (!d) return false;
    if (d.type === 'jog') return true; // the angle comes from jogTurn
    if (d.type === 'fader') { fade(ray); return true; }
    if (d.type === 'screen') { const p = local(ray); if (p) moveTo(d.start + (d.x - p.x) * (st.length / winUnits)); return true; }
    if (d.type === 'body') {
      if (!ray.ray.intersectPlane(dragPlane, v3)) return true;
      const pull = v3.z - d.z, side = v3.x - d.x;
      if (st.phase === 'grab') { // the magnets hold on, until you pull hard enough
        st.off = Math.max(0, pull) * 0.16; st.x = 0;
        if (pull > BREAK) { st.phase = 'free'; ctx.unsnap(); }
      } else if (st.phase === 'free') {
        st.off = Math.max(0.3, d.off + pull); st.x = d.sx + side;
        if (st.off < CATCH && Math.abs(st.x) < 3) { // brought back close while still held: the magnets take it
          st.phase = 'pull'; st.t = 0; st.from = st.off; st.fromX = st.x;
          Object.assign(d, { z: v3.z, x: v3.x, off: 0, sx: 0 }); // keep holding: pulling again has to break the magnets again
        }
      } else if (st.phase === 'on') st.phase = 'grab';
    }
    return true;
  }
  function jogTurn(e) { // dragging round the jog wheel
    const d = st.drag; if (!d || d.type !== 'jog') return false;
    const a = jogAngle(e); let da = a - d.a; da = Math.atan2(Math.sin(da), Math.cos(da)); d.a = a;
    st.jog += da; moveTo(st.start + (da / (Math.PI * 2)) * JOG.turn * st.length);
    st.tick += da; while (Math.abs(st.tick) > Math.PI / 16) { st.tick -= Math.sign(st.tick) * Math.PI / 16; ctx.tick(); }
    return true;
  }
  function pointerUp() {
    const d = st.drag; st.drag = null; for (const c of CTL) c.down = false;
    if (!d || d.type !== 'body') return;
    if (st.phase === 'grab') { st.phase = 'on'; st.v = 0; } // let go before the magnets broke: it settles back
    else if (st.phase === 'free') { if (st.off > 5) close(); else { st.from = st.off; st.fromX = st.x; st.t = 0; st.phase = 'back'; } }
  }
  function wheel(ray, e) {
    if (!attached()) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.sp; if (!u) return false;
    if (!st.buffer) return u.type !== 'body';
    if (u.type === 'screen' && e.ctrlKey) { wake(); setLength(st.length * Math.exp(e.deltaY * 0.012)); return true; } // pinch on the trackpad
    if (u.type === 'screen' || u.type === 'jog') {
      const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY; wake(); moveTo(st.start + d * st.length / 240);
      if (u.type === 'jog') { st.jog += d / 240 * Math.PI * 2 / JOG.turn; ctx.tick(); }
      return true;
    }
    if (u.type === 'fader') { wake(); setLength(st.length * Math.exp(-Math.sign(e.deltaY) * 0.08)); return true; }
    return u.type !== 'body';
  }
  function key(id) { // the main device's keys while the sampler is on
    if (id === 'up' || id === 'down') { wake(); setLength(st.length + (id === 'up' ? 0.05 : -0.05)); }
    else if (id === 'ok') keep();
    else if (id === 'play') toggle();
    else if (id === 'back') close();
  }
  function nudge(s) { wake(); moveTo(st.start + s); }
  const hovering = (ray) => {
    if (!attached()) return null;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.sp; if (!u) return null;
    return u.type === 'ctl' ? 'pointer' : u.type === 'fader' ? 'ew-resize' : u.type === 'body' ? (st.drag ? 'grabbing' : 'grab') : 'grab';
  };
  const command = () => { // the same cut, typed in the terminal
    const t = tape(); if (!t || !st.buffer) return '';
    return `$ utopia sample "${t.song.title}" --from ${st.source} --at ${clock(st.start)} --length ${st.length.toFixed(2)}`;
  };
  const zone = () => { // the desk it covers, while it's on
    if (!attached()) return null;
    const cx = ctx.dev.position.x; return { x0: cx - SP.W / 2, x1: cx + SP.W / 2, z0: Z0 - SP.D / 2, z1: Z0 + SP.D / 2 };
  };
  return {
    open, close, update, pointerDown, drag, jogTurn, pointerUp, wheel, key, nudge, hovering, restyle: drawPlate, command, zone,
    active: attached, dragging: () => !!st.drag, playing: () => st.playing, meshes: [body, plateMesh], info: () => st, overview,
  };

  function overview(cols) { // the whole song squeezed into `cols` columns, for the main screen
    if (!st.peaks) return null;
    if (st.ov && st.ov.cols === cols && st.ov.peaks === st.peaks) return st.ov.v;
    const v = new Float32Array(cols), per = st.peaks.length / cols;
    for (let c = 0; c < cols; c++) { let m = 0; for (let j = Math.floor(c * per); j < Math.floor((c + 1) * per); j++) if (st.peaks[j] > m) m = st.peaks[j]; v[c] = m; }
    st.ov = { cols, peaks: st.peaks, v }; return v;
  }
}

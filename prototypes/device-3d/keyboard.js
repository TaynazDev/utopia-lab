// NOTES, full size: the device morphs into a 37-key controller. Naturals in the body's colour, sharps in lit
// rubber, a light guide over the keys, and a wide LCD where the notes fall onto the key that plays them.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { PARTS, SPEEDS, sounding, barOf, barLen, firstNote, noteName, usesFlats, midiFile } from './notes.js';

export const KB = { W: 54, D: 24 };
const PL = { w: KB.W - 2.6, d: KB.D - 2.6 }, PX = 40; // the printed plate, and its pixels per unit
const NK = 37, BED_X0 = -11.5, BED_W = 36, WW = BED_W / 22, KZ0 = -1.6, WD = 10.6, BD = 6.4, BW = WW * 0.56;
const SCR = { x: BED_X0 + BED_W / 2, z: -6.5, w: BED_W, d: 6.2 }, RO = { x: -19.8, z: -6.6, w: 12, d: 5.4 };
const BLACK = new Set([1, 3, 6, 8, 10]);
const clamp01 = (v) => Math.max(0, Math.min(1, v)), smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
const OFF = new THREE.Color('#141417');

function canvasTex(w, h) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  return { c, g: c.getContext('2d'), tex };
}
// light through silicone: dim in the middle, bright at the edges
function edgeGlow(w, h) {
  const t = canvasTex(w, h), g = t.g;
  const gx = g.createLinearGradient(0, 0, w, 0); gx.addColorStop(0, '#ffffff'); gx.addColorStop(0.22, '#5a5a5a'); gx.addColorStop(0.78, '#5a5a5a'); gx.addColorStop(1, '#ffffff');
  g.fillStyle = gx; g.fillRect(0, 0, w, h);
  const gy = g.createLinearGradient(0, 0, 0, h); gy.addColorStop(0, 'rgba(0,0,0,.55)'); gy.addColorStop(0.85, 'rgba(0,0,0,0)'); gy.addColorStop(1, 'rgba(255,255,255,.6)');
  g.fillStyle = gy; g.fillRect(0, 0, w, h); t.tex.needsUpdate = true; return t.tex;
}
function grain(w, h, base, dots) {
  const t = canvasTex(w, h); t.g.fillStyle = base; t.g.fillRect(0, 0, w, h);
  for (let i = 0; i < w * h / 50; i++) { t.g.fillStyle = dots; t.g.fillRect(Math.random() * w, Math.random() * h, 1.5, 1.5); }
  t.tex.needsUpdate = true; return t.tex;
}

export function createKeyboard(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const kb = new THREE.Group(); kb.position.copy(ctx.dev.position); kb.rotation.x = ctx.dev.rotation.x; kb.visible = false; ctx.scene.add(kb);
  const st = { m: 0, lastM: 0, dir: 0, cursor: 0, base: 36, clicked: null, open: false };
  const pick = [];

  // ---- the body: same material as the device, so it keeps its finish
  const plate = canvasTex(PL.w * PX, PL.d * PX); // one pixel grid with the plate, so the prints sit under their parts
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(new RoundedBoxGeometry(KB.W, DH, KB.D, 6, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; kb.add(body);
  const plateMesh = new THREE.Mesh(new THREE.PlaneGeometry(PL.w, PL.d), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; kb.add(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-24.5, -9.5], [24.5, -9.5], [-24.5, 9.5], [24.5, 9.5]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); kb.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(KB.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, KB.D / 2 - 0.9); kb.add(strip);

  // ---- screens: the wide one over the keys, the readout on the left
  const scr = canvasTex(1440, 248), ro = canvasTex(480, 216);
  const screenMat = new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false }), roMat = new THREE.MeshBasicMaterial({ map: ro.tex, toneMapped: false });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), screenMat); screen.rotation.x = -Math.PI / 2; screen.position.set(SCR.x, TOP + 0.01, SCR.z); kb.add(screen);
  screen.userData.kb = { type: 'screen' }; pick.push(screen);
  const roMesh = new THREE.Mesh(new THREE.PlaneGeometry(RO.w, RO.d), roMat); roMesh.rotation.x = -Math.PI / 2; roMesh.position.set(RO.x, TOP + 0.01, RO.z); kb.add(roMesh);
  for (const s of [SCR, RO]) { const gl = new THREE.Mesh(new THREE.PlaneGeometry(s.w, s.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 })); gl.rotation.x = -Math.PI / 2; gl.position.set(s.x, TOP + 0.05, s.z); kb.add(gl); }

  // ---- the keys, on hinges at their back edge
  const keys = [];
  const naturalMat = () => new THREE.MeshPhysicalMaterial({ roughness: 0.55, clearcoat: 0.25, clearcoatRoughness: 0.5, emissive: '#000' }); // satin, in the body's own colour
  const rubberTop = grain(64, 256, '#2b2c30', 'rgba(255,255,255,.04)'), rubberGlow = edgeGlow(64, 256);
  const whiteGeo = new RoundedBoxGeometry(WW - 0.12, 1.0, WD, 3, 0.14), blackGeo = new RoundedBoxGeometry(BW, 1.15, BD, 4, 0.22);
  let w = 0;
  for (let i = 0; i < NK; i++) {
    const black = BLACK.has(i % 12), x = black ? BED_X0 + w * WW : BED_X0 + (w + 0.5) * WW;
    if (!black) w++;
    const hinge = new THREE.Group(); hinge.position.set(x, black ? TOP + 0.85 : TOP + 0.06, KZ0); kb.add(hinge);
    let mats;
    if (black) {
      const top = new THREE.MeshPhysicalMaterial({ map: rubberTop, emissiveMap: rubberGlow, emissive: '#000', roughness: 0.82, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color('#55565c') });
      const side = new THREE.MeshPhysicalMaterial({ color: '#1f2024', emissive: '#000', roughness: 0.85, sheen: 0.5, sheenColor: new THREE.Color('#55565c') });
      mats = [side, side, top, side, side, side];
    } else { const m = naturalMat(); mats = [m, m, m, m, m, m]; }
    const mesh = new THREE.Mesh(black ? blackGeo : whiteGeo, mats); mesh.position.z = (black ? BD : WD) / 2; mesh.castShadow = mesh.receiveShadow = true;
    mesh.userData.kb = { type: 'key', i }; pick.push(mesh); hinge.add(mesh);
    const led = new THREE.Mesh(new THREE.BoxGeometry(black ? 0.5 : 0.8, 0.08, 0.26), new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
    led.position.set(x, TOP + 0.05, KZ0 - 0.75); kb.add(led);
    keys.push({ i, black, x, hinge, mesh, mats, led, p: 0, v: 0, rise: 0 });
  }

  // ---- rubber controls on the left
  const CTL = [
    { id: '808', x: -24.2, z: -0.4, w: 3.6, d: 2.2, text: '808', white: true }, { id: 'chords', x: -19.8, z: -0.4, w: 3.6, d: 2.2, text: 'CHORDS', white: true },
    { id: 'melody', x: -15.4, z: -0.4, w: 3.6, d: 2.2, text: 'MELODY', white: true },
    { id: 'play', x: -24.2, z: 3.4, w: 3.6, d: 2.2, text: 'PLAY', white: true }, { id: 'solo', x: -19.8, z: 3.4, w: 3.6, d: 2.2, text: 'SOLO' },
    { id: 'midi', x: -15.4, z: 3.4, w: 3.6, d: 2.2, text: 'MIDI' }, { id: 'back', x: -16.2, z: 7.9, r: 1.5, text: 'BACK' },
  ];
  for (const c of CTL) {
    const round = !!c.r, W = round ? c.r * 2 : c.w, D = round ? c.r * 2 : c.d, t = canvasTex(Math.round(W * 64), Math.round(D * 64)), g = t.g;
    const rg = g.createRadialGradient(t.c.width / 2, t.c.height * 0.44, 2, t.c.width / 2, t.c.height / 2, Math.max(t.c.width, t.c.height) * 0.62);
    if (c.white) { rg.addColorStop(0, '#f5f4f0'); rg.addColorStop(0.6, '#e4e2dc'); rg.addColorStop(1, '#bcb9b1'); } else { rg.addColorStop(0, '#3e3f44'); rg.addColorStop(0.6, '#2d2e32'); rg.addColorStop(1, '#1c1d20'); }
    g.fillStyle = rg; g.fillRect(0, 0, t.c.width, t.c.height);
    g.fillStyle = c.white ? '#2a2a2e' : '#c6c7cc'; g.font = `600 ${c.text.length > 4 ? 30 : 38}px Cinzel`; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(c.text, t.c.width / 2, t.c.height / 2 + 2); t.tex.needsUpdate = true;
    if (round) { t.tex.center.set(0.5, 0.5); t.tex.rotation = Math.PI / 2; }
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color(c.white ? '#ffffff' : '#55565c'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: c.white ? '#d8d6d0' : '#232428' });
    const geo = round ? new THREE.CylinderGeometry(c.r, c.r * 1.04, 0.95, 48) : new RoundedBoxGeometry(c.w, 0.95, c.d, 4, 0.32);
    const mesh = new THREE.Mesh(geo, round ? [sideMat, topMat, sideMat] : [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + 0.47, c.z); mesh.castShadow = true; mesh.userData.kb = { type: 'ctl', id: c.id }; kb.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, p: 0, v: 0, down: false });
  }
  // the speed knob, with an LED for each speed
  const KNOB = { x: -23.2, z: 7.9, r: 1.5 };
  const knob = new THREE.Group(); knob.position.set(KNOB.x, TOP, KNOB.z); kb.add(knob);
  const knobMesh = new THREE.Mesh(new THREE.CylinderGeometry(KNOB.r, KNOB.r * 1.06, 1.3, 48), new THREE.MeshPhysicalMaterial({ color: '#232428', roughness: 0.5, metalness: 0.3, clearcoat: 0.4 }));
  knobMesh.position.y = 0.65; knobMesh.castShadow = true; knobMesh.userData.kb = { type: 'knob' }; knob.add(knobMesh); pick.push(knobMesh);
  const notch = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.05, KNOB.r * 0.8), new THREE.MeshBasicMaterial({ color: '#ffffff', toneMapped: false }));
  notch.position.set(0, 1.32, -KNOB.r * 0.5); knob.add(notch);
  const SPEED_A = [150, 90, 30].map((a) => (a * Math.PI) / 180);
  const speedLeds = SPEED_A.map((a) => { const l = new THREE.Mesh(new THREE.SphereGeometry(0.2, 12, 8), new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); l.position.set(KNOB.x + Math.cos(a) * (KNOB.r + 0.75), TOP + 0.08, KNOB.z - Math.sin(a) * (KNOB.r + 0.75)); kb.add(l); return l; });

  // ---- the printed top plate
  function drawPlate() {
    const b = ctx.body(), g = plate.g, W = plate.c.width, H = plate.c.height;
    const P = (x, z) => [(x + PL.w / 2) * PX, (z + PL.d / 2) * PX];
    g.fillStyle = b.albedo; g.fillRect(0, 0, W, H);
    if (b.brushed) for (let y = 0; y < H; y++) { g.fillStyle = `rgba(${Math.random() < 0.5 ? '255,255,255' : '0,0,0'},${(Math.random() * 0.07).toFixed(3)})`; g.fillRect(0, y, W, 1); }
    if (b.grain) for (let i = 0; i < W * H / 25; i++) { g.fillStyle = `rgba(255,255,255,${(Math.random() * 0.05).toFixed(3)})`; g.fillRect(Math.random() * W, Math.random() * H, 1.4, 1.4); }
    const well = (x, z, w, d, r, deep) => {
      const [px, py] = P(x - w / 2, z - d / 2);
      g.save(); g.fillStyle = deep ? '#0b0b0d' : b.well; g.beginPath(); g.roundRect(px, py, w * PX, d * PX, r * PX); g.fill();
      g.clip(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 16; g.shadowOffsetY = 6; g.lineWidth = 12; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke(); g.restore();
    };
    well(SCR.x, SCR.z, SCR.w + 1, SCR.d + 1, 0.6); well(RO.x, RO.z, RO.w + 0.9, RO.d + 0.9, 0.6);
    well(BED_X0 + BED_W / 2, KZ0 + WD / 2 - 0.9, BED_W + 0.8, WD + 2.6, 0.5, true); // the key bed, with the light guide along its back
    for (const c of CTL) c.r ? well(c.x, c.z, c.r * 2 + 0.7, c.r * 2 + 0.7, c.r + 0.35) : well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
    well(KNOB.x, KNOB.z, KNOB.r * 2 + 0.8, KNOB.r * 2 + 0.8, KNOB.r + 0.4);
    g.fillStyle = b.logo; g.font = 'italic 500 46px "Cormorant Garamond"'; g.textBaseline = 'middle'; g.textAlign = 'left'; g.letterSpacing = '0px';
    g.textAlign = 'right'; g.fillText('utopia.lab', ...P(25.4, 10.0)); // on the front lip, under the keys
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.textAlign = 'center';
    g.fillText('SPEED', ...P(KNOB.x, KNOB.z + KNOB.r + 0.95)); g.fillText('EXPORT', ...P(-15.4, 3.4 + 1.1 + 0.85));
    ['½', '¾', '1×'].forEach((s, i) => { const a = SPEED_A[i]; g.fillText(s, ...P(KNOB.x + Math.cos(a) * (KNOB.r + 1.45), KNOB.z - Math.sin(a) * (KNOB.r + 1.45))); });
    plate.tex.needsUpdate = true;
    for (const k of keys) if (!k.black) { k.mats[0].color.set(b.albedo); k.mats[0].metalness = b.metal * 0.8; k.mats[0].roughness = Math.max(0.32, b.rough); }
  }

  // ---- what it shows
  const data = () => ctx.tape()?.song.notesData;
  const now = () => (ctx.S.playing === ctx.tape() && ctx.player.readyState >= 1 ? ctx.player.currentTime : null); // not while the audio is still loading
  const notesOf = () => data()?.parts[S.part]?.notes || [];
  function baseFor() { // the lowest C that fits the part on 37 keys
    let lo = 127, hi = 0; for (const n of notesOf()) for (const p of [n[2], n[3]]) if (p != null) { lo = Math.min(lo, p); hi = Math.max(hi, p); }
    if (lo > hi) return 48;
    let base = Math.floor(lo / 12) * 12; while (hi > base + 36 && base + 12 <= lo) base += 12; return base;
  }
  const keyX = (p) => { const k = keys[p - st.base]; return k ? k.x : null; };
  function drawScreen(t) { // notes fall from the far edge onto the key that plays them
    const d = data(), g = scr.g, W = scr.c.width, H = scr.c.height, acc = ctx.accent(), hi = ctx.accentHi();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H);
    if (!d) return;
    const top = 44, nowY = H - 6, secs = barLen(d) * 2, pps = (nowY - top) / secs, ux = (x) => ((x - BED_X0) / BED_W) * W;
    for (const k of keys) if (k.black) { g.fillStyle = '#111118'; g.fillRect(ux(k.x) - (BW * 40) / 2, top, BW * 40, H - top); }
    g.font = '26px VT323'; g.textBaseline = 'alphabetic'; g.textAlign = 'left';
    for (let b = barOf(d, t) - 1; b < barOf(d, t) + 4; b++) { // bar lines
      const y = nowY - (d.barOne + (b - 1) * barLen(d) - t) * pps; if (y < top || y > H) continue;
      g.fillStyle = '#2a2935'; g.fillRect(0, y, W, 2); if (b >= 1) { g.fillStyle = '#5d5a72'; g.fillText(String(b), 8, y - 6); }
    }
    g.save(); g.beginPath(); g.rect(0, top, W, H - top); g.clip();
    for (const n of notesOf()) {
      if (n[1] < t - 0.1 || n[0] > t + secs) continue;
      const x = keyX(n[2]); if (x == null) continue;
      const k = keys[n[2] - st.base], cw = (k.black ? BW : WW) * 40 * 0.78, on = n[0] <= t && t < n[1];
      const y1 = nowY - (n[0] - t) * pps, y0 = nowY - (n[1] - t) * pps;
      g.fillStyle = on ? '#ffffff' : acc; g.beginPath(); g.roundRect(ux(x) - cw / 2, y0, cw, Math.max(4, y1 - y0 - 2), 5); g.fill();
      if (n[3] != null && keyX(n[3]) != null) { g.strokeStyle = hi; g.lineWidth = 3; g.beginPath(); g.moveTo(ux(x), y0 + 2); g.lineTo(ux(keyX(n[3])), y0 - 10); g.stroke(); }
    }
    g.restore();
    g.fillStyle = hi; g.fillRect(0, nowY, W, 3);
    // a tip along the top, one at a time; long ones scroll
    const tips = d.parts[S.part]?.tips || [];
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, top - 2); g.fillStyle = '#25242f'; g.fillRect(0, top - 2, W, 2);
    if (tips.length) {
      const clock = performance.now() / 1000, i = Math.floor(clock / 9) % tips.length, txt = tips[i];
      g.font = '32px VT323'; g.fillStyle = '#aaa6c4'; const tw = g.measureText(txt).width;
      const x = tw < W - 24 ? 12 : 12 - Math.max(0, ((clock % 9) - 1.5) / 6) * (tw - W + 36);
      g.fillText(txt, x, 32);
    }
    scr.tex.needsUpdate = true;
  }
  function drawReadout(t) {
    const d = data(), g = ro.g, W = ro.c.width, H = ro.c.height, acc = ctx.accentHi();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H);
    if (!d) return;
    const flats = usesFlats(ctx.tape().song.meta), on = [...new Set(sounding(notesOf(), t).map((n) => noteName(n[2], flats)))];
    g.textBaseline = 'alphabetic'; g.textAlign = 'left';
    g.font = '52px VT323'; g.fillStyle = acc; g.fillText(PARTS.find((p) => p[0] === S.part)[1], 20, 56);
    g.textAlign = 'right'; g.fillStyle = '#8a86a3'; g.fillText((S.solo ? 'SOLO · ' : '') + SPEEDS.find((s) => s[0] === S.speed)[1], W - 20, 56);
    g.textAlign = 'left'; g.font = '40px VT323'; g.fillText('BAR ' + Math.max(1, barOf(d, t)), 20, 112);
    g.font = '70px VT323'; g.fillStyle = on.length ? '#ffffff' : '#3a3850'; g.fillText(on.length ? on.join(' ') : '--', 20, 190);
    ro.tex.needsUpdate = true;
  }

  // ---- playing
  const playing = () => ctx.S.playing === ctx.tape() && !ctx.player.paused;
  const src = () => (S.solo && data()?.stems ? data().stems[S.part] : null);
  function togglePlay() { if (playing()) { st.cursor = ctx.player.currentTime; ctx.stop(); } else ctx.play(ctx.tape(), { src: src(), at: st.cursor }); }
  function setPart(id) { S.part = id; st.base = baseFor(); if (S.solo && playing()) ctx.play(ctx.tape(), { src: src(), at: ctx.player.currentTime }); }
  function seek(t) { st.cursor = Math.max(0, t); if (ctx.S.playing === ctx.tape()) ctx.player.currentTime = st.cursor; }
  function control(id) {
    if (PARTS.some((p) => p[0] === id)) setPart(id);
    else if (id === 'play') togglePlay();
    else if (id === 'solo') { S.solo = !S.solo; if (playing()) ctx.play(ctx.tape(), { src: src(), at: ctx.player.currentTime }); }
    else if (id === 'midi') {
      const name = ctx.tape().song.title + ' ' + S.part, a = document.createElement('a');
      a.href = URL.createObjectURL(midiFile(data(), S.part, name)); a.download = name + '.mid'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    } else if (id === 'back') close();
    else if (id === 'knob') { const i = SPEEDS.findIndex((s) => s[0] === S.speed); S.speed = SPEEDS[(i + 1) % SPEEDS.length][0]; if (playing()) ctx.player.playbackRate = ctx.player.defaultPlaybackRate = S.speed; }
  }

  // ---- open and close: the morph
  function open() {
    const d = data(); if (!d || st.dir > 0 || st.m === 1) return;
    S.keys = true; st.dir = 1; st.base = baseFor();
    if (st.m === 0) st.cursor = now() ?? firstNote(d, S.part) + 0.01;
    drawPlate(); ctx.click();
  }
  function close() { if (st.dir < 0 || st.m === 0) return; st.dir = -1; st.open = false; ctx.click(); }

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.keys = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m)); st.lastM = m; }
    kb.visible = m >= 0.5;
    if (!kb.visible) return;
    const appear = (m - 0.5) / 0.5;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const lightUp = smooth((appear - 0.6) / 0.3);
    screenMat.color.setScalar(lightUp); roMat.color.setScalar(lightUp);
    const t = now() ?? st.cursor, lit = new Set(sounding(notesOf(), now()).map((n) => n[2]));
    const used = new Set(notesOf().map((n) => n[2]));
    const accent = new THREE.Color(ctx.accent()), glow = S.glow;
    for (const k of keys) { // rise in a wave, press with the music, glow
      k.rise = smooth((appear - 0.1 - (k.i / NK) * 0.45) / 0.3);
      const target = lit.has(st.base + k.i) || st.clicked === k.i ? 1 : 0;
      if (ctx.reduce()) { k.p = target; k.v = 0; } else { k.v += (700 * (target - k.p) - 30 * k.v) * dt; k.p += k.v * dt; }
      k.hinge.rotation.x = 0.07 * k.p; k.hinge.position.y = (k.black ? TOP + 0.85 : TOP + 0.06) - (1 - k.rise) * 1.6; k.hinge.visible = k.rise > 0.01;
      const level = (k.black ? 0.45 + 1.3 * Math.max(0, k.p) : 0.22 * Math.max(0, k.p)) * glow * k.rise;
      if (k.black) { k.mats[2].emissive.copy(accent); k.mats[2].emissiveIntensity = 2.2 * level; k.mats[0].emissive.copy(accent); k.mats[0].emissiveIntensity = 1.6 * level; }
      else { k.mats[0].emissive.copy(accent); k.mats[0].emissiveIntensity = level; }
      const guide = lit.has(st.base + k.i) ? 14 : used.has(st.base + k.i) ? 1.6 : 0;
      k.led.material.color.copy(guide ? accent.clone().multiplyScalar(guide * glow * lightUp) : OFF);
    }
    const litCtl = { 808: S.part === '808', chords: S.part === 'chords', melody: S.part === 'melody', play: playing(), solo: !!S.solo };
    CTL.forEach((c, j) => {
      const rise = smooth((appear - 0.2 - j * 0.04) / 0.3);
      if (ctx.reduce()) { c.p = c.down ? 1 : 0; } else { c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * dt; c.p += c.v * dt; }
      c.mesh.position.y = TOP + 0.47 - (1 - rise) * 1.2 - 0.2 * c.p; c.mesh.scale.y = Math.max(0.35, 1 - 0.42 * c.p);
      const level = (c.white && litCtl[c.id] ? 1 : litCtl[c.id] ? 0.6 : 0) * glow * rise;
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.2 * level; c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 4 * level;
    });
    const si = SPEEDS.findIndex((s) => s[0] === S.speed);
    knob.position.y = TOP - (1 - smooth((appear - 0.3) / 0.3)) * 1.4;
    knob.rotation.y += ((SPEED_A[si] - Math.PI / 2) - knob.rotation.y) * Math.min(1, dt * 12);
    speedLeds.forEach((l, i) => l.material.color.copy(i === si ? accent.clone().multiplyScalar(14 * glow * lightUp) : OFF));
    if (now() != null && Math.abs(now() - st.cursor) > 0.001) st.cursor = now();
    drawScreen(t); drawReadout(t);
  }

  // ---- pointer and keys
  function pointerDown(ray) {
    if (!st.open) return false;
    const hit = ray.intersectObjects(pick, false)[0]; if (!hit) return false;
    const u = hit.object.userData.kb;
    if (u.type === 'key') { st.clicked = u.i; ctx.tone(st.base + u.i); }
    else if (u.type === 'ctl') { const c = CTL.find((x) => x.id === u.id); c.down = true; ctx.click(); control(u.id); }
    else if (u.type === 'knob') { ctx.click(); control('knob'); }
    else if (u.type === 'screen') { const d = data(); if (d) { const nowY = 1 - 6 / 248, y = 1 - hit.uv.y, pps = (nowY - 44 / 248) / (barLen(d) * 2); seek((now() ?? st.cursor) + (nowY - y) / pps); } }
    return true;
  }
  function pointerUp() { st.clicked = null; for (const c of CTL) c.down = false; }
  function wheel(ray, e) {
    if (!st.open || !ray.intersectObject(screen, false).length) return false;
    if (!playing()) st.cursor = Math.max(0, st.cursor - e.deltaY * 0.004); return true;
  }
  function key(id) { // the device's keys, from the computer keyboard
    const i = PARTS.findIndex((p) => p[0] === S.part);
    if (id === 'up' || id === 'down') setPart(PARTS[(i + (id === 'up' ? -1 : 1) + PARTS.length) % PARTS.length][0]);
    else if (id === 'ok' || id === 'play') togglePlay();
    else if (id === 'back') close();
  }
  const seekBars = (n) => { const d = data(); if (d) seek(d.barOne + (barOf(d, now() ?? st.cursor) - 1 + n) * barLen(d)); };
  const hovering = (ray) => st.open && ray.intersectObjects(pick, false).length > 0;
  return { open, close, update, pointerDown, pointerUp, wheel, key, seekBars, hovering, restyle: drawPlate, get open_() { return st.open; } };
}

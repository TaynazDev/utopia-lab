// NOTES, full size: the device morphs into a 37-key controller. Naturals in the body's colour, sharps in the same
// white rubber as the buttons, lit through their edges, a light guide over the keys, and a wide LCD where the notes fall onto the key
// that plays them. The notes arrive as a transmission: static, sparks flying in, then the notes resolve.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { PARTS, SPEEDS, sounding, barOf, barLen, firstNote, noteName, usesFlats, midiFile } from './notes.js';

export const KB = { W: 60, D: 28, FX: 27.5, FZ: 11 };
const PL = { w: KB.W - 0.2, d: KB.D - 0.2 }, PX = 40; // the printed plate, and its pixels per unit
const NK = 37, BED_X0 = -8.5, BED_W = 36, WW = BED_W / 22, KZ0 = -1.25, WD = 10.6, BD = 6.4, BW = WW * 0.56;
const SCR = { x: BED_X0 + BED_W / 2, z: -5.9, w: BED_W, d: 5.6 }, RO = { x: -21.3, z: -5.7, w: 12.6, d: 5.2 };
const SCR_PX = [1440, 224], RO_PX = [504, 208];
const BLACK = new Set([1, 3, 6, 8, 10]);
const ZOOMS = [1, 2, 4]; // bars of notes on the screen
const RX_DUR = 2.6, PRESS = 0.035; // seconds the transmission takes; how far a clicked key dips (radians)
const clamp01 = (v) => Math.max(0, Math.min(1, v)), smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
const OFF = new THREE.Color('#141417');

// A body like a laptop's: rounded corners seen from above, but a flat top with a crisp edge (a hairline chamfer, no roll-off).
// Centred like RoundedBoxGeometry, so it drops in for it. Normals are smoothed round the corners and kept sharp at the edges.
export function slab(w, h, d, r, bev = 0.07) {
  const x = w / 2 - bev, z = d / 2 - bev, c = Math.min(r, x, z) - bev, s = new THREE.Shape();
  s.moveTo(-x + c, -z); s.lineTo(x - c, -z); s.quadraticCurveTo(x, -z, x, -z + c); s.lineTo(x, z - c); s.quadraticCurveTo(x, z, x - c, z);
  s.lineTo(-x + c, z); s.quadraticCurveTo(-x, z, -x, z - c); s.lineTo(-x, -z + c); s.quadraticCurveTo(-x, -z, -x + c, -z);
  const g = new THREE.ExtrudeGeometry(s, { depth: h - 2 * bev, bevelEnabled: true, bevelThickness: bev, bevelSize: bev, bevelSegments: 2, curveSegments: 20 });
  g.translate(0, 0, -(h - 2 * bev) / 2); g.rotateX(-Math.PI / 2);
  const pos = g.attributes.position, n = pos.count, fn = [], groups = new Map(), key = i => `${pos.getX(i).toFixed(4)},${pos.getY(i).toFixed(4)},${pos.getZ(i).toFixed(4)}`;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), e = new THREE.Vector3();
  for (let i = 0; i < n; i += 3) {
    a.fromBufferAttribute(pos, i); b.fromBufferAttribute(pos, i + 1); e.fromBufferAttribute(pos, i + 2);
    const f = b.clone().sub(a).cross(e.clone().sub(a)).normalize(); fn.push(f, f, f);
  }
  for (let i = 0; i < n; i++) { const k = key(i); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(i); }
  const out = new Float32Array(n * 3), crease = Math.cos(Math.PI / 6), v = new THREE.Vector3();
  for (let i = 0; i < n; i++) {
    v.set(0, 0, 0);
    for (const j of groups.get(key(i))) if (fn[j].dot(fn[i]) > crease) v.add(fn[j]);
    v.normalize(); out.set([v.x, v.y, v.z], i * 3);
  }
  g.setAttribute('normal', new THREE.BufferAttribute(out, 3));
  return g;
}

// The printed top: covers the whole flat top of a slab, corners rounded to match, so there's no band round the edge.
// UVs run like a PlaneGeometry's, so the same canvas maths prints in the same places.
export function topPlate(w, d, r) {
  const x = w / 2, z = d / 2, c = Math.min(r, x, z), s = new THREE.Shape();
  s.moveTo(-x + c, -z); s.lineTo(x - c, -z); s.quadraticCurveTo(x, -z, x, -z + c); s.lineTo(x, z - c); s.quadraticCurveTo(x, z, x - c, z);
  s.lineTo(-x + c, z); s.quadraticCurveTo(-x, z, -x, z - c); s.lineTo(-x, -z + c); s.quadraticCurveTo(-x, -z, -x + c, -z);
  const g = new THREE.ShapeGeometry(s, 20), pos = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, (pos.getX(i) + x) / w, (pos.getY(i) + z) / d);
  return g;
}

// The printed plates share the body's finish (but not its grain map: their own canvas carries the grain).
export function copyFinish(dst, src) {
  dst.roughness = src.roughness; dst.metalness = src.metalness; dst.envMapIntensity = src.envMapIntensity;
  dst.clearcoat = src.clearcoat; dst.clearcoatRoughness = src.clearcoatRoughness;
}

export function canvasTex(w, h) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  return { c, g: c.getContext('2d'), tex };
}
// light through silicone: dim in the middle, bright at the edges
export function edgeGlow(w, h) {
  const t = canvasTex(w, h), g = t.g;
  const gx = g.createLinearGradient(0, 0, w, 0); gx.addColorStop(0, '#ffffff'); gx.addColorStop(0.22, '#6a6a6a'); gx.addColorStop(0.78, '#6a6a6a'); gx.addColorStop(1, '#ffffff');
  g.fillStyle = gx; g.fillRect(0, 0, w, h);
  const gy = g.createLinearGradient(0, 0, 0, h); gy.addColorStop(0, 'rgba(0,0,0,.45)'); gy.addColorStop(0.85, 'rgba(0,0,0,0)'); gy.addColorStop(1, 'rgba(255,255,255,.6)');
  g.fillStyle = gy; g.fillRect(0, 0, w, h); t.tex.needsUpdate = true; return t.tex;
}
export function ridges() { // the grip on a wheel
  const t = canvasTex(256, 32), g = t.g; g.fillStyle = '#1d1e22'; g.fillRect(0, 0, 256, 32);
  for (let i = 0; i < 48; i++) { g.fillStyle = '#34353b'; g.fillRect(i * 256 / 48, 0, 2.2, 32); }
  t.tex.needsUpdate = true; return t.tex;
}
// the rubber everywhere on the device: a soft gradient, lightest just above the middle, darker at the rim
export function rubberFace(g, w, h, white) {
  const rg = g.createRadialGradient(w / 2, h * 0.44, 2, w / 2, h / 2, Math.max(w, h) * 0.62);
  if (white) { rg.addColorStop(0, '#f5f4f0'); rg.addColorStop(0.6, '#e4e2dc'); rg.addColorStop(1, '#bcb9b1'); } else { rg.addColorStop(0, '#3e3f44'); rg.addColorStop(0.6, '#2d2e32'); rg.addColorStop(1, '#1c1d20'); }
  g.fillStyle = rg; g.fillRect(0, 0, w, h);
}
const rng = (seed) => () => (seed = (seed * 16807) % 2147483647) / 2147483647; // the same brushed grain every redraw

export function createKeyboard(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const kb = new THREE.Group(); kb.position.copy(ctx.dev.position); kb.rotation.x = ctx.dev.rotation.x; kb.visible = false; ctx.scene.add(kb);
  const st = { m: 0, lastM: 0, dir: 0, cursor: 0, base: 36, home: 36, clicked: null, open: false, zoom: 1, rx: 1, bend: 0, mod: 0, drag: null, pop: null, edge: null, flick: 0, blink: 0 };
  const pick = [], voices = [];

  // ---- the body: same material as the device, so it keeps its finish
  const plate = canvasTex(PL.w * PX, PL.d * PX); // one pixel grid with the plate, so the prints sit under their parts
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(slab(KB.W, DH, KB.D, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; kb.add(body);
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.3), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; kb.add(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-KB.FX, -KB.FZ], [KB.FX, -KB.FZ], [-KB.FX, KB.FZ], [KB.FX, KB.FZ]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); kb.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(KB.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, KB.D / 2 - 0.9); kb.add(strip);
  const port = new THREE.Mesh(new RoundedBoxGeometry(1.9, 0.62, 0.3, 2, 0.28), new THREE.MeshStandardMaterial({ color: '#08080a', roughness: 0.6 }));
  port.position.set(20, FOOT + DH / 2, -KB.D / 2 + 0.1); kb.add(port); // USB-C on the back edge
  const metal = new THREE.MeshStandardMaterial({ color: '#8d8f96', roughness: 0.35, metalness: 0.9 }), slot = new THREE.MeshBasicMaterial({ color: '#202024' });
  for (const [x, z] of [[-27.9, -11.9], [27.9, -11.9], [-27.9, 11.9], [27.9, 11.9]]) { // corner screws
    const s = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.36, 0.1, 20), metal); s.position.set(x, TOP + 0.05, z); kb.add(s);
    const c = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.02, 0.07), slot); c.position.set(x, TOP + 0.105, z); c.rotation.y = Math.PI / 4 + x * z; kb.add(c);
  }
  const ledGeo = new THREE.SphereGeometry(0.16, 12, 8);
  const pwr = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })), rxLed = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
  pwr.position.set(26.6, TOP + 0.06, -10.9); rxLed.position.set(23.6, TOP + 0.06, -10.9); kb.add(pwr, rxLed);

  // ---- screens: the wide one over the keys, the readout on the left
  const scr = canvasTex(...SCR_PX), ro = canvasTex(...RO_PX);
  const screenMat = new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false }), roMat = new THREE.MeshBasicMaterial({ map: ro.tex, toneMapped: false });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), screenMat); screen.rotation.x = -Math.PI / 2; screen.position.set(SCR.x, TOP + 0.01, SCR.z); kb.add(screen);
  screen.userData.kb = { type: 'screen' }; pick.push(screen);
  const roMesh = new THREE.Mesh(new THREE.PlaneGeometry(RO.w, RO.d), roMat); roMesh.rotation.x = -Math.PI / 2; roMesh.position.set(RO.x, TOP + 0.01, RO.z); kb.add(roMesh);
  for (const s of [SCR, RO]) { const gl = new THREE.Mesh(new THREE.PlaneGeometry(s.w, s.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 })); gl.rotation.x = -Math.PI / 2; gl.position.set(s.x, TOP + 0.05, s.z); kb.add(gl); }

  // ---- the keys, on hinges at their back edge; crisp edges, like a real keybed
  const keys = [];
  const naturalMat = () => new THREE.MeshPhysicalMaterial({ roughness: 0.55, clearcoat: 0.25, clearcoatRoughness: 0.5, emissive: '#000' }); // satin, in the body's own colour
  const rubberGlow = edgeGlow(64, 256), sharpTop = canvasTex(64, 256); rubberFace(sharpTop.g, 64, 256, true); sharpTop.tex.needsUpdate = true;
  const whiteGeo = made.pianoKey(false) || new RoundedBoxGeometry(WW - 0.1, 1.0, WD, 2, 0.05), blackGeo = made.pianoKey(true) || new RoundedBoxGeometry(BW, 1.15, BD, 2, 0.09);
  const spillTex = (() => { // light leaking out from under a key: bright under it, fading past its edges
    const t = canvasTex(128, 512), g = t.g; g.fillStyle = '#000'; g.fillRect(0, 0, 128, 512);
    g.filter = 'blur(14px)'; g.fillStyle = '#fff'; g.fillRect(24, 20, 80, 440); g.filter = 'none'; t.tex.needsUpdate = true; return t.tex;
  })();
  const spillGeo = new THREE.PlaneGeometry(WW + 1.0, WD + 3.4); // reaches past the key's front edge onto the panel
  let w = 0;
  for (let i = 0; i < NK; i++) {
    const black = BLACK.has(i % 12), x = black ? BED_X0 + w * WW : BED_X0 + (w + 0.5) * WW;
    if (!black) w++;
    const hinge = new THREE.Group(); hinge.position.set(x, black ? TOP + 0.85 : TOP + 0.06, KZ0); kb.add(hinge);
    let mats;
    if (black) { // white rubber, the same as the buttons: the light comes through its edges
      const rub = { emissive: '#000', roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color('#ffffff') };
      const top = new THREE.MeshPhysicalMaterial({ ...rub, map: sharpTop.tex, emissiveMap: rubberGlow }), side = new THREE.MeshPhysicalMaterial({ ...rub, color: '#d8d6d0' });
      mats = [side, side, top, side, side, side];
    } else { const m = naturalMat(); mats = [m, m, m, m, m, m]; }
    const mesh = new THREE.Mesh(black ? blackGeo : whiteGeo, mats); mesh.position.z = (black ? BD : WD) / 2; mesh.castShadow = mesh.receiveShadow = true;
    mesh.userData.kb = { type: 'key', i }; pick.push(mesh); hinge.add(mesh);
    const led = new THREE.Mesh(new THREE.BoxGeometry(black ? 0.5 : 0.8, 0.08, 0.26), new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
    led.position.set(x, TOP + 0.05, KZ0 - 0.75); kb.add(led);
    let spill = null;
    if (!black) {
      spill = new THREE.Mesh(spillGeo, new THREE.MeshBasicMaterial({ map: spillTex, color: '#000', transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
      spill.rotation.x = -Math.PI / 2; spill.position.set(x, TOP + 0.012, KZ0 + WD / 2 + 1.1); kb.add(spill);
    }
    keys.push({ i, black, x, hinge, mesh, mats, led, spill, p: 0, v: 0, l: 0, rise: 0, wasOn: false });
  }

  // ---- rubber controls on the left
  const COL = [-25.6, -21.2, -16.8], WX = [-13.3, -11.1]; // button columns; pitch and mod wheel columns
  const CTL = [
    { id: '808', x: COL[0], z: 0.1, w: 3.6, d: 2.2, text: '808', white: true }, { id: 'chords', x: COL[1], z: 0.1, w: 3.6, d: 2.2, text: 'CHORDS', white: true },
    { id: 'melody', x: COL[2], z: 0.1, w: 3.6, d: 2.2, text: 'MELODY', white: true },
    { id: 'play', x: COL[0], z: 3.7, w: 3.6, d: 2.2, text: 'PLAY', white: true }, { id: 'solo', x: COL[1], z: 3.7, w: 3.6, d: 2.2, text: 'SOLO' },
    { id: 'midi', x: COL[2], z: 3.7, w: 3.6, d: 2.2, text: 'MIDI' }, { id: 'back', x: COL[2], z: 8.5, r: 1.4, text: 'BACK' },
    { id: 'octdn', x: WX[0], z: 0.1, w: 1.8, d: 1.8, text: '−' }, { id: 'octup', x: WX[1], z: 0.1, w: 1.8, d: 1.8, text: '+' },
  ];
  for (const c of CTL) {
    const round = !!c.r, W = round ? c.r * 2 : c.w, D = round ? c.r * 2 : c.d, t = canvasTex(Math.round(W * 64), Math.round(D * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, c.white);
    g.fillStyle = c.white ? '#2a2a2e' : '#c6c7cc'; g.font = `600 ${c.text.length > 4 ? 30 : c.text.length === 1 ? 64 : 38}px Cinzel`; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(c.text, t.c.width / 2, t.c.height / 2 + 2); t.tex.needsUpdate = true;
    if (round) { t.tex.center.set(0.5, 0.5); t.tex.rotation = Math.PI / 2; }
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color(c.white ? '#ffffff' : '#55565c'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: c.white ? '#d8d6d0' : '#232428' });
    c.h = c.id === 'play' ? 0.95 : 0.55; // flat like the device's keys; PLAY stays tall
    const geo = (round ? made.roundPad(c.r, c.h) : made.pad(c.w, c.h, c.d)) || (round ? new THREE.CylinderGeometry(c.r, c.r * 1.04, c.h, 48) : new RoundedBoxGeometry(c.w, c.h, c.d, 4, Math.min(0.32, c.h / 2 - 0.02)));
    const mesh = new THREE.Mesh(geo, round ? [sideMat, topMat, sideMat] : [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.kb = { type: 'ctl', id: c.id }; kb.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, p: 0, v: 0, down: false });
  }

  // ---- the knob row: VOLUME, SPEED, ZOOM, LIGHT. Drag or scroll to turn; the readout shows the value.
  const KNOBS = [
    { id: 'volume', label: 'VOLUME', get: () => ctx.player.volume, set: (v) => { ctx.player.volume = v; }, show: (v) => Math.round(v * 100) + '%' },
    { id: 'speed', label: 'SPEED', steps: SPEEDS.length, get: () => SPEEDS.findIndex((s) => s[0] === S.speed) / (SPEEDS.length - 1),
      set: (v) => { S.speed = SPEEDS[Math.round(v * (SPEEDS.length - 1))][0]; if (playing()) ctx.player.playbackRate = ctx.player.defaultPlaybackRate = S.speed; }, show: () => SPEEDS.find((s) => s[0] === S.speed)[1] },
    { id: 'zoom', label: 'ZOOM', steps: ZOOMS.length, get: () => st.zoom / (ZOOMS.length - 1), set: (v) => { st.zoom = Math.round(v * (ZOOMS.length - 1)); }, show: () => ZOOMS[st.zoom] + (ZOOMS[st.zoom] > 1 ? ' BARS' : ' BAR') },
    { id: 'light', label: 'LIGHT', get: () => (S.glow - 0.3) / 1.5, set: (v) => { S.glow = Math.round((0.3 + v * 1.5) * 20) / 20; }, show: () => Math.round(S.glow * 100) + '%', done: () => ctx.saveOpts() },
  ];
  const KN = { z: -11.0, r: 0.95, xs: [-25.85, -22.55, -19.25, -15.95] }, ARC = (f) => (-135 + 270 * f) * Math.PI / 180;
  const knobGeo = made.knob(KN.r, 1.1) || new THREE.CylinderGeometry(KN.r, KN.r * 1.06, 1.1, 40), knobMat = new THREE.MeshPhysicalMaterial({ color: '#232428', roughness: 0.5, metalness: 0.3, clearcoat: 0.4 });
  const capGeo = new THREE.CylinderGeometry(KN.r * 0.72, KN.r * 0.72, 0.04, 40), capMat = new THREE.MeshStandardMaterial({ color: '#3a3b40', roughness: 0.3, metalness: 0.85 });
  KNOBS.forEach((k, j) => {
    k.x = KN.xs[j]; k.group = new THREE.Group(); k.group.position.set(k.x, TOP, KN.z); kb.add(k.group);
    const mesh = new THREE.Mesh(knobGeo, [knobMat, knobMat, knobMat]); mesh.position.y = 0.55; mesh.castShadow = true; mesh.userData.kb = { type: 'knob', id: k.id }; k.group.add(mesh); pick.push(mesh);
    const cap = new THREE.Mesh(capGeo, capMat); cap.position.y = 1.11; k.group.add(cap);
    const notch = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.05, KN.r * 0.7), new THREE.MeshBasicMaterial({ color: '#ffffff', toneMapped: false }));
    notch.position.set(0, 1.12, -KN.r * 0.55); k.group.add(notch);
  });

  // ---- pitch and mod wheels: pitch springs back to the middle, mod stays where you leave it
  const WHEEL = { z: 5.0, r: 2.6, w: 1.15, show: 0.9 };
  const wheelMat = new THREE.MeshPhysicalMaterial({ map: ridges(), roughness: 0.85, sheen: 0.5, sheenColor: new THREE.Color('#55565c') });
  const wheelGeo = made.wheel();
  const WHEELS = ['pitch', 'mod'].map((id, j) => {
    const g = new THREE.Group(); g.position.set(WX[j], TOP - WHEEL.r + WHEEL.show, WHEEL.z); kb.add(g);
    const mesh = new THREE.Mesh(wheelGeo || new THREE.CylinderGeometry(WHEEL.r, WHEEL.r, WHEEL.w, 64, 1), wheelGeo ? wheelMat : [wheelMat, ctx.bodyMat, ctx.bodyMat]);
    mesh.rotation.z = Math.PI / 2; mesh.userData.kb = { type: 'wheel', id }; g.add(mesh); pick.push(mesh);
    const mark = new THREE.Mesh(new THREE.BoxGeometry(WHEEL.w * 0.9, 0.05, 0.16), new THREE.MeshBasicMaterial({ color: '#d8d8dc', toneMapped: false }));
    mark.position.y = WHEEL.r + 0.01; g.add(mark);
    return { id, g, y: g.position.y };
  });

  // ---- the printed top plate
  function drawPlate() {
    copyFinish(plateMat, ctx.bodyMat);
    const b = ctx.body(), g = plate.g, W = plate.c.width, H = plate.c.height, rnd = rng(7);
    const P = (x, z) => [(x + PL.w / 2) * PX, (z + PL.d / 2) * PX];
    g.fillStyle = b.albedo; g.fillRect(0, 0, W, H);
    if (b.brushed) for (let y = 0; y < H; y++) { g.fillStyle = `rgba(${rnd() < 0.5 ? '255,255,255' : '0,0,0'},${(rnd() * 0.07).toFixed(3)})`; g.fillRect(0, y, W, 1); }
    if (b.grain) for (let i = 0; i < W * H / 25; i++) { g.fillStyle = `rgba(255,255,255,${(rnd() * 0.05).toFixed(3)})`; g.fillRect(rnd() * W, rnd() * H, 1.4, 1.4); }
    const well = (x, z, w, d, r, deep) => {
      const [px, py] = P(x - w / 2, z - d / 2);
      g.save(); g.fillStyle = deep ? '#0b0b0d' : b.well; g.beginPath(); g.roundRect(px, py, w * PX, d * PX, r * PX); g.fill();
      g.clip(); g.shadowColor = 'rgba(0,0,0,.7)'; g.shadowBlur = 16; g.shadowOffsetY = 6; g.lineWidth = 12; g.strokeStyle = 'rgba(0,0,0,.6)'; g.stroke(); g.restore();
    };
    well(SCR.x, SCR.z, SCR.w + 1, SCR.d + 0.9, 0.6); well(RO.x, RO.z, RO.w + 0.9, RO.d + 0.9, 0.6);
    well(BED_X0 + BED_W / 2, KZ0 + WD / 2 - 0.9, BED_W + 0.8, WD + 2.6, 0.5, true); // the key bed, with the light guide along its back
    for (const c of CTL) c.r ? well(c.x, c.z, c.r * 2 + 0.7, c.r * 2 + 0.7, c.r + 0.35) : well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
    for (const k of KNOBS) well(k.x, KN.z, KN.r * 2 + 0.6, KN.r * 2 + 0.6, KN.r + 0.3);
    for (const x of WX) well(x, WHEEL.z, WHEEL.w + 0.55, 6.2, 0.4, true);
    // speaker grille, bottom left
    g.fillStyle = 'rgba(0,0,0,.72)';
    for (let gz = 7.3; gz <= 10.1; gz += 0.47) for (let gx = -27.3; gx <= -19.4; gx += 0.47) { const [px, py] = P(gx, gz); g.beginPath(); g.arc(px, py, 0.13 * PX, 0, Math.PI * 2); g.fill(); }
    // ticks around each knob
    g.strokeStyle = b.ink; g.lineWidth = 2.4;
    for (const k of KNOBS) {
      const n = k.steps || 11, r0 = KN.r + 0.42, r1 = KN.r + (k.steps ? 0.72 : 0.6);
      for (let i = 0; i < n; i++) {
        const a = ARC(i / (n - 1)), s = Math.sin(a), c = -Math.cos(a);
        g.beginPath(); g.moveTo(...P(k.x + s * r0, KN.z + c * r0)); g.lineTo(...P(k.x + s * r1, KN.z + c * r1)); g.stroke();
      }
    }
    g.fillStyle = b.logo; g.font = 'italic 500 50px "Cormorant Garamond"'; g.textBaseline = 'middle'; g.letterSpacing = '0px';
    g.textAlign = 'left'; g.fillText('utopia.lab', ...P(BED_X0 - 0.3, -10.75));
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.textAlign = 'center';
    for (const k of KNOBS) g.fillText(k.label, ...P(k.x, -9.2));
    g.fillText('EXPORT', ...P(COL[2], 3.7 + 1.1 + 0.85)); g.fillText('OCTAVE', ...P((WX[0] + WX[1]) / 2, -1.55));
    g.fillText('PITCH', ...P(WX[0], 8.75)); g.fillText('MOD', ...P(WX[1], 8.75));
    g.fillText('RX', ...P(23.6, -12.0)); g.fillText('PWR', ...P(26.6, -12.0));
    g.textAlign = 'left'; g.fillText('NOTES 37', ...P(BED_X0 + 6.9, -10.7));
    g.textAlign = 'center'; // C labels under the keys, for the octave the keys play now
    for (const k of keys) if ((st.base + k.i) % 12 === 0) g.fillText(noteName(st.base + k.i, false), ...P(k.x, 10.45));
    plate.tex.needsUpdate = true;
    for (const k of keys) if (!k.black) { k.mats[0].color.set(b.albedo); k.mats[0].metalness = b.metal * 0.8; k.mats[0].roughness = Math.max(0.32, b.rough); }
  }

  // ---- the transmission: sparks from far off land on the screen
  const NP = 420, spark = new Float32Array(NP * 3), sparkGeo = new THREE.BufferGeometry();
  sparkGeo.setAttribute('position', new THREE.BufferAttribute(spark, 3));
  const sparkMat = new THREE.PointsMaterial({ size: 0.75, sizeAttenuation: true, toneMapped: false, transparent: true, depthWrite: false });
  const sparks = new THREE.Points(sparkGeo, sparkMat); sparks.frustumCulled = false; sparks.visible = false; kb.add(sparks);
  const trail = new Float32Array(NP * 6), trailGeo = new THREE.BufferGeometry(); trailGeo.setAttribute('position', new THREE.BufferAttribute(trail, 3));
  const trailMat = new THREE.LineBasicMaterial({ toneMapped: false, transparent: true, opacity: 0.8, depthWrite: false });
  const trails = new THREE.LineSegments(trailGeo, trailMat); trails.frustumCulled = false; trails.visible = false; kb.add(trails);
  const flight = Array.from({ length: NP }, () => ({
    from: new THREE.Vector3(SCR.x + (Math.random() - 0.5) * 90, TOP + 8 + Math.random() * 16, -34 - Math.random() * 20),
    to: new THREE.Vector3(SCR.x + (Math.random() - 0.5) * SCR.w * 0.96, TOP + 0.12, SCR.z + (Math.random() - 0.5) * SCR.d * 0.9),
    at: Math.random() * 0.5, len: 0.22 + Math.random() * 0.14, wob: Math.random() * 6.28,
  }));
  function receive(from = 0) { st.rx = ctx.reduce() ? 1 : from; st.edge = null; }
  function updateSparks(accent) {
    sparks.visible = trails.visible = st.open && st.rx < 0.8;
    if (!sparks.visible) return;
    sparkMat.color.copy(accent).multiplyScalar(10 * S.glow); trailMat.color.copy(accent).multiplyScalar(5 * S.glow);
    flight.forEach((f, i) => {
      const u = (st.rx - f.at) / f.len;
      if (u <= 0 || u >= 1) { spark[i * 3 + 1] = trail[i * 6 + 1] = trail[i * 6 + 4] = -999; return; }
      const at = (v) => { const e = v * v * (3 - 2 * v), side = Math.sin(f.wob + v * 9) * (1 - v) * 1.6; return [f.from.x + (f.to.x - f.from.x) * e + side, f.from.y + (f.to.y - f.from.y) * e, f.from.z + (f.to.z - f.from.z) * e]; };
      const head = at(u), tail = at(Math.max(0, u - 0.07));
      spark.set(head, i * 3); trail.set(head, i * 6); trail.set(tail, i * 6 + 3);
    });
    sparkGeo.attributes.position.needsUpdate = true; trailGeo.attributes.position.needsUpdate = true;
  }
  const reveal = () => smooth((st.rx - 0.5) / 0.45);

  // ---- motes: notes beamed onto the screen, and dust lifting off the keys you hear
  const NM = 800, mp = new Float32Array(NM * 3), mc = new Float32Array(NM * 3), mv = new Float32Array(NM * 3);
  const ml = new Float32Array(NM), mmax = new Float32Array(NM), mb = new Float32Array(NM), mdrag = new Float32Array(NM), mout = new Float32Array(NM);
  let mNext = 0;
  for (let i = 0; i < NM; i++) mp[i * 3 + 1] = -999;
  const moteGeo = new THREE.BufferGeometry(); moteGeo.setAttribute('position', new THREE.BufferAttribute(mp, 3)); moteGeo.setAttribute('color', new THREE.BufferAttribute(mc, 3));
  const moteMat = new THREE.PointsMaterial({ size: 0.24, sizeAttenuation: true, vertexColors: true, toneMapped: false, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const motes = new THREE.Points(moteGeo, moteMat); motes.frustumCulled = false; kb.add(motes);
  function mote(x, y, z, vx, vy, vz, life, bright, drag, out) { // out: 1 fades over its whole life, 8 holds then fades at the end
    if (ctx.reduce()) return;
    const i = mNext; mNext = (mNext + 1) % NM;
    mp.set([x, y, z], i * 3); mv.set([vx, vy, vz], i * 3); ml[i] = mmax[i] = life; mb[i] = bright; mdrag[i] = drag; mout[i] = out;
  }
  function updateMotes(dt, accent) {
    for (let i = 0; i < NM; i++) {
      if (ml[i] <= 0) { mp[i * 3 + 1] = -999; continue; }
      ml[i] -= dt; const keep = Math.exp(-mdrag[i] * dt);
      for (let a = 0; a < 3; a++) { mv[i * 3 + a] *= keep; mp[i * 3 + a] += mv[i * 3 + a] * dt; }
      const f = clamp01(ml[i] / mmax[i]), fade = Math.min(1, (1 - f) * 8) * Math.min(1, f * mout[i]) * mb[i] * S.glow;
      mc[i * 3] = accent.r * fade; mc[i * 3 + 1] = accent.g * fade; mc[i * 3 + 2] = accent.b * fade;
    }
    moteGeo.attributes.position.needsUpdate = moteGeo.attributes.color.needsUpdate = true;
  }
  const Z_IN = SCR.z - SCR.d / 2 + (44 / SCR_PX[1]) * SCR.d; // where notes come onto the screen
  function beam(x, count, bright) { // a few sparks dropping onto the screen
    st.blink = 0.06;
    for (let j = 0; j < count; j++) {
      const h = 2 + Math.random() * 2.2, v = 9 + Math.random() * 4;
      mote(x + (Math.random() - 0.5) * 0.5, TOP + h, Z_IN + Math.random() * 0.4, (Math.random() - 0.5) * 0.5, -v, 0, (h - 0.05) / v, bright, 0, 8);
    }
  }
  function dust(k) { // a mote drifting up off a key
    const top = k.black ? TOP + 1.43 : TOP + 0.56, z0 = k.black ? KZ0 + 0.3 : KZ0 + BD + 0.3, z1 = k.black ? KZ0 + BD - 0.3 : KZ0 + WD - 0.4;
    mote(k.x + (Math.random() - 0.5) * (k.black ? BW : WW) * 0.8, top + 0.05, z0 + Math.random() * (z1 - z0),
      (Math.random() - 0.5) * 0.5, 0.9 + Math.random() * 1.2, (Math.random() - 0.5) * 0.4, 1.3 + Math.random() * 1.1, 2.8, 0.9, 1);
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
  const hash = (a, b) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); };
  function staticNoise(g, W, H, y0, density, cell) {
    const seed = Math.floor(performance.now() / 50);
    for (let y = y0; y < H; y += cell) for (let x = 0; x < W; x += cell) {
      if (hash(x + seed * 13, y + seed * 7) > density) continue;
      const v = 40 + Math.floor(hash(y, x + seed) * 90); g.fillStyle = `rgb(${v},${v},${v + 12})`; g.fillRect(x, y, cell, cell);
    }
  }
  function bars(g, x, y, n, h) { for (let i = 0; i < 4; i++) { g.fillStyle = i < n ? ctx.accentHi() : '#2b2a36'; g.fillRect(x + i * 14, y - (i + 1) * h, 10, (i + 1) * h); } }
  function drawScreen(t) { // notes fall from the far edge onto the key that plays them
    const d = data(), g = scr.g, [W, H] = SCR_PX, acc = ctx.accent(), hi = ctx.accentHi(), r = st.open ? reveal() : 0;
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H);
    if (!d) return;
    const top = 44, nowY = H - 6, secs = barLen(d) * ZOOMS[st.zoom], pps = (nowY - top) / secs, ux = (x) => ((x - BED_X0) / BED_W) * W;
    if (r > 0) {
      for (const k of keys) if (k.black) { g.fillStyle = '#111118'; g.fillRect(ux(k.x) - (BW * 40) / 2, top, BW * 40, H - top); }
      g.font = '26px VT323'; g.textBaseline = 'alphabetic'; g.textAlign = 'left';
      for (let b = barOf(d, t) - 1; b < barOf(d, t) + ZOOMS[st.zoom] + 2; b++) { // bar lines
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
    }
    if (r < 1) { // the notes resolve out of the static, block by block
      g.fillStyle = '#0d0e12'; const cell = 16;
      for (let y = top; y < H; y += cell) for (let x = 0; x < W; x += cell) if (hash(x, y) > r) g.fillRect(x, y, cell, cell);
      staticNoise(g, W, H, top, 0.5 * (1 - r) * (1 - r), 8);
    }
    if (st.flick > 0 && r >= 1) staticNoise(g, W, H, top, 0.28 * st.flick / 0.35, 8); // a crackle of static
    // the top line: the signal while it comes in, then a tip, one at a time; long ones scroll
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, top - 2); g.fillStyle = '#25242f'; g.fillRect(0, top - 2, W, 2);
    g.font = '32px VT323'; g.textBaseline = 'alphabetic'; g.textAlign = 'left';
    if (st.rx < 1) {
      bars(g, 12, 36, Math.min(4, Math.floor(st.rx * 5.5)), 6);
      g.fillStyle = '#aaa6c4'; g.fillText('RECEIVING ' + ctx.tape().song.title.toUpperCase() + ' · ' + PARTS.find((p) => p[0] === S.part)[1] + ' ' + '.'.repeat(1 + Math.floor(performance.now() / 300) % 3), 80, 32);
    } else {
      const tips = d.parts[S.part]?.tips || [];
      if (tips.length) {
        const clock = performance.now() / 1000, i = Math.floor(clock / 9) % tips.length, txt = tips[i];
        g.fillStyle = '#aaa6c4'; const tw = g.measureText(txt).width;
        const x = tw < W - 24 ? 12 : 12 - Math.max(0, ((clock % 9) - 1.5) / 6) * (tw - W + 36);
        g.fillText(txt, x, 32);
      }
    }
    scr.tex.needsUpdate = true;
  }
  function drawReadout(t) {
    const d = data(), g = ro.g, [W, H] = RO_PX, acc = ctx.accentHi();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H);
    if (!d) return;
    g.textBaseline = 'alphabetic'; g.textAlign = 'left';
    g.font = '52px VT323'; g.fillStyle = acc; g.fillText(PARTS.find((p) => p[0] === S.part)[1], 20, 54);
    g.textAlign = 'right'; g.fillStyle = '#8a86a3'; g.fillText((S.solo ? 'SOLO · ' : '') + SPEEDS.find((s) => s[0] === S.speed)[1], W - 20, 54);
    g.textAlign = 'left'; g.font = '40px VT323';
    const pop = st.pop && performance.now() < st.pop.until ? st.pop : null;
    if (st.rx < 1) { g.fillText('SIGNAL', 20, 108); bars(g, 160, 110, Math.min(4, Math.floor(st.rx * 5.5)), 8); staticNoise(g, W, H, 128, 0.35 * (1 - st.rx), 10); }
    else if (pop) { g.fillText(pop.label, 20, 108); g.font = '70px VT323'; g.fillStyle = '#ffffff'; g.fillText(pop.value, 20, 190); }
    else {
      const flats = usesFlats(ctx.tape().song.meta), on = [...new Set(sounding(notesOf(), t).map((n) => noteName(n[2], flats)))];
      g.fillText('BAR ' + Math.max(1, barOf(d, t)), 20, 108);
      g.font = '70px VT323'; g.fillStyle = on.length ? '#ffffff' : '#3a3850'; g.fillText(on.length ? on.join(' ') : '--', 20, 190);
    }
    ro.tex.needsUpdate = true;
  }
  const popUp = (label, value) => { st.pop = { label, value, until: performance.now() + 1400 }; };

  // ---- playing
  const playing = () => ctx.S.playing === ctx.tape() && !ctx.player.paused;
  const src = () => (S.solo && data()?.stems ? data().stems[S.part] : null);
  function togglePlay() { if (playing()) { st.cursor = ctx.player.currentTime; ctx.stop(); } else ctx.play(ctx.tape(), { src: src(), at: st.cursor }); }
  function setPart(id) {
    if (id === S.part) return;
    S.part = id; st.base = st.home = baseFor(); drawPlate(); receive(0.35);
    if (S.solo && playing()) ctx.play(ctx.tape(), { src: src(), at: ctx.player.currentTime });
  }
  function octave(dir) {
    const b = Math.max(0, Math.min(84, st.base + dir * 12)); if (b === st.base) return;
    st.base = b; drawPlate(); st.flick = 0.35; popUp('OCTAVE', noteName(b, false) + '–' + noteName(b + 36, false));
  }
  function seek(t) { st.cursor = Math.max(0, t); if (ctx.S.playing === ctx.tape()) ctx.player.currentTime = st.cursor; }
  function control(id) {
    if (PARTS.some((p) => p[0] === id)) setPart(id);
    else if (id === 'play') togglePlay();
    else if (id === 'solo') { S.solo = !S.solo; if (playing()) ctx.play(ctx.tape(), { src: src(), at: ctx.player.currentTime }); }
    else if (id === 'midi' && ctx.midi) popUp('MIDI', ctx.midi(ctx.tape(), S.part) ? 'IN ITS FOLDER' : 'NONE');
    else if (id === 'midi') {
      const name = ctx.tape().song.title + ' ' + S.part, a = document.createElement('a');
      a.href = URL.createObjectURL(midiFile(data(), S.part, name)); a.download = name + '.mid'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    } else if (id === 'back') close();
    else if (id === 'octdn' || id === 'octup') octave(id === 'octup' ? 1 : -1);
  }
  function turn(k, v) { // set a knob, snapping the stepped ones, with a click on each step
    v = clamp01(v); const before = k.show(k.get());
    if (k.steps) v = Math.round(v * (k.steps - 1)) / (k.steps - 1);
    k.set(v); const after = k.show(k.get());
    if (after !== before) { if (k.steps) ctx.click(); popUp(k.label, after); }
  }

  // ---- open and close: the morph
  function open() {
    const d = data(); if (!d || st.dir > 0 || st.m === 1) return;
    S.keys = true; st.dir = 1; st.base = st.home = baseFor(); st.rx = 0;
    if (st.m === 0) st.cursor = now() ?? firstNote(d, S.part) + 0.01;
    drawPlate(); ctx.click();
  }
  function close() { if (st.dir < 0 || st.m === 0) return; st.dir = -1; st.open = false; st.drag = null; ctx.click(); }

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; receive(0); }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.keys = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m)); st.lastM = m; }
    kb.visible = m >= 0.5;
    if (!kb.visible) return;
    if (st.open && st.rx < 1) st.rx = Math.min(1, st.rx + dt / RX_DUR);
    const appear = (m - 0.5) / 0.5, accent = new THREE.Color(ctx.accent()), glow = S.glow, r = st.open ? reveal() : 0;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const lightUp = smooth((appear - 0.6) / 0.3);
    screenMat.color.setScalar(lightUp); roMat.color.setScalar(lightUp);
    updateSparks(accent); updateMotes(dt, accent);
    st.flick = Math.max(0, st.flick - dt); st.blink = Math.max(0, st.blink - dt);
    const rxOn = st.open && (st.rx < 1 || st.flick > 0) ? (Math.sin(performance.now() / 45) > 0 ? 1 : 0.15) : st.blink > 0 ? 0.6 : 0;
    rxLed.material.color.copy(rxOn ? accent.clone().multiplyScalar(14 * glow * rxOn) : OFF);
    pwr.material.color.copy(accent.clone().multiplyScalar(4 * glow * lightUp));
    const t = now() ?? st.cursor, lit = new Set(sounding(notesOf(), now()).map((n) => n[2]));
    const used = new Set(notesOf().map((n) => n[2])), d = data();
    if (d && st.open && st.rx >= 1) { // notes arriving at the far edge get beamed in; a new bar crackles; a jump re-tunes
      const edge = t + barLen(d) * ZOOMS[st.zoom], bar = (x) => Math.floor((x - d.barOne) / barLen(d));
      if (st.edge != null && edge > st.edge && edge - st.edge < 0.5) {
        for (const n of notesOf()) if (n[0] > st.edge && n[0] <= edge && keyX(n[2]) != null) beam(keyX(n[2]), 3, 5);
        if (bar(edge) > bar(st.edge)) { st.flick = Math.max(st.flick, 0.22); for (let j = 0; j < 14; j++) beam(SCR.x + (Math.random() - 0.5) * SCR.w * 0.95, 1, 3); }
      } else if (st.edge != null && Math.abs(edge - st.edge) >= 0.5) st.flick = 0.35;
      st.edge = edge;
    }
    for (const k of keys) { // rise in a wave; light up with the music, and only dip when you press one
      k.rise = smooth((appear - 0.1 - (k.i / NK) * 0.45) / 0.3);
      const target = st.clicked === k.i ? 1 : 0;
      if (ctx.reduce()) { k.p = target; k.v = 0; } else { k.v += (700 * (target - k.p) - 30 * k.v) * dt; k.p += k.v * dt; }
      k.hinge.rotation.x = PRESS * k.p; k.hinge.position.y = (k.black ? TOP + 0.85 : TOP + 0.06) - (1 - k.rise) * 1.6; k.hinge.visible = k.rise > 0.01;
      const on = (lit.has(st.base + k.i) && r > 0.5) || st.clicked === k.i ? 1 : 0;
      k.l = ctx.reduce() ? on : k.l + (on - k.l) * Math.min(1, dt * (on ? 40 : 9));
      if (k.black) { // lit like a white button, only brighter; the one you hear just switches its light off
        const lvl = (1 - k.l) * glow * k.rise;
        for (const [mat, e] of [[k.mats[2], 3.4], [k.mats[0], 6.5]]) { mat.emissive.copy(accent); mat.emissiveIntensity = e * lvl; }
      } else k.spill.material.color.copy(accent).multiplyScalar(4 * k.l * glow * k.rise); // backlit: the light spills out from under it
      if (on && k.rise > 0.9) { const n = (k.wasOn ? 0 : 5) + (Math.random() < dt * 9 ? 1 : 0); for (let j = 0; j < n; j++) dust(k); }
      k.wasOn = !!on;
      const guide = (lit.has(st.base + k.i) ? 14 : used.has(st.base + k.i) ? 1.6 : 0) * r;
      k.led.material.color.copy(guide ? accent.clone().multiplyScalar(guide * glow * lightUp) : OFF);
    }
    const litCtl = { 808: S.part === '808', chords: S.part === 'chords', melody: S.part === 'melody', play: playing(), solo: !!S.solo, octdn: st.base < st.home, octup: st.base > st.home };
    CTL.forEach((c, j) => {
      const rise = smooth((appear - 0.2 - j * 0.03) / 0.3);
      if (ctx.reduce()) { c.p = c.down ? 1 : 0; } else { c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * dt; c.p += c.v * dt; }
      c.mesh.position.y = TOP + c.h / 2 - (1 - rise) * 1.2 - 0.21 * c.h * c.p; c.mesh.scale.y = Math.max(0.35, 1 - 0.42 * c.p);
      const level = (c.white && litCtl[c.id] ? 1 : litCtl[c.id] ? 0.6 : 0) * glow * rise;
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.2 * level; c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 4 * level;
    });
    KNOBS.forEach((k, j) => {
      k.group.position.y = TOP - (1 - smooth((appear - 0.3 - j * 0.04) / 0.3)) * 1.4;
      const a = -ARC(k.get()); k.group.rotation.y += (a - k.group.rotation.y) * Math.min(1, dt * 14);
    });
    if (!(st.drag && st.drag.id === 'pitch')) st.bend *= Math.max(0, 1 - dt * 10); // the pitch wheel springs back
    WHEELS.forEach((wh) => {
      wh.g.position.y = wh.y - (1 - smooth((appear - 0.35) / 0.3)) * 1.2;
      const v = wh.id === 'pitch' ? st.bend * 0.45 : (st.mod - 0.5) * 0.9; wh.g.rotation.x += (v - wh.g.rotation.x) * Math.min(1, dt * 20);
    });
    for (let i = voices.length - 1; i >= 0; i--) { // the wheels bend and shake the notes you play
      const v = voices[i], tn = v.o.context.currentTime; if (tn > v.end) { voices.splice(i, 1); continue; }
      v.o.detune.setTargetAtTime(st.bend * 200, tn, 0.01); v.depth.gain.setTargetAtTime(st.mod * 45, tn, 0.02);
    }
    if (now() != null && Math.abs(now() - st.cursor) > 0.001) st.cursor = now();
    drawScreen(t); drawReadout(t);
  }

  // ---- pointer and keys
  function pointerDown(ray, e) {
    if (!st.open) return false;
    const hit = ray.intersectObjects(pick, false)[0]; if (!hit) return false;
    const u = hit.object.userData.kb;
    if (u.type === 'key') { st.clicked = u.i; const v = ctx.tone(st.base + u.i, st.mod); if (v) { v.o.detune.value = st.bend * 200; voices.push(v); } }
    else if (u.type === 'ctl') { const c = CTL.find((x) => x.id === u.id); c.down = true; ctx.click(); control(u.id); }
    else if (u.type === 'knob') { const k = KNOBS.find((x) => x.id === u.id); st.drag = { id: k.id, y: e.clientY, v: k.get(), moved: false }; }
    else if (u.type === 'wheel') st.drag = { id: u.id, y: e.clientY, v: u.id === 'pitch' ? st.bend : st.mod, moved: false };
    else if (u.type === 'screen') { const d = data(); if (d) { const nowY = 1 - 6 / SCR_PX[1], y = 1 - hit.uv.y, pps = (nowY - 44 / SCR_PX[1]) / (barLen(d) * ZOOMS[st.zoom]); seek((now() ?? st.cursor) + (nowY - y) / pps); } }
    return true;
  }
  function drag(e) { // knobs and wheels turn as you drag up and down
    const g = st.drag; if (!g) return false;
    const dy = g.y - e.clientY; if (Math.abs(dy) > 3) g.moved = true;
    if (g.id === 'pitch') { st.bend = Math.max(-1, Math.min(1, g.v + dy / 90)); popUp('PITCH', (st.bend >= 0 ? '+' : '') + (st.bend * 2).toFixed(1)); }
    else if (g.id === 'mod') { st.mod = clamp01(g.v + dy / 120); popUp('MOD', Math.round(st.mod * 100) + '%'); }
    else turn(KNOBS.find((k) => k.id === g.id), g.v + dy / 160);
    return true;
  }
  function pointerUp() {
    const g = st.drag; st.drag = null; st.clicked = null; for (const c of CTL) c.down = false;
    if (!g) return;
    const k = KNOBS.find((x) => x.id === g.id); if (!k) return;
    if (!g.moved && k.steps) turn(k, ((Math.round(k.get() * (k.steps - 1)) + 1) % k.steps) / (k.steps - 1)); // a click steps it round
    k.done?.();
  }
  function wheel(ray, e) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.kb; if (!u) return false;
    const dir = -Math.sign(e.deltaY);
    if (u.type === 'knob') { const k = KNOBS.find((x) => x.id === u.id); turn(k, k.get() + dir * (k.steps ? 1 / (k.steps - 1) : 0.04)); k.done?.(); return true; }
    if (u.type === 'wheel' && u.id === 'mod') { st.mod = clamp01(st.mod + dir * 0.05); popUp('MOD', Math.round(st.mod * 100) + '%'); return true; }
    if (u.type === 'screen') { if (!playing()) st.cursor = Math.max(0, st.cursor - e.deltaY * 0.004); return true; }
    return false;
  }
  function key(id) { // the device's keys, from the computer keyboard
    const i = PARTS.findIndex((p) => p[0] === S.part);
    if (id === 'up' || id === 'down') setPart(PARTS[(i + (id === 'up' ? -1 : 1) + PARTS.length) % PARTS.length][0]);
    else if (id === 'ok' || id === 'play') togglePlay();
    else if (id === 'back') close();
  }
  const seekBars = (n) => { const d = data(); if (d) seek(d.barOne + (barOf(d, now() ?? st.cursor) - 1 + n) * barLen(d)); };
  const hovering = (ray) => { // the cursor to show
    if (!st.open) return 'default';
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.kb;
    return !u ? 'default' : u.type === 'knob' || u.type === 'wheel' ? 'ns-resize' : 'pointer';
  };
  return { open, close, update, pointerDown, pointerUp, drag, wheel, key, seekBars, hovering, restyle: drawPlate };
}

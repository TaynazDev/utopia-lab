// SOUNDS: the device morphs into two synth modules side by side, the 808 and the SYNTHS. Each has six knobs set
// to what the breakdown measured (drive, width, pitch drop, glide, tail; tone, width, unison, detune, length,
// pluck), with a ring of lights showing how far each is turned, a screen with the how-to tips, and AUDITION,
// which plays that part's stem from its first note.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { canvasTex, edgeGlow, rubberFace, ridges, slab, copyFinish, topPlate } from './keyboard.js';
import { loadNotes } from './notes.js';

export const SD = { W: 58, D: 30, FX: 26, FZ: 11.5, view: { look: new THREE.Vector3(7, 0, 0.5), v: 40, h: 70 } };
const PL = { w: SD.W - 0.2, d: SD.D - 0.2 }, PX = 40;
const KNOB = { z: -6.6, r: 1.35, dx: 4.0, ring: 1.95, dots: 11 }, SCR = { z: 2.0, w: 24, d: 6.4 }, SCR_PX = [1440, 384], KEYS_Z = 9.4;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), clamp01 = (v) => clamp(v, 0, 1);
const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
const OFF = new THREE.Color('#141417');
const word = (notes, label) => ((notes || []).find((n) => n.startsWith(label + ':')) || '').replace(label + ': ', '').split(/[.(:]/)[0].trim();
const ms = (s) => Math.round(s * 1000) + ' ms';

// the knobs: what they read from the breakdown, how far they turn (0 to 1), and what they say under them
const MODULES = [
  { id: '808', name: '808', stem: '808', knobs: [
    ['DRIVE', (c) => [clamp01((c.harmonics_db + 40) / 40), word(c.notes, 'Tone') || c.harmonics_db + ' dB']],
    ['WIDTH', (c) => { const w = Math.max(c.sub_width || 0, c.top_width || 0); return [clamp01(w / 0.3), w < 0.02 ? 'mono' : Math.round(w * 100) + '%']; }],
    ['PITCH', (c) => (c.pitch_drop ? [clamp01(c.pitch_drop.semitones / 12), '+' + c.pitch_drop.semitones + ' st'] : [0, 'none'])],
    ['DROP', (c) => (c.pitch_drop ? [clamp01(c.pitch_drop.ms / 300), c.pitch_drop.ms + ' ms'] : [0, '—'])],
    ['GLIDE', (c) => (c.glide_ms ? [clamp01(c.glide_ms / 200), c.glide_ms + ' ms'] : [0, 'none'])],
    ['TAIL', (c) => (c.fade_db_per_s != null ? [clamp01(1 + c.fade_db_per_s / 30), c.fade_db_per_s + ' dB/s'] : [0, '—'])],
  ] },
  { id: 'synths', name: 'SYNTHS', stem: 'melody', knobs: [
    ['TONE', (c) => [clamp01(Math.log(c.brightness_hz / 200) / Math.log(40)), c.brightness_hz >= 1000 ? (c.brightness_hz / 1000).toFixed(1) + ' kHz' : c.brightness_hz + ' Hz']],
    ['WIDTH', (c) => [clamp01(c.width / 0.4), c.width < 0.02 ? 'mono' : Math.round(c.width * 100) + '%']],
    ['UNISON', (c) => { const ct = c.detune?.cents || 0, v = c.detune?.supersaw || ct >= 25 ? 7 : ct >= 5 ? 3 : 1; return [v / 9, v + (v === 1 ? ' voice' : ' voices')]; }],
    ['DETUNE', (c) => [clamp01((c.detune?.cents || 0) / 60), Math.round(c.detune?.cents || 0) + ' ct']],
    ['LENGTH', (c) => [clamp01(c.median_note_s / 1), ms(c.median_note_s)]],
    ['PLUCK', (c) => (c.pluck ? [clamp01(c.pluck.fade_db_s / 50), Math.round(c.pluck.fade_db_s) + ' dB/s'] : [0, '—'])],
  ] },
];

export function createSounds(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const sd = new THREE.Group(); sd.position.copy(ctx.dev.position); sd.rotation.x = ctx.dev.rotation.x; sd.visible = false; ctx.scene.add(sd);
  const parts = new THREE.Group(); sd.add(parts);
  const st = { m: 0, lastM: 0, dir: 0, open: false, tapeId: undefined, loading: '', data: null, sel: 0 };
  const pick = [];

  // ---- the body
  const plate = canvasTex(PL.w * PX, PL.d * PX);
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(slab(SD.W, DH, SD.D, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; sd.add(body);
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.3), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; sd.add(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-SD.FX, -SD.FZ], [SD.FX, -SD.FZ], [-SD.FX, SD.FZ], [SD.FX, SD.FZ]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); sd.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(SD.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, SD.D / 2 - 0.9); sd.add(strip);
  const ledGeo = new THREE.SphereGeometry(0.16, 12, 8), dotGeo = new THREE.SphereGeometry(0.12, 10, 6);

  // ---- the knobs: ridged rubber with a white line on top, and a ring of lights round each
  const grip = ridges(), capTex = canvasTex(128, 128);
  { const g = capTex.g, r = g.createRadialGradient(64, 56, 4, 64, 64, 64); r.addColorStop(0, '#3a3b40'); r.addColorStop(1, '#202125'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); capTex.tex.needsUpdate = true; }
  const pointerGeo = new THREE.BoxGeometry(0.16, 0.03, KNOB.r * 0.7), pointerMat = new THREE.MeshBasicMaterial({ color: '#e9e7f0' }); // the white line on top
  const knobGeo = made.knob(KNOB.r, 1.0) || new THREE.CylinderGeometry(KNOB.r, KNOB.r * 1.05, 1.0, 48);
  const knobMats = [new THREE.MeshPhysicalMaterial({ map: grip, roughness: 0.8, sheen: 0.4, sheenColor: new THREE.Color('#55565c') }), new THREE.MeshPhysicalMaterial({ map: capTex.tex, roughness: 0.6, sheen: 0.4, sheenColor: new THREE.Color('#55565c') }), new THREE.MeshStandardMaterial({ color: '#202125' })];
  const rubberGlow = edgeGlow(64, 256);
  function rubberKey(c) {
    const t = canvasTex(Math.round(c.w * 64), Math.round(c.d * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, true); g.fillStyle = '#2a2a2e'; g.font = '600 34px Cinzel'; g.letterSpacing = '4px'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(c.text, t.c.width / 2, t.c.height / 2 + 2); t.tex.needsUpdate = true;
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color('#ffffff'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: '#d8d6d0' });
    c.h = 0.55; const mesh = new THREE.Mesh(made.pad(c.w, c.h, c.d) || new RoundedBoxGeometry(c.w, c.h, c.d, 4, 0.25), [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.sd = { type: 'ctl', c }; parts.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, p: 0, v: 0, down: false });
  }
  const mods = MODULES.map((def, mi) => {
    const cx = mi ? 14.3 : -14.3, mod = { ...def, mi, cx, tip: 0, knobs: [] };
    def.knobs.forEach(([label, read], i) => {
      const x = cx + (i - 2.5) * KNOB.dx, k = { label, read, x, v: 0, shown: 0, text: '—' };
      k.mesh = new THREE.Mesh(knobGeo, knobMats); k.mesh.position.set(x, TOP + 0.5, KNOB.z); k.mesh.castShadow = true; k.mesh.userData.sd = { type: 'knob', mod, k }; parts.add(k.mesh); pick.push(k.mesh);
      const line = new THREE.Mesh(pointerGeo, pointerMat); line.position.set(0, 0.51, -KNOB.r * 0.5); k.mesh.add(line);
      k.dots = [];
      for (let d = 0; d < KNOB.dots; d++) {
        const a = (-135 + (270 * d) / (KNOB.dots - 1)) * Math.PI / 180, m = new THREE.Mesh(dotGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false }));
        m.position.set(x + Math.sin(a) * KNOB.ring, TOP + 0.05, KNOB.z - Math.cos(a) * KNOB.ring); parts.add(m); k.dots.push(m);
      }
      mod.knobs.push(k);
    });
    mod.scr = canvasTex(...SCR_PX); mod.scrMat = new THREE.MeshBasicMaterial({ map: mod.scr.tex, toneMapped: false });
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), mod.scrMat); scr.rotation.x = -Math.PI / 2; scr.position.set(cx, TOP + 0.01, SCR.z); scr.userData.sd = { type: 'screen', mod }; sd.add(scr); pick.push(scr);
    const gl = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 })); gl.rotation.x = -Math.PI / 2; gl.position.set(cx, TOP + 0.05, SCR.z); sd.add(gl);
    mod.audition = { id: 'audition', mod, text: 'AUDITION', x: cx - 6.2, z: KEYS_Z, w: 7.6, d: 2.4 }; rubberKey(mod.audition);
    mod.next = { id: 'tip', mod, text: 'NEXT TIP', x: cx + 2.6, z: KEYS_Z, w: 6.4, d: 2.4 }; rubberKey(mod.next);
    mod.led = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); mod.led.position.set(cx - 11.3, TOP + 0.06, -12.0); parts.add(mod.led);
    return mod;
  });

  // ---- the printed top: two panels, each knob's name above and its reading below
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
    g.strokeStyle = b.engrave; g.lineWidth = 3; g.beginPath(); g.moveTo(...P(0, -13.2)); g.lineTo(...P(0, 11.2)); g.stroke(); // the seam between the two modules
    for (const mod of mods) {
      well(mod.cx, SCR.z, SCR.w + 0.9, SCR.d + 0.9, 0.6);
      for (const c of [mod.audition, mod.next]) well(c.x, c.z, c.w + 0.6, c.d + 0.6, 0.6);
      g.fillStyle = b.logo; g.font = '600 46px Cinzel'; g.letterSpacing = '8px'; g.textAlign = 'left'; g.textBaseline = 'middle';
      g.fillText(mod.name, ...P(mod.cx - 10.7, -12.0));
      g.fillStyle = b.ink; g.font = '600 15px Cinzel'; g.letterSpacing = '3px'; g.textAlign = 'center';
      for (const k of mod.knobs) {
        g.fillText(k.label, ...P(k.x, KNOB.z - 2.75));
        g.font = '600 15px Cinzel'; g.fillText(k.text.toUpperCase(), ...P(k.x, KNOB.z + 2.75));
        well(k.x, KNOB.z, KNOB.r * 2 + 0.5, KNOB.r * 2 + 0.5, KNOB.r + 0.25);
      }
    }
    g.fillStyle = b.logo; g.font = 'italic 500 50px "Cormorant Garamond"'; g.letterSpacing = '0px'; g.textAlign = 'center';
    g.fillText('utopia.lab', ...P(0, 13.1));
    plate.tex.needsUpdate = true;
  }

  // ---- the song
  const tape = () => ctx.tape();
  async function watchTape() {
    const t = tape(), id = t ? t.song.key : null;
    if (id === st.tapeId) return;
    st.tapeId = id; st.data = null; st.loading = t ? 'reading…' : 'Slot a tape';
    for (const mod of mods) { mod.tip = 0; for (const k of mod.knobs) { k.v = 0; k.text = '—'; } }
    drawPlate(); if (!t) return;
    const d = await loadNotes(t.song);
    if (tape() !== t) return;
    st.data = d; st.loading = d?.sounds ? '' : 'No sound clues for this tape.';
    for (const mod of mods) {
      const c = d?.sounds?.[mod.id];
      for (const k of mod.knobs) { if (c) { try { [k.v, k.text] = k.read(c); } catch { k.v = 0; k.text = '—'; } } }
    }
    drawPlate();
  }
  const srcOf = (mod) => st.data?.stems?.[mod.stem] || null;
  const auditioning = (mod) => !!S.playing && S.playing === tape() && !ctx.player.paused && !!srcOf(mod) && ctx.player.src.endsWith(srcOf(mod));
  function audition(mod) {
    const t = tape(); if (!t) return;
    if (auditioning(mod)) { ctx.stop(); return; }
    const src = srcOf(mod); if (!src) { mod.flash = 'no ' + mod.name.toLowerCase() + ' stem on this tape'; mod.flashAt = performance.now(); return; }
    const first = st.data?.parts?.[mod.id === '808' ? '808' : 'melody']?.notes?.[0]?.[0] ?? 0;
    ctx.play(t, { src, at: Math.max(0, first - 0.3) });
  }
  function presetsOf(mod) {
    const p = st.data?.sounds?.presets || {};
    return Object.entries(p).filter(([k]) => (mod.id === '808' ? k.startsWith('808') : !k.startsWith('808'))).map(([, f]) => f.replace(/\.vital$/, ''));
  }
  function drawScreen(mod) {
    const g = mod.scr.g, [W, H] = SCR_PX, c = st.data?.sounds?.[mod.id], tips = c?.notes || [], acc = ctx.accentHi();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.letterSpacing = '0px'; g.textAlign = 'left';
    g.font = '38px VT323'; g.fillStyle = '#8a86a3';
    g.fillText(auditioning(mod) ? '▶ AUDITION · the ' + mod.name.toLowerCase() + ' on its own' : tips.length ? 'HOW TO MAKE IT · ' + (mod.tip + 1) + '/' + tips.length : 'HOW TO MAKE IT', 26, 50);
    let text = st.loading || (c ? tips[mod.tip] : 'No ' + mod.name.toLowerCase() + ' found in this song.');
    if (mod.flash && performance.now() - mod.flashAt < 2200) text = mod.flash;
    g.font = '46px VT323'; g.fillStyle = '#e9e7f0';
    let y = 108, line = '';
    for (const w of String(text || '').split(' ')) { if (line && g.measureText(line + ' ' + w).width > W - 52) { g.fillText(line, 26, y); y += 48; line = w; } else line = line ? line + ' ' + w : w; }
    if (line) g.fillText(line, 26, y);
    const pre = presetsOf(mod);
    if (pre.length) { g.font = '32px VT323'; g.fillStyle = acc; let s = 'VITAL · ' + pre.join(' · '); while (g.measureText(s).width > W - 52 && s.length > 12) s = s.slice(0, -2); g.fillText(s, 26, H - 22); }
    mod.scr.tex.needsUpdate = true;
  }

  // ---- open and close
  function open() { if (st.dir > 0 || st.m === 1) return; S.sounds3d = true; st.dir = 1; watchTape(); drawPlate(); ctx.click(); }
  function close() { if (st.dir < 0 || st.m === 0) return; if (mods.some(auditioning)) ctx.stop(); st.dir = -1; st.open = false; ctx.click(); }

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.sounds3d = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m), SD); st.lastM = m; }
    sd.visible = m >= 0.5;
    if (!sd.visible) return;
    if (S.sounds3d && st.dir >= 0) watchTape();
    const appear = (m - 0.5) / 0.5, accent = new THREE.Color(ctx.accent()), glow = S.glow;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const rise = smooth((appear - 0.25) / 0.5); parts.position.y = -1.3 * (1 - rise); parts.visible = rise > 0;
    const lightUp = smooth((appear - 0.6) / 0.3);
    const ease = 1 - Math.exp(-dt * (st.open ? 5 : 0)); // the knobs turn to their readings once it's open
    for (const mod of mods) {
      mod.scrMat.color.setScalar(lightUp);
      mod.led.material.color.copy(mod.mi === st.sel ? accent.clone().multiplyScalar(10 * glow * lightUp) : OFF);
      for (const k of mod.knobs) {
        k.shown += (k.v - k.shown) * ease;
        k.mesh.rotation.y = -((-135 + 270 * k.shown) * Math.PI) / 180;
        const lit = Math.round(k.shown * (KNOB.dots - 1));
        k.dots.forEach((d, i) => d.material.color.copy(st.data && i <= lit && k.v > 0 ? accent.clone().multiplyScalar((3 + i * 0.6) * glow * lightUp) : OFF));
      }
      for (const c of [mod.audition, mod.next]) {
        const level = (c === mod.audition && auditioning(mod) ? 1 : 0) * glow * lightUp;
        c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.4 * level; c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 5 * level;
        c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * Math.min(dt, 0.03); c.p += c.v * Math.min(dt, 0.03); c.mesh.position.y = TOP + c.h / 2 - Math.max(-0.05, c.p) * 0.28;
      }
      drawScreen(mod);
    }
  }

  function nextTip(mod, d = 1) { const n = st.data?.sounds?.[mod.id]?.notes?.length || 0; if (n) mod.tip = (mod.tip + d + n) % n; ctx.click(); }
  function pointerDown(ray) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.sd; if (!u) return false;
    if (u.type === 'ctl') { u.c.down = true; st.sel = u.c.mod.mi; if (u.c.id === 'tip') nextTip(u.c.mod); else { ctx.click(); audition(u.c.mod); } return true; }
    if (u.type === 'screen') { st.sel = u.mod.mi; nextTip(u.mod); return true; }
    if (u.type === 'knob') { st.sel = u.mod.mi; u.k.shown = Math.max(0, u.k.shown - 0.12); ctx.click(); return true; } // a nudge springs back: they show readings, they don't change them
    return false;
  }
  function pointerUp() { for (const mod of mods) mod.audition.down = mod.next.down = false; }
  function select(d) { st.sel = (st.sel + d + mods.length) % mods.length; ctx.click(); }
  function key(id) { // ← → (or ▲▼ at the ends) pick a module, ▲▼ step its tips, OK or PLAY auditions it
    const mod = mods[st.sel];
    if (id === 'back') return close();
    if (id === 'ok' || id === 'play') { ctx.click(); return audition(mod); }
    if (id === 'up' || id === 'down') nextTip(mod, id === 'up' ? -1 : 1);
  }
  const hovering = (ray) => (st.open && ray.intersectObjects(pick, false).length ? 'pointer' : 'default');
  const info = () => ({ open: st.open, loading: st.loading, sel: st.sel, knobs: mods.map((m) => m.knobs.map((k) => k.label + '=' + k.text + '@' + k.v.toFixed(2)).join(' ')), tips: mods.map((m) => m.tip) });
  return { open, close, update, pointerDown, pointerUp, key, select, hovering, info, restyle: drawPlate, active: () => st.m > 0 };
}

// REBUILD: the device morphs into a checklist console for the recipe. One rubber key per step, with a light that
// stays on once you've done it; a big screen with the step (what, why, how, check); DONE ticks it off; a row of
// lights across the top shows how far you are. Ticks are kept per song, so you can come back to it.
import * as THREE from 'three';
import * as made from './models.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { canvasTex, edgeGlow, rubberFace, slab, copyFinish, topPlate } from './keyboard.js';
import { loadNotes } from './notes.js';

export const RB = { W: 60, D: 30, FX: 27, FZ: 11.5, view: { look: new THREE.Vector3(7, 0, 0.5), v: 42, h: 72 } };
const PL = { w: RB.W - 0.2, d: RB.D - 0.2 }, PX = 40;
const SCR = { x: 6.4, z: -1.4, w: 33, d: 20.6 }, SCR_PX = [1650, 1030];
const STEP = { x: -19.6, z0: -10.6, dz: 2.42, w: 14.6, d: 2.0 }, PROG = { z: -13.5, x0: -10, x1: 22.8 };
const LINE = 50, TOP_LINES = 160; // the screen's text, in pixels
const OFF = new THREE.Color('#141417');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), clamp01 = (v) => clamp(v, 0, 1);
const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };

export function createRebuild(ctx) {
  const { S, TOP, FOOT, DH } = ctx;
  const rb = new THREE.Group(); rb.position.copy(ctx.dev.position); rb.rotation.x = ctx.dev.rotation.x; rb.visible = false; ctx.scene.add(rb);
  const parts = new THREE.Group(); rb.add(parts);
  const song = new THREE.Group(); parts.add(song);
  const st = { m: 0, lastM: 0, dir: 0, open: false, tapeId: undefined, loading: '', steps: [], sel: 0, scroll: 0, lines: [], done: new Set(), keys: [], prog: [], title: '' };
  const pick = [];

  // ---- the body
  const plate = canvasTex(PL.w * PX, PL.d * PX);
  const plateMat = new THREE.MeshPhysicalMaterial({ map: plate.tex, clearcoat: 0.2, clearcoatRoughness: 0.6, transparent: true });
  const body = new THREE.Mesh(slab(RB.W, DH, RB.D, 1.4), ctx.bodyMat);
  body.position.y = FOOT + DH / 2; body.castShadow = body.receiveShadow = true; rb.add(body);
  const plateMesh = new THREE.Mesh(topPlate(PL.w, PL.d, 1.3), plateMat);
  plateMesh.rotation.x = -Math.PI / 2; plateMesh.position.y = TOP + 0.002; plateMesh.receiveShadow = true; rb.add(plateMesh);
  const footMat = new THREE.MeshStandardMaterial({ color: '#111113', roughness: 0.95 });
  for (const [x, z] of [[-RB.FX, -RB.FZ], [RB.FX, -RB.FZ], [-RB.FX, RB.FZ], [RB.FX, RB.FZ]]) { const f = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.2, FOOT, 24), footMat); f.position.set(x, FOOT / 2, z); rb.add(f); }
  const strip = new THREE.Mesh(new THREE.BoxGeometry(RB.W - 6, 0.16, 0.16), ctx.glowMat); strip.position.set(0, FOOT - 0.05, RB.D / 2 - 0.9); rb.add(strip);
  const ledGeo = new THREE.SphereGeometry(0.2, 12, 8);

  // ---- the screen
  const scr = canvasTex(...SCR_PX), scrMat = new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false });
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), scrMat); screen.rotation.x = -Math.PI / 2; screen.position.set(SCR.x, TOP + 0.01, SCR.z);
  screen.userData.rb = { type: 'screen' }; rb.add(screen); pick.push(screen);
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(SCR.w, SCR.d), new THREE.MeshPhysicalMaterial({ color: '#fff', roughness: 0.04, transparent: true, opacity: 0.03, clearcoat: 1 }));
  glass.rotation.x = -Math.PI / 2; glass.position.set(SCR.x, TOP + 0.05, SCR.z); rb.add(glass);

  // ---- rubber keys
  const rubberGlow = edgeGlow(64, 256);
  function rubberKey(c, draw, group = parts) {
    const t = canvasTex(Math.round(c.w * 64), Math.round(c.d * 64)), g = t.g;
    rubberFace(g, t.c.width, t.c.height, true); g.fillStyle = '#2a2a2e'; g.textBaseline = 'middle'; draw(g, t.c.width, t.c.height); t.tex.needsUpdate = true;
    const rub = { roughness: 0.8, sheen: 0.6, sheenRoughness: 0.7, sheenColor: new THREE.Color('#ffffff'), emissive: '#000' };
    const topMat = new THREE.MeshPhysicalMaterial({ ...rub, map: t.tex, emissiveMap: rubberGlow }), sideMat = new THREE.MeshPhysicalMaterial({ ...rub, color: '#d8d6d0' });
    c.h = c.tall ? 0.95 : 0.55; const mesh = new THREE.Mesh(made.pad(c.w, c.h, c.d) || new RoundedBoxGeometry(c.w, c.h, c.d, 4, 0.25), [sideMat, sideMat, topMat, sideMat, sideMat, sideMat]);
    mesh.position.set(c.x, TOP + c.h / 2, c.z); mesh.castShadow = true; mesh.userData.rb = { type: c.type, c }; group.add(mesh); pick.push(mesh);
    Object.assign(c, { mesh, topMat, sideMat, tex: t.tex, p: 0, v: 0, down: false });
  }
  const centred = (text, size) => (g, w, h) => { g.font = `600 ${size}px Cinzel`; g.letterSpacing = '4px'; g.textAlign = 'center'; g.fillText(text, w / 2, h / 2 + 2); };
  const up = { type: 'up', x: -6.6, z: 12.0, w: 3.0, d: 2.2 }, down = { type: 'down', x: -2.6, z: 12.0, w: 3.0, d: 2.2 }, done = { type: 'done', x: 6.4, z: 12.0, w: 8.0, d: 2.4, tall: true };
  rubberKey(up, centred('▲', 44)); rubberKey(down, centred('▼', 44)); rubberKey(done, centred('DONE', 40));
  const CTL = [up, down, done];

  // ---- this song's steps: one key each, with its light, and a light in the progress row
  function clearSong() {
    for (const o of [...song.children]) { song.remove(o); o.geometry?.dispose(); for (const m of [].concat(o.material || [])) { m.map?.dispose(); m.dispose(); } }
    pick.length = 0; pick.push(screen, ...CTL.map((c) => c.mesh));
    st.keys = []; st.prog = [];
  }
  function buildSong() {
    clearSong();
    const n = st.steps.length, dz = Math.min(STEP.dz, 24 / Math.max(1, n));
    st.steps.forEach((s, i) => {
      const c = { type: 'step', i, s, x: STEP.x, z: STEP.z0 + i * dz, w: STEP.w, d: Math.min(STEP.d, dz - 0.36) };
      rubberKey(c, (g, w, h) => {
        g.textAlign = 'left'; g.font = '600 44px Cinzel'; g.letterSpacing = '2px'; g.fillStyle = '#6b6a70'; g.fillText(s.ref ? '?' : s.n ?? '·', 30, h / 2 + 2);
        g.fillStyle = '#2a2a2e'; g.font = '600 42px Cinzel'; let t = s.title.toUpperCase(); while (g.measureText(t).width > w - 100 && t.length > 4) t = t.slice(0, -2) + '…';
        g.fillText(t, 96, h / 2 + 2);
      }, song);
      c.led = new THREE.Mesh(ledGeo, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); c.led.position.set(STEP.x - STEP.w / 2 - 1.0, TOP + 0.06, c.z); song.add(c.led);
      st.keys.push(c);
    });
    const real = st.steps.filter((s) => !s.ref), seg = new THREE.BoxGeometry(Math.min(2.6, (PROG.x1 - PROG.x0) / Math.max(1, real.length) - 0.3), 0.08, 0.5);
    real.forEach((s, i) => { const m = new THREE.Mesh(seg, new THREE.MeshBasicMaterial({ color: OFF, toneMapped: false })); m.position.set(PROG.x0 + (i + 0.5) * (PROG.x1 - PROG.x0) / real.length, TOP + 0.04, PROG.z); song.add(m); st.prog.push({ m, s }); });
    drawPlate(); layout();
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
    well(SCR.x, SCR.z, SCR.w + 1, SCR.d + 1, 0.7);
    for (const c of [...st.keys, ...CTL]) well(c.x, c.z, c.w + 0.6, c.d + 0.5, 0.5);
    if (st.prog.length) well((PROG.x0 + PROG.x1) / 2, PROG.z, PROG.x1 - PROG.x0 + 0.5, 1.0, 0.3, true);
    g.fillStyle = b.ink; g.font = '600 16px Cinzel'; g.letterSpacing = '4px'; g.textBaseline = 'middle'; g.textAlign = 'right';
    if (st.prog.length) g.fillText('PROGRESS', ...P(PROG.x0 - 0.8, PROG.z));
    g.textAlign = 'left'; g.fillText('STEPS', ...P(STEP.x - STEP.w / 2 - 1.3, STEP.z0 - 2.0));
    g.textAlign = 'center'; g.fillText('SCROLL', ...P((up.x + down.x) / 2, 13.9));
    g.fillStyle = b.logo; g.font = 'italic 500 54px "Cormorant Garamond"'; g.letterSpacing = '0px'; g.textAlign = 'left';
    g.fillText('utopia.lab', ...P(13.8, 12.3));
    g.fillStyle = b.ink; g.font = '600 17px Cinzel'; g.letterSpacing = '4px'; g.fillText('REBUILD', ...P(21.3, 12.35));
    plate.tex.needsUpdate = true;
  }

  // ---- the step on screen: word-wrapped once, then scrolled
  function layout() {
    const g = scr.g, [W] = SCR_PX, s = st.steps[st.sel], out = [];
    if (!s) { st.lines = []; return; }
    let code = false;
    for (const raw of s.body.split('\n')) {
      if (raw.startsWith('```')) { code = !code; continue; }
      if (code) { out.push({ t: raw, code: true }); continue; }
      const line = raw.replace(/^- /, '• ').replace(/`([^`]+)`/g, '$1'), indent = /^(• |\d+\. )/.test(line) ? 34 : 0;
      if (!line.trim()) { out.push({ t: '' }); continue; }
      g.font = '46px VT323'; let cur = '', first = true;
      for (const w of line.split(' ')) {
        const max = W - 70 - (first ? 0 : indent);
        if (cur && g.measureText(cur + ' ' + w).width > max) { out.push({ t: cur, indent: first ? 0 : indent }); cur = w; first = false; } else cur = cur ? cur + ' ' + w : w;
      }
      if (cur) out.push({ t: cur, indent: first ? 0 : indent, head: /^(What|Why|How|Check):/.test(line) && first });
    }
    st.lines = out; st.scroll = 0;
  }
  const page = () => Math.floor((SCR_PX[1] - TOP_LINES - 40) / LINE);
  function drawScreen() {
    const g = scr.g, [W, H] = SCR_PX, s = st.steps[st.sel], acc = ctx.accentHi();
    g.fillStyle = '#0d0e12'; g.fillRect(0, 0, W, H); g.textBaseline = 'alphabetic'; g.letterSpacing = '0px'; g.textAlign = 'left';
    if (!s) { g.font = '54px VT323'; g.fillStyle = '#8a86a3'; g.fillText(st.loading || 'No recipe for this tape yet.', 36, 120); g.font = '40px VT323'; g.fillText(st.loading ? '' : 'utopia analyze writes one: recipe.md, in the song’s folder.', 36, 180); scr.tex.needsUpdate = true; return; }
    const real = st.steps.filter((x) => !x.ref).length, ticked = st.steps.filter((x, i) => !x.ref && st.done.has(i)).length;
    g.font = '40px VT323'; g.fillStyle = '#8a86a3'; g.fillText(s.ref ? 'WORDS USED IN THE STEPS' : (s.n ? 'STEP ' + s.n + ' OF ' + (real - 1) : 'FIRST') + ' · ' + ticked + '/' + real + ' DONE', 36, 52);
    g.font = '72px VT323'; g.fillStyle = st.done.has(st.sel) ? acc : '#ffffff'; g.fillText((st.done.has(st.sel) ? '✓ ' : '') + s.title, 36, 118);
    g.fillStyle = '#25242f'; g.fillRect(36, 138, W - 72, 2);
    const n = page(), from = clamp(st.scroll, 0, Math.max(0, st.lines.length - n));
    st.lines.slice(from, from + n).forEach((l, i) => {
      const y = TOP_LINES + 30 + i * LINE;
      g.font = l.code ? '40px VT323' : '46px VT323'; g.fillStyle = l.code ? acc : l.head ? '#ffffff' : '#c9c5dc';
      g.fillText(l.t, 36 + (l.indent || 0) + (l.code ? 20 : 0), y);
    });
    if (st.lines.length > n) { // a scroll bar on the right
      const track = H - TOP_LINES - 40, bar = Math.max(40, track * n / st.lines.length), y = TOP_LINES + (track - bar) * from / (st.lines.length - n);
      g.fillStyle = '#25242f'; g.fillRect(W - 22, TOP_LINES, 8, track); g.fillStyle = acc; g.fillRect(W - 22, y, 8, bar);
    }
    scr.tex.needsUpdate = true;
  }

  // ---- the song, and the ticks it keeps
  const tape = () => ctx.tape();
  const storeKey = () => 'utopia.rebuild.' + (tape()?.song.title || '');
  function saveDone() { try { localStorage.setItem(storeKey(), JSON.stringify([...st.done])); } catch { /* private mode */ } }
  async function watchTape() {
    const t = tape(), id = t ? t.song.key : null;
    if (id === st.tapeId) return;
    st.tapeId = id; st.steps = []; st.sel = 0; st.done = new Set(); st.loading = t ? 'reading…' : 'Slot a tape'; clearSong(); drawPlate(); layout();
    if (!t) return;
    const d = await loadNotes(t.song);
    if (tape() !== t) return;
    st.steps = d?.steps || []; st.loading = '';
    try { st.done = new Set(JSON.parse(localStorage.getItem(storeKey()) || '[]')); } catch { st.done = new Set(); }
    st.sel = Math.max(0, st.steps.findIndex((s, i) => !s.ref && !st.done.has(i))); // open on the first step not done yet
    buildSong();
  }
  function choose(i) { if (!st.steps.length) return; st.sel = clamp(i, 0, st.steps.length - 1); layout(); ctx.click(); }
  function scrollBy(n) { st.scroll = clamp(st.scroll + n, 0, Math.max(0, st.lines.length - page())); }
  function tick() {
    const s = st.steps[st.sel]; if (!s || s.ref) return;
    if (st.done.has(st.sel)) st.done.delete(st.sel); else { st.done.add(st.sel); ctx.ding?.(); }
    saveDone(); ctx.click();
    if (st.done.has(st.sel)) { const next = st.steps.findIndex((x, i) => i > st.sel && !x.ref && !st.done.has(i)); if (next >= 0) setTimeout(() => { if (S.rebuild) choose(next); }, 650); } // on to the next one
  }

  // ---- open and close
  function open() { if (st.dir > 0 || st.m === 1) return; S.rebuild = true; st.dir = 1; watchTape(); drawPlate(); ctx.click(); }
  function close() { if (st.dir < 0 || st.m === 0) return; st.dir = -1; st.open = false; ctx.click(); }

  function update(dt) {
    if (st.dir) {
      st.m = clamp01(st.m + st.dir * dt / (ctx.reduce() ? 0.15 : 1.7));
      if (st.m === 1 && st.dir > 0) { st.dir = 0; st.open = true; }
      if (st.m === 0 && st.dir < 0) { st.dir = 0; S.rebuild = false; ctx.closed(); }
    }
    const m = st.m;
    if (m !== st.lastM) { ctx.morph(smooth(m / 0.22), smooth((m - 0.18) / 0.32), smooth(m), RB); st.lastM = m; }
    rb.visible = m >= 0.5;
    if (!rb.visible) return;
    if (S.rebuild && st.dir >= 0) watchTape();
    const appear = (m - 0.5) / 0.5, accent = new THREE.Color(ctx.accent()), glow = S.glow;
    plateMat.opacity = smooth(appear / 0.25); plateMat.transparent = plateMat.opacity < 1;
    const rise = smooth((appear - 0.25) / 0.5); parts.position.y = -1.3 * (1 - rise); parts.visible = rise > 0;
    const lightUp = smooth((appear - 0.6) / 0.3); scrMat.color.setScalar(lightUp);
    const lit = (c, level) => {
      c.topMat.emissive.copy(level ? accent : OFF); c.topMat.emissiveIntensity = 2.4 * level; c.sideMat.emissive.copy(level ? accent : OFF); c.sideMat.emissiveIntensity = 5 * level;
      c.v += (900 * ((c.down ? 1 : 0) - c.p) - 22 * c.v) * Math.min(dt, 0.03); c.p += c.v * Math.min(dt, 0.03); c.mesh.position.y = TOP + c.h / 2 - Math.max(-0.05, c.p) * 0.28;
    };
    st.keys.forEach((c, i) => { lit(c, (i === st.sel ? 0.55 : 0) * glow * lightUp); c.led.material.color.copy(st.done.has(i) && !c.s.ref ? accent.clone().multiplyScalar(12 * glow * lightUp) : OFF); });
    st.prog.forEach(({ m: seg, s }) => { const i = st.steps.indexOf(s); seg.material.color.copy(st.done.has(i) ? accent.clone().multiplyScalar(8 * glow * lightUp) : i === st.sel ? accent.clone().multiplyScalar(1.2 * glow * lightUp) : OFF); });
    lit(done, (st.done.has(st.sel) ? 1 : 0) * glow * lightUp); lit(up, 0); lit(down, 0);
    drawScreen();
  }

  function pointerDown(ray) {
    if (!st.open) return false;
    const u = ray.intersectObjects(pick, false)[0]?.object.userData.rb; if (!u) return false;
    if (u.c) u.c.down = true;
    if (u.type === 'step') choose(u.c.i);
    else if (u.type === 'up' || u.type === 'down') { scrollBy(u.type === 'up' ? -page() + 2 : page() - 2); ctx.click(); }
    else if (u.type === 'done') tick();
    else if (u.type === 'screen') { scrollBy(page() - 2); ctx.click(); }
    return true;
  }
  function pointerUp() { for (const c of [...st.keys, ...CTL]) c.down = false; }
  function wheel(ray, e) { if (!st.open || !ray.intersectObject(screen, false).length) return false; scrollBy(Math.sign(e.deltaY) * 3); return true; }
  function key(id) { // ▲▼ scroll, OK ticks it off, BACK goes home; ← → change step (from main)
    if (id === 'back') return close();
    if (id === 'up' || id === 'down') return scrollBy(id === 'up' ? -3 : 3);
    if (id === 'ok' || id === 'play') return tick();
  }
  const hovering = (ray) => (st.open && ray.intersectObjects(pick, false).length ? 'pointer' : 'default');
  const info = () => ({ open: st.open, loading: st.loading, steps: st.steps.map((s) => (s.n || '-') + ' ' + s.title), sel: st.sel, lines: st.lines.length, scroll: st.scroll, done: [...st.done] });
  return { open, close, update, pointerDown, pointerUp, wheel, key, step: (d) => choose(st.sel + d), hovering, info, restyle: drawPlate, active: () => st.m > 0 };
}

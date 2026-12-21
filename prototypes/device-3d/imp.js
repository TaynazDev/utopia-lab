// The imp: the second easter egg from the 19 Dec mockup. A little pixel guy, built from voxels, drops onto the
// device and walks along its front edge. Every few seconds he hops and gets up to something: changes your light
// colour, flips the music, moves the menu cursor, or just squeals. Grab him and throw him off to get rid of him
// (your colour comes back). Let go gently and he just drops and carries on walking.
import * as THREE from 'three';

// the mockup's frames: two walking, one flailing (held or flying). # body, o eyes
const FRAMES = [
  ['..####..', '.######.', '.#o##o#.', '.######.', '..####..', '.#.##.#.', '#..##..#', '..#..#..', '.##..##.'],
  ['..####..', '.######.', '.#o##o#.', '.######.', '..####..', '#..##..#', '.#.##.#.', '...##...', '..#..#..'],
  ['#.####.#', '########', '.#o##o#.', '.######.', '..####..', '...##...', '...##...', '..#..#..', '.#....#.'],
];
const VOX = 0.46, W = 8 * VOX, H = 9 * VOX;
const G = 130, HOP = 30, WALK = 2.2, THROW = 14; // in the device's units: gravity, a hop, walking speed, the speed that counts as a throw
const COLOURS = ['#ff5c8a', '#2fd3a0', '#ffb020', '#4da3ff', '#ff7a3d'];
const EVERY = { often: [20, 45], normal: [180, 720] };

export function createImp(ctx) {
  const { dev, TOP, DW, DD, S } = ctx;
  const root = new THREE.Group(); root.visible = false; dev.add(root);
  const lean = new THREE.Group(); lean.rotation.x = -0.55; root.add(lean); // leaning back a little, so the camera up high sees his face
  const body = new THREE.Group(); lean.add(body); // turns and flips around his feet
  const cube = new THREE.BoxGeometry(VOX, VOX, VOX * 2);
  const ink = new THREE.MeshStandardMaterial({ color: '#0a0a0d', roughness: 0.55, metalness: 0.1 });
  const eye = new THREE.MeshBasicMaterial({ color: '#ffffff', toneMapped: false });
  const rim = new THREE.MeshBasicMaterial({ color: '#e9e3ff', transparent: true, opacity: 0.7, side: THREE.BackSide, toneMapped: false });
  const rimGeo = new THREE.BoxGeometry(VOX * 1.3, VOX * 1.3, VOX * 2.3);
  const frames = FRAMES.map((rows) => {
    const f = new THREE.Group();
    rows.forEach((row, y) => [...row].forEach((ch, x) => {
      if (ch === '.') return;
      const px = (x - 3.5) * VOX, py = (8 - y) * VOX + VOX / 2;
      const m = new THREE.Mesh(cube, ch === 'o' ? eye : ink); m.position.set(px, py, 0); m.castShadow = true; f.add(m);
      const r = new THREE.Mesh(rimGeo, rim); r.position.copy(m.position); f.add(r); // a faint light edge, like the mockup's glow
    }));
    f.visible = false; body.add(f); return f;
  });
  const hitBox = new THREE.Mesh(new THREE.BoxGeometry(W + 0.6, H + 0.6, 1.4), new THREE.MeshBasicMaterial({ visible: false }));
  hitBox.position.y = H / 2; body.add(hitBox);

  const FRONT = DD / 2 - 1.7, EDGE = DW / 2 - 2.4; // where he walks: along the front edge of the top
  let m = null, held = null, act = 0, spawn = 0, colourWas = false;

  const rand = (a, b) => a + Math.random() * (b - a);
  function later() { const r = EVERY[S.eggs]; spawn = r ? performance.now() + rand(...r) * 1000 : Infinity; }
  function floor(x, z) { return Math.abs(x) < DW / 2 && Math.abs(z) < DD / 2 ? TOP : 0; }
  function arrive() {
    m = { mode: 'fall', x: rand(-EDGE, EDGE), y: TOP + 26, z: FRONT, vx: 0, vy: 0, vz: 0, dir: Math.random() < 0.5 ? -1 : 1, th: 0, om: 0, frame: 0, ft: 0 };
    root.visible = true; act = performance.now() + rand(2200, 3800);
  }
  // the bin: drop him in (or throw him in) and he goes poof in a puff of smoke
  const smokeTex = (() => {
    const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(255,255,255,.9)'); gr.addColorStop(0.45, 'rgba(255,255,255,.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 128, 128); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();
  let puffs = [];
  function eek() { // into the bin: a loud, wobbling squeal that falls away, so you hear him go
    if (!S.sounds) return;
    const a = ctx.audio(), t = a.currentTime + 0.01, o = a.createOscillator(), f = a.createBiquadFilter(), g = a.createGain();
    const vib = a.createOscillator(), depth = a.createGain(); vib.frequency.value = 24; depth.gain.value = 140; vib.connect(depth).connect(o.frequency);
    o.type = 'square'; o.frequency.setValueAtTime(1500, t); o.frequency.linearRampToValueAtTime(2600, t + 0.08); o.frequency.exponentialRampToValueAtTime(500, t + 0.5);
    f.type = 'lowpass'; f.frequency.value = 3800;
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.16, t + 0.02); g.gain.setValueAtTime(0.16, t + 0.3); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.52);
    o.connect(f).connect(g).connect(a.destination); o.start(t); o.stop(t + 0.55); vib.start(t); vib.stop(t + 0.55);
  }
  function poof(at) {
    eek(); setTimeout(() => ctx.poof(), 260); // the squeal first, then the pop
    for (let i = 0; i < 22; i++) {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: smokeTex, color: new THREE.Color().setHSL(0.72, 0.08, 0.72 + Math.random() * 0.2), transparent: true, depthWrite: false, opacity: 0 }));
      const a = Math.random() * Math.PI * 2, out = 2 + Math.random() * 5;
      sp.position.copy(at).add(new THREE.Vector3(Math.cos(a) * 0.4, Math.random() * 1.2, Math.sin(a) * 0.4));
      ctx.scene.add(sp);
      puffs.push({ sp, v: new THREE.Vector3(Math.cos(a) * out, 3 + Math.random() * 6, Math.sin(a) * out), s0: 1 + Math.random() * 1.2, t: 0, life: 0.9 + Math.random() * 0.8, spin: (Math.random() - 0.5) * 3 });
    }
    leave();
  }
  function puffsUpdate(dt) {
    puffs = puffs.filter((p) => {
      p.t += dt; const k = p.t / p.life;
      if (k >= 1) { ctx.scene.remove(p.sp); p.sp.material.dispose(); return false; }
      p.v.multiplyScalar(Math.pow(0.15, dt)); p.v.y += 1.5 * dt; p.sp.position.addScaledVector(p.v, dt);
      const s = p.s0 * (1 + 3.5 * Math.sqrt(k)); p.sp.scale.set(s, s, s); p.sp.material.rotation += p.spin * dt;
      p.sp.material.opacity = (k < 0.12 ? k / 0.12 : 1 - (k - 0.12) / 0.88) * 0.6;
      return true;
    });
  }
  const world = new THREE.Vector3();
  function leave() { // gone: off the edge of the world
    m = null; held = null; root.visible = false;
    if (colourWas) { colourWas = false; ctx.colour(null); }
    later();
  }
  function mischief(force) { // the mockup's four tricks, one per hop
    const pick = force ?? Math.floor(Math.random() * 4);
    if (pick === 0) ctx.music();
    if (pick === 1) { colourWas = true; ctx.colour(COLOURS[Math.floor(Math.random() * COLOURS.length)]); }
    if (pick === 2) ctx.cursor();
    if (pick === 3) squeal(); else ctx.hop();
    m.mode = 'fall'; m.vy = HOP;
  }
  function squeal() { // a tiny rising squeak, two chirps
    if (!S.sounds) return;
    const a = ctx.audio(), t = a.currentTime + 0.01;
    for (const [d, f0, f1] of [[0, 900, 1900], [0.09, 1200, 2600]]) {
      const o = a.createOscillator(), g = a.createGain(); o.type = 'square';
      o.frequency.setValueAtTime(f0, t + d); o.frequency.exponentialRampToValueAtTime(f1, t + d + 0.07);
      g.gain.setValueAtTime(0.0001, t + d); g.gain.exponentialRampToValueAtTime(0.05, t + d + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + d + 0.08);
      const f = a.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 3000;
      o.connect(f).connect(g).connect(a.destination); o.start(t + d); o.stop(t + d + 0.1);
    }
  }

  function update(dt) {
    dt = Math.min(dt, 0.05);
    const now = performance.now();
    puffsUpdate(dt);
    if (!m) { if (now > spawn && !ctx.busy()) arrive(); else if (now > spawn) spawn = now + 5000; return; }
    if (ctx.busy() && !held) return leave(); // a big view opening scares him off
    const reduce = ctx.reduce();
    if (held) {
      m.frame = 2;
      const target = THREE.MathUtils.clamp(held.vel.x * 2.2, -70, 70);
      if (reduce) m.th = 0; else { m.om += (150 * (target - m.th) - 9 * m.om) * dt; m.th += m.om * dt; } // he dangles and swings
    } else if (m.mode === 'walk') {
      m.x += m.dir * WALK * dt; if (m.x < -EDGE) m.dir = 1; if (m.x > EDGE) m.dir = -1;
      m.th += (0 - m.th) * Math.min(1, dt * 6);
      m.ft += dt; m.frame = Math.floor(m.ft * 4) % 2;
      if (now > act) { act = now + rand(2200, 3800); mischief(); }
    } else if (m.mode === 'fall') {
      m.vy -= G * dt; m.y += m.vy * dt; m.x += m.vx * dt; m.z += m.vz * dt; m.vx *= Math.pow(0.3, dt); m.vz *= Math.pow(0.3, dt); m.th *= Math.pow(0.05, dt);
      m.frame = m.vy > 2 ? 2 : m.frame;
      const fy = floor(m.x, m.z);
      if (m.vy < 0 && m.y <= fy) { m.y = fy; m.vy = 0; m.vx = 0; m.vz = 0; m.mode = 'walk'; if (fy === TOP) m.z = THREE.MathUtils.clamp(m.z, -DD / 2 + 1.5, DD / 2 - 1.5); }
    } else if (m.mode === 'fly') {
      m.vy -= G * 0.5 * dt; m.x += m.vx * dt; m.y += m.vy * dt; m.z += m.vz * dt; m.th += m.om * dt; m.frame = 2;
      if (Math.hypot(m.x, m.z) > 90 || m.y > 70 || m.y < -30) return leave();
    }
    root.position.set(m.x, m.y, m.z);
    if (!held && m.mode !== 'walk') { dev.localToWorld(world.set(m.x, m.y + H / 2, m.z)); if (ctx.inBin(world)) return poof(world.clone()); }
    body.rotation.z = THREE.MathUtils.degToRad(-m.th);
    body.scale.x = m.mode === 'walk' && m.dir < 0 && !held ? -1 : 1;
    frames.forEach((f, i) => { f.visible = i === m.frame; });
  }

  // grabbing him: the pointer moves on a level plane, like the tapes; a quick fling throws him
  function pointerDown(ray, point) {
    if (!m || m.mode === 'fly' || !ray.intersectObject(hitBox, false).length) return false;
    held = { vel: new THREE.Vector3(), last: performance.now(), moved: false, p: null };
    squeal(); return true;
  }
  function drag(point) { // point: where the pointer meets the lift plane, in world space
    if (!held || !point) return;
    const p = dev.worldToLocal(point.clone()), now = performance.now(), dt = Math.max(1, now - held.last) / 1000;
    if (held.p) held.vel.lerp(p.clone().sub(held.p).divideScalar(dt), 0.5);
    held.p = p; held.last = now; held.moved = true;
    m.x = p.x; m.y = p.y - H * 0.8; m.z = p.z; m.mode = 'fall'; m.vy = 0; // hanging from your fingers by his head
  }
  function pointerUp() {
    if (!held) return false;
    const v = held.vel, speed = Math.hypot(v.x, v.z);
    if (held.moved && speed > THROW) { // thrown: he spins off and is gone
      const k = Math.max(1.6, 40 / speed);
      Object.assign(m, { mode: 'fly', vx: v.x * k, vz: v.z * k, vy: Math.max(28, v.y + 22), om: v.x > 0 ? 720 : -720 });
      squeal();
    } else { Object.assign(m, { mode: 'fall', vx: v.x * 0.3, vz: v.z * 0.3, vy: held.moved ? 0 : HOP * 0.7 }); if (!held.moved) squeal(); }
    held = null; return true;
  }
  const hovering = (ray) => (m && m.mode !== 'fly' && ray.intersectObject(hitBox, false).length ? (held ? 'grabbing' : 'grab') : null);

  later();
  return {
    update, pointerDown, drag, pointerUp, hovering, later, held: () => !!held, here: () => !!m,
    info: () => (m ? { mode: m.mode, x: +m.x.toFixed(2), y: +m.y.toFixed(2), z: +m.z.toFixed(2), frame: m.frame } : null),
    summon: () => { if (!m) arrive(); }, puffs: () => puffs.length, place: (x, y, z) => m && Object.assign(m, { x, y, z, mode: 'fall', vx: 0, vy: 0, vz: 0 }), prank: (i) => m && mischief(i), // for testing
  };
}

// SPDX-License-Identifier: GPL-3.0-or-later
// The Blender models (apps/mac/Models, saved here as .glb by its make.sh), as shapes that take the same materials
// as three's own boxes and cylinders. If a model is missing, made() says null and the code-made shape is used.
import * as THREE from 'three';

const objects = {}; // name -> [{ geo, material }]: one entry for each material it uses
const ARRAYS = { 5121: Uint8Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array }, SIZE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };

/** Reads a .glb the way Blender writes ours: plain meshes, no compression, no pictures. */
export function readGlb(buffer) {
  const head = new DataView(buffer); if (head.getUint32(0, true) !== 0x46546c67) throw new Error('not a .glb file');
  const len = head.getUint32(12, true), j = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, len))), bin = 28 + len, out = {};
  const read = (i) => { const a = j.accessors[i], v = j.bufferViews[a.bufferView]; return new ARRAYS[a.componentType](buffer.slice(bin + (v.byteOffset || 0) + (a.byteOffset || 0)), 0, a.count * SIZE[a.type]); };
  for (const n of j.nodes) if (n.mesh != null) out[n.name] = j.meshes[n.mesh].primitives.map((p) => {
    const g = new THREE.BufferGeometry(), m = j.materials[p.material];
    g.setAttribute('position', new THREE.BufferAttribute(read(p.attributes.POSITION), 3)); g.setAttribute('normal', new THREE.BufferAttribute(read(p.attributes.NORMAL), 3)); g.setIndex(new THREE.BufferAttribute(read(p.indices), 1));
    g.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(...(n.translation || [0, 0, 0])), new THREE.Quaternion(...(n.rotation || [0, 0, 0, 1])), new THREE.Vector3(...(n.scale || [1, 1, 1]))));
    return { geo: g.toNonIndexed(), material: { name: m.name, color: m.pbrMetallicRoughness.baseColorFactor || [1, 1, 1], metalness: m.pbrMetallicRoughness.metallicFactor ?? 1, roughness: m.pbrMetallicRoughness.roughnessFactor ?? 1 } };
  });
  return out;
}
await Promise.all(['device', 'keys', 'parts', 'tape', 'bin'].map(async (f) => {
  try { const r = await fetch(`models/${f}.glb`); if (r.ok) Object.assign(objects, readGlb(await r.arrayBuffer())); } catch (e) { console.warn('model ' + f + ': ' + e.message); }
}));
export const have = (name) => name in objects;

/** A copy with every corner moved, for sliding a cap's halves apart without stretching its corners. */
function copy(name, move = null) {
  const g = objects[name][0].geo.clone(), p = g.attributes.position;
  if (move) { const v = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { move(v.fromBufferAttribute(p, i)); p.setXYZ(i, v.x, v.y, v.z); } }
  return g;
}
/** Sorts the triangles into the sides (material `side`) and the top (material `top`), and lays the top's picture over it.
 *  round: turned the way a cylinder's own lid is, so the same pictures fit both. */
function lid(g, side, top, round) {
  g.computeBoundingBox(); const { min, max } = g.boundingBox, w = max.x - min.x, d = max.z - min.z, P = g.attributes.position, N = g.attributes.normal, up = [], rest = [];
  for (let i = 0; i < P.count; i += 3) (N.getY(i) + N.getY(i + 1) + N.getY(i + 2) > 2.1 ? up : rest).push(i);
  const order = [...rest, ...up], pos = new Float32Array(P.count * 3), nor = new Float32Array(P.count * 3), uv = new Float32Array(P.count * 2);
  order.forEach((from, k) => { for (let c = 0; c < 3; c++) {
    const i = from + c, o = k * 3 + c, u = (P.getX(i) - min.x) / w, v = (P.getZ(i) - min.z) / d;
    pos.set([P.getX(i), P.getY(i), P.getZ(i)], o * 3); nor.set([N.getX(i), N.getY(i), N.getZ(i)], o * 3); uv.set(round ? [v, u] : [u, 1 - v], o * 2);
  } });
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(pos, 3)); out.setAttribute('normal', new THREE.BufferAttribute(nor, 3)); out.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  out.addGroup(0, rest.length * 3, side); out.addGroup(rest.length * 3, up.length * 3, top); return out;
}
const flatUv = (g, at = [0.012, 0.5]) => { const n = g.attributes.position.count, uv = new Float32Array(n * 2); for (let i = 0; i < n; i++) uv.set(at, i * 2); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); return g; };

/** A device key, by its id. Box keys: materials like a box's (top is 2). Round ones: like a cylinder's (top is 1). */
export function keyCap(id, h, round) {
  if (!have('key_' + id)) return null;
  const g = copy('key_' + id); g.computeBoundingBox(); g.scale(1, h / (g.boundingBox.max.y - g.boundingBox.min.y), 1);
  return round ? lid(g, 0, 1, true) : lid(g, 0, 2, false);
}
/** A big view's rubber button. */
export function pad(w, h, d) {
  if (!have('pad') || w < 0.7 || d < 0.7) return null;
  const x = (w - 0.7) / 2, y = (h - 0.55) / 2, z = (d - 0.7) / 2;
  return lid(copy('pad', (v) => { v.x += v.x > 0 ? x : -x; v.y += v.y > 0 ? y : -y; v.z += v.z > 0 ? z : -z; }), 0, 2, false);
}
export function roundPad(r, h) {
  if (!have('pad_round')) return null; const y = (h - 0.55) / 2;
  return lid(copy('pad_round', (v) => { v.x *= r * 2; v.z *= r * 2; v.y += v.y > 0 ? y : -y; }), 0, 1, true);
}
/** A knob, centred, with real ridges round its skirt. */
export const knob = (r, h) => (have('knob') ? lid(copy('knob').scale(r, h / 1.04, r).translate(0, -h / 2, 0), 0, 1, true) : null);
/** A fader's cap, 2.4 across its track; turned: for a fader that slides sideways. */
export const fader = (turned = false) => { if (!have('fader')) return null; const g = copy('fader'); if (turned) g.rotateY(Math.PI / 2).scale(0.96, 1, 0.96); return lid(g, 0, 2, false); };
/** A thumbwheel lying the way three's cylinders do. */
export const wheel = () => (have('wheel') ? flatUv(copy('wheel').rotateZ(-Math.PI / 2)) : null);
export const pianoKey = (black) => (have(black ? 'black' : 'white') ? lid(copy(black ? 'black' : 'white'), 0, 2, false) : null);
export const hub = () => (have('hub') ? copy('hub') : null);
export const basket = (r, h) => (have('basket') ? copy('basket').scale(r, h, r) : null);
export const frames = () => (have('frames') ? grained(copy('frames')) : null);
export const throat = () => (have('dark') ? copy('dark') : null);
export const deviceCase = () => (have('case') ? grained(copy('case')) : null);
function grained(g) { // where the body's grain picture falls: straight on from whichever way each corner faces
  const P = g.attributes.position, N = g.attributes.normal, uv = new Float32Array(P.count * 2);
  for (let i = 0; i < P.count; i++) { const x = Math.abs(N.getX(i)), y = Math.abs(N.getY(i)), z = Math.abs(N.getZ(i)); uv.set(y >= x && y >= z ? [P.getX(i), P.getZ(i)] : x >= z ? [P.getZ(i), P.getY(i)] : [P.getX(i), P.getY(i)], i * 2); }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); return g;
}
/** The cassette: one shape and its materials, with the shell's, the tape's, the hubs' and the screws' own colours. */
export function cassette() {
  if (!have('tape')) return null;
  const all = objects.tape, n = all.reduce((a, p) => a + p.geo.attributes.position.count, 0), pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), geo = new THREE.BufferGeometry(); let at = 0;
  const materials = all.map(({ geo: g, material: m }, i) => {
    pos.set(g.attributes.position.array, at * 3); nor.set(g.attributes.normal.array, at * 3); geo.addGroup(at, g.attributes.position.count, i); at += g.attributes.position.count;
    return new THREE.MeshPhysicalMaterial({ color: new THREE.Color().setRGB(...m.color.slice(0, 3)), roughness: m.roughness, metalness: m.metalness, clearcoat: m.name === 'shell' ? 0.4 : 0 });
  });
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('normal', new THREE.BufferAttribute(nor, 3)); return { geo, materials };
}

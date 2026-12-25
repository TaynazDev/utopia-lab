// SPDX-License-Identifier: GPL-3.0-or-later
// The engine module on its own: paths, reading songs, adding stems up. Run: npm test
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), os = require('os'), path = require('path')
const { Engine, readWav, wavBytes, mixWavs } = require('../engine')

const temp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'utopia-test-'))
const make = (extra = {}) => { const home = temp(); return new Engine({ home, data: path.join(home, 'data'), env: {}, ...extra }) }
const tape = (e, title, report = {}) => { const f = path.join(e.root, title); fs.mkdirSync(f, { recursive: true }); fs.writeFileSync(path.join(f, 'report.json'), JSON.stringify({ tempo: { bpm: 140 }, key: { name: 'F minor' }, mix: { lufs: -9 }, source: { duration: 30 }, ...report })); return f }

test('~ is your home folder, on both kinds of path', () => {
  const e = make()
  assert.equal(e.expand('~/Music/utopia.lab'), e.root)
  assert.equal(e.expand('~'), e.home)
  assert.equal(e.expand(path.join(e.home, '~odd')), path.join(e.home, '~odd'))
})

test('a results folder is safe on Windows and stays inside the save folder', () => {
  const e = make(), name = (t) => path.basename(e.resultsFolder(path.join('/x', t), '~/Music/utopia.lab'))
  assert.equal(name('ETHANOL.mp3'), 'ETHANOL')
  assert.equal(name('what? a:song*.wav'), 'what_ a_song_.wav'.replace('.wav', ''))
  assert.equal(name('ends in dots...mp3'), 'ends in dots')
  assert.equal(name('CON.wav'), 'CON_')
  assert.equal(name('señorita ♯1.flac'), 'señorita _1')
  assert.equal(name('....mp3'), 'track')
  assert.equal(path.dirname(e.resultsFolder('/x/..mp3', '~/Music/utopia.lab')), e.root)
})

test('scanning finds finished songs, oldest first, and skips everything else', () => {
  const e = make(); assert.deepEqual(e.scan([e.root]), [])
  const b = tape(e, 'second'), a = tape(e, 'first'); fs.utimesSync(path.join(a, 'report.json'), 1, 1)
  fs.mkdirSync(path.join(e.root, 'tutorials')); fs.mkdirSync(path.join(e.root, 'broken')); fs.writeFileSync(path.join(e.root, 'broken', 'report.json'), '{"tempo":')
  fs.writeFileSync(path.join(b, 'second (utopia.lab).RPP'), '')
  const got = e.scan([e.root, e.root])
  assert.deepEqual(got.map((s) => s.title), ['first', 'second'])
  assert.equal(got[1].reaper, 'second (utopia.lab).RPP'); assert.equal(got[1].bpm, 140); assert.equal(got[0].fl, null)
})

test('stems add back up to the song, and a loud sum is brought down, not clipped', async () => {
  const d = temp(), a = Float32Array.from({ length: 1000 }, (_, i) => 0.7 * Math.sin(i / 9)), half = a.slice(0, 500), to = path.join(d, 'mix.wav')
  fs.writeFileSync(path.join(d, 'a.wav'), wavBytes(a, a, 44100)); fs.writeFileSync(path.join(d, 'b.wav'), wavBytes(half, half, 44100))
  await mixWavs([path.join(d, 'b.wav'), path.join(d, 'a.wav')], to)
  const w = readWav(fs.readFileSync(to)); let peak = 0
  for (let i = 0; i < w.frames * 2; i++) peak = Math.max(peak, Math.abs(w.get(i)))
  assert.equal(w.frames, 1000); assert.equal(w.rate, 44100); assert.ok(peak > 0.99 && peak <= 1)
  const at = (i) => w.get(i * 2); assert.ok(Math.abs(at(100) / at(600) - (2 * a[100]) / a[600]) < 0.01) // still in proportion
})

test('float and 24-bit WAVs, and ones with extra chunks, are read', () => {
  const head = (kind, bits, data) => { const b = Buffer.alloc(56); b.write('RIFF', 0); b.write('WAVE', 8); b.write('LIST', 12); b.writeUInt32LE(3, 16); b.write('fmt ', 24); b.writeUInt32LE(16, 28); b.writeUInt16LE(kind, 32); b.writeUInt16LE(1, 34); b.writeUInt32LE(48000, 36); b.writeUInt16LE(bits, 46); b.write('data', 48); b.writeUInt32LE(data.length, 52); return Buffer.concat([b, data]) }
  const f = Buffer.alloc(8); f.writeFloatLE(0.5, 0); f.writeFloatLE(-0.25, 4); let w = readWav(head(3, 32, f)); assert.deepEqual([w.frames, w.get(0), w.get(1)], [2, 0.5, -0.25])
  const t = Buffer.alloc(6); t.writeIntLE(4194304, 0, 3); t.writeIntLE(-2097152, 3, 3); w = readWav(head(1, 24, t)); assert.deepEqual([w.frames, w.get(0), w.get(1)], [2, 0.5, -0.25])
  assert.throws(() => readWav(Buffer.from('not a wav at all, sorry')), /not a WAV/)
})

test('no engine: says so instead of crashing', () => {
  const e = make(); assert.equal(e.python, null)
  assert.throws(() => e.run(['analyze', 'x']), /isn’t set up/)
})

test('a song without stems plays the track it came from, if it is still there', async () => {
  const e = make(), f = tape(e, 'plain'), src = path.join(e.home, 'plain.mp3')
  assert.equal(await e.full(f), null)
  fs.writeFileSync(src, 'x'); e.remember(f, src); assert.equal(await e.full(f), src)
  fs.rmSync(src); assert.equal(await e.full(f), null)
})

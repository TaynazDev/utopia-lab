// SPDX-License-Identifier: GPL-3.0-or-later
// First-run setup with a pretend uv, so it's quick and can be made to go wrong. The real one: npm run selftest, "setup".
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), os = require('os'), path = require('path')
const { Setup } = require('../setup'), { Engine } = require('../engine')
const skip = process.platform === 'win32' ? 'the pretend uv is a shell script' : false

// the pretend uv makes a "Python" that prints what the models command would. $BREAK names the step that fails.
const UV = `#!/bin/sh
echo "$1 $2" >> "$CALLS"
[ "$BREAK" = "$1" ] && { echo "error: no route to host" >&2; exit 2; }
[ "$SLOW" = "$1" ] && sleep 30
if [ "$1" = venv ]; then for d; do :; done; mkdir -p "$d/bin"; cat > "$d/bin/python" <<'PY'
#!/bin/sh
echo "python $*" >> "$CALLS"
case "$*" in *models*) [ "$BREAK" = models ] && exit 1; echo "htdemucs 100%"; echo "drumsep 50%"; echo "drumsep 100%"; echo "rmvpe 100%";; esac
[ "$BREAK" = vc ] && case "$*" in *torch*) echo 'Microsoft Visual C++ Redistributable is not installed'; exit 1;; esac
exit 0
PY
chmod +x "$d/bin/python"; fi
exit 0
`
function make(env = {}) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'utopia-setup-')), kit = path.join(home, 'kit'), dir = path.join(home, 'data', 'engine'), calls = path.join(home, 'calls')
  fs.mkdirSync(kit); fs.writeFileSync(path.join(kit, 'uv'), UV, { mode: 0o755 }); fs.writeFileSync(path.join(kit, 'engine-lock.txt'), 'numpy==2'); fs.writeFileSync(path.join(kit, 'utopia_lab-0.1.0-py3-none-any.whl'), 'one')
  const s = new Setup({ dir, kit, env: { PATH: process.env.PATH, CALLS: calls, PYTHONHOME: '/somewhere/else', ...env } }); s.free = async () => 50e9
  return { s, kit, dir, home, engine: new Engine({ home, data: path.join(home, 'data'), env: {} }), calls: () => (fs.existsSync(calls) ? fs.readFileSync(calls, 'utf8').trim().split('\n') : []) }
}

test('a first setup runs every step, in order, and only then counts', { skip }, async () => {
  const { s, engine, calls, dir } = make(); assert.equal(s.state(), 'new'); assert.equal(engine.python, null)
  const seen = []; await s.run((x) => seen.push(x))
  assert.equal(s.state(), 'ready'); assert.equal(engine.python, s.python)
  assert.deepEqual([...new Set(seen.map((x) => x.step))], ['Python', 'the engine’s tools', 'the engine', 'the AI models'])
  assert.ok(seen.every((x, i) => !i || x.pct >= seen[i - 1].pct)); assert.ok(Math.abs(seen.at(-1).pct - 1) < 1e-9)
  assert.deepEqual(calls().filter((c) => !c.startsWith('python')), ['venv --clear', 'pip install', 'pip install'])
  assert.ok(!fs.existsSync(path.join(dir, 'cache'))); assert.equal(s.environment().PYTHONHOME, undefined)
})

test('a download that fails says so plainly, and the next try carries on', { skip }, async () => {
  const { s, engine, calls } = make({ BREAK: 'pip' })
  await assert.rejects(s.run(), /Check the internet/); assert.equal(s.state(), 'new'); assert.equal(engine.python, null)
  delete s.env.BREAK; await s.run(); assert.equal(s.state(), 'ready')
  assert.equal(calls().filter((c) => c.startsWith('venv')).length, 1) // the Python it already had is kept
})

test('if only the models fail, the engine still works: they come when a song needs them', { skip }, async () => {
  const { s, engine } = make({ BREAK: 'models' }); await assert.rejects(s.run(), /Check the internet/)
  assert.equal(s.state(), 'ready'); assert.equal(engine.python, s.python)
})

test('a Windows without Microsoft’s runtime is told where to get it', { skip }, async () => {
  const { s } = make({ BREAK: 'vc' }); await assert.rejects(s.run(), /aka\.ms/); assert.equal(s.state(), 'new')
})

test('stopping it stops what it started', { skip }, async () => {
  const { s } = make({ SLOW: 'pip' }), t = Date.now(), going = s.run(); setTimeout(() => s.stop(), 700)
  await assert.rejects(going, /^Error: stopped$/); assert.ok(Date.now() - t < 5000); assert.equal(s.state(), 'new'); assert.equal(s.child, null)
})

test('a new engine is swapped in on its own; new packages ask first', { skip }, async () => {
  const { s, kit, calls } = make(); await s.run()
  fs.writeFileSync(path.join(kit, 'utopia_lab-0.1.0-py3-none-any.whl'), 'two'); assert.equal(s.state(), 'refresh')
  const before = calls().length; await s.refresh(); assert.equal(s.state(), 'ready'); assert.equal(calls().length, before + 1)
  fs.writeFileSync(path.join(kit, 'engine-lock.txt'), 'numpy==3'); assert.equal(s.state(), 'update'); await s.run(); assert.equal(s.state(), 'ready')
})

test('too little room is said before anything downloads', { skip }, async () => {
  const { s, calls } = make(); s.free = async () => 1.24e9
  await assert.rejects(s.run(), /6 GB of free space, and this disk has 1\.2/); assert.deepEqual(calls(), [])
})

test('a copy without its kit', () => { const s = new Setup({ dir: '/nowhere', kit: '/nowhere' }); assert.equal(s.state(), 'none') })

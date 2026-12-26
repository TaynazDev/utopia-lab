// SPDX-License-Identifier: GPL-3.0-or-later
// First-run setup: gives the app its own Python, the engine's packages, the engine itself and the AI models, in one
// folder that belongs to the app. Nothing is installed anywhere else on the computer. Plain Node, tested in npm test.
//
// What it needs comes with the installer, in one folder (the kit, made by build/kit.sh):
//   uv or uv.exe      fetches Python and the packages (astral-sh/uv, MIT or Apache-2.0)
//   engine-lock.txt   the exact packages, with checksums: what the engine was tested with
//   utopia_lab-*.whl  the engine
// Every step can be stopped and carries on where it was. ready.json is written last, so half a setup never counts.
const { spawn } = require('child_process')
const crypto = require('crypto')
const fs = require('fs')
const path = require('path')
const { pythonIn, killTree, writeWhole, isFile, clean } = require('./engine')

const PYTHON = '3.13'
const GB = 1e9
const ROOM = 6 * GB            // free disk it asks for: packages, models and a little air
const UNPACKED = 1.3 * GB      // about what the packages take, for the bar
// each part's name on the screen, and its share of the bar
const STEPS = [['Python', 0.03], ['the engine’s tools', 0.35], ['the engine', 0.02], ['the AI models', 0.6]]
const MODELS = { htdemucs: 80, 'bs-roformer-sw': 699, drumsep: 438, yourmt3: 562, rmvpe: 181 } // MB
const hash = (file) => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')

class Setup {
  /** dir: the app's engine folder. kit: the folder that came with the installer. */
  constructor({ dir, kit, env = process.env }) { Object.assign(this, { dir, kit, env, child: null, stopped: false }) }

  get python() { return pythonIn(path.join(this.dir, 'venv')) }
  /** The kit's files, or null if this copy of the app came without one. */
  files() {
    let names = []; try { names = fs.readdirSync(this.kit) } catch { return null }
    const at = (n) => n && path.join(this.kit, n), wheel = at(names.find((n) => /^utopia_lab-.*\.whl$/.test(n)))
    const uv = at(names.find((n) => n === 'uv.exe' || n === 'uv')), lock = at(names.find((n) => n === 'engine-lock.txt'))
    return wheel && uv && lock ? { wheel, uv, lock } : null
  }
  done() { try { return JSON.parse(fs.readFileSync(path.join(this.dir, 'ready.json'), 'utf8')) } catch { return null } }

  /** 'ready'; 'new' (never set up); 'update' (needs other packages); 'refresh' (only the engine changed); 'none' (no kit). */
  state() {
    const done = isFile(this.python) ? this.done() : null, kit = this.files()
    if (!kit) return done ? 'ready' : 'none'
    if (!done) return 'new'
    if (done.lock !== hash(kit.lock)) return 'update'
    return done.wheel === hash(kit.wheel) ? 'ready' : 'refresh'
  }

  environment() {
    const env = { ...this.env, UV_PYTHON_INSTALL_DIR: path.join(this.dir, 'python'), UV_CACHE_DIR: path.join(this.dir, 'cache'), UV_NO_CONFIG: '1', UV_PYTHON_INSTALL_BIN: '0', UV_PYTHON_INSTALL_REGISTRY: '0', NO_COLOR: '1', PYTHONUTF8: '1', PYTHONUNBUFFERED: '1' }
    for (const k of ['PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV', 'CONDA_PREFIX']) delete env[k] // another Python's settings
    return env
  }

  exec(cmd, args, line = () => {}) {
    if (this.stopped) return Promise.reject(new Error('stopped'))
    return new Promise((resolve, reject) => {
      const p = this.child = spawn(cmd, args, { env: this.environment(), stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true, detached: process.platform !== 'win32' })
      const feed = (s) => { let rest = ''; s.setEncoding('utf8').on('data', (d) => { const bits = (rest + d).split(/[\r\n]+/); rest = bits.pop(); bits.forEach(hear) }).on('end', () => hear(rest)) }
      const hear = (s) => { s = clean(s); if (s) { this.log(s); line(s) } }
      this.log('$ ' + path.basename(cmd) + ' ' + args.join(' ')); feed(p.stdout); feed(p.stderr)
      p.on('error', (e) => { this.child = null; this.log(e.message); reject(e) })
      p.on('close', (code) => { this.child = null; if (this.stopped) reject(new Error('stopped')); else if (code) reject(new Error('exit ' + code)); else resolve() })
    })
  }
  log(s) { try { fs.appendFileSync(path.join(this.dir, 'setup.log'), s + '\n') } catch { /* the disk may be what's wrong */ } }
  stop() { this.stopped = true; if (this.child) killTree(this.child) }

  async free() { const s = await fs.promises.statfs(this.dir); return s.bavail * s.bsize }
  installEngine(kit) { return this.exec(kit.uv, ['pip', 'install', '--python', this.python, '--no-deps', '--reinstall', kit.wheel]) }
  mark(kit) { writeWhole(path.join(this.dir, 'ready.json'), JSON.stringify({ lock: hash(kit.lock), wheel: hash(kit.wheel) })) }

  /** The app was updated but its packages weren't: swap in the new engine. A second or so. */
  async refresh() { const kit = this.files(); this.stopped = false; await this.installEngine(kit); this.mark(kit) }

  /** The whole thing. say({ pct, step }) as it goes; throws an Error whose message is ready for the screen. */
  async run(say = () => {}) {
    const kit = this.files(); if (!kit) throw new Error('This copy of the app came without its engine. Download it again.')
    this.stopped = false; fs.mkdirSync(this.dir, { recursive: true }); fs.rmSync(path.join(this.dir, 'setup.log'), { force: true })
    let best = 0
    const at = (i, part) => { best = Math.max(best, STEPS.slice(0, i).reduce((s, x) => s + x[1], 0) + STEPS[i][1] * Math.min(1, Math.max(0, part))); say({ pct: best, step: STEPS[i][0] }) }
    const net = 'The download stopped. Check the internet, then try again: it carries on where it was.'
    const attempt = async (why, fn) => { try { await fn() } catch (e) { this.log('! ' + e.message); throw new Error(this.stopped ? 'stopped' : typeof why === 'function' ? why() : why) } }

    if (!this.done()) { const free = await this.free(); if (free < ROOM) throw new Error(`It needs ${ROOM / GB} GB of free space, and this disk has ${(free / GB).toFixed(1)}. Make some room, then try again.`) }
    at(0, 0)
    await attempt(net, async () => { // a Python that doesn't start (a stopped setup) is made again
      const works = isFile(this.python) && (await this.exec(this.python, ['-c', '']).then(() => true, () => false))
      if (!works) await this.exec(kit.uv, ['venv', '--clear', '--managed-python', '--python', PYTHON, path.join(this.dir, 'venv')])
    })
    at(1, 0)
    await attempt(net, async () => { // uv says little as it goes, so the bar follows the disk filling up
      const before = await this.free(), timer = setInterval(() => this.free().then((now) => at(1, Math.min(0.97, (before - now) / UNPACKED)), () => {}), 1000)
      try { await this.exec(kit.uv, ['pip', 'install', '--python', this.python, '--no-deps', '--only-binary', ':all:', '--require-hashes', '-r', kit.lock]) } finally { clearInterval(timer) }
    })
    at(2, 0)
    let why = 'The engine didn’t go in. Try again. If it keeps happening, setup.log says why.'
    await attempt(() => why, async () => {
      await this.installEngine(kit)
      await this.exec(this.python, ['-c', 'import torch, onnxruntime, soundfile, librosa, utopialab.cli'], (s) => { // PyTorch uses a part of Windows that most PCs have from a game or a DAW, but not all
        if (/Visual C\+\+ Redistributable|msvcp140|vcruntime140/i.test(s)) why = 'Windows is missing a free part from Microsoft. Get it at aka.ms/vc14/vc_redist.x64.exe, open it, then try again here.'
      })
    })
    this.mark(kit)
    try { fs.rmSync(path.join(this.dir, 'cache'), { recursive: true, force: true, maxRetries: 3 }) } catch (e) { this.log('the cache is still there: ' + e.message) } // antivirus can hold a file for a moment: only disk space
    at(3, 0) // from here the engine works: a model that's missing is fetched when a song first needs it
    const total = Object.values(MODELS).reduce((a, b) => a + b), have = {}
    await attempt(net, () => this.exec(this.python, ['-m', 'utopialab.appdata', 'models'], (s) => {
      const m = /^(\S+) (\d+)%$/.exec(s); if (m && MODELS[m[1]]) { have[m[1]] = +m[2] / 100; at(3, Object.entries(have).reduce((a, [k, v]) => a + MODELS[k] * v, 0) / total) }
    }))
    at(3, 1)
  }
}

module.exports = { Setup, STEPS }

// SPDX-License-Identifier: GPL-3.0-or-later
// Runs the real utopia.lab engine, and knows about the songs on disk. Plain Node, no Electron, so it can be
// tested on its own (npm test). The same jobs as the Mac app's Engine.swift and Data.swift.
const { spawn } = require('child_process')
const crypto = require('crypto')
const fs = require('fs')
const path = require('path')

const WIN = process.platform === 'win32'
const AUDIO = ['.mp3', '.wav', '.flac', '.aif', '.aiff', '.ogg', '.m4a']
const CACHE = 'v1' // bump when appdata's output changes shape

/** A venv's Python. */
const pythonIn = (venv) => (WIN ? path.join(venv, 'Scripts', 'python.exe') : path.join(venv, 'bin', 'python'))
const isFile = (p) => { try { return fs.statSync(p).isFile() } catch { return false } }
const isDir = (p) => { try { return fs.statSync(p).isDirectory() } catch { return false } }
const clean = (s) => s.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, '').trim()

class Engine {
  /** home: the user's folder. data: where the app keeps its own files (cache, home music). own: the engine setup.js made. */
  constructor({ home, data, own = path.join(data, 'engine'), enginePath = null, env = process.env }) {
    Object.assign(this, { home, data, own, enginePath, env })
    this.root = path.join(home, 'Music', 'utopia.lab')
  }

  /** ~/Music/… to a real path. */
  expand(p) { return path.resolve(/^~(?=$|[\\/])/.test(p) ? path.join(this.home, p.slice(1)) : p) }

  /** The Python that has the engine: the one in OPTIONS, $UTOPIA_BIN's, the app's own, then a checkout's. */
  get python() {
    const own = [this.enginePath, this.env.UTOPIA_BIN].filter(Boolean).map((p) => this.expand(p))
    const spots = own.flatMap((p) => (isDir(p) ? [pythonIn(p), pythonIn(path.join(p, '.venv'))] : [path.join(path.dirname(p), WIN ? 'python.exe' : 'python')]))
    if (isFile(path.join(this.own, 'ready.json'))) spots.push(pythonIn(path.join(this.own, 'venv'))) // only a finished setup counts
    for (const dir of [path.join(this.home, 'Projects', 'utopia-lab'), path.join(this.home, 'utopia-lab')]) spots.push(pythonIn(path.join(dir, '.venv')))
    return spots.find(isFile) || null
  }

  environment() {
    const bin = this.python ? path.dirname(this.python) : null
    const PATH = [bin, ...(WIN ? [] : ['/opt/homebrew/bin', '/usr/local/bin']), this.env.PATH || this.env.Path || '/usr/bin:/bin'].filter(Boolean).join(path.delimiter)
    const env = { ...this.env, UTOPIA_SOUNDS: 'off', UTOPIA_OPEN: 'off', NO_COLOR: '1', TERM: 'dumb', PYTHONUNBUFFERED: '1', PYTHONUTF8: '1' } // the app plays its own sounds
    for (const k of ['Path', 'PATH', 'PYTHONHOME', 'PYTHONPATH']) delete env[k] // PATH goes back in below; the others are for another Python
    return { ...env, PATH }
  }

  spawn(args) {
    if (!this.python) throw new Error('The engine isn’t set up yet.')
    // its own process group, so stopping it stops everything it started
    return spawn(this.python, args, { env: this.environment(), stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true, detached: !WIN })
  }

  /** Runs `utopia <args>`, handing over each line it prints. Returns { done: Promise<code>, stop() }. */
  run(args, line = () => {}) {
    const p = this.spawn(['-m', 'utopialab', ...args])
    let ended = false
    const feed = (stream) => {
      let rest = ''; stream.setEncoding('utf8')
      stream.on('data', (s) => { const bits = (rest + s).split(/[\r\n]/); rest = bits.pop(); for (const b of bits) if (clean(b)) line(clean(b)) })
      stream.on('end', () => { if (clean(rest)) line(clean(rest)) })
    }
    feed(p.stdout); feed(p.stderr)
    const done = new Promise((resolve) => {
      p.on('error', (e) => { ended = true; line(e.message); resolve(-1) })
      p.on('close', (code) => { ended = true; resolve(code ?? -1) })
    })
    return { done, stop: () => { if (!ended) killTree(p) } }
  }

  /** JSON from `python -m utopialab.appdata …`. */
  appdata(args) {
    return new Promise((resolve, reject) => {
      const p = this.spawn(['-m', 'utopialab.appdata', ...args]); let out = '', err = ''
      p.stdout.setEncoding('utf8').on('data', (s) => { out += s }); p.stderr.setEncoding('utf8').on('data', (s) => { err += s })
      p.on('error', reject)
      p.on('close', (code) => {
        if (code) return reject(new Error(err.trim().split('\n').pop() || 'the engine failed'))
        try { resolve(out.trim() ? JSON.parse(out) : null) } catch (e) { reject(e) }
      })
    })
  }

  // ---- songs on disk
  read(folder) {
    try {
      const file = path.join(folder, 'report.json'), r = JSON.parse(fs.readFileSync(file, 'utf8'))
      return {
        title: path.basename(folder), folder, made: fs.statSync(file).mtimeMs, bpm: r.tempo?.bpm ?? null, key: r.key?.name ?? null, lufs: r.mix?.lufs ?? null, length: r.source?.duration ?? null,
        reaper: fs.readdirSync(folder).find((f) => /\.rpp$/i.test(f)) || null, fl: isDir(path.join(folder, 'FL Studio')) ? 'FL Studio' : null,
      }
    } catch { return null } // no report, or half written: not a tape (yet)
  }

  /** Every analysed song one level down in these folders, oldest first (the order tapes pile up in). */
  scan(roots) {
    const out = new Map()
    for (const root of roots) {
      let kids = []; try { kids = fs.readdirSync(root, { withFileTypes: true }) } catch { /* not made yet */ }
      for (const k of kids) { const f = path.join(root, k.name); if ((k.isDirectory() || k.isSymbolicLink()) && !out.has(f)) { const s = this.read(f); if (s) out.set(f, s) } }
    }
    return [...out.values()].sort((a, b) => a.made - b.made)
  }

  cacheName(folder) { return path.basename(folder).replace(/[^\p{L}\p{N} _.-]/gu, '_').slice(0, 60) + '-' + crypto.createHash('sha1').update(folder).digest('hex').slice(0, 10) }
  cacheDir() { const d = path.join(this.data, 'cache'); fs.mkdirSync(d, { recursive: true }); return d }

  /** One song's full results, kept until its report changes (or a rebuild adds to it). */
  async song(folder) {
    const s = this.read(folder); if (!s) throw new Error('This tape’s results are gone.')
    const file = path.join(this.cacheDir(), this.cacheName(folder) + '.json')
    const stamp = [CACHE, s.made, mtime(path.join(folder, 'recipe.md')), s.reaper, s.fl].join('|')
    try { const c = JSON.parse(fs.readFileSync(file, 'utf8')); if (c.stamp === stamp) return c.data } catch { /* not cached */ }
    const data = await this.appdata(['song', folder])
    writeWhole(file, JSON.stringify({ stamp, data }))
    return data
  }

  forget(folder) { for (const x of ['.json', '.wav']) fs.rmSync(path.join(this.cacheDir(), this.cacheName(folder) + x), { force: true }) }

  /** The whole song as one file: its stems added back up, so it lines up exactly with the notes. */
  async full(folder) {
    const stems = ['drums', 'bass', 'other', 'vocals'].map((n) => path.join(folder, 'stems', n + '.wav')).filter(isFile)
    if (!stems.length) { const src = this.sources()[folder]; return src && isFile(src) ? src : null }
    const file = path.join(this.cacheDir(), this.cacheName(folder) + '.wav')
    if (isFile(file) && mtime(file) >= Math.max(...stems.map(mtime))) return file
    this.mixing ||= new Map()
    if (!this.mixing.has(file)) this.mixing.set(file, mixWavs(stems, file).finally(() => this.mixing.delete(file)))
    await this.mixing.get(file); return file
  }

  /** Where each song's own audio file was, for songs analysed without stems. */
  sources() { try { return JSON.parse(fs.readFileSync(path.join(this.data, 'sources.json'), 'utf8')) } catch { return {} } }
  remember(folder, track) { fs.mkdirSync(this.data, { recursive: true }); writeWhole(path.join(this.data, 'sources.json'), JSON.stringify({ ...this.sources(), [folder]: track })) }

  /** The folder a track's results go in: its name, made safe for any disk. */
  resultsFolder(track, saveDir) {
    let name = path.basename(track, path.extname(track)).replace(/[^\p{L}\p{M}\p{N} _.-]/gu, '_').trim().replace(/[. ]+$/, '')
    if (/^(con|prn|aux|nul|com\d|lpt\d)$/i.test(name)) name += '_' // names Windows keeps for itself
    return path.join(this.expand(saveDir), name || 'track')
  }

  /** The home screen's music and the CLI's little sounds, made once by the engine. */
  async homeSounds() {
    const dir = path.join(this.data, 'audio', 'home')
    if (!isFile(path.join(dir, 'home.json'))) await this.appdata(['home', dir])
    return true
  }
}

const mtime = (p) => { try { return fs.statSync(p).mtimeMs } catch { return 0 } }
/** Writes beside the file, then swaps it in, so a crash never leaves half a file. */
function writeWhole(file, data) { const tmp = file + '.' + process.pid + '.tmp'; fs.writeFileSync(tmp, data); fs.renameSync(tmp, file) }

function killTree(p) {
  if (WIN) spawn('taskkill', ['/pid', String(p.pid), '/T', '/F'], { windowsHide: true })
  else try { process.kill(-p.pid, 'SIGTERM') } catch { p.kill() }
}

/** A WAV's format and where its samples are. 16, 24 and 32-bit whole numbers, and 32-bit floats. */
function readWav(buf) {
  if (buf.toString('latin1', 0, 4) !== 'RIFF' || buf.toString('latin1', 8, 12) !== 'WAVE') throw new Error('not a WAV file')
  let at = 12, fmt = null
  while (at + 8 <= buf.length) {
    const id = buf.toString('latin1', at, at + 4), size = buf.readUInt32LE(at + 4), body = at + 8
    if (id === 'fmt ') { let kind = buf.readUInt16LE(body); if (kind === 0xfffe) kind = buf.readUInt16LE(body + 24); fmt = { kind, channels: buf.readUInt16LE(body + 2), rate: buf.readUInt32LE(body + 4), bits: buf.readUInt16LE(body + 14) } }
    if (id === 'data' && fmt) {
      const bytes = fmt.bits / 8, frames = Math.floor(Math.min(size, buf.length - body) / bytes / fmt.channels)
      const get = fmt.kind === 3 && fmt.bits === 32 ? (i) => buf.readFloatLE(body + i * 4)
        : fmt.kind === 1 && fmt.bits === 16 ? (i) => buf.readInt16LE(body + i * 2) / 32768
          : fmt.kind === 1 && fmt.bits === 24 ? (i) => buf.readIntLE(body + i * 3, 3) / 8388608
            : fmt.kind === 1 && fmt.bits === 32 ? (i) => buf.readInt32LE(body + i * 4) / 2147483648 : null
      if (!get) throw new Error(`a WAV of a kind that isn’t read here (${fmt.kind}, ${fmt.bits}-bit)`)
      return { ...fmt, frames, get }
    }
    at = body + size + (size % 2)
  }
  throw new Error('a WAV with no sound in it')
}

/** 16-bit stereo WAV bytes from two channels of floats. */
function wavBytes(left, right, rate) {
  const n = left.length, out = Buffer.alloc(44 + n * 4)
  out.write('RIFF', 0); out.writeUInt32LE(36 + n * 4, 4); out.write('WAVEfmt ', 8); out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(2, 22)
  out.writeUInt32LE(rate, 24); out.writeUInt32LE(rate * 4, 28); out.writeUInt16LE(4, 32); out.writeUInt16LE(16, 34); out.write('data', 36); out.writeUInt32LE(n * 4, 40)
  const q = (v) => Math.max(-32768, Math.min(32767, Math.round(v * 32767)))
  for (let i = 0; i < n; i++) { out.writeInt16LE(q(left[i]), 44 + i * 4); out.writeInt16LE(q(right[i]), 46 + i * 4) }
  return out
}

/** Adds WAV files together into one. If the sum is too loud for 16-bit, the whole thing comes down a touch. */
async function mixWavs(files, to) {
  let L = null, R = null, rate = 0
  for (const f of files) {
    const w = readWav(await fs.promises.readFile(f)); rate ||= w.rate
    if (w.rate !== rate) throw new Error('stems at different sample rates')
    if (!L || w.frames > L.length) { const grow = (a) => { const b = new Float32Array(w.frames); if (a) b.set(a); return b }; L = grow(L); R = grow(R) }
    const c = w.channels, second = c > 1 ? 1 : 0
    for (let i = 0; i < w.frames; i++) { L[i] += w.get(i * c); R[i] += w.get(i * c + second) }
    await new Promise(setImmediate) // let the window breathe between stems
  }
  let peak = 0; for (let i = 0; i < L.length; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]))
  if (peak > 1) for (let i = 0; i < L.length; i++) { L[i] /= peak; R[i] /= peak }
  writeWhole(to, wavBytes(L, R, rate))
}

module.exports = { Engine, AUDIO, readWav, wavBytes, mixWavs, writeWhole, isFile, isDir, pythonIn, killTree, clean }

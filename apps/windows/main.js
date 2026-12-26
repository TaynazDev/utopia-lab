// SPDX-License-Identifier: GPL-3.0-or-later
// utopia.lab for Windows (and anywhere Electron runs): the three.js device in its own window, on the real engine.
//
// The page is served from utopia://app/, one fixed address, so its saved options are kept between runs:
//   /…                the device's own files (device/)
//   /audio/…          sounds the engine made for the app (home music), from the app's data folder
//   /@file/<path>     a song's stem, or a track you picked: only files the app has been shown
//   /@full/<folder>   a whole song, its stems added back up
// Audio needs byte ranges to start partway through, so every one of them answers those.
const { app, BrowserWindow, Notification, clipboard, dialog, ipcMain, powerSaveBlocker, protocol, shell } = require('electron')
const fs = require('fs')
const path = require('path')
const { Readable } = require('stream')
const { Engine, AUDIO, writeWhole, isFile } = require('./engine')
const { Setup } = require('./setup')

const ORIGIN = 'utopia://app'
const DEVICE = path.join(__dirname, 'device')
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.flac': 'audio/flac', '.ogg': 'audio/ogg', '.aif': 'audio/aiff', '.aiff': 'audio/aiff',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.glb': 'model/gltf-binary',
}
// the page only ever needs its own files: nothing from the internet, no other scripts
const POLICY = "default-src 'self' blob: data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; object-src 'none'; base-uri 'none'"

if (process.env.UTOPIA_DATA) app.setPath('userData', path.resolve(process.env.UTOPIA_DATA)) // tests keep their own options and cache
const alone = app.requestSingleInstanceLock()
if (!alone) app.quit()
protocol.registerSchemesAsPrivileged([{ scheme: 'utopia', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } }])

if (process.env.UTOPIA_TEST) { shell.showItemInFolder = () => {}; shell.openPath = async () => ''; shell.openExternal = async () => {} } // a test never opens a folder, an app or the browser

let win = null, engine = null, setup = null
let roots = new Set()          // folders whose songs the app may read
const shown = new Set()        // single files it may read: tracks you picked or dropped
const busy = { job: null, run: null, setup: null }

// ---------------------------------------------------------------- serving files
const inside = (dir, file) => { const r = path.relative(dir, file); return r === '' || (!r.startsWith('..' + path.sep) && r !== '..' && !path.isAbsolute(r)) }
const isSong = (folder) => [...roots].some((r) => path.dirname(path.resolve(folder)) === r)
const mayRead = (file) => shown.has(file) || [...roots].some((r) => inside(r, file) && path.dirname(file) !== r)

async function fileFor(url) {
  const p = new URL(url).pathname
  if (p.startsWith('/@file/')) { const f = path.resolve(decodeURIComponent(p.slice(7))); return mayRead(f) ? f : null }
  if (p.startsWith('/@full/')) { const f = path.resolve(decodeURIComponent(p.slice(7))); return isSong(f) ? engine.full(f) : null }
  const rel = decodeURIComponent(p).replace(/^\/+/, '') || 'index.html'
  const base = rel.startsWith('audio/') ? app.getPath('userData') : DEVICE, file = path.resolve(base, rel)
  return inside(rel.startsWith('audio/') ? path.join(base, 'audio') : base, file) ? file : null
}

async function answer(req) {
  let file = null, st = null
  try { file = await fileFor(req.url); st = file && (await fs.promises.stat(file)) } catch (e) { if (e.code !== 'ENOENT') console.error(req.url, e.message) }
  if (!st || !st.isFile()) return new Response('not found', { status: 404 })
  const ext = path.extname(file).toLowerCase()
  const head = { 'Content-Type': TYPES[ext] || 'application/octet-stream', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-cache', ...(ext === '.html' ? { 'Content-Security-Policy': POLICY } : {}) }
  const body = (opts) => Readable.toWeb(fs.createReadStream(file, opts))
  const range = /^bytes=(\d*)-(\d*)$/.exec((req.headers.get('range') || '').trim())
  if (!range || (!range[1] && !range[2])) return new Response(body(), { status: 200, headers: { ...head, 'Content-Length': String(st.size) } })
  const [, a, b] = range
  const start = a ? +a : Math.max(0, st.size - +b), end = a && b ? Math.min(+b, st.size - 1) : st.size - 1 // bytes=-N: the last N bytes
  if (start > end || start >= st.size) return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${st.size}` } })
  return new Response(body({ start, end }), { status: 206, headers: { ...head, 'Content-Range': `bytes ${start}-${end}/${st.size}`, 'Content-Length': String(end - start + 1) } })
}

// ---------------------------------------------------------------- what the page can ask for
const send = (event) => { if (win && !win.isDestroyed()) win.webContents.send('utopia:event', event) }
const song = (folder) => { const f = path.resolve(String(folder)); if (!isSong(f)) throw new Error('That isn’t one of your tapes.'); return f }
const COMMANDS = new Set(['reaper', 'fl', 'sample', 'claude', 'skill', 'example', 'accent'])
const safeName = (s) => String(s).replace(/[^\p{L}\p{M}\p{N} _.,()+-]/gu, '_').replace(/^\.+/, '').slice(0, 120) || 'untitled'

/** Keeps the computer from falling asleep over a long job (the screen may still turn off). Call what it returns when done. */
function stayAwake() { const id = powerSaveBlocker.start('prevent-app-suspension'); return () => powerSaveBlocker.stop(id) }
function start(slot, args) { // one analysis and one other command at a time
  if (busy[slot]) throw new Error('Something is still running.')
  const r = engine.run(args, (line) => send({ kind: slot, line })), awake = stayAwake(); busy[slot] = r
  return r.done.then((code) => { busy[slot] = null; awake(); return code })
}
function setRoots(saveDir) { roots = new Set([engine.root, engine.expand(saveDir || engine.root)].map((p) => path.resolve(p))); return [...roots] }

// the self-test's tapes go to its own folder, not your Trash
const throwAway = (f) => (process.env.UTOPIA_TEST ? fs.promises.rename(f, path.join(app.getPath('userData'), 'thrown ' + path.basename(f))) : shell.trashItem(f))

/** What a finished command made: opened if you asked for that, or shown in its folder, ready to drag. */
async function showResult(cmd, folder, open) {
  if (cmd === 'reaper' && open) { const e = await shell.openPath(path.join(folder, engine.read(folder)?.reaper || '')); if (e) send({ kind: 'run', line: 'Nothing here opens it. Is REAPER installed? The project is in the song’s folder.' }) }
  if (cmd === 'fl' && open) await shell.openPath(path.join(folder, 'FL Studio'))
  if (cmd === 'claude') { const md = fs.readdirSync(folder).find((n) => /breakdown.*\.md$/i.test(n)); if (md) shell.showItemInFolder(path.join(folder, md)) }
  if (cmd === 'skill') shell.showItemInFolder(path.join(engine.root, 'utopia-lab-skill.zip'))
}

const api = {
  /** setup: null when the engine is ready, else 'new' or 'update' (it can be set up here), or 'none' (it can't). */
  info: async () => {
    const own = () => !engine.python || engine.python === setup.python
    if (own() && setup.state() === 'refresh') await setup.refresh().catch((e) => console.error('the new engine didn’t go in:', e.message)) // the old one still works
    const state = own() ? setup.state() : 'ready', needs = ['new', 'update', 'none'].includes(state) ? state : null
    return { platform: process.platform, ready: !needs, setup: needs, version: app.getVersion(), testing: !!process.env.UTOPIA_TEST }
  },
  /** Sets the engine up. { kind: 'setup', pct, step } events as it goes; the answer is { ok, ready, why }. */
  setup: async () => {
    if (busy.setup) throw new Error('It’s already being set up.')
    let why = ''; const done = setup.run((s) => send({ kind: 'setup', ...s })).catch((e) => { why = e.message })
    const awake = stayAwake(); busy.setup = { stop: () => setup.stop(), done }; await done; busy.setup = null; awake()
    return { ok: !why, ready: setup.state() === 'ready', why }
  },
  scan: (saveDir) => engine.scan(setRoots(saveDir)),
  song: (folder) => engine.song(song(folder)),
  library: () => engine.appdata(['library']),
  homeSounds: () => engine.homeSounds(),
  /** A track you picked or dropped: the app may play it from now on. Null if it isn't one it can read. */
  track: (file) => { const f = path.resolve(String(file)); if (!isFile(f) || !AUDIO.includes(path.extname(f).toLowerCase())) return null; shown.add(f); return { path: f, name: path.basename(f, path.extname(f)) } },
  pickTrack: async () => {
    const r = await dialog.showOpenDialog(win, { title: 'Pick a track to take apart', properties: ['openFile'], filters: [{ name: 'Audio', extensions: AUDIO.map((x) => x.slice(1)) }] })
    return r.canceled ? null : api.track(r.filePaths[0])
  },
  pickFolder: async () => { const r = await dialog.showOpenDialog(win, { title: 'Pick a folder for your songs', properties: ['openDirectory', 'createDirectory'] }); return r.canceled ? null : r.filePaths[0] },
  resultsFolder: (track, saveDir) => engine.resultsFolder(String(track), saveDir || engine.root),
  /** Reads a track. Its lines arrive as events; the answer is { ok, folder }. */
  analyze: async (track, saveDir, flags) => {
    const f = path.resolve(String(track)); if (!shown.has(f)) throw new Error('Pick the track again.')
    const out = engine.resultsFolder(f, saveDir || engine.root)
    const code = await start('job', ['analyze', f, '--out', out, ...flags.map(String)])
    if (code === 0) engine.remember(out, f)
    return { ok: code === 0, folder: out }
  },
  /** One of the other commands, on a tape when it needs one. */
  run: async (cmd, folder, flags = []) => {
    if (!COMMANDS.has(cmd)) throw new Error('unknown command ' + cmd)
    const f = folder && song(folder), track = f && engine.sources()[f]
    const on = f ? [track && isFile(track) ? track : path.basename(f), '--out', f] : [] // with its own track at hand, a REAPER project gets the real song on top
    const code = await start('run', [cmd, ...on, ...flags.map(String).filter((x) => x !== '--open')])
    if (code === 0 && !process.env.UTOPIA_TEST) await showResult(cmd, f, flags.includes('--open'))
    return code
  },
  stop: async (slot) => { const r = busy[slot]; if (r) { r.stop(); await r.done } return true },
  makeExample: async () => {
    fs.mkdirSync(engine.root, { recursive: true }); const f = path.join(engine.root, 'example_track.wav')
    return (await start('run', ['example', f])) === 0 ? api.track(f) : null
  },
  trash: async (folder) => { const f = song(folder); await throwAway(f); engine.forget(f); return true },
  reveal: (folder, file = '') => { const f = path.resolve(song(folder), String(file)); if (inside(song(folder), f) && fs.existsSync(f)) shell.showItemInFolder(f); return fs.existsSync(f) },
  open: async (folder, file) => { const f = path.resolve(song(folder), String(file)); return inside(song(folder), f) ? shell.openPath(f) : 'no' },
  openTutorials: () => { const d = path.join(engine.root, 'tutorials'); fs.mkdirSync(d, { recursive: true }); return shell.openPath(d) },
  /** Saves a mix the page made (WAV bytes) next to the song's stems. */
  saveWav: async (folder, name, bytes) => {
    const dir = path.join(song(folder), 'stems'); fs.mkdirSync(dir, { recursive: true })
    const file = path.join(dir, safeName(name) + '.wav'); writeWhole(file, Buffer.from(bytes)); return file
  },
  notify: (title, body) => { if (Notification.isSupported() && win && !win.isFocused()) { const n = new Notification({ title, body, silent: false }); n.on('click', () => { win.show(); win.focus() }); n.show() } return true },
  copy: (text) => { clipboard.writeText(String(text)); return true },
}

function listen() {
  ipcMain.handle('utopia', async (e, name, args) => {
    if (!e.senderFrame || !e.senderFrame.url.startsWith(ORIGIN + '/') || !Object.hasOwn(api, name)) throw new Error('not allowed')
    try { return { value: await api[name](...args) } } catch (err) { return { error: err.message || String(err) } }
  })
}

// ---------------------------------------------------------------- the window
function open() {
  win = new BrowserWindow({
    width: 1440, height: 940, minWidth: 900, minHeight: 600,
    backgroundColor: '#141317', title: 'utopia.lab', autoHideMenuBar: true, show: false,
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: true, nodeIntegration: false, autoplayPolicy: 'no-user-gesture-required', backgroundThrottling: !process.env.UTOPIA_TEST },
  })
  win.once('ready-to-show', () => (process.env.UTOPIA_TEST ? win.showInactive() : win.show()))
  win.webContents.setWindowOpenHandler(({ url }) => { if (/^https:/.test(url)) shell.openExternal(url); return { action: 'deny' } }) // links open in the browser
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith(ORIGIN + '/')) e.preventDefault() })
  win.webContents.session.setPermissionRequestHandler((_, _what, ok) => ok(false)) // no camera, no microphone, nothing
  win.on('closed', () => { win = null })
  win.loadURL(ORIGIN + '/index.html')
}

if (alone) app.whenReady().then(() => {
  const data = app.getPath('userData'), local = process.platform === 'win32' && !process.env.UTOPIA_DATA && process.env.LOCALAPPDATA // gigabytes don't belong in the folder Windows copies between computers
  const own = local ? path.join(local, 'utopia.lab', 'engine') : path.join(data, 'engine')
  engine = new Engine({ home: process.env.UTOPIA_HOME || app.getPath('home'), data, own })
  setup = new Setup({ dir: own, kit: process.env.UTOPIA_KIT || (app.isPackaged ? path.join(process.resourcesPath, 'kit') : path.join(__dirname, 'kit')) })
  setRoots()
  protocol.handle('utopia', answer)
  listen(); open()
  if (process.env.UTOPIA_TEST) require('./test/selftest').run({ win, app, engine })
  app.on('activate', () => { if (!win) open() })
})
app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus() } })
app.on('window-all-closed', () => app.quit())
app.on('will-quit', () => { for (const r of Object.values(busy)) r?.stop() }) // a half-read song never keeps running behind your back

// utopia.lab for Windows (and anywhere Electron runs): the three.js device in its own window.
// The device's files are served under utopia://app/, one fixed address, so its saved options
// (finish, light colour, glow...) are kept between runs. Audio needs byte ranges to start a song
// partway (NOTES plays from any bar), so the server answers those too.
const { app, BrowserWindow, protocol, shell } = require('electron')
const fs = require('fs')
const path = require('path')
const { Readable } = require('stream')

const ROOT = path.join(__dirname, 'device')
const TYPES = {
  '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.flac': 'audio/flac', '.ogg': 'audio/ogg',
  '.mid': 'audio/midi', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2', '.glb': 'model/gltf-binary', '.vital': 'application/json',
}

protocol.registerSchemesAsPrivileged([
  { scheme: 'utopia', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } },
])

/** A file under ROOT, or null if the address points anywhere else. */
function fileFor(url) {
  const rel = decodeURIComponent(new URL(url).pathname).replace(/^\/+/, '') || 'index.html'
  const file = path.resolve(ROOT, rel)
  return file === ROOT || file.startsWith(ROOT + path.sep) ? file : null
}

async function answer(req) {
  const file = fileFor(req.url)
  let st
  try { st = file && (await fs.promises.stat(file)) } catch { st = null }
  if (!st || !st.isFile()) return new Response('not found', { status: 404 })
  const type = TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream'
  const head = { 'Content-Type': type, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-cache' }
  const range = /^bytes=(\d*)-(\d*)$/.exec((req.headers.get('range') || '').trim())
  if (!range) {
    return new Response(Readable.toWeb(fs.createReadStream(file)), { status: 200, headers: { ...head, 'Content-Length': String(st.size) } })
  }
  let [, a, b] = range, start, end
  if (a) { start = +a; end = b ? Math.min(+b, st.size - 1) : st.size - 1 }
  else { start = Math.max(0, st.size - +(b || 0)); end = st.size - 1 }   // bytes=-N: the last N bytes
  if (start > end || start >= st.size) return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${st.size}` } })
  return new Response(Readable.toWeb(fs.createReadStream(file, { start, end })), {
    status: 206, headers: { ...head, 'Content-Range': `bytes ${start}-${end}/${st.size}`, 'Content-Length': String(end - start + 1) },
  })
}

function open() {
  const win = new BrowserWindow({
    width: 1440, height: 940, minWidth: 900, minHeight: 600,
    backgroundColor: '#141317', title: 'utopia.lab', autoHideMenuBar: true, show: false,
    webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false },
  })
  win.once('ready-to-show', () => win.show())
  win.webContents.setWindowOpenHandler(({ url }) => {   // links open in the browser, never a second app window
    if (/^https?:/.test(url)) shell.openExternal(url)
    return { action: 'deny' }
  })
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('utopia://')) { e.preventDefault(); if (/^https?:/.test(url)) shell.openExternal(url) } })
  win.loadURL('utopia://app/index.html')
}

app.whenReady().then(() => {
  protocol.handle('utopia', answer)
  open()
  app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) open() })
})
app.on('window-all-closed', () => app.quit())

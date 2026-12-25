// Draws build/icon.svg into icon.png (and icon.icns on a Mac): npx electron build/icon.js
const { app, BrowserWindow } = require('electron'), fs = require('fs'), path = require('path'), { execFileSync } = require('child_process')
app.whenReady().then(async () => {
  const win = new BrowserWindow({ show: false, webPreferences: { offscreen: true } }), svg = fs.readFileSync(path.join(__dirname, 'icon.svg')).toString('base64')
  await win.loadURL('data:text/html,<p>')
  const draw = async (n) => Buffer.from(await win.webContents.executeJavaScript(`new Promise((ok) => { const i = new Image(); i.onload = () => { const c = document.createElement('canvas'); c.width = c.height = ${n}; c.getContext('2d').drawImage(i, 0, 0, ${n}, ${n}); ok(c.toDataURL('image/png').split(',')[1]) }; i.src = 'data:image/svg+xml;base64,${svg}' })`), 'base64')
  fs.writeFileSync(path.join(__dirname, 'icon.png'), await draw(1024))
  if (process.platform === 'darwin') {
    const set = path.join(app.getPath('temp'), 'utopia.iconset'); fs.rmSync(set, { recursive: true, force: true }); fs.mkdirSync(set)
    for (const n of [16, 32, 128, 256, 512]) { fs.writeFileSync(path.join(set, `icon_${n}x${n}.png`), await draw(n)); fs.writeFileSync(path.join(set, `icon_${n}x${n}@2x.png`), await draw(n * 2)) }
    execFileSync('iconutil', ['-c', 'icns', set, '-o', path.join(__dirname, 'icon.icns')]); fs.rmSync(set, { recursive: true })
  }
  app.quit()
})

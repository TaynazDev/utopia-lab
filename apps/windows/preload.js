// SPDX-License-Identifier: GPL-3.0-or-later
// The only door between the page and the computer: window.utopia. main.js decides what each call may do.
const { contextBridge, ipcRenderer, webUtils } = require('electron')

const ask = async (name, ...args) => { const r = await ipcRenderer.invoke('utopia', name, args); if (r.error) throw new Error(r.error); return r.value }
const names = ['info', 'setup', 'scan', 'song', 'library', 'homeSounds', 'track', 'pickTrack', 'pickFolder', 'resultsFolder', 'analyze', 'run', 'stop', 'makeExample', 'trash', 'reveal', 'open', 'openTutorials', 'saveWav', 'notify', 'copy']
contextBridge.exposeInMainWorld('utopia', {
  ...Object.fromEntries(names.map((n) => [n, (...args) => ask(n, ...args)])),
  /** A dropped file's place on disk. */
  pathOf: (file) => webUtils.getPathForFile(file),
  /** Lines from the engine as it works: { kind: 'job' | 'run', line }, or { kind: 'setup', pct, step }. */
  on: (fn) => { ipcRenderer.on('utopia:event', (_, e) => fn(e)) },
})

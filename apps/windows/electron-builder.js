// SPDX-License-Identifier: GPL-3.0-or-later
// The Windows installer, built on a Mac or a PC: npm run installer
const path = require('path'), fs = require('fs'), asar = require('@electron/asar')
const testing = process.env.UTOPIA_PACK_TEST // a Mac build of the packaged app that can run the self-test
const MUSIC = /\.(wav|mp3|m4a|flac|ogg|aiff?|mid|notes\.json)$/i

module.exports = {
  appId: 'io.github.taynazdev.utopialab', productName: 'utopia.lab', copyright: 'GPL-3.0-or-later',
  directories: { output: 'dist', buildResources: 'build' },
  files: ['main.js', 'preload.js', 'engine.js', 'setup.js', 'device/**', '!device/audio', '!device/audio/**', '!device/notes', '!device/notes/**', '!device/tools', '!device/tools/**', '!**/*.md', ...(testing ? ['test/selftest.js'] : [])],
  extraResources: [{ from: testing ? 'kit-mac' : 'kit', to: 'kit' }, { from: '../../LICENSE', to: 'LICENSE' }, { from: 'build/uv-LICENSE-MIT', to: 'uv-LICENSE-MIT' }],
  electronLanguages: ['en', 'en-US'],
  electronFuses: { runAsNode: false, enableNodeOptionsEnvironmentVariable: false, enableNodeCliInspectArguments: false, onlyLoadAppFromAsar: true },
  win: { target: [{ target: 'nsis', arch: ['x64'] }], icon: 'build/icon.png' },
  nsis: { oneClick: true, perMachine: false, artifactName: 'utopia.lab Setup ${version}.${ext}', shortcutName: 'utopia.lab', include: 'build/uninstall.nsh', deleteAppDataOnUninstall: false },
  mac: { target: 'dir', identity: '-', icon: 'build/icon.icns' },
  toolsets: { nsis: '1.2.1' }, // NSIS 3.12: the old default (3.0.4) is an Intel program that stopped starting on this Mac
  publish: null,
  // songs sit in device/audio on the computer this is made on: none may ever ship
  afterPack: ({ appOutDir, packager }) => {
    const res = packager.getResourcesDir(appOutDir), inside = asar.listPackage(path.join(res, 'app.asar'), {}), beside = fs.readdirSync(res, { recursive: true }).map(String)
    const music = [...inside, ...beside].filter((f) => MUSIC.test(f)); if (music.length) throw new Error('There is music in the installer: ' + music.slice(0, 5).join(', '))
    for (const need of ['main.js', 'setup.js', 'device/index.html', 'device/models/tape.glb', 'device/vendor']) if (!inside.some((f) => f.replace(/\\/g, '/') === '/' + need)) throw new Error('Missing from the installer: ' + need)
    for (const need of ['engine-lock.txt', testing ? 'uv' : 'uv.exe']) if (!beside.includes(path.join('kit', need))) throw new Error('Missing from the kit: ' + need + ' (sh build/kit.sh)')
  },
}

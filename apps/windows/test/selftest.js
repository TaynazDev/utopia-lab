// SPDX-License-Identifier: GPL-3.0-or-later
// Drives the real app and checks what it does: npm run selftest. It runs on copies in its own folder (UTOPIA_HOME),
// never on your library. Pictures of every screen go in UTOPIA_TEST.
const fs = require('fs'), path = require('path')
const { readWav } = require('../engine')

exports.run = async ({ win, app, engine }) => {
  const out = path.resolve(process.env.UTOPIA_TEST), only = process.env.UTOPIA_ONLY; fs.mkdirSync(out, { recursive: true })
  let failed = 0; const errors = []
  const check = (what, ok, detail = '') => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${what}${detail !== '' ? '  (' + detail + ')' : ''}`) }
  const wait = (ms) => new Promise((r) => setTimeout(r, ms))
  const js = (code) => win.webContents.executeJavaScript(`(async () => { const { S, tapes, press, refresh, slotted, player, views } = window.device; ${code} })()`, true)
  const until = async (what, code, secs = 10) => { const t = Date.now(); while (Date.now() - t < secs * 1000) { if (await js(`return !!(${code})`)) return true; await wait(100) } check(what, false, 'waited ' + secs + ' s'); return false }
  const shot = async (name) => { const img = await win.webContents.capturePage(); fs.writeFileSync(path.join(out, name + '.png'), (process.env.UTOPIA_BIG ? img : img.resize({ width: 1400 })).toPNG()) }
  /** How much of the right half of the window is pure white: where the meters are. */
  const blown = async () => { const img = (await win.webContents.capturePage()).resize({ width: 700 }), { width, height } = img.getSize(), px = img.toBitmap(); let n = 0; for (let y = 0; y < height; y++) for (let x = width >> 1; x < width; x++) { const i = (y * width + x) * 4; if (px[i] > 250 && px[i + 1] > 250 && px[i + 2] > 250) n++ } return n / (width * height / 2) }
  const part = async (name, fn) => { if (only && !only.split(',').includes(name)) return; try { await fn() } catch (e) { check(name, false, e.message) } }
  const menu = (item) => js(`while (S.view !== 'home') press('back'); const m = ['library','overview','learn','rebuilds','notes','stems','mix','sounds','recipe','sample','guide','tutorials','genres','example','skill','options']; S.cursor = m.indexOf('${item}'); press('ok')`)
  win.webContents.setAudioMuted(true) // it plays everything, silently: people may be asleep
  win.webContents.on('console-message', (e) => { if (e.level === 'error' || e.level === 'warning') errors.push(e.message) })
  win.webContents.on('render-process-gone', (_, d) => { console.log('FAIL the page crashed', d.reason); app.exit(1) })
  try {
    const t0 = Date.now(); for (;;) { if (await win.webContents.executeJavaScript('!!window.device')) break; if (Date.now() - t0 > 20000) throw new Error('the device never started: ' + errors.join(' | ')); await wait(100) }
    await js(`window.device.quiet(); player.volume = 0.05`)
    if (process.env.UTOPIA_KIT) { // no engine at all yet: the whole first start, for real (it downloads the packages)
      check('it asks to set up', await js(`return S.view === 'setup' && !S.ready`)); await shot('setup ask')
      await js(`press('back'); press('reaper')`); await js(`press('ok')`); await wait(200); const tape = await js(`await window.device.sync(); return tapes.length`); check('your tapes are there already', tape > 0)
      await js(`while (S.view !== 'home') press('back')`); await menu('skill'); await wait(200); await js(`press('ok')`); await wait(200); check('anything that needs the engine asks for the setup', await js(`return S.view === 'setup'`))
      await js(`window.device.S.setup && press('ok')`); await until('it starts', `S.setup?.running && S.setup.pct > 0.03`, 60); await wait(1500); await shot('setup running')
      await js(`press('ok')`); await until('OK stops it', `S.setup && !S.setup.running`, 10); await wait(300); await shot('setup stopped'); check('and it says so', /You stopped it/.test(await js('return S.setup.why')))
      await js(`press('ok')`); const t = Date.now(); let last = 0, back = false; while (await js('return !!S.setup?.running') && Date.now() - t < 1200000) { const p = await js('return S.setup?.pct ?? 1'); if (p < last) back = true; last = p; await wait(250) }
      check('it finishes', await js('return !S.setup && S.ready'), Math.round((Date.now() - t) / 1000) + ' s ' + (await js('return S.setup?.why || ""'))); check('its bar never goes backwards', !back)
      check('the app uses its own engine', engine.python === path.join(engine.own, 'venv', 'bin', 'python'), engine.python)
    }
    const songs = await js('return tapes.map((t) => t.song.title)'); check('your songs are tapes', songs.length > 0, songs.join(', '))
    const title = process.env.UTOPIA_SONG || songs[0]
    await js(`window.device.loadTape(tapes.find((t) => t.song.title === ${JSON.stringify(title)})); refresh()`); await until('a tape goes in the slot', `slotted()?.song.notesData`, 60); await wait(900); await shot('home')
    const d = await js(`const d = slotted().song.notesData; return { parts: Object.keys(d.parts), meta: slotted().song.meta, stems: Object.keys(d.mix || {}), steps: d.steps.length, bpm: d.bpm }`)
    check('its results are read', d.parts.length > 0 && d.steps > 3, JSON.stringify(d))

    await part('play', async () => {
      await js(`press('play')`); await until('the whole song plays', `S.playing && player.currentTime > 0.8`)
      const len = await js('return player.duration'), stem = readWav(fs.readFileSync(path.join(engine.root, title, 'stems', 'drums.wav')))
      check('it is as long as its stems', Math.abs(len - stem.frames / stem.rate) < 0.01, len); await shot('preview')
      await js(`press('play')`); check('PLAY stops it', await js('return !S.playing && player.paused'))
    })
    for (const [item, flag, view, probe] of [['overview', 'overview', 'ovw', 's.sections?.length !== 0'], ['stems', 'mixer', 'mxr', 'true'], ['mix', 'mixview', 'mvw', 'true'], ['sounds', 'sounds3d', 'snd', 'true'], ['recipe', 'rebuild', 'rcp', 's.steps.length > 3']]) await part(item, async () => {
      await menu(item); await until(item + ' opens', `S.${flag}`); await wait(2600)
      const info = await js(`return views().${view}.info?.() ?? {}`); check(item + ' reads the song', await js(`const s = ${JSON.stringify(info)}; return !s.loading && !!(${probe})`), JSON.stringify(info).slice(0, 220)); await shot(item)
      if (item !== 'recipe') { await js(`press('play')`); await wait(1600); await shot(item + ' playing');
        if (['mix', 'stems'].includes(item)) { let worst = 0; for (let k = 0; k < 6; k++) { worst = Math.max(worst, await blown()); await wait(250) } check(item + ': no light washes the panel out', worst < 0.004, (worst * 100).toFixed(2) + '% pure white') } const on = await js(`return !!S.playing || !!views().mxr.info?.().playing`); check(item + ' plays', on); await js(`press('play')`) }
      if (item === 'stems') await js(`press('ok')`)
      if (item === 'stems') { // solo on, then export just that
        const before = fs.readdirSync(path.join(engine.root, title, 'stems')); await js(`views().mxr.exportMix()`); await wait(3000)
        const made = fs.readdirSync(path.join(engine.root, title, 'stems')).filter((f) => !before.includes(f)); check('EXPORT saves what you hear', made.length === 1, made.join(', '))
        for (const f of made) { const w = readWav(fs.readFileSync(path.join(engine.root, title, 'stems', f))); let p = 0; for (let i = 0; i < w.frames; i += 7) p = Math.max(p, Math.abs(w.get(i * w.channels))); check('and there is sound in it', p > 0.01, p.toFixed(2)); fs.rmSync(path.join(engine.root, title, 'stems', f)) }
      }
      await js(`press('back')`); await until(item + ' closes', `!S.${flag}`)
    })
    await part('notes', async () => {
      await menu('notes'); await wait(300); await shot('notes small'); await js(`press('ok')`); await until('notes opens', 'S.keys'); await wait(3200); await shot('notes')
      for (const _ of d.parts) { await js(`press('down')`); await wait(900); await shot('notes ' + (await js('return S.part'))) }
      await js(`press('play')`); await wait(2500); await shot('notes playing'); check('notes plays', await js('return !!S.playing')); await js(`press('play'); press('back')`); await until('notes closes', '!S.keys')
    })
    await part('sample', async () => {
      await menu('sample'); await until('the sampler snaps on', 'views().smp.info().buffer', 20); await wait(900); await shot('sample')
      await js(`press('ok')`); await until('KEEP finishes', 'views().smp.info().saved || /NOT/.test(views().smp.info().pop?.label)', 60); const f = await js('return views().smp.info().saved?.file'); check('KEEP makes a Vital preset', !!f && fs.existsSync(path.join(engine.root, title, 'Vital', f)), f); await js(`press('back')`); await until('the sampler comes off', '!S.sampler')
    })
    for (const item of ['library', 'learn', 'rebuilds', 'guide', 'tutorials', 'genres', 'example', 'skill', 'options']) await part(item, async () => {
      await menu(item); await until(item + ' has something on it', `S.view === 'options' || (S.list && (S.list.rows().length || S.list.empty)) || S.page`, 20); await wait(150); await shot(item)
      const rows = await js(`return S.list ? S.list.rows().map((r) => r.label + (r.right ? ' | ' + r.right : '')) : S.page ? [S.page.title] : ['options']`); check(item, rows.length > 0, rows.slice(0, 6).join(', '))
      if (item === 'guide') { await js(`press('ok')`); await wait(150); await shot('guide page') }
      if (item === 'learn') { await js(`press('ok')`); await wait(150); for (const _ of [0, 1, 2]) { await js(`press('ok')`); await wait(900); check('lesson row ' + _, await js('return !!S.learnPlay')); await js(`press('ok'); press('down')`) } await shot('lesson') }
    })
    await part('ask', async () => { await js(`while (S.view !== 'home') press('back'); press('ask')`); await wait(300); await shot('ask'); await js(`press('ok')`); await until('ASK writes a breakdown', `S.run?.title === 'ASK CLAUDE' && !S.run.running && S.run.ok`, 60); await wait(300); await shot('ask done') })
    for (const [id, file] of [['reaper', /\.RPP$/], ['fl', /^FL Studio$/]]) await part(id, async () => {
      await js(`while (S.view !== 'home') press('back'); press('${id}'); S.opts['${id}'].open = false; refresh()`); await wait(300); await shot(id); await js(`press('ok')`)
      await until(id + ' is built', 'S.run && !S.run.running && S.run.ok', 90); await shot(id + ' done'); check(id + ' is on the disk', fs.readdirSync(path.join(engine.root, title)).some((f) => file.test(f)))
      check('REBUILDS knows', await js(`return !!slotted().song.rebuilds.${id}`))
    })
    await part('tapes', async () => { // things going wrong, and tapes coming and going
      const drop = (f) => js(`while (S.view !== 'home') press('back'); const tr = await window.utopia.track(${JSON.stringify(f)}); await window.device.newTape(tr)`)
      const has = (name) => js(`return tapes.some((t) => t.song.title === ${JSON.stringify(name)})`)
      const junk = path.join(engine.home, 'not really a song.wav'); fs.writeFileSync(junk, 'hello')
      await drop(junk); await until('a broken file is given up on', '!S.job', 90); await wait(300); await shot('broken')
      const said = await js('return S.panel?.text || ""'); check('and it says why, in plain words', said.length > 8 && /damaged/.test(said), said)
      check('its tape is still there to try again', await js(`return tapes.some((t) => t.song.title === 'not really a song' && t.song.status === 'waiting')`))
      const bad = await js(`return window.utopia.track(${JSON.stringify(path.join(engine.home, 'notes.txt'))}).then((t) => t, () => null)`); check('a text file isn’t taken for a song', !bad)
      const src = path.join(engine.home, 'café ♯ 100%.wav'); fs.copyFileSync(path.join(engine.root, title, 'stems', 'drums.wav'), src)
      await drop(src); await until('a name with odd letters starts reading', 'S.job', 10); await wait(4000)
      await js(`const t = tapes.find((o) => o.song.id === S.job.id); await window.device.throwAway(t)`); await wait(1500)
      check('thrown away while it’s read: it stops', await js('return !S.job')); check('and the track itself is untouched', fs.existsSync(src))
      const left = require('child_process').spawnSync('pgrep', ['-f', engine.home + '.*analyze|analyze.*' + engine.home]).stdout.toString().trim(); check('nothing is left running', !left, left)
      const copy = path.join(engine.root, 'added by the terminal'); fs.cpSync(path.join(engine.root, title), copy, { recursive: true })
      await js('await window.device.sync()'); check('a song the terminal made shows up', await has('added by the terminal'))
      await js(`await window.device.throwAway(tapes.find((t) => t.song.title === 'added by the terminal'))`); check('throwing it away moves its folder', !fs.existsSync(copy) && !(await has('added by the terminal')))
      fs.cpSync(path.join(engine.root, title), copy, { recursive: true }); await js('await window.device.sync()'); fs.rmSync(copy, { recursive: true }); await js('await window.device.sync()'); check('one deleted elsewhere goes too', !(await has('added by the terminal')))
      fs.mkdirSync(path.join(engine.root, 'bare')); fs.copyFileSync(path.join(engine.root, title, 'report.json'), path.join(engine.root, 'bare', 'report.json'))
      await js(`await window.device.sync(); window.device.loadTape(tapes.find((t) => t.song.title === 'bare'))`); await until('a song with no stems loads', `slotted()?.song.title === 'bare' && slotted().song.notesData`, 20)
      for (const [item, flag] of [['overview', 'overview'], ['stems', 'mixer'], ['mix', 'mixview'], ['sounds', 'sounds3d'], ['recipe', 'rebuild']]) { await menu(item); await until(item + ' opens without stems', `S.${flag}`); await wait(1800); await shot('bare ' + item); await js(`press('play')`); await wait(300); await js(`press('back')`); await wait(900); if (await js(`return !!S.${flag}`)) { await js(`press('back')`); await until(item + ' closes', `!S.${flag}`) } }
      await js(`while (S.view !== 'home') press('back')`)
    })
    await part('many', async () => { // a big collection
      for (let i = 1; i < 30; i++) { const f = path.join(engine.root, 'song ' + i); fs.mkdirSync(f); fs.copyFileSync(path.join(engine.root, title, 'report.json'), path.join(f, 'report.json')) }
      const t = Date.now(); await js('await window.device.sync()'); check('30 songs load quickly', Date.now() - t < 4000, Date.now() - t + ' ms'); await wait(2500); await shot('many')
      check('none of them is in the basket', await js(`return tapes.filter((t) => t.place === 'stack').every((t) => t.mesh.position.z < 8)`)); check('they stand evenly', await js(`const z = tapes.filter((t) => t.place === 'stack').sort((a, b) => a.song.id - b.song.id).slice(0, 12).map((t) => t.mesh.position.z); return z.slice(1).every((v, i) => Math.abs(v - z[i] - 14 / 11) < 0.02)`)); await menu('library'); await wait(300); await shot('many library')
      const fps = await js(`return new Promise((r) => { let n = 0; const t = performance.now(); const f = () => { n++; performance.now() - t > 2000 ? r(n / 2) : requestAnimationFrame(f) }; f() })`); check('and it stays smooth', fps > 25, Math.round(fps) + ' frames a second')
    })
    await part('play', async () => { // RECIPE from inside every other screen: it once froze the screen after REAPER
      for (const from of ['reaper', 'fl', 'analyze', 'ask']) { await js(`while (S.view !== 'home') press('back'); press('${from}'); press('recipe')`); await until('RECIPE opens from ' + from, 'S.rebuild'); await wait(900); await js(`press('back')`); await until('and closes', '!S.rebuild'); await wait(500); check('RECIPE after ' + from.toUpperCase() + ' goes back home', await js(`return S.view === 'home'`), await js('return S.view')) }
    })
    await part('example', async () => { await menu('example'); await until('EXAMPLE opens', 'S.page'); await js(`press('ok')`); await wait(300); check('OK on EXAMPLE does something sensible', await js(`return S.view === 'home' || S.view === 'page' || S.view === 'run'`)); await js(`while (S.view !== 'home') press('back')`) })
    await part('play', async () => { // a start that's still loading must not go off after a stop
      await js(`player.removeAttribute('src'); player.load(); press('play'); press('play')`); await wait(1500); check('PLAY twice, fast, stays stopped', await js('return !S.playing && player.paused'))
    })
    await part('gpu', async () => { // Windows restarts the graphics driver now and then: the picture must come back
      const bright = async () => { const img = (await win.webContents.capturePage()).resize({ width: 350 }).toBitmap(); let n = 0; for (let i = 0; i < img.length; i += 4) n += img[i] + img[i + 1] + img[i + 2]; return n / img.length }
      await wait(1500); const before = await bright(); await shot('gpu before'); const had = errors.length
      await js(`const g = document.querySelector('canvas').getContext('webgl2'), x = g.getExtension('WEBGL_lose_context'); x.loseContext(); await new Promise((r) => setTimeout(r, 800)); x.restoreContext()`); await wait(3000)
      const after = await bright(); await shot('gpu after'); check('the picture comes back after the graphics restart', Math.abs(after - before) < before * 0.06, before.toFixed(2) + ' then ' + after.toFixed(2))
      const lost = errors.splice(had).filter((e) => !/context.*lost|context.*restored/i.test(e)); check('and nothing breaks', !lost.length, lost.slice(0, 3).join(' | ').slice(0, 300))
      await menu('stems'); await until('views still open', 'S.mixer'); await wait(2500); await shot('gpu stems'); await js(`press('back')`); await until('and close', '!S.mixer')
    })
    await part('monkey', async () => { // random buttons, fast and slow: nothing may break, and BACK always gets home. UTOPIA_SEED repeats a run
      let seed = +(process.env.UTOPIA_SEED || Date.now() % 100000); console.log('monkey seed ' + seed); const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648
      const keys = ['up', 'down', 'up', 'down', 'down', 'ok', 'ok', 'ok', 'back', 'play', 'recipe', 'reaper', 'fl', 'analyze', 'ask', 'art', 'music', 'eject', 'tidy'], trail = [], t = Date.now(); let n = 0
      while (Date.now() - t < 45000 && !errors.length) {
        const k = keys[Math.floor(rnd() * keys.length)]; trail.push(k); n++
        await js(`if (S.view === 'command' && S.cmd === 'analyze' && '${k}' === 'ok') press('back'); else if (S.view === 'options' && '${k}' === 'ok') press('down'); else press('${k}')`.replace(/^/, 'try { ') + ` } catch (e) { console.error(e.stack.slice(0, 600)) }`) // not the file picker, and not your options
        await wait(rnd() < 0.15 ? 900 : 40); if (rnd() < 0.04) await js(`const t = tapes.filter((x) => x.place === 'stack')[0]; if (t && !S.keys && !S.mixer && !S.overview && !S.mixview && !S.sounds3d && !S.rebuild) window.device.loadTape(t)`)
      }
      check(n + ' random buttons, no errors', !errors.length, errors.length ? errors[0].slice(0, 600) + ' after ' + trail.slice(-12).join(' ') : '')
      await js(`for (let i = 0; i < 8; i++) { press('back'); await new Promise((r) => setTimeout(r, 700)) }`); await until('BACK gets home from anywhere', `S.view === 'home' && !S.keys && !S.mixer && !S.overview && !S.mixview && !S.sounds3d && !S.rebuild && !S.sampler`, 10)
      if (!(await js(`return S.view === 'home'`))) console.log(trail.slice(-15).join(' '), await js(`return S.view`)); await wait(1200); await shot('monkey after')
      if (!(await js('return !!slotted()'))) await js(`window.device.loadTape(tapes.find((t) => t.song.status === 'ready' && t.place !== 'bin'))`); if (!(await until('a tape is in', 'slotted()?.song.notesData', 20))) console.log(trail.slice(-25).join(' '), JSON.stringify(await js(`return { view: S.view, tapes: tapes.map((t) => [t.song.title, t.song.status, t.place, typeof t.song.notesData]) }`)))
      await js(`for (let i = 0; i < 3 && S.playing; i++) press('play'); press('play')`); if (!(await until('and it still plays', 'S.playing && player.currentTime > 0.3', 15))) { console.log(trail.slice(-25).join(' '), JSON.stringify(await js(`return { view: S.view, panel: S.panel, playing: S.playing?.song.title, src: player.src, at: player.currentTime, ready: player.readyState, err: player.error?.message, paused: player.paused, rate: player.playbackRate, tapes: tapes.map((t) => [t.song.title, t.song.status, t.place]), learn: !!S.learnPlay }`))); await shot('monkey stuck') }
    })
    if (process.env.UTOPIA_ANALYZE) await part('analyze', async () => { // the real thing, from a dropped track to a tape
      const src = path.resolve(process.env.UTOPIA_ANALYZE), name = path.basename(src, path.extname(src))
      await js(`while (S.view !== 'home') press('back'); const tr = await window.utopia.track(${JSON.stringify(src)}); await window.device.newTape(tr)`); await until('reading starts', `S.job && S.view === 'analyzing'`)
      await js(`const tr = await window.utopia.track(${JSON.stringify(path.join(engine.root, title, 'stems', 'drums.wav'))}); await window.device.newTape(tr)`); check('a second track waits on the pile', await js(`return tapes.some((t) => t.song.status === 'waiting' && t.song.title === 'drums')`))
      let last = 0, back = false; const t = Date.now(); while (await js('return !!S.job') && Date.now() - t < 900000) { const p = await js('return S.job ? S.job.run.pct() : 1'); if (p < last) back = true; last = p; await wait(3000); if (Date.now() - t < 30000) await shot('analysing') }
      check('the bar never goes backwards', !back); check('it reaches the end', last > 0.7, last.toFixed(2)); check('the tape is ready', await js(`const t = tapes.find((o) => o.song.title === ${JSON.stringify(name)}); return t?.song.status === 'ready' && /BPM/.test(t.song.meta)`)); await shot('analysed')
      await js(`press('ok')`); await until('OK slots it in', `slotted()?.song.title === ${JSON.stringify(name)}`)
    })
    check('no errors in the page', errors.length === 0, errors.slice(0, 5).join(' | '))
  } catch (e) { check('the test itself', false, e.stack) }
  console.log(failed ? `${failed} FAILED` : 'ALL PASSED'); app.exit(failed ? 1 : 0)
}

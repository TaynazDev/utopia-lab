// SPDX-License-Identifier: GPL-3.0-or-later
// What the device's LCD shows and what its keys do: the home menu, lists, reading pages, the command
// options and the analysis. Every action goes to AppModel, the same one the plain window uses.
import AppKit
import Foundation
import Observation

@MainActor @Observable
final class DeviceUI {
    enum View { case home, list, page, analyzing }

    struct Row {
        var label: String
        var right: String? = nil
        var off = false          // the right-hand value is "OFF": dimmed
        var ok: (() -> Void)? = nil
        var dial: ((Int) -> Void)? = nil  // ◀ ▶ (or turning +) changes it
    }
    struct ListScreen { var title: String; var rows: () -> [Row]; var cursor = 0; var hint: String = ""; var back: (() -> Void)? = nil }
    struct Page { var title: String; var text: String; var scroll = 0; var ok: (() -> Void)? = nil; var okLabel: String? = nil; var back: (() -> Void)? = nil }

    let m: AppModel
    var view: View = .home
    var cursor = 0
    var list: ListScreen?
    var page: Page?
    var art = false
    var command: String?  // the command key you're inside: it stays lit
    var flash: String?   // a line shown for a moment at the bottom of the LCD
    var redraw = 0       // bumped on every change, so the LCD knows to repaint

    init(_ m: AppModel) { self.m = m }

    /// The 3D device turns into a big view (NOTES, STEMS…). Nil, or false back, where there's no 3D device:
    /// then the LCD shows it as a list instead.
    @ObservationIgnored var openBig: ((String) -> Bool)?
    @ObservationIgnored var closeBig: (() -> Void)?
    private func big(_ id: String, _ s: Screen) -> Bool {
        guard openBig?(id) == true else { return false }
        view = .home; list = nil; page = nil; m.screen = s; changed()
        return true
    }
    /// The row under the cursor turns with ◀ ▶ (or the + dial).
    var onDial: Bool {
        guard view == .list, let l = list else { return false }
        let r = l.rows(); return r.indices.contains(l.cursor) && r[l.cursor].dial != nil
    }

    private func changed() { redraw &+= 1 }
    func say(_ s: String) {
        flash = s; changed()
        Task { @MainActor in try? await Task.sleep(for: .seconds(3)); if flash == s { flash = nil; changed() } }
    }

    // ---------------------------------------------------------------- keys
    func up() { m.audio.tap(); move(-1) }
    func down() { m.audio.tap(); move(1) }
    private func move(_ d: Int) {
        switch view {
        case .home: cursor = (cursor + d + Screen.menu.count) % Screen.menu.count
        case .list: if var l = list { let n = l.rows().count; if n > 0 { l.cursor = (l.cursor + d + n) % n }; list = l }
        case .page: if var p = page { p.scroll = max(0, p.scroll + d * 4); page = p }
        case .analyzing: break
        }
        changed()
    }
    func dial(_ d: Int) {
        m.audio.tap()
        if view == .list, let l = list { let rows = l.rows(); if rows.indices.contains(l.cursor) { rows[l.cursor].dial?(d) } }
        changed()
    }
    func ok() {
        m.audio.tap()
        switch view {
        case .home: openMenu(Screen.menu[cursor])
        case .list: if let l = list { let rows = l.rows(); if rows.indices.contains(l.cursor) { rows[l.cursor].ok?() } }
        case .page: page?.ok?()
        case .analyzing: if m.job?.finished == true { m.clearJob(); openOverview() }
        }
        changed()
    }
    func back() {
        m.audio.tap()
        switch view {
        case .home: art = false
        case .list: if let b = list?.back { b() } else { home() }
        case .page: if let b = page?.back { b() } else { home() }
        case .analyzing: home()
        }
        changed()
    }
    func home() { view = .home; list = nil; page = nil; command = nil; m.screen = .home; changed() }

    func show(_ title: String, hint: String = "", cursor: Int = 0, back: (() -> Void)? = nil, rows: @escaping () -> [Row]) {
        list = ListScreen(title: title, rows: rows, cursor: cursor, hint: hint, back: back); page = nil; view = .list
        m.screen = .library  // anything but home: the home music fades
        changed()
    }
    func read(_ title: String, _ text: String, ok: (() -> Void)? = nil, okLabel: String? = nil, back: (() -> Void)? = nil) {
        page = Page(title: title, text: text, ok: ok, okLabel: okLabel, back: back); view = .page
        m.screen = .library
        changed()
    }
    private func again(_ f: @escaping (Int) -> Void) -> () -> Void { let at = list?.cursor ?? 0; return { f(at) } }

    /// A screen that needs the slotted song: says so when there isn't one.
    private func withSong(_ f: (SongData) -> Void) {
        if let d = m.data { f(d) } else if m.slotted == nil { say("slot a tape first: LIBRARY, or click one"); openLibrary() } else { say("reading the tape…") }
    }

    // ---------------------------------------------------------------- the home menu
    func openMenu(_ s: Screen) {
        switch s {
        case .library: openLibrary()
        case .overview: openOverview()
        case .learn: openLearn()
        case .rebuilds: openRebuilds()
        case .notes: openNotes()
        case .stems: openStems()
        case .mix: openMix()
        case .sounds: openSounds()
        case .recipe: openRecipe()
        case .sample: openSample()
        case .guide: openGuide()
        case .tutorials: openTutorials()
        case .genres: openGenres()
        case .example: openExample()
        case .skill: openSkill()
        case .options: openOptions()
        case .analyze: openAnalyze()
        case .reaper: openRebuildCommand(fl: false)
        case .fl: openRebuildCommand(fl: true)
        case .ask: openAsk()
        case .home: home()
        }
    }

    func openLibrary(cursor: Int = 0) {
        show("LIBRARY", hint: "OK slots it", cursor: cursor) { [unowned self] in
            var rows = m.waiting.map { u in Row(label: "◌ " + u.deletingPathExtension().lastPathComponent, right: "waiting", ok: { [unowned self] in self.m.add(u); self.watchAnalysis() }) }
            rows += m.songs.map { s in Row(label: s.title, right: m.slotted?.folder == s.folder ? "▣" : s.bpm.map { "\(Int($0.rounded()))" }, ok: { [unowned self] in self.m.slot(s); self.say("\(s.title) is in"); self.home() }) }
            if rows.isEmpty { rows = [Row(label: "no tapes yet: press +")] }
            return rows
        }
    }

    func openOverview() {
        withSong { d in
            if big("overview", .overview) { return }
            show("OVERVIEW", hint: "OK plays a section or a chord") { [unowned self] in
                var rows = [Row(label: "\(d.bpm.map { String(Int($0.rounded())) } ?? "--") BPM · \(d.key ?? "--")", right: d.camelot),
                            Row(label: "relative: \(d.relative ?? "--")", right: d.length.map(clock)),
                            Row(label: "genre: \(d.genre ?? "none")", right: d.lufs.map { String(format: "%.1f LUFS", $0) })]
                rows += d.sections.map { s in
                    Row(label: "▶ \(s.name) · bars \(s.bars.first ?? 0)–\(s.bars.last ?? 0)", right: s.parts.joined(separator: " "),
                        ok: { [unowned self] in self.m.audio.play(from: d.time(ofBar: s.bars.first ?? 1)); self.m.updateMusic() })
                }
                rows += d.progression.map { c in Row(label: "♪ chord \(c.name)", right: c.roman, ok: { [unowned self] in self.m.audio.strike(OverviewView(d: d).chordPitches(c)) }) }
                return rows
            }
        }
    }

    func openLearn(cursor: Int = 0) {
        withSong { d in
            show("LEARN", hint: "a lesson per part", cursor: cursor) { [unowned self] in
                PARTS.filter { d.parts[$0.0] != nil }.enumerated().map { i, p in
                    Row(label: "the " + p.1.lowercased(), right: "\(d.parts[p.0]!.notes.count) notes", ok: { [unowned self] in self.openLesson(d, p.0, back: { self.openLearn(cursor: i) }) })
                }
            }
        }
    }

    func openLesson(_ d: SongData, _ part: String, back: @escaping () -> Void) {
        let first = d.parts[part]?.notes.first?.start ?? 0
        show("LEARN · " + part.uppercased(), hint: "hear it three ways, then read how", back: { [unowned self] in self.m.audio.stop(); back() }) { [unowned self] in
            [Row(label: "in the song", ok: { [unowned self] in self.m.audio.play(from: max(0, first - 0.3)); self.m.updateMusic() }),
             Row(label: part == "808" ? "on its own" : "synths alone", ok: { [unowned self] in self.m.audio.play(from: max(0, first - 0.3), only: [stemOf(part)]); self.m.updateMusic() }),
             Row(label: "just the notes", ok: { [unowned self] in if let p = d.parts[part] { self.m.audio.playNotes(midi: URL(fileURLWithPath: d.folder).appendingPathComponent(p.midi), part: part, from: first, barOne: d.midiAt ?? d.barOne) } }),
             Row(label: "how to make it", ok: { [unowned self] in
                 let step = d.steps.first { $0.title.lowercased().contains(part == "808" ? "808" : "chord") }
                 let again = self.list
                 self.read(step?.title ?? "HOW", ((d.parts[part]?.tips ?? []).map { "· " + $0 }.joined(separator: "\n") + "\n\n" + (step?.body ?? "")), back: { [unowned self] in self.list = again; self.view = .list })
             }),
             Row(label: "stop", ok: { [unowned self] in self.m.audio.stop() })]
        }
    }

    func openRebuilds() {
        show("REBUILDS", hint: "OK opens it") { [unowned self] in
            m.songs.map { s in
                let rpp = (try? FileManager.default.contentsOfDirectory(at: s.folder, includingPropertiesForKeys: nil))?.first { $0.pathExtension == "RPP" }
                let fl = s.folder.appendingPathComponent("FL Studio"), hasFL = FileManager.default.fileExists(atPath: fl.path)
                let right = [rpp != nil ? "REAPER" : nil, hasFL ? "FL" : nil].compactMap { $0 }.joined(separator: " · ")
                return Row(label: s.title, right: right.isEmpty ? "none yet" : right, off: right.isEmpty, ok: { [unowned self] in
                    if let rpp { NSWorkspace.shared.open(rpp) } else if hasFL { self.m.reveal(fl) } else { self.m.slot(s); self.openRebuildCommand(fl: false) }
                })
            }
        }
    }

    func openNotes(part: String = "808", bar: Int = 1, cursor: Int = 0) {
        withSong { d in
            if big("notes", .notes) { return }
            var part = d.parts[part] != nil ? part : (PARTS.first { d.parts[$0.0] != nil }?.0 ?? "808")
            var bar = bar, solo = false
            show("NOTES", hint: "◀ ▶ change the value", cursor: cursor) { [unowned self] in
                let p = d.parts[part]
                return [
                    Row(label: "part", right: part.uppercased(), dial: { s in let have = PARTS.map(\.0).filter { d.parts[$0] != nil }; if let i = have.firstIndex(of: part) { part = have[(i + s + have.count) % have.count] } }),
                    Row(label: "from bar", right: "\(bar)", dial: { s in bar = max(1, min(d.bar(at: d.length ?? 60), bar + s)) }),
                    Row(label: m.audio.playing ? "■ stop" : "▶ play the song", ok: { [unowned self] in
                        if self.m.audio.playing { self.m.audio.stop() } else { self.m.audio.play(from: d.time(ofBar: bar), only: solo ? [stemOf(part)] : nil) }
                    }),
                    Row(label: "♪ just the notes", right: "\(p?.notes.count ?? 0)", ok: { [unowned self] in if let p { self.m.audio.playNotes(midi: URL(fileURLWithPath: d.folder).appendingPathComponent(p.midi), part: part, from: d.time(ofBar: bar), barOne: d.midiAt ?? d.barOne) } }),
                    Row(label: "solo", right: solo ? "ON" : "OFF", off: !solo, ok: { solo.toggle() }),
                    Row(label: "speed", right: m.audio.speed == 1 ? "1×" : m.audio.speed == 0.75 ? "¾×" : "½×", dial: { [unowned self] s in
                        let speeds: [Float] = [0.5, 0.75, 1]; let i = speeds.firstIndex(of: self.m.audio.speed) ?? 2; self.m.audio.speed = speeds[max(0, min(2, i + s))]
                    }),
                    Row(label: "how to play it", ok: { [unowned self] in let again = self.list; self.read("HOW TO PLAY IT", (p?.tips ?? []).map { "· " + $0 }.joined(separator: "\n"), back: { [unowned self] in self.list = again; self.view = .list }) }),
                    Row(label: "show the MIDI file", ok: { [unowned self] in if let p { self.m.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent(p.midi)) } }),
                ]
            }
            m.screen = .notes
        }
    }

    func openStems() {
        withSong { d in
            if big("stems", .stems) { return }
            show("STEMS", hint: "◀ ▶ fader · OK mutes") { [unowned self] in
                var rows = Audio.stemOrder.filter { d.stems[$0] != nil }.map { s in
                    Row(label: (m.audio.muted.contains(s) ? "× " : "") + (Audio.stemNames[s] ?? s), right: String(repeating: "▮", count: Int(((m.audio.volume[s] ?? 0.8) * 10).rounded())) + " \(Int((m.audio.volume[s] ?? 0.8) * 100))",
                        off: m.audio.muted.contains(s),
                        ok: { [unowned self] in if self.m.audio.muted.contains(s) { self.m.audio.muted.remove(s) } else { self.m.audio.muted.insert(s) } },
                        dial: { [unowned self] k in self.m.audio.volume[s] = max(0, min(1, (self.m.audio.volume[s] ?? 0.8) + Float(k) * 0.1)) })
                }
                rows.append(Row(label: m.audio.playing ? "■ stop" : "▶ play", ok: { [unowned self] in self.m.togglePlay() }))
                rows.append(Row(label: "export the mix", ok: { [unowned self] in
                    let u = URL(fileURLWithPath: d.folder).appendingPathComponent("\(d.title) (my mix).wav")
                    do { try self.m.audio.exportMix(to: u); self.m.reveal(u); self.say("saved: \(u.lastPathComponent)") } catch { self.say(error.localizedDescription) }
                }))
                rows.append(Row(label: "reset", ok: { [unowned self] in self.m.audio.muted = []; self.m.audio.soloed = []; for s in d.stems.keys { self.m.audio.volume[s] = 0.8 } }))
                return rows
            }
            m.screen = .stems
        }
    }

    func openMix() {
        withSong { d in
            if big("mix", .mix) { return }
            let bands = ["sub", "bass", "low mids", "mids", "upper mids", "highs"]
            let bar = { (v: Double) in String(repeating: "▮", count: Int((v * 20).rounded())) }
            var t = "LUFS \(d.mix["lufs"]?.text ?? "--")   TRUE PEAK \(d.mix["true_peak_db"]?.text ?? "--") dB   RANGE \(d.mix["loudness_range_lu"]?.text ?? "--") LU\n\nWHERE THE ENERGY IS\n"
            t += bands.map { "\($0.padding(toLength: 11, withPad: " ", startingAt: 0)) \(bar(d.mix["balance"]?[$0]?.num ?? 0))" }.joined(separator: "\n")
            t += "\n\nHOW WIDE\n" + bands.map { "\($0.padding(toLength: 11, withPad: " ", startingAt: 0)) \(bar(d.mix["width"]?[$0]?.num ?? 0))" }.joined(separator: "\n")
            t += "\n\n" + (d.mix["notes"]?.arr.compactMap(\.str) ?? []).map { "· " + $0 }.joined(separator: "\n")
            read("MIX", t)
        }
    }

    func openSounds() {
        withSong { d in
            if big("sounds", .sounds) { return }
            show("SOUNDS", hint: "the 808 and synths, knob by knob") { [unowned self] in
                var rows: [Row] = []
                for which in ["808", "synths"] {
                    guard let s = d.sounds[which] else { continue }
                    rows.append(Row(label: "\(which) knobs", ok: { [unowned self] in
                        let again = self.list
                        let knobs = s.obj.filter { $0.key != "notes" }.sorted { $0.key < $1.key }.map { "\($0.key.replacingOccurrences(of: "_", with: " ")): \(SoundsView(d: d).knob($0.value))" }
                        self.read(which.uppercased(), knobs.joined(separator: "\n") + "\n\n" + (s["notes"]?.arr.compactMap(\.str) ?? []).map { "· " + $0 }.joined(separator: "\n"), back: { [unowned self] in self.list = again; self.view = .list })
                    }))
                    if let h = d.hits[which]?.first?.arr, h.count >= 2, let at = h[0].num, let len = h[1].num {
                        rows.append(Row(label: "▶ hear a clean \(which) hit", ok: { [unowned self] in self.m.audio.audition(which == "808" ? "bass" : "other", at: at, length: len) }))
                    }
                }
                rows += d.presets.sorted { $0.key < $1.key }.map { k, f in Row(label: "preset: \(k)", right: "Vital", ok: { [unowned self] in self.m.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent("Vital").appendingPathComponent(f)) }) }
                return rows
            }
        }
    }

    func openRecipe(cursor: Int? = nil) {
        withSong { d in
            if d.steps.isEmpty { read("RECIPE", "This song has no recipe yet. Analyze it again to make one."); return }
            if big("recipe", .recipe) { return }
            let ticks = m.ticks(d.title)
            let start = cursor ?? d.steps.indices.first { !d.steps[$0].ref && !ticks.contains($0) } ?? 0
            show("RECIPE", hint: "\(ticks.count) of \(d.steps.filter { !$0.ref }.count) done · OK reads it", cursor: start) { [unowned self] in
                let t = m.ticks(d.title)
                return d.steps.enumerated().map { i, s in
                    Row(label: s.title, right: s.ref ? "≡" : t.contains(i) ? "✓" : nil, ok: { [unowned self] in self.openStep(d, i) })
                }
            }
            m.screen = .recipe
        }
    }

    private func openStep(_ d: SongData, _ i: Int) {
        let s = d.steps[i], done = m.ticks(d.title).contains(i)
        read("\(i + 1). " + s.title.uppercased(), s.body, ok: s.ref ? nil : { [unowned self] in
            self.m.setTick(d.title, i, !done)
            if !done { self.m.audio.cli("tick") }
            let t = self.m.ticks(d.title)
            let next = d.steps.indices.first { $0 > i && !d.steps[$0].ref && !t.contains($0) }
            if !done, let next { self.openStep(d, next) } else { self.openRecipe(cursor: i) }
        }, okLabel: s.ref ? nil : done ? "OK undoes DONE" : "OK = DONE, on to the next", back: { [unowned self] in self.openRecipe(cursor: i) })
    }

    func openSample() {
        withSong { _ in
            show("SAMPLE", hint: "OK opens the sampler on it") { [unowned self] in
                ["808", "synths", "drums", "vocals", "guitar", "piano", "full"].map { src in Row(label: "from the \(src)", ok: { [unowned self] in self.m.sample(from: src); self.watchRun() }) }
            }
        }
    }

    func openGuide(cursor: Int = 0) {
        show("GUIDE", hint: "OK reads a chapter", cursor: cursor) { [unowned self] in
            (m.library?.guide ?? []).enumerated().map { i, c in Row(label: "\(c.n). \(c.title)", ok: { [unowned self] in self.read(c.title.uppercased(), c.body, back: { [unowned self] in self.openGuide(cursor: i) }) }) }
        }
    }

    func openTutorials(cursor: Int = 0) {
        show("TUTORIALS", hint: "yours, from ~/Music/utopia.lab/tutorials", cursor: cursor) { [unowned self] in
            let t = m.library?.tutorials ?? []
            if t.isEmpty { return [Row(label: "none yet: OK shows the folder", ok: { [unowned self] in self.m.reveal(AppModel.defaultRoot.appendingPathComponent("tutorials")) })] }
            return t.enumerated().map { i, x in Row(label: x.title, ok: { [unowned self] in self.read(x.title.uppercased(), x.body, back: { [unowned self] in self.openTutorials(cursor: i) }) }) }
        }
    }

    func openGenres(from analyze: Bool = false) {
        let genres = m.library?.genres ?? [:]
        show("GENRES", hint: "OK picks it for ANALYZE", back: analyze ? { [unowned self] in self.openAnalyze() } : nil) { [unowned self] in
            var rows = [Row(label: "none", right: m.options.genre == nil ? "✓" : nil, ok: { [unowned self] in self.m.options.genre = nil; self.m.options.sub = nil; if analyze { self.openAnalyze() } })]
            for g in genres.keys.sorted() {
                rows += (genres[g] ?? [:]).sorted { $0.key < $1.key }.map { name, sub in
                    Row(label: "\(g) · \(name)", right: m.options.sub == name ? "✓" : "\(sub.tempo.first ?? 0)–\(sub.tempo.last ?? 0)",
                        ok: { [unowned self] in self.m.options.genre = g; self.m.options.sub = name; self.say("analysis tuned for \(name)"); if analyze { self.openAnalyze() } })
                }
            }
            return rows
        }
    }

    func openStyles() {
        show("STYLES", hint: "OK switches one", back: { [unowned self] in self.openAnalyze() }) { [unowned self] in
            (m.library?.styles ?? []).map { s in
                Row(label: s, right: m.options.styles.contains(s) ? "ON" : "OFF", off: !m.options.styles.contains(s), ok: { [unowned self] in
                    if self.m.options.styles.contains(s) { self.m.options.styles.removeAll { $0 == s } } else { self.m.options.styles.append(s) }
                })
            }
        }
    }

    func openExample() {
        show("EXAMPLE", hint: "a 30-second test track with known answers") { [unowned self] in
            var rows = [Row(label: "make the example track", ok: { [unowned self] in self.m.makeExample(); self.watchRun() })]
            if let t = m.exampleTrack { rows.append(Row(label: "analyze it", ok: { [unowned self] in self.m.add(t); self.watchAnalysis() })) }
            return rows
        }
    }

    func openSkill() {
        read("SKILL", (m.library?.skill ?? []).enumerated().map { "\($0 + 1). \($1)" }.joined(separator: "\n\n"), ok: { [unowned self] in self.m.makeSkill(); self.watchRun() }, okLabel: "OK makes the skill")
    }

    func openOptions(cursor: Int = 0) {
        show("OPTIONS", hint: "◀ ▶ or OK changes it", cursor: cursor) { [unowned self] in
            let o = m.options
            @MainActor func flip(_ k: WritableKeyPath<Options, Bool>) -> () -> Void { { @MainActor [unowned self] in self.m.options[keyPath: k].toggle() } }
            return [
                Row(label: "body", right: o.body, ok: { [unowned self] in self.cycleBody(1) }, dial: { [unowned self] d in self.cycleBody(d) }),
                Row(label: "light", right: LIGHTS[o.light].name, ok: { [unowned self] in self.m.options.light = (o.light + 1) % LIGHTS.count }, dial: { [unowned self] d in self.m.options.light = (o.light + d + LIGHTS.count) % LIGHTS.count }),
                Row(label: "tone", right: m.toneName, ok: { [unowned self] in self.m.options.tone = 0 }, dial: { [unowned self] d in self.m.options.tone = max(-1, min(1, (o.tone + Double(d) * 0.1 * 10).rounded() / 10)) }),
                Row(label: "glow", right: String(format: "%.1f", o.glow), ok: { [unowned self] in self.m.options.glow = 1 }, dial: { [unowned self] d in self.m.options.glow = max(0.3, min(1.8, o.glow + Double(d) * 0.1)) }),
                Row(label: "dark keys glow", right: o.glowDark ? "ON" : "OFF", off: !o.glowDark, ok: flip(\.glowDark)),
                Row(label: "under-glow", right: o.underglow ? "ON" : "OFF", off: !o.underglow, ok: flip(\.underglow)),
                Row(label: "easter eggs", right: o.eggs, ok: { [unowned self] in let e = ["often", "normal", "off"]; self.m.options.eggs = e[((e.firstIndex(of: o.eggs) ?? 0) + 1) % 3] }),
                Row(label: "sounds", right: o.sounds ? "ON" : "OFF", off: !o.sounds, ok: flip(\.sounds)),
                Row(label: "home music", right: o.music ? "ON" : "OFF", off: !o.music, ok: { [unowned self] in self.m.toggleMusic() }),
                Row(label: "ask where to save", right: o.askSave ? "ON" : "OFF", off: !o.askSave, ok: flip(\.askSave)),
                Row(label: "save to", right: o.saveDir, ok: { [unowned self] in
                    let p = NSOpenPanel(); p.canChooseDirectories = true; p.canChooseFiles = false; p.canCreateDirectories = true
                    if p.runModal() == .OK, let u = p.url { self.m.options.saveDir = u.path; self.m.rescan() }
                }),
                Row(label: "use this colour in Terminal", right: CLI_ACCENTS[m.accentHex] ?? "", ok: { [unowned self] in self.m.setTerminalAccent(); self.watchRun() }),
            ]
        }
    }
    private func cycleBody(_ d: Int) { let i = BODIES.firstIndex(of: m.options.body) ?? 0; m.options.body = BODIES[(i + d + BODIES.count) % BODIES.count] }

    // ---------------------------------------------------------------- the command keys
    func openAnalyze() {
        if let j = m.job, !j.finished { watchAnalysis(); return }
        show("ANALYZE", hint: "OK picks · ◀ ▶ changes") { [unowned self] in
            let o = m.options
            @MainActor func flip(_ k: WritableKeyPath<Options, Bool>) -> () -> Void { { @MainActor [unowned self] in self.m.options[keyPath: k].toggle() } }
            let models = ["htdemucs", "htdemucs_ft", "bs-roformer-sw"], passes = [1, 2, 4, 6, 8]
            return [
                Row(label: "pick a track", ok: { [unowned self] in self.pick() }),
                Row(label: "genre", right: o.sub ?? o.genre ?? "none", off: o.genre == nil, ok: { [unowned self] in self.openGenres(from: true) }),
                Row(label: "styles", right: o.styles.isEmpty ? "none" : o.styles.joined(separator: ","), off: o.styles.isEmpty, ok: { [unowned self] in self.openStyles() }),
                Row(label: "stem model", right: o.model, ok: { [unowned self] in self.m.options.model = models[((models.firstIndex(of: o.model) ?? 0) + 1) % 3] }, dial: { [unowned self] d in self.m.options.model = models[((models.firstIndex(of: o.model) ?? 0) + d + 3) % 3] }),
                Row(label: "passes", right: "\(o.passes)", ok: { [unowned self] in self.m.options.passes = passes[((passes.firstIndex(of: o.passes) ?? 2) + 1) % 5] }, dial: { [unowned self] d in self.m.options.passes = passes[max(0, min(4, (passes.firstIndex(of: o.passes) ?? 2) + d))] }),
                Row(label: "split stems", right: o.splitStems ? "ON" : "OFF", off: !o.splitStems, ok: flip(\.splitStems)),
                Row(label: "split again", right: o.fresh ? "ON" : "OFF", off: !o.fresh, ok: flip(\.fresh)),
                Row(label: "use the Mac’s GPU", right: o.gpu ? "ON" : "OFF", off: !o.gpu, ok: flip(\.gpu)),
                Row(label: "ping me when done", right: o.notify ? "ON" : "OFF", off: !o.notify, ok: flip(\.notify)),
            ]
        }
        m.screen = .analyze
    }

    /// The + key and ANALYZE's "pick a track".
    func pick() {
        let p = NSOpenPanel(); p.allowedContentTypes = [.audio]; p.message = "Pick a track to take apart"
        guard p.runModal() == .OK, let u = p.url else { return }
        add(u)
    }

    func add(_ u: URL) {
        if let j = m.job, !j.finished { m.add(u); say("\(u.deletingPathExtension().lastPathComponent) waits on the pile"); m.message = nil; return }
        if m.options.askSave {
            read("SAVE", "\(u.lastPathComponent) will be taken apart and saved to:\n\n\(m.resultsFolder(for: u).path)\n\nOK saves it there. BACK cancels. Change the folder in OPTIONS.",
                 ok: { [unowned self] in self.m.options.askSave = self.m.options.askSave; self.m.analyze(u); self.watchAnalysis() }, okLabel: "OK saves here")
        } else { m.analyze(u); watchAnalysis() }
    }

    func watchAnalysis() { view = .analyzing; list = nil; page = nil; m.screen = .analyze; changed() }

    func openRebuildCommand(fl: Bool) {
        withSong { d in
            show(fl ? "FL STUDIO" : "REAPER", hint: fl ? "a folder to drag into FL Studio" : "a project with every part on the grid") { [unowned self] in
                var rows = [
                    Row(label: fl ? "make the FL Studio folder" : "build the REAPER project", ok: { [unowned self] in fl ? self.m.buildFL() : self.m.buildReaper(); self.watchRun() }),
                    Row(label: fl ? "open the folder when done" : "open REAPER when done", right: (fl ? m.options.flOpen : m.options.reaperOpen) ? "ON" : "OFF",
                        ok: { [unowned self] in if fl { self.m.options.flOpen.toggle() } else { self.m.options.reaperOpen.toggle() } }),
                ]
                if !fl, let r = d.rebuilds.reaper { rows.append(Row(label: "open \(r)", ok: { NSWorkspace.shared.open(URL(fileURLWithPath: d.folder).appendingPathComponent(r)) })) }
                if fl, d.rebuilds.fl != nil { rows.append(Row(label: "show the folder", ok: { [unowned self] in self.m.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent("FL Studio")) })) }
                return rows
            }
            m.screen = fl ? .fl : .reaper
        }
    }

    func openAsk() {
        withSong { d in
            read("ASK CLAUDE", "Writes a breakdown of \(d.title): every note, the drums bar by bar, the chords, sound, mix and the recipe, in one file.\n\nDrag it into a chat in the Claude app and ask how to rebuild it. Add the SKILL once so Claude knows the format.",
                 ok: { [unowned self] in self.m.askClaude(); self.watchRun() }, okLabel: "OK writes it")
        }
    }

    /// Shows what a command prints, on the LCD, until it's done.
    func watchRun() {
        guard let r = m.run else { return }
        read(r.title, "", back: { [unowned self] in self.m.run = self.m.run?.running == true ? self.m.run : nil; self.home() })
        page?.title = "RUN:" + r.title
    }
}

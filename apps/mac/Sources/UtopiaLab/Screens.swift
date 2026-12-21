// SPDX-License-Identifier: GPL-3.0-or-later
// The home menu, the library, analyze, and the reading screens (guide, tutorials, genres, skill,
// example, options). Plain for now.
import AppKit
import SwiftUI

struct HomeView: View {
    @Environment(AppModel.self) private var m
    @State private var pick: Screen? = .library
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Head(title: "HOME", sub: m.slotted.map { "slotted: \($0.title)" })
            List(Screen.menu, selection: $pick) { s in
                HStack {
                    Text(s.label).font(.system(.body, design: .monospaced)).frame(width: 130, alignment: .leading)
                    Text(s.hint).foregroundStyle(.secondary)
                }
                .tag(s)
                .contentShape(Rectangle())
                .onTapGesture(count: 2) { m.open(s) }
            }
            .onKeyPress(.return) { if let p = pick { m.open(p) }; return .handled }
            Text("↑↓ move · return or double-click opens · esc comes back here · drop a track anywhere to analyze it")
                .font(.caption).foregroundStyle(.secondary).padding(.top, 8)
        }.padding(20)
    }
}

struct LibraryView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        VStack(alignment: .leading) {
            HStack {
                Head(title: "LIBRARY", sub: "\(m.songs.count) tapes · \(m.saveRoot.path)")
                Spacer()
                Button("Rescan") { m.rescan() }
                Button("Show in Finder") { m.reveal(m.saveRoot) }
            }
            List {
                if !m.waiting.isEmpty {
                    Section("WAITING TO BE READ") {
                        ForEach(m.waiting, id: \.self) { u in
                            HStack {
                                Image(systemName: "recordingtape").foregroundStyle(.secondary)
                                Text(u.deletingPathExtension().lastPathComponent)
                                Spacer()
                                Button("Analyze") { m.add(u) }.disabled(m.job != nil && m.job?.finished == false)
                                Button { m.waiting.removeAll { $0 == u } } label: { Image(systemName: "xmark") }.buttonStyle(.borderless)
                            }
                        }
                    }
                }
                Section("TAPES") {
                    if m.songs.isEmpty { Text("No tapes yet. Press + to take a track apart, or make the EXAMPLE.").foregroundStyle(.secondary) }
                    ForEach(m.songs) { s in
                        HStack {
                            Image(systemName: m.slotted?.folder == s.folder ? "recordingtape.circle.fill" : "recordingtape").foregroundStyle(m.slotted?.folder == s.folder ? m.accent : .secondary)
                            VStack(alignment: .leading) { Text(s.title).font(.headline); Text(s.meta).font(.caption).foregroundStyle(.secondary) }
                            Spacer()
                            if let l = s.lufs { Text(String(format: "%.1f LUFS", l)).font(.caption).foregroundStyle(.secondary) }
                            Button(m.slotted?.folder == s.folder ? "Slotted" : "Slot") { m.audio.tap(); m.slot(s) }.disabled(m.slotted?.folder == s.folder)
                            Button { m.slot(s); Task { while m.data == nil && m.slotted?.folder == s.folder { try? await Task.sleep(for: .milliseconds(100)) }; m.audio.play(from: 0); m.updateMusic() } } label: { Image(systemName: "play.fill") }.help("preview")
                            Button { m.reveal(s.folder) } label: { Image(systemName: "folder") }.help("show in Finder")
                            Button { m.confirmTrash = s } label: { Image(systemName: "trash") }.help("put in the Bin")
                        }
                        .contentShape(Rectangle())
                        .onTapGesture(count: 2) { m.slot(s); m.screen = .home }
                    }
                }
            }
        }.padding(20)
    }
}

struct AnalyzeView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        @Bindable var m = m
        if let j = m.job { JobView(j: j) } else {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Head(title: "ANALYZE", sub: "take a track apart: tempo, key, 808, drums, chords, melody, sound and mix")
                    HStack {
                        Button { m.pickTrack() } label: { Label("Pick a track…", systemImage: "plus.circle.fill") }.controlSize(.large).keyboardShortcut(.defaultAction)
                        Text("or drop one anywhere on the window").foregroundStyle(.secondary)
                    }
                    GroupBox("GENRE") { GenrePicker() }
                    GroupBox("HOW") {
                        Form {
                            Picker("stem model", selection: $m.options.model) {
                                Text("htdemucs (default)").tag("htdemucs"); Text("htdemucs_ft (better, about 4× slower)").tag("htdemucs_ft"); Text("bs-roformer-sw (6 stems)").tag("bs-roformer-sw")
                            }
                            Picker("passes", selection: $m.options.passes) { ForEach([1, 2, 4, 6, 8], id: \.self) { Text("\($0)").tag($0) } }
                            Toggle("split stems", isOn: $m.options.splitStems)
                            Toggle("split again (ignore saved stems)", isOn: $m.options.fresh)
                            Toggle("use the Mac’s GPU", isOn: $m.options.gpu)
                            Toggle("ping me when done", isOn: $m.options.notify)
                        }
                    }
                    Text(m.commandLine(m.analyzeArgs(URL(fileURLWithPath: "/song.mp3"))).replacingOccurrences(of: "/song.mp3", with: "<track>"))
                        .font(.system(.caption, design: .monospaced)).foregroundStyle(m.accent).textSelection(.enabled)
                }.padding(20)
            }
        }
    }
}

struct GenrePicker: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        @Bindable var m = m
        let genres = m.library?.genres ?? [:]
        VStack(alignment: .leading) {
            HStack {
                Picker("genre", selection: Binding(get: { m.options.genre ?? "" }, set: { m.options.genre = $0.isEmpty ? nil : $0; m.options.sub = nil })) {
                    Text("none (saved or skipped)").tag("")
                    ForEach(genres.keys.sorted(), id: \.self) { Text($0).tag($0) }
                }.frame(width: 300)
                Picker("sub-genre", selection: Binding(get: { m.options.sub ?? "" }, set: { m.options.sub = $0.isEmpty ? nil : $0 })) {
                    Text("none").tag("")
                    ForEach((genres[m.options.genre ?? ""] ?? [:]).keys.sorted(), id: \.self) { Text($0).tag($0) }
                }.frame(width: 260).disabled(m.options.genre == nil)
            }
            HStack {
                Text("styles")
                ForEach(m.library?.styles ?? [], id: \.self) { s in
                    Toggle(s, isOn: Binding(get: { m.options.styles.contains(s) }, set: { on in if on { m.options.styles.append(s) } else { m.options.styles.removeAll { $0 == s } } }))
                        .toggleStyle(.button)
                }
            }
        }.padding(4)
    }
}

struct JobView: View {
    @Environment(AppModel.self) private var m
    let j: Job
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Head(title: j.finished ? (j.failed ? "COULDN'T READ IT" : "DONE") : "ANALYSING", sub: j.track.lastPathComponent)
            ProgressView(value: j.progress)
            HStack(spacing: 6) {
                ForEach(Array(Job.steps.enumerated()), id: \.offset) { i, s in
                    Text(s).font(.system(.caption, design: .monospaced))
                        .padding(.horizontal, 6).padding(.vertical, 3)
                        .background(RoundedRectangle(cornerRadius: 4).fill(i < j.step || j.finished ? m.accent.opacity(0.35) : i == j.step ? m.accent.opacity(0.15) : .clear))
                        .overlay(RoundedRectangle(cornerRadius: 4).stroke(i == j.step && !j.finished ? m.accent : .secondary.opacity(0.3)))
                }
            }
            if !j.finished {
                TimelineView(.periodic(from: .now, by: 1)) { t in
                    Text("\(Job.quips[min(j.step, Job.quips.count - 1)])   \(clock(t.date.timeIntervalSince(j.started)))").foregroundStyle(.secondary)
                }
            }
            ScrollViewReader { sv in
                ScrollView {
                    VStack(alignment: .leading, spacing: 2) {
                        ForEach(Array(j.lines.suffix(400).enumerated()), id: \.offset) { i, l in Text(l).font(.system(.caption, design: .monospaced)).textSelection(.enabled).id(i) }
                    }.frame(maxWidth: .infinity, alignment: .leading)
                }.onChange(of: j.lines.count) { sv.scrollTo(min(j.lines.count, 400) - 1, anchor: .bottom) }
            }
            .padding(8).background(.black.opacity(0.25)).clipShape(RoundedRectangle(cornerRadius: 6))
            HStack {
                if j.finished {
                    if !j.failed { Button("OVERVIEW") { m.open(.overview) }; Button("NOTES") { m.open(.notes) }; Button("RECIPE") { m.open(.recipe) } }
                    Button("Analyze another") { m.clearJob() }
                    if let next = m.waiting.first { Button("Read \(next.deletingPathExtension().lastPathComponent) next") { m.clearJob(); m.add(next) } }
                } else {
                    Button("Stop", role: .destructive) { m.cancelJob() }
                }
            }
        }.padding(20)
    }
}

// ---------------------------------------------------------------- reading
struct ReadingList<Item: Hashable, Row: View, Detail: View>: View {
    let items: [Item]
    @ViewBuilder let row: (Item) -> Row
    @ViewBuilder let detail: (Item) -> Detail
    @State private var pick: Item?
    var body: some View {
        HSplitView {
            List(items, id: \.self, selection: $pick) { row($0).tag($0) }.frame(minWidth: 220, maxWidth: 300)
            ScrollView { if let p = pick ?? items.first { detail(p).frame(maxWidth: 680, alignment: .leading).padding(20) } }
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

struct GuideView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Head(title: "GUIDE", sub: "how to use it, chapter by chapter").padding([.top, .horizontal], 20)
            ReadingList(items: m.library?.guide ?? []) { c in Text("\(c.n). \(c.title)") } detail: { c in
                VStack(alignment: .leading, spacing: 10) { Text(c.title).font(.title2); Text(c.body).textSelection(.enabled) }
            }
        }
    }
}

struct TutorialsView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Head(title: "TUTORIALS", sub: "your own, from ~/Music/utopia.lab/tutorials")
                Spacer()
                Button("Show the folder") {
                    let dir = AppModel.defaultRoot.appendingPathComponent("tutorials")
                    try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true); m.reveal(dir)
                }
                Button("Reload") { Task { await m.loadLibrary() } }
            }.padding([.top, .horizontal], 20)
            if (m.library?.tutorials ?? []).isEmpty {
                Text("None yet. Write a tutorial as a .md file in that folder (run `utopia tutorials` for the template), then press Reload.").foregroundStyle(.secondary).padding(20)
            } else {
                ReadingList(items: m.library?.tutorials ?? []) { t in Text(t.title) } detail: { t in
                    VStack(alignment: .leading, spacing: 10) { Text(t.title).font(.title2); Text(t.body).textSelection(.enabled) }
                }
            }
        }
    }
}

struct GenresView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        let genres = m.library?.genres ?? [:]
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Head(title: "GENRES", sub: "pick one in ANALYZE and the analysis listens for that style")
                ForEach(genres.keys.sorted(), id: \.self) { g in
                    GroupBox(g) {
                        VStack(alignment: .leading, spacing: 10) {
                            ForEach((genres[g] ?? [:]).sorted(by: { $0.key < $1.key }), id: \.key) { name, sub in
                                VStack(alignment: .leading, spacing: 3) {
                                    HStack {
                                        Text(name).font(.headline)
                                        Text("\(sub.tempo.first ?? 0)–\(sub.tempo.last ?? 0) BPM\(sub.minor ? " · minor" : "")").foregroundStyle(.secondary)
                                        Spacer()
                                        Button("Use it") { m.options.genre = g; m.options.sub = name; m.open(.analyze) }
                                    }
                                    ForEach(sub.tips, id: \.self) { Text("· " + $0).font(.callout).foregroundStyle(.secondary) }
                                }
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading).padding(6)
                    }
                }
                GroupBox("STYLES") { Text((m.library?.styles ?? []).joined(separator: " · ")).frame(maxWidth: .infinity, alignment: .leading).padding(6) }
            }.padding(20)
        }
    }
}

struct ExampleView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Head(title: "EXAMPLE", sub: "a 30-second test track to try it on, made by the engine")
            Button("Make the example track") { m.makeExample() }.disabled(m.run?.running == true)
            if let t = m.exampleTrack {
                Text(t.path).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                HStack { Button("Analyze it") { m.add(t) }; Button("Show in Finder") { m.reveal(t) } }
            }
        }.padding(20)
    }
}

struct SkillView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Head(title: "SKILL", sub: "teach Claude to read utopia.lab breakdowns")
            ForEach(Array((m.library?.skill ?? []).enumerated()), id: \.offset) { i, s in Text("\(i + 1). \(s)").textSelection(.enabled) }
            Button("Make the skill") { m.makeSkill() }.disabled(m.run?.running == true)
        }.padding(20)
    }
}

struct OptionsView: View {
    @Environment(AppModel.self) private var m
    @State private var enginePath = UserDefaults.standard.string(forKey: "enginePath") ?? ""
    var body: some View {
        @Bindable var m = m
        Form {
            Section("LOOK") {
                Picker("body", selection: $m.options.body) { ForEach(BODIES, id: \.self) { Text($0).tag($0) } }
                Picker("light", selection: $m.options.light) {
                    ForEach(Array(LIGHTS.enumerated()), id: \.offset) { i, l in Text(l.name).tag(i) }
                }
                HStack {
                    Slider(value: $m.options.tone, in: -1...1, step: 0.1) { Text("tone") } minimumValueLabel: { Text(LIGHTS[m.options.light].dark.0).font(.caption) } maximumValueLabel: { Text(LIGHTS[m.options.light].light.0).font(.caption) }
                    RoundedRectangle(cornerRadius: 4).fill(m.accent).frame(width: 30, height: 18)
                }
                Slider(value: $m.options.glow, in: 0.3...1.8, step: 0.1) { Text("glow") }
                Toggle("dark keys glow", isOn: $m.options.glowDark)
                Toggle("under-glow", isOn: $m.options.underglow)
                HStack { Text("$ utopia accent \(CLI_ACCENTS[m.accentHex] ?? m.accentHex)").font(.system(.caption, design: .monospaced)).foregroundStyle(m.accent); Spacer(); Button("Use this colour in Terminal too") { m.setTerminalAccent() } }
            }
            Section("FUN") {
                Picker("easter eggs", selection: $m.options.eggs) { ForEach(["often", "normal", "off"], id: \.self) { Text($0).tag($0) } }
                Toggle("sounds (the thunks and clicks)", isOn: $m.options.sounds)
                Toggle("home music", isOn: Binding(get: { m.options.music }, set: { _ in m.toggleMusic() }))
            }
            Section("SAVING") {
                HStack {
                    Text("save to"); Text(m.options.saveDir).font(.system(.body, design: .monospaced)).foregroundStyle(.secondary)
                    Spacer()
                    Button("Change…") {
                        let p = NSOpenPanel(); p.canChooseDirectories = true; p.canChooseFiles = false; p.canCreateDirectories = true
                        if p.runModal() == .OK, let u = p.url { m.options.saveDir = u.path; m.rescan() }
                    }
                    Button("Default") { m.options.saveDir = "~/Music/utopia.lab"; m.rescan() }
                }
                Toggle("ask where to save, before each analysis", isOn: $m.options.askSave)
            }
            Section("ENGINE") {
                Text(Engine.shared.utopia?.path ?? "not found").font(.system(.caption, design: .monospaced)).foregroundStyle(.secondary)
                HStack {
                    TextField("path to utopia (leave empty to find it)", text: $enginePath)
                    Button("Set") { UserDefaults.standard.set(enginePath.isEmpty ? nil : enginePath, forKey: "enginePath"); m.rescan() }
                }
            }
        }.formStyle(.grouped).padding(.horizontal, 10)
    }
}

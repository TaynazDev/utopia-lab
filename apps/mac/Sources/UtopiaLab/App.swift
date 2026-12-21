// SPDX-License-Identifier: GPL-3.0-or-later
// utopia.lab for the Mac: the window and its frame. Plain on purpose for now: functionality first,
// the 3D device goes on top later.
import AppKit
import SwiftUI

@main
struct UtopiaLabApp: App {
    @State private var model: AppModel
    @State private var ui: DeviceUI
    @AppStorage("plainWindow") private var plain = false

    init() {
        Fonts.register()
        let m = AppModel(); _model = State(initialValue: m); _ui = State(initialValue: DeviceUI(m))
        NSApplication.shared.setActivationPolicy(.regular)
        DispatchQueue.main.async { NSApp.activate(ignoringOtherApps: true) }
    }

    var body: some Scene {
        WindowGroup("utopia.lab") {
            Group {
                if plain { ContentView() } else {
                    DeviceView(ui: ui)
                        .onChange(of: model.message) { if let msg = model.message { ui.say(msg); model.message = nil } }
                }
            }
                .environment(model)
                .frame(minWidth: 900, minHeight: 520)
                .preferredColorScheme(.dark)
                .tint(model.accent)
                .containerBackground(.clear, for: .window)   // no box: the device floats over the desktop
        }
        .windowStyle(.hiddenTitleBar)
        .defaultSize(width: 1100, height: 620)   // about the device's shape, so there's little empty space
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("Analyze a Track…") { model.pickTrack() }.keyboardShortcut("o")
            }
            CommandMenu("Tape") {
                Button(model.audio.playing ? "Stop" : "Play") { model.togglePlay() }.keyboardShortcut("p")
                Button("Eject") { model.eject() }.keyboardShortcut("e").disabled(model.slotted == nil)
                Button("Home") { model.back() }.keyboardShortcut("h", modifiers: [.command, .shift])
                Divider()
                Button(model.options.music ? "Music Off" : "Music On") { model.toggleMusic() }.keyboardShortcut("m", modifiers: [.command, .shift])
            }
            CommandGroup(after: .sidebar) {
                Toggle("Plain Window (for testing)", isOn: $plain)
            }
        }
    }
}

struct ContentView: View {
    @Environment(AppModel.self) private var m

    var body: some View {
        @Bindable var m = m
        NavigationSplitView {
            Sidebar().navigationSplitViewColumnWidth(min: 190, ideal: 210)
        } detail: {
            VStack(spacing: 0) {
                TopBar()
                Divider()
                Group {
                    if !m.engineFound { EngineMissingView() } else { ScreenView(screen: m.screen) }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                if m.run != nil { RunPanel() }
            }
        }
        .dropDestination(for: URL.self) { urls, _ in
            guard let u = urls.first else { return false }
            m.add(u); return true
        }
        .onKeyPress(.escape) { if m.screen != .home { m.back(); return .handled }; return .ignored }
        .alert("utopia.lab", isPresented: Binding(get: { m.message != nil }, set: { if !$0 { m.message = nil } })) {
            Button("OK") { m.message = nil }
        } message: { Text(m.message ?? "") }
        .sheet(item: Binding(get: { m.confirmSave.map(Pending.init) }, set: { m.confirmSave = $0?.url })) { p in SaveSheet(track: p.url) }
        .confirmationDialog("Put \(m.confirmTrash?.title ?? "") in the Bin?", isPresented: Binding(get: { m.confirmTrash != nil }, set: { if !$0 { m.confirmTrash = nil } })) {
            Button("Put in the Bin", role: .destructive) { if let s = m.confirmTrash { m.trash(s) }; m.confirmTrash = nil }
        } message: { Text("Its whole results folder goes: stems, MIDI, rebuilds. You can put it back from the Bin in Finder.") }
    }
}

struct Pending: Identifiable { let url: URL; var id: String { url.path } }

struct Sidebar: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        List(selection: Binding(get: { m.screen }, set: { if let s = $0 { m.open(s) } })) {
            Section("UTOPIA") {
                Label("HOME", systemImage: "house").tag(Screen.home)
            }
            Section("COMMANDS") {
                Label("ANALYZE", systemImage: "waveform").tag(Screen.analyze)
                Label("RECIPE", systemImage: "list.bullet").tag(Screen.recipe)
                Label("REAPER", systemImage: "slider.horizontal.3").tag(Screen.reaper)
                Label("FL STUDIO", systemImage: "folder").tag(Screen.fl)
                Label("ASK CLAUDE", systemImage: "text.bubble").tag(Screen.ask)
            }
            Section("MENU") {
                ForEach(Screen.menu.filter { $0 != .recipe }) { s in Text(s.label).tag(s) }
            }
        }
    }
}

/// The strip across the top: the tape in the slot, BPM / KEY / LUFS, the analysis, and the + PLAY MUSIC EJECT keys.
struct TopBar: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        HStack(spacing: 14) {
            VStack(alignment: .leading, spacing: 2) {
                Text(m.slotted?.title ?? "no tape").font(.headline)
                Text(m.slotted?.meta ?? "slot a tape from LIBRARY, or press + for a new track").font(.caption).foregroundStyle(.secondary)
            }
            if m.loading { ProgressView().controlSize(.small) }
            Spacer()
            if let j = m.job, !j.finished {
                Button { m.screen = .analyze } label: {
                    HStack { ProgressView(value: j.progress).frame(width: 90); Text("reading \(j.name) \(Int(j.progress * 100))%").font(.caption) }
                }.buttonStyle(.plain)
            }
            Readout(name: "BPM", value: m.slotted?.bpm.map { String(Int($0.rounded())) })
            Readout(name: "KEY", value: m.slotted?.shortKey)
            Readout(name: "LUFS", value: m.slotted?.lufs.map { String(format: "%.1f", $0) })
            Button { m.pickTrack() } label: { Image(systemName: "plus.circle.fill").font(.title2) }.buttonStyle(.plain).foregroundStyle(m.accent).help("analyze a new track")
            Toggle(isOn: Binding(get: { m.audio.playing }, set: { _ in m.togglePlay() })) { Image(systemName: "play.fill") }
                .toggleStyle(.button).disabled(m.data == nil).help("play the song (its stems together)")
            Toggle(isOn: Binding(get: { m.options.music }, set: { _ in m.toggleMusic() })) { Image(systemName: "music.note") }
                .toggleStyle(.button).help("the home music")
            Button { m.eject() } label: { Image(systemName: "eject.fill") }.disabled(m.slotted == nil).help("eject the tape")
        }
        .padding(.horizontal, 16).padding(.vertical, 10)
    }
}

struct Readout: View {
    @Environment(AppModel.self) private var m
    let name: String; let value: String?
    var body: some View {
        VStack(spacing: 0) {
            Text(name).font(.system(size: 9, weight: .semibold)).foregroundStyle(.secondary)
            Text(value ?? "--").font(.system(.title3, design: .monospaced)).foregroundStyle(value == nil ? .secondary : m.accent)
        }.frame(minWidth: 52)
    }
}

/// What the engine prints while a command runs.
struct RunPanel: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        if let r = m.run {
            VStack(alignment: .leading, spacing: 6) {
                HStack {
                    if r.running { ProgressView().controlSize(.small) } else { Image(systemName: r.code == 0 ? "checkmark.circle.fill" : "xmark.octagon.fill").foregroundStyle(r.code == 0 ? m.accent : .red) }
                    Text(r.title).font(.headline)
                    Spacer()
                    if !r.running { Button("Close") { m.run = nil } }
                }
                ScrollViewReader { sv in
                    ScrollView {
                        VStack(alignment: .leading, spacing: 2) {
                            ForEach(Array(r.lines.suffix(300).enumerated()), id: \.offset) { i, l in Text(l).font(.system(.caption, design: .monospaced)).textSelection(.enabled).id(i) }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .onChange(of: r.lines.count) { sv.scrollTo(min(r.lines.count, 300) - 1, anchor: .bottom) }
                }.frame(height: 130)
            }
            .padding(12).background(.black.opacity(0.25))
        }
    }
}

struct SaveSheet: View {
    @Environment(AppModel.self) private var m
    @Environment(\.dismiss) private var dismiss
    let track: URL
    @State private var dontAsk = false
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("SAVE").font(.headline).foregroundStyle(m.accent)
            Text("\(track.lastPathComponent) will be taken apart and saved to:")
            Text(m.resultsFolder(for: track).path).font(.system(.body, design: .monospaced)).textSelection(.enabled)
            Toggle("don’t show this again", isOn: $dontAsk)
            HStack {
                Button("Change folder…") {
                    let p = NSOpenPanel(); p.canChooseDirectories = true; p.canChooseFiles = false; p.canCreateDirectories = true
                    if p.runModal() == .OK, let u = p.url { m.options.saveDir = u.path }
                }
                Spacer()
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction)
                Button("Save here") {
                    if dontAsk { m.options.askSave = false }
                    let t = track; dismiss(); m.analyze(t)
                }.keyboardShortcut(.defaultAction)
            }
        }.padding(22).frame(width: 520)
    }
}

struct EngineMissingView: View {
    @Environment(AppModel.self) private var m
    @State private var path = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Can't find the utopia engine").font(.title2)
            Text("The app runs the same engine as the `utopia` command. Install it (see the README), or paste where `utopia` is: run `which utopia` in Terminal to find it.")
                .foregroundStyle(.secondary)
            HStack {
                TextField("/path/to/utopia", text: $path).textFieldStyle(.roundedBorder).frame(width: 420)
                Button("Use it") { UserDefaults.standard.set(path, forKey: "enginePath"); m.rescan(); Task { await m.loadLibrary() }; m.screen = .home }
            }
        }.padding(30)
    }
}

/// Which screen to show.
struct ScreenView: View {
    let screen: Screen
    var body: some View {
        switch screen {
        case .home: HomeView()
        case .library: LibraryView()
        case .analyze: AnalyzeView()
        case .overview: SongGate { OverviewView(d: $0) }
        case .learn: SongGate { LearnView(d: $0) }
        case .rebuilds: RebuildsView()
        case .notes: SongGate { NotesView(d: $0) }
        case .stems: SongGate { StemsView(d: $0) }
        case .mix: SongGate { MixView(d: $0) }
        case .sounds: SongGate { SoundsView(d: $0) }
        case .recipe: SongGate { RecipeView(d: $0) }
        case .sample: SongGate { SampleView(d: $0) }
        case .guide: GuideView()
        case .tutorials: TutorialsView()
        case .genres: GenresView()
        case .example: ExampleView()
        case .skill: SkillView()
        case .options: OptionsView()
        case .reaper: SongGate { RebuildCommandView(d: $0, fl: false) }
        case .fl: SongGate { RebuildCommandView(d: $0, fl: true) }
        case .ask: SongGate { AskView(d: $0) }
        }
    }
}

/// Shows its content once the slotted song's results are loaded.
struct SongGate<Content: View>: View {
    @Environment(AppModel.self) private var m
    @ViewBuilder let content: (SongData) -> Content
    var body: some View {
        if let d = m.data { content(d) }
        else if let e = m.dataError { VStack(alignment: .leading) { Text("Couldn't read this tape").font(.title3); Text(e).foregroundStyle(.secondary); Button("Try again") { Task { await m.loadData(fresh: true) } } }.padding(24) }
        else if m.slotted == nil { Text("Slot a tape first: pick one in LIBRARY.").foregroundStyle(.secondary).padding(24) }
        else { ProgressView("reading the tape…").padding(24) }
    }
}

/// A screen's title row.
struct Head: View {
    @Environment(AppModel.self) private var m
    let title: String; var sub: String? = nil
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.system(.title2, design: .monospaced)).foregroundStyle(m.accent)
            if let sub { Text(sub).foregroundStyle(.secondary) }
        }.padding(.bottom, 8)
    }
}

// SPDX-License-Identifier: GPL-3.0-or-later
// The app's state and everything it can do. Views only read this and call it, so the plain window
// today and the 3D device later drive the same app.
import AppKit
import Foundation
import Observation
import SwiftUI
import UserNotifications

enum Screen: String, CaseIterable, Identifiable, Hashable {
    case home, library, overview, learn, rebuilds, notes, stems, mix, sounds, recipe, sample, guide, tutorials, genres, example, skill, options
    case analyze, reaper, fl, ask
    var id: String { rawValue }

    static let menu: [Screen] = [.library, .overview, .learn, .rebuilds, .notes, .stems, .mix, .sounds, .recipe, .sample, .guide, .tutorials, .genres, .example, .skill, .options]
    static let commands: [Screen] = [.analyze, .recipe, .reaper, .fl]

    var label: String {
        switch self {
        case .fl: return "FL STUDIO"
        case .ask: return "ASK CLAUDE"
        default: return rawValue.uppercased()
        }
    }
    var hint: String {
        switch self {
        case .home: return "the home menu"
        case .library: return "every tape you own"
        case .overview: return "the whole song at a glance"
        case .learn: return "lessons built from your songs"
        case .rebuilds: return "your remakes next to the real thing"
        case .notes: return "every note, bar by bar"
        case .stems: return "every stem on its own fader"
        case .mix: return "how loud, how wide, where the bass sits"
        case .sounds: return "the 808 and synths, knob by knob"
        case .recipe: return "rebuild it step by step, ticking each off"
        case .sample: return "cut a hit into a Vital sampler"
        case .guide: return "how to use it, chapter by chapter"
        case .tutorials: return "your own tutorials"
        case .genres: return "the styles that tune the analysis"
        case .example: return "make a 30-second test track"
        case .skill: return "teach Claude to read breakdowns"
        case .options: return "body, lights and sounds"
        case .analyze: return "take a track apart"
        case .reaper: return "build the REAPER project"
        case .fl: return "make the FL Studio folder"
        case .ask: return "a breakdown to give to Claude"
        }
    }
    /// Screens that need a slotted song.
    var needsSong: Bool { [.overview, .learn, .notes, .stems, .mix, .sounds, .recipe, .sample, .reaper, .fl, .ask].contains(self) }
}

/// The light colours: each has a darker and a lighter end, set by the tone.
struct Light { let name: String; let mid: String; let dark: (String, String); let light: (String, String) }
let LIGHTS: [Light] = [
    Light(name: "violet", mid: "#8b5cff", dark: ("ultraviolet", "#7048ff"), light: ("orchid", "#d670e6")),
    Light(name: "magenta", mid: "#ec48c4", dark: ("plum", "#a01f8c"), light: ("lavender", "#f6b2ea")),
    Light(name: "pink", mid: "#ff4fa3", dark: ("raspberry", "#c8186e"), light: ("bubblegum", "#ffa3cf")),
    Light(name: "red", mid: "#ff3b3b", dark: ("crimson", "#b8141e"), light: ("coral", "#ff8a80")),
    Light(name: "amber", mid: "#ffb02e", dark: ("rust", "#d0600c"), light: ("lemon", "#ffe27a")),
    Light(name: "mint", mid: "#40d6a8", dark: ("emerald", "#12965a"), light: ("seafoam", "#a6f2d6")),
    Light(name: "cyan", mid: "#22d3ee", dark: ("teal", "#0b8fa6"), light: ("ice", "#a6f0fb")),
    Light(name: "blue", mid: "#528cff", dark: ("cobalt", "#1c4fd6"), light: ("sky", "#9cc4ff")),
    Light(name: "white", mid: "#f4f1ff", dark: ("warm", "#ffd9a8"), light: ("cold", "#cfe0ff")),
]
/// The colours the CLI knows by name (engine/utopialab/style.py), for `utopia accent`.
let CLI_ACCENTS = ["#7048ff": "ultraviolet", "#d670e6": "orchid", "#ec48c4": "magenta", "#528cff": "blue", "#40d6a8": "mint", "#ffb02e": "amber", "#9d6cff": "violet"]
let BODIES = ["graphite", "light", "silver", "starlight", "space grey", "midnight", "cherry", "sage", "cream", "cobalt"]

func hex(_ s: String) -> (Double, Double, Double) {
    let v = Int(s.dropFirst(), radix: 16) ?? 0
    return (Double((v >> 16) & 255) / 255, Double((v >> 8) & 255) / 255, Double(v & 255) / 255)
}
func mixHex(_ a: String, _ b: String, _ t: Double) -> String {
    let (r1, g1, b1) = hex(a), (r2, g2, b2) = hex(b)
    let f = { (x: Double, y: Double) in String(format: "%02x", Int(((x + (y - x) * t) * 255).rounded())) }
    return "#" + f(r1, r2) + f(g1, g2) + f(b1, b2)
}

struct Options: Codable, Equatable {
    var light = 0, tone = 0.0, body = "graphite", glow = 1.0, glowDark = false, underglow = true, eggs = "often"
    var sounds = true, music = true, saveDir = "~/Music/utopia.lab", askSave = true
    // analyze
    var genre: String? = nil, sub: String? = nil, styles: [String] = [], model = "htdemucs", passes = 4
    var splitStems = true, fresh = false, gpu = true, notify = true
    // commands
    var reaperOpen = true, flOpen = true
}

/// One analysis, running in the engine.
struct Job {
    static let steps = ["STEMS", "808", "TEMPO", "KEY", "DRUMS", "NOTES", "VOCALS", "MIX", "VITAL"]
    static let quips = ["pulling the drums out of the mix…", "untangling the 808…", "counting to four, very carefully…", "humming until it sounds like home…",
                        "asking the hi-hats nicely…", "stacking the chords back up…", "following the singer…", "checking who is loudest…", "turning knobs in Vital…"]
    let track: URL
    var name: String { track.deletingPathExtension().lastPathComponent }
    var lines: [String] = []
    var step = 0
    var started = Date()
    var process: Process?
    var finished = false
    var failed = false

    /// Which step a line from the engine means (pipeline.py's say() lines).
    static func step(of line: String) -> Int? {
        let l = line.lowercased()
        if l.hasPrefix("splitting stems") || l.hasPrefix("splitting the synths") || l.hasPrefix("stems done") { return 0 }
        if l.hasPrefix("tracing the 808") { return 1 }
        if l.hasPrefix("reading the tempo") { return 2 }
        if l.hasPrefix("finding the key") { return 3 }
        if l.hasPrefix("finding the drum") || l.hasPrefix("splitting the drums") { return 4 }
        if l.hasPrefix("reading the") && l.contains("notes") { return 5 }
        if l.hasPrefix("reading the vocal") { return 6 }
        if l.hasPrefix("measuring the mix") { return 7 }
        if l.hasPrefix("making the vital") { return 8 }
        return nil
    }
    var progress: Double { finished ? 1 : Double(step) / Double(Job.steps.count) }
}

/// A command the engine is running for a song (REAPER, FL, sample, Ask Claude, example, skill).
struct Run { let title: String; var lines: [String] = []; var running = true; var code: Int32 = 0 }

@MainActor @Observable
final class AppModel {
    var screen: Screen = .home { didSet { screenChanged(from: oldValue) } }
    var cursor = 0  // the home menu's row, for the keys
    var songs: [Song] = []
    var slotted: Song?
    var data: SongData?
    var dataError: String?
    var loading = false
    var library: LibraryData?
    var options = Options() { didSet { if options != oldValue { saveOptions(); audio.soundsOn = options.sounds } } }
    var job: Job?
    var waiting: [URL] = [] { didSet { UserDefaults.standard.set(waiting.map(\.path), forKey: "waiting") } }
    var run: Run?
    var message: String?
    var confirmSave: URL?   // a track waiting on "this will be saved to…"
    var confirmTrash: Song?
    let audio = Audio()
    var engineFound: Bool { Engine.shared.utopia != nil }

    init() {
        if let d = UserDefaults.standard.data(forKey: "options"), let o = try? JSONDecoder().decode(Options.self, from: d) { options = o }
        audio.soundsOn = options.sounds
        waiting = (UserDefaults.standard.stringArray(forKey: "waiting") ?? []).map { URL(fileURLWithPath: $0) }.filter { FileManager.default.fileExists(atPath: $0.path) }
        rescan()
        if let last = UserDefaults.standard.string(forKey: "slotted"), let s = songs.first(where: { $0.folder.path == last }) { slot(s) }
        Task { await loadLibrary() }
        updateMusic()
        giveExampleTape()
        if let screen = UserDefaults.standard.string(forKey: "screen").flatMap(Screen.init(rawValue:)) { self.screen = screen }
        if let name = UserDefaults.standard.string(forKey: "slot"), let s = songs.first(where: { $0.title == name }) { slot(s) }
        if SelfTest.folder != nil { Task { @MainActor in await SelfTest.run(self) } }
        Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { [weak self] _ in Task { @MainActor in self?.audio.tick() } }
    }

    // ---------------------------------------------------------------- options and colour
    var testing = false  // the self-test never saves its options
    private func saveOptions() { if testing { return }; if let d = try? JSONEncoder().encode(options) { UserDefaults.standard.set(d, forKey: "options") } }

    var accentHex: String {
        if let c = impAccent { return c }
        let l = LIGHTS[options.light], t = options.tone
        return t < 0 ? mixHex(l.mid, l.dark.1, -t) : mixHex(l.mid, l.light.1, t)
    }
    /// The imp's colours, while he's on the device: never saved, and yours come back when he goes.
    var impAccent: String?
    var impBody: String?
    var bodyName: String { impBody ?? options.body }
    func impColours(_ c: String?) {
        impAccent = c
        if c != nil { impBody = BODY.keys.filter { $0 != options.body && $0 != impBody }.randomElement() } else { impBody = nil }
    }
    var accent: Color { let (r, g, b) = hex(accentHex); return Color(red: r, green: g, blue: b) }
    var toneName: String {
        let l = LIGHTS[options.light]
        return options.tone <= -0.5 ? l.dark.0 : options.tone >= 0.5 ? l.light.0 : l.name
    }

    var saveRoot: URL { URL(fileURLWithPath: (options.saveDir as NSString).expandingTildeInPath) }
    static let defaultRoot = URL(fileURLWithPath: ("~/Music/utopia.lab" as NSString).expandingTildeInPath)

    // ---------------------------------------------------------------- navigation
    func open(_ s: Screen) {
        audio.tap()
        if s.needsSong && slotted == nil { message = "Slot a tape first: pick one in LIBRARY."; screen = .library; return }
        screen = s
    }

    func back() { audio.tap(); screen = .home }

    private func screenChanged(from old: Screen) {
        if old == .stems || old == .notes || old == .learn || old == .sample || old == .overview { if screen != old { audio.stop() } }
        updateMusic()
    }

    func updateMusic() { audio.homeMusic(options.music && screen == .home && !audio.playing) }

    func toggleMusic() { options.music.toggle(); updateMusic() }

    // ---------------------------------------------------------------- library
    func rescan() {
        var roots = [AppModel.defaultRoot]
        if saveRoot != AppModel.defaultRoot { roots.append(saveRoot) }
        songs = Song.scan(roots)
        if let s = slotted { slotted = songs.first { $0.folder == s.folder } }
    }

    func slot(_ s: Song) {
        guard slotted?.folder != s.folder || data == nil else { return }
        audio.stop(); audio.unload()
        slotted = s; data = nil; dataError = nil
        if !testing { UserDefaults.standard.set(s.folder.path, forKey: "slotted") }
        Task { await loadData() }
    }

    func eject() { audio.tap(); audio.stop(); audio.unload(); slotted = nil; data = nil; if !testing { UserDefaults.standard.removeObject(forKey: "slotted") } }

    func loadData(fresh: Bool = false) async {
        guard let s = slotted else { return }
        if fresh { try? FileManager.default.contentsOfDirectory(at: Cache.dir, includingPropertiesForKeys: nil).filter { $0.lastPathComponent.hasPrefix(s.title + "-") }.forEach { try? FileManager.default.removeItem(at: $0) } }
        loading = true; defer { loading = false }
        do {
            let d = try await Cache.song(s)
            guard slotted?.folder == s.folder else { return }
            data = d
            audio.load(d.stems, folder: d.folder)
        } catch { dataError = error.localizedDescription }
    }

    func loadLibrary() async {
        if let d = try? await Engine.shared.appdata(["library"]) { library = try? JSONDecoder().decode(LibraryData.self, from: d) }
    }

    func trash(_ s: Song) {
        if slotted?.folder == s.folder { eject() }
        do { try FileManager.default.trashItem(at: s.folder, resultingItemURL: nil); message = "\(s.title) is in the Bin. Put it back from Finder if you change your mind." }
        catch { message = error.localizedDescription }
        rescan()
    }

    func reveal(_ url: URL) { NSWorkspace.shared.activateFileViewerSelecting([url]) }

    // ---------------------------------------------------------------- play
    func togglePlay() {
        if audio.playing { audio.stop() } else if data != nil { audio.play(from: audio.from >= audio.length - 0.5 ? 0 : audio.from) }
        updateMusic()
    }

    // ---------------------------------------------------------------- analyze
    /// The + key: pick a track. Mid-analysis it becomes a waiting tape (one song at a time, no queue).
    func pickTrack() {
        let p = NSOpenPanel()
        p.allowedContentTypes = [.audio]; p.allowsMultipleSelection = false; p.message = "Pick a track to take apart"
        if p.runModal() == .OK, let u = p.url { add(u) }
    }

    func add(_ track: URL) {
        if job != nil && !(job!.finished) {
            if !waiting.contains(track) { waiting.append(track) }
            message = "Still reading \(job!.name). \(track.deletingPathExtension().lastPathComponent) is waiting on the pile: start it when this one's done."
            return
        }
        screen = .analyze
        if options.askSave { confirmSave = track } else { analyze(track) }
    }

    func resultsFolder(for track: URL) -> URL {
        let name = String(track.deletingPathExtension().lastPathComponent.map { $0.isLetter || $0.isNumber || " -_.".contains($0) ? $0 : "_" }).trimmingCharacters(in: .whitespaces)
        return saveRoot.appendingPathComponent(name.isEmpty ? "track" : name)
    }

    func analyzeArgs(_ track: URL) -> [String] {
        var a = ["analyze", track.path]
        if saveRoot != AppModel.defaultRoot { a += ["--out", resultsFolder(for: track).path] }
        if !options.splitStems { a.append("--no-stems") }
        if options.fresh { a.append("--fresh") }
        if options.model != "htdemucs" { a += ["--model", options.model] }
        if !options.gpu { a += ["--device", "cpu"] }
        if options.passes != 4 { a += ["--passes", String(options.passes)] }
        if let g = options.genre { a += ["--genre", g] }
        if let s = options.sub { a += ["--sub-genre", s] }
        if !options.styles.isEmpty { a += ["--style", options.styles.joined(separator: ",")] }
        return a
    }

    func commandLine(_ args: [String]) -> String {
        "$ utopia " + args.map { $0.contains(" ") || $0.contains("(") ? "\"\($0)\"" : $0 }.joined(separator: " ")
    }

    func analyze(_ track: URL) {
        waiting.removeAll { $0 == track }
        job = Job(track: track)
        let args = analyzeArgs(track)
        if options.notify { askToNotify() }
        // reading takes minutes: the Mac stays awake for it (the screen may still turn off), and the app isn't paused behind it
        let awake = ProcessInfo.processInfo.beginActivity(options: .userInitiated, reason: "Reading \(track.lastPathComponent)")
        Task {
            defer { ProcessInfo.processInfo.endActivity(awake) }
            do {
                let code = try await Engine.shared.run(args, started: { p in Task { @MainActor in self.job?.process = p } }) { line in
                    Task { @MainActor in
                        guard self.job != nil else { return }
                        self.job!.lines.append(line)
                        if let s = Job.step(of: line) { self.job!.step = max(self.job!.step, s) }
                    }
                }
                try? await Task.sleep(for: .milliseconds(100))
                finishJob(ok: code == 0)
            } catch { job?.lines.append(error.localizedDescription); finishJob(ok: false) }
        }
    }

    private func finishJob(ok: Bool) {
        guard var j = job else { return }
        j.finished = true; j.failed = !ok; job = j
        audio.cli(ok ? "done" : "error")
        rescan()
        if ok, let s = songs.first(where: { $0.folder.standardizedFileURL == resultsFolder(for: j.track).standardizedFileURL }) ?? songs.first(where: { $0.title == j.name }) {
            slotted = nil; slot(s)
            notify("\(s.title) is ready", s.meta)
        } else if !ok { notify("Couldn't read \(j.name)", j.lines.last ?? "") }
    }

    func cancelJob() { job?.process?.terminate(); job?.lines.append("stopped"); }

    func clearJob() { if job?.finished == true || job?.process?.isRunning == false { job = nil } }

    private func askToNotify() {
        guard Bundle.main.bundleIdentifier != nil else { return }
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in }
    }

    private func notify(_ title: String, _ body: String) {
        guard options.notify, Bundle.main.bundleIdentifier != nil, !NSApp.isActive else { return }
        let c = UNMutableNotificationContent(); c.title = title; c.body = body
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
    }

    // ---------------------------------------------------------------- the other commands, on the slotted song
    /// Runs `utopia <command>` on the slotted song, showing what it prints.
    func command(_ title: String, _ args: [String], reload: Bool = false, then: ((Run) -> Void)? = nil) {
        guard run?.running != true else { message = "Wait for \(run!.title) to finish."; return }
        run = Run(title: title)
        Task {
            let code: Int32
            do {
                code = try await Engine.shared.run(args) { line in Task { @MainActor in self.run?.lines.append(line) } }
            } catch { run?.lines.append(error.localizedDescription); code = -1 }
            try? await Task.sleep(for: .milliseconds(100))
            run?.running = false; run?.code = code
            audio.cli(code == 0 ? "done" : "error")
            if reload { await loadData(fresh: true) }
            if let r = run { then?(r) }
        }
    }

    func songArgs(_ cmd: String) -> [String]? {
        guard let s = slotted else { return nil }
        return [cmd, s.title, "--out", s.folder.path]
    }

    func buildReaper() { if var a = songArgs("reaper") { if options.reaperOpen { a.append("--open") }; command("REAPER", a, reload: true) } }
    func buildFL() { if var a = songArgs("fl") { if options.flOpen { a.append("--open") }; command("FL STUDIO", a, reload: true) } }
    func sample(from source: String) { if let a = songArgs("sample") { command("SAMPLE", a + ["--from", source]) } }
    func askClaude() {
        guard let a = songArgs("claude"), let s = slotted else { return }
        command("ASK CLAUDE", a) { [weak self] r in
            guard r.code == 0 else { return }
            let file = (try? FileManager.default.contentsOfDirectory(at: s.folder, includingPropertiesForKeys: [.contentModificationDateKey]))?
                .filter { $0.pathExtension == "md" && $0.lastPathComponent.contains("breakdown") }.first
            if let file { self?.reveal(file) }
        }
    }
    func makeExample() {
        let file = AppModel.defaultRoot.appendingPathComponent("example_track.wav")
        try? FileManager.default.createDirectory(at: AppModel.defaultRoot, withIntermediateDirectories: true)
        command("EXAMPLE", ["example", file.path]) { [weak self] r in if r.code == 0 { self?.exampleTrack = file } }
    }
    var exampleTrack: URL?
    /// The free tape: on first launch the CLI makes its example track (an original, made in code) and analyzes it,
    /// so there's a tape to try everything on before you add your own. Once only; trash it and it stays gone.
    func giveExampleTape() {
        guard !testing, !UserDefaults.standard.bool(forKey: "gaveExample"), !songs.contains(where: { $0.title.lowercased().hasPrefix("example") }) else { return }
        UserDefaults.standard.set(true, forKey: "gaveExample")
        let file = AppModel.defaultRoot.appendingPathComponent("example_track.wav")
        try? FileManager.default.createDirectory(at: AppModel.defaultRoot, withIntermediateDirectories: true)
        command("EXAMPLE", ["example", file.path]) { [weak self] r in if r.code == 0 { self?.exampleTrack = file; self?.analyze(file) } }
    }
    func makeSkill() {
        command("SKILL", ["skill"]) { [weak self] r in
            if r.code == 0 {
                let zip = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Music/utopia.lab/utopia-lab-skill.zip")
                if FileManager.default.fileExists(atPath: zip.path) { self?.reveal(zip) }
            }
        }
    }
    func setTerminalAccent() {
        let name = CLI_ACCENTS[accentHex] ?? accentHex
        command("ACCENT", ["accent", name])
    }

    // ---------------------------------------------------------------- recipe ticks, saved per song
    func ticks(_ title: String) -> Set<Int> { Set(UserDefaults.standard.array(forKey: "utopia.rebuild.\(title)") as? [Int] ?? []) }
    func setTick(_ title: String, _ i: Int, _ on: Bool) {
        var t = ticks(title); if on { t.insert(i) } else { t.remove(i) }
        UserDefaults.standard.set(Array(t).sorted(), forKey: "utopia.rebuild.\(title)")
    }
}

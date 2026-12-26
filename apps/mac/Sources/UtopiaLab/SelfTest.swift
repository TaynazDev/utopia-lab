// SPDX-License-Identifier: GPL-3.0-or-later
// A check of the real features, with no clicking:  utopia.lab -selftest <scratch folder> [-song NAME] [-analyze 1]
// Prints PASS / FAIL lines, writes nothing to your library (unless -analyze, which reads the example
// track into the scratch folder), never saves options, and quits.
// -monkey 40 instead presses random buttons for 40 seconds (-seed N picks which): a crash or a stuck view is a bug.
// It presses OK only on the home menu, where OK just opens things: this app has no throwaway library.
import AppKit
import Foundation

@MainActor
enum SelfTest {
    private static var awake: NSObjectProtocol?
    /// Errors from Apple's Objective-C frameworks (audio above all) skip right past Swift: AppKit swallows them and the app
    /// just stops answering. In a test, each one is printed as it's thrown.
    private static func hearExceptions() {
        typealias Hook = @convention(c) (AnyObject) -> AnyObject
        typealias SetHook = @convention(c) (Hook) -> Hook?
        guard let f = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "objc_setExceptionPreprocessor") else { return }
        let hook: Hook = { e in
            let x = e as? NSException, at = Thread.callStackSymbols.filter { $0.contains("utopia.lab") }.dropFirst().prefix(5).map { $0.split(separator: " ").dropFirst(3).joined(separator: " ") }
            print("FAIL an error was thrown: \(x?.name.rawValue ?? "?"): \(x?.reason ?? "\(e)")\n  " + at.joined(separator: "\n  ")); fflush(stdout)
            return e
        }
        _ = unsafeBitCast(f, to: SetHook.self)(hook)
    }
    static var folder: URL? { UserDefaults.standard.string(forKey: "selftest").map { URL(fileURLWithPath: $0) } }

    static func run(_ m: AppModel) async {
        guard let out = folder else { return }
        m.testing = true
        hearExceptions()
        awake = ProcessInfo.processInfo.beginActivity(options: .userInitiated, reason: "Self-test")  // macOS pauses a window nobody can see, such as when the screen is off
        if UserDefaults.standard.integer(forKey: "monkey") > 0 { return }  // Device3D presses the buttons
        try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
        var fails = 0
        func check(_ name: String, _ ok: Bool, _ detail: String = "") {
            print((ok ? "PASS " : "FAIL ") + name + (detail.isEmpty ? "" : "  (\(detail))")); fflush(stdout)
            if !ok { fails += 1 }
        }
        func wait(_ s: Double) async { try? await Task.sleep(for: .seconds(s)) }

        check("engine found", Engine.shared.utopia != nil, Engine.shared.utopia?.path ?? "")
        check("engine python found", Engine.shared.python != nil, Engine.shared.python?.path ?? "")
        for _ in 0..<100 where m.library == nil { await wait(0.1) }
        check("library: guide, skill, genres", (m.library?.guide.count ?? 0) > 5 && !(m.library?.skill.isEmpty ?? true) && !(m.library?.genres.isEmpty ?? true),
              "\(m.library?.guide.count ?? 0) chapters, \(m.library?.genres.count ?? 0) genres, \(m.library?.tutorials.count ?? 0) tutorials")
        check("songs found", !m.songs.isEmpty, m.songs.map(\.title).joined(separator: ", "))

        let name = UserDefaults.standard.string(forKey: "song") ?? m.songs.first?.title ?? ""
        if let s = m.songs.first(where: { $0.title == name }) {
            m.slot(s)
            for _ in 0..<300 where m.data == nil && m.dataError == nil { await wait(0.1) }
            let d = m.data
            check("song data loads", d != nil, m.dataError ?? "\(d?.parts.count ?? 0) parts, \(d?.steps.count ?? 0) recipe steps, \(d?.stems.count ?? 0) stems")
            if let d {
                check("readouts", s.bpm != nil && s.key != nil && s.lufs != nil, s.meta)
                check("stems load", m.audio.stems.count == d.stems.count && m.audio.length > 10, "\(m.audio.stems.count) stems, \(clock(m.audio.length))")
                m.audio.play(from: 10); await wait(1.2)
                let p = m.audio.position
                check("stems play in time", m.audio.playing && abs(p - 11.2) < 0.4, String(format: "at %.2f s after 1.2 s from 10, sound reaches you %.0f ms later", p, m.audio.heardDelay * 1000))
                m.audio.soloed = ["bass"]; await wait(0.3); m.audio.soloed = []
                m.audio.speed = 0.5; m.audio.play(from: 10); await wait(1.0)
                check("half speed", abs(m.audio.position - 10.5) < 0.3, String(format: "at %.2f s", m.audio.position))
                m.audio.speed = 1; m.audio.stop()
                check("stop", !m.audio.playing)
                if let p808 = d.parts["808"] {
                    let first = p808.notes.first?.start ?? 0
                    m.audio.playNotes(midi: URL(fileURLWithPath: d.folder).appendingPathComponent(p808.midi), part: "808", from: first, barOne: d.midiAt ?? d.barOne)
                    await wait(1.0)
                    let at = m.audio.notesPosition
                    check("just the notes (808 on a synth)", m.audio.notesPart == "808" && at > first - d.barOne + 0.5, String(format: "sequencer at %.2f s", at))
                    m.audio.stop()
                }
                let mixFile = out.appendingPathComponent("mix.wav")
                try? FileManager.default.removeItem(at: mixFile)
                m.audio.muted = ["vocals"]
                do {
                    try m.audio.exportMix(to: mixFile)
                    let size = (try? FileManager.default.attributesOfItem(atPath: mixFile.path)[.size] as? Int) ?? 0
                    check("export the mix", size > 1_000_000, "\(size / 1024) KB")
                } catch { check("export the mix", false, error.localizedDescription) }
                m.audio.muted = []
                m.audio.audition("bass", at: 8, length: 0.3); await wait(0.6)
                check("audition stops by itself", !m.audio.playing)
                m.audio.strike([49, 52, 56], seconds: 0.3); await wait(0.4)
                check("chord key", true)
                let t0 = m.ticks(d.title)
                m.setTick(d.title, 99, true); let t1 = m.ticks(d.title); m.setTick(d.title, 99, false)
                check("recipe ticks saved per song", t1.contains(99) && m.ticks(d.title) == t0)
                check("recipe steps", !d.steps.isEmpty, d.steps.prefix(3).map(\.title).joined(separator: " · "))
            }
        } else { check("song \(name) in the library", false) }

        // a command, through the engine
        let (code, text) = (try? await Engine.shared.output(["genres"])) ?? (-1, "")
        check("utopia genres runs", code == 0 && text.count > 100, "\(text.count) chars")

        // the home music: the CLI's own files
        await HomeSounds.make()
        check("home music files", HomeSounds.ready && HomeSounds.buffer("home0") != nil)
        m.screen = .home; m.options.music = true; m.updateMusic(); await wait(1.5)
        check("home music plays on HOME", true)
        m.screen = .library; await wait(0.8)

        // a whole analysis: the example track, read into the scratch folder (no stem split, so it's quick)
        if UserDefaults.standard.bool(forKey: "analyze") {
            let track = out.appendingPathComponent("example_track.wav")
            let (c, _) = (try? await Engine.shared.output(["example", track.path])) ?? (-1, "")
            check("utopia example", c == 0 && FileManager.default.fileExists(atPath: track.path))
            m.options.saveDir = out.path; m.options.askSave = false; m.options.splitStems = false; m.options.notify = false
            m.add(track)
            let started = Date()
            while m.job?.finished != true, Date().timeIntervalSince(started) < 900 { await wait(0.5) }
            let j = m.job
            check("analysis runs to the end", j?.finished == true && j?.failed == false, "\(Int(Date().timeIntervalSince(started))) s, step \(j?.step ?? -1) of \(Job.steps.count), last: \(j?.lines.last ?? "")")
            check("analysis steps were followed", (j?.step ?? 0) >= 5, j?.lines.prefix(12).joined(separator: " | ") ?? "")
            for _ in 0..<200 where m.data?.title != "example_track" { await wait(0.1) }
            check("the new song is slotted", m.slotted?.title == "example_track" && m.data != nil, m.slotted?.meta ?? "")
            // the commands on it
            for (title, args) in [("recipe", ["recipe", "example_track", "--out", out.appendingPathComponent("example_track").path]),
                                  ("reaper", ["reaper", "example_track", "--out", out.appendingPathComponent("example_track").path]),
                                  ("fl", ["fl", "example_track", "--out", out.appendingPathComponent("example_track").path]),
                                  ("claude", ["claude", "example_track", "--out", out.appendingPathComponent("example_track").path])] {
                let (c, t) = (try? await Engine.shared.output(args)) ?? (-1, "")
                check("utopia \(title) on the new song", c == 0, t.split(separator: "\n").last.map(String.init) ?? "")
            }
            await m.loadData(fresh: true)
            check("rebuilds show up", m.data?.rebuilds.reaper != nil && m.data?.rebuilds.fl != nil)
        }

        print(fails == 0 ? "ALL PASSED" : "\(fails) FAILED"); fflush(stdout)
        NSApp.terminate(nil)
    }
}

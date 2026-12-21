// SPDX-License-Identifier: GPL-3.0-or-later
// Sound: the song's stems in sync (the mixer, previews, solo), a part's notes on a synth, the CLI's own
// home music, and the little clicks. No views.
import AVFoundation
import Foundation
import Observation

@MainActor @Observable
final class Audio {
    static let stemOrder = ["drums", "bass", "other", "vocals"]
    static let stemNames = ["drums": "DRUMS", "bass": "808 / BASS", "other": "SYNTHS", "vocals": "VOCALS"]

    // stems
    private(set) var stems: [String: AVAudioFile] = [:]
    var volume: [String: Float] = [:] { didSet { applyGains() } }
    var muted: Set<String> = [] { didSet { applyGains() } }
    var soloed: Set<String> = [] { didSet { applyGains() } }
    private(set) var playing = false
    private(set) var from: Double = 0
    var speed: Float = 1 { didSet { pitch.rate = speed; seq?.rate = speed } }
    var length: Double { stems.values.map { Double($0.length) / $0.processingFormat.sampleRate }.max() ?? 0 }
    private(set) var loaded: String?   // folder of the loaded stems
    private(set) var notesPart: String?  // the part playing as notes, if any

    @ObservationIgnored private let engine = AVAudioEngine()
    private let sub = AVAudioMixerNode()
    private let pitch = AVAudioUnitTimePitch()
    private var nodes: [String: AVAudioPlayerNode] = [:]
    private let sampler = AVAudioUnitSampler()
    private let drumSampler = AVAudioUnitSampler()
    private var seq: AVAudioSequencer?
    private let sfx = AVAudioPlayerNode()
    private let music = AVAudioPlayerNode(), screech = AVAudioPlayerNode(), musicBus = AVAudioMixerNode()
    private var generation = 0

    init() {
        for n in [sub, pitch, sampler, drumSampler, sfx, music, screech, musicBus] as [AVAudioNode] { engine.attach(n) }
        engine.connect(sub, to: pitch, format: nil)
        engine.connect(pitch, to: engine.mainMixerNode, format: nil)
        engine.connect(sampler, to: engine.mainMixerNode, format: nil)
        engine.connect(drumSampler, to: engine.mainMixerNode, format: nil)
        engine.connect(sfx, to: engine.mainMixerNode, format: nil)
        engine.connect(music, to: musicBus, format: nil)
        engine.connect(screech, to: musicBus, format: nil)
        engine.connect(musicBus, to: engine.mainMixerNode, format: nil)
        musicBus.outputVolume = 0
        let dls = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
        try? drumSampler.loadSoundBankInstrument(at: dls, program: 0, bankMSB: UInt8(kAUSampler_DefaultPercussionBankMSB), bankLSB: 0)
        try? engine.start()
    }

    private func running() { if !engine.isRunning { try? engine.start() } }

    // ---------------------------------------------------------------- stems
    func load(_ paths: [String: String], folder: String) {
        if loaded == folder { return }
        stop()
        for n in nodes.values { engine.detach(n) }
        nodes = [:]; stems = [:]
        for (name, path) in paths {
            guard let f = try? AVAudioFile(forReading: URL(fileURLWithPath: path)) else { continue }
            let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: sub, format: f.processingFormat)
            nodes[name] = n; stems[name] = f
            if volume[name] == nil { volume[name] = 0.8 }
        }
        loaded = folder
        applyGains()
    }

    func unload() { stop(); for n in nodes.values { engine.detach(n) }; nodes = [:]; stems = [:]; loaded = nil }

    private func applyGains() {
        for (name, n) in nodes {
            let audible = soloed.isEmpty ? !muted.contains(name) : soloed.contains(name)
            n.volume = audible ? (volume[name] ?? 0.8) : 0
        }
    }

    /// Plays the stems from a time (seconds), all starting on the same sample.
    func play(from t: Double, only: Set<String>? = nil) {
        stop(); running()
        let t = max(0, min(t, length - 0.05))
        let when = AVAudioTime(hostTime: mach_absolute_time() + AVAudioTime.hostTime(forSeconds: 0.08))
        generation += 1; let gen = generation
        for (name, n) in nodes {
            guard let f = stems[name] else { continue }
            if let only, !only.contains(name) { continue }
            let sr = f.processingFormat.sampleRate, start = AVAudioFramePosition(t * sr)
            guard start < f.length else { continue }
            n.scheduleSegment(f, startingFrame: start, frameCount: AVAudioFrameCount(f.length - start), at: nil) { [weak self] in
                Task { @MainActor in if self?.generation == gen, self?.position ?? 0 >= (self?.length ?? 0) - 0.2 { self?.stop() } }
            }
            n.play(at: when)
        }
        from = t; playing = true
    }

    func stop() {
        generation += 1
        for n in nodes.values { n.stop() }
        stopNotes()
        playing = false
    }

    /// Where the stems are, in song seconds.
    var position: Double {
        guard playing, let (_, n) = nodes.first(where: { $0.value.isPlaying }) ?? nodes.first,
              let rt = n.lastRenderTime, let pt = n.playerTime(forNodeTime: rt), pt.sampleTime > 0 else { return from }
        return from + Double(pt.sampleTime) / pt.sampleRate
    }

    /// The stems mixed as they're set now, written to a WAV. Runs offline, faster than real time.
    func exportMix(to url: URL) throws {
        guard let first = stems.values.first else { return }
        let e = AVAudioEngine(), fmt = first.processingFormat
        var players: [(AVAudioPlayerNode, AVAudioFile, Float)] = []
        for (name, f) in stems {
            let audible = soloed.isEmpty ? !muted.contains(name) : soloed.contains(name)
            let p = AVAudioPlayerNode(); e.attach(p); e.connect(p, to: e.mainMixerNode, format: f.processingFormat)
            players.append((p, f, audible ? (volume[name] ?? 0.8) : 0))
        }
        try e.enableManualRenderingMode(.offline, format: fmt, maximumFrameCount: 4096)
        try e.start()
        for (p, f, v) in players { f.framePosition = 0; p.volume = v; p.scheduleFile(f, at: nil); p.play() }
        let out = try AVAudioFile(forWriting: url, settings: fmt.settings)
        let buf = AVAudioPCMBuffer(pcmFormat: e.manualRenderingFormat, frameCapacity: e.manualRenderingMaximumFrameCount)!
        let total = stems.values.map(\.length).max() ?? 0
        while e.manualRenderingSampleTime < total {
            let n = min(AVAudioFrameCount(total - e.manualRenderingSampleTime), buf.frameCapacity)
            if try e.renderOffline(n, to: buf) == .success { try out.write(from: buf) } else { break }
        }
        e.stop()
    }

    /// A short piece of one stem, like a sample hit.
    func audition(_ stem: String, at t: Double, length: Double) {
        play(from: t, only: [stem])
        let gen = generation
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(length / Double(speed)))
            if generation == gen { stop() }
        }
    }

    // ---------------------------------------------------------------- just the notes, on a synth
    /// Plays a part's MIDI file from a song time, on the Mac's built-in General MIDI sounds.
    func playNotes(midi: URL, part: String, from t: Double, barOne: Double) {
        stop(); running()
        let dls = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
        let program: UInt8 = part == "808" ? 38 : part == "chords" ? 89 : 80  // synth bass, warm pad, square lead
        try? sampler.loadSoundBankInstrument(at: dls, program: program, bankMSB: UInt8(kAUSampler_DefaultMelodicBankMSB), bankLSB: 0)
        let s = AVAudioSequencer(audioEngine: engine)
        guard (try? s.load(from: midi, options: [])) != nil else { return }
        for tr in s.tracks { tr.destinationAudioUnit = part == "drums" ? drumSampler : sampler }
        s.currentPositionInSeconds = max(0, t - barOne)
        s.rate = speed
        s.prepareToPlay()
        try? s.start()
        seq = s; notesPart = part; from = t; playing = true
    }

    /// One chord or note now, for a short while (chord keys, the overview).
    func strike(_ pitches: [Int], seconds: Double = 1.2, program: UInt8 = 89) {
        running()
        let dls = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
        try? sampler.loadSoundBankInstrument(at: dls, program: program, bankMSB: UInt8(kAUSampler_DefaultMelodicBankMSB), bankLSB: 0)
        for p in pitches { sampler.startNote(UInt8(p), withVelocity: 92, onChannel: 0) }
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(seconds))
            for p in pitches { sampler.stopNote(UInt8(p), onChannel: 0) }
        }
    }

    private func stopNotes() {
        seq?.stop(); seq = nil; notesPart = nil
        for ch in 0..<16 { sampler.sendController(123, withValue: 0, onChannel: UInt8(ch)); drumSampler.sendController(123, withValue: 0, onChannel: UInt8(ch)) }
    }

    var notesPosition: Double { seq.map { $0.currentPositionInSeconds } ?? 0 }

    // ---------------------------------------------------------------- clicks and the CLI's sounds
    var soundsOn = true
    @ObservationIgnored private lazy var click: AVAudioPCMBuffer = {
        let fmt = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!, n = 1800
        let b = AVAudioPCMBuffer(pcmFormat: fmt, frameCapacity: AVAudioFrameCount(n))!; b.frameLength = AVAudioFrameCount(n)
        var lp: Float = 0
        for i in 0..<n {  // a soft rubber thump: low-passed noise over a quick low sine, both fading fast
            let t = Float(i) / 44100, env = expf(-t * 90)
            lp += (Float.random(in: -1...1) - lp) * 0.18
            b.floatChannelData![0][i] = (lp * 0.5 + sinf(2 * .pi * 150 * t) * 0.6) * env * 0.5
        }
        return b
    }()

    func tap() {
        guard soundsOn else { return }
        running()
        if sfx.outputFormat(forBus: 0).channelCount != 1 { engine.disconnectNodeOutput(sfx); engine.connect(sfx, to: engine.mainMixerNode, format: click.format) }
        sfx.scheduleBuffer(click, at: nil, options: .interrupts); sfx.play()
    }

    /// The CLI's own sounds: done, error, tick. Made by the engine the first time.
    func cli(_ name: String) {
        guard soundsOn, let buf = HomeSounds.buffer(name) else { return }
        running()
        let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: engine.mainMixerNode, format: buf.format)
        n.scheduleBuffer(buf) { [weak self] in Task { @MainActor in self?.engine.detach(n) } }
        n.play()
    }

    // ---------------------------------------------------------------- the home music (homeloop.py, ported)
    // The bells once round, then the pad slowing down, then slow rounds of the pad picked at random
    // (never the same twice running), and now and then a far-off screech. It plays on the home menu
    // and fades out the moment you open anything else; back home the pad swells in again, no bells.
    private static let musicLevel: Float = 0.45
    @ObservationIgnored private var heardIntro = false
    @ObservationIgnored private var lastLoop = -1
    @ObservationIgnored private var musicStarted: Date?
    @ObservationIgnored private var nextScreech = Date()
    @ObservationIgnored private var musicWanted = false

    func homeMusic(_ on: Bool) {
        guard on != musicWanted else { return }
        musicWanted = on
        if on { startMusic() } else { fade(to: 0, over: 0.6) { [weak self] in if self?.musicWanted == false { self?.music.stop(); self?.screech.stop() } } }
    }

    private func startMusic() {
        guard HomeSounds.ready else { Task { await HomeSounds.make(); if musicWanted { musicWanted = false; homeMusic(true) } }; return }
        running()
        if musicStarted == nil || Date().timeIntervalSince(musicStarted!) > 1800 { musicStarted = Date() }
        music.stop()
        if !heardIntro, let intro = HomeSounds.buffer("open"), let slow = HomeSounds.buffer("slowing") {
            heardIntro = true
            connect(music, intro.format)
            music.scheduleBuffer(intro); music.scheduleBuffer(slow)
            musicBus.outputVolume = Self.musicLevel
        } else {
            musicBus.outputVolume = 0
            fade(to: Self.musicLevel, over: 3)
        }
        queueLoop(); queueLoop()
        music.play()
        nextScreech = Date().addingTimeInterval(.random(in: 30...60))
    }

    private func connect(_ n: AVAudioPlayerNode, _ fmt: AVAudioFormat) {
        if n.outputFormat(forBus: 0) != fmt { engine.disconnectNodeOutput(n); engine.connect(n, to: musicBus, format: fmt) }
    }

    private func queueLoop() {
        var i = Int.random(in: 0..<5); if i == lastLoop { i = (i + 1 + Int.random(in: 0..<4)) % 5 }
        lastLoop = i
        guard let b = HomeSounds.buffer("home\(i)") else { return }
        connect(music, b.format)
        music.scheduleBuffer(b, completionCallbackType: .dataConsumed) { [weak self] _ in
            Task { @MainActor in
                guard let self, self.musicWanted, let started = self.musicStarted, Date().timeIntervalSince(started) < 1800 else { return }
                self.queueLoop()
            }
        }
    }

    /// Called a few times a second: the far-off screech, now and then.
    func tick() {
        guard musicWanted, music.isPlaying, Date() > nextScreech else { return }
        nextScreech = Date().addingTimeInterval(.random(in: 30...60))
        guard let b = HomeSounds.buffer("screech\(Int.random(in: 1...4))") else { return }
        connect(screech, b.format)
        screech.scheduleBuffer(b); screech.play()
    }

    @ObservationIgnored private var fadeTask: Task<Void, Never>?
    private func fade(to v: Float, over s: Double, then: (() -> Void)? = nil) {
        fadeTask?.cancel()
        let from = musicBus.outputVolume
        fadeTask = Task { @MainActor in
            let steps = max(1, Int(s * 30))
            for i in 1...steps {
                try? await Task.sleep(for: .milliseconds(33))
                if Task.isCancelled { return }
                musicBus.outputVolume = from + (v - from) * Float(i) / Float(steps)
            }
            then?()
        }
    }
}

/// The CLI's sound files (engine/utopialab/sounds.py writes them to Application Support).
enum HomeSounds {
    static let names = ["open", "slowing", "home0", "home1", "home2", "home3", "home4", "screech1", "screech2", "screech3", "screech4", "done", "error", "tick"]
    static var folder: URL {
        FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/utopia.lab/sounds")
    }
    nonisolated(unsafe) private static var cache: [String: AVAudioPCMBuffer] = [:]

    static func url(_ name: String) -> URL? {
        let files = (try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? []
        return files.filter { $0.lastPathComponent.hasPrefix(name + "-v") && $0.pathExtension == "wav" }
            .max { $0.lastPathComponent.localizedStandardCompare($1.lastPathComponent) == .orderedAscending }
    }

    static var ready: Bool { names.allSatisfy { url($0) != nil } }

    static func buffer(_ name: String) -> AVAudioPCMBuffer? {
        if let b = cache[name] { return b }
        guard let u = url(name), let f = try? AVAudioFile(forReading: u),
              let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: AVAudioFrameCount(f.length)),
              (try? f.read(into: b)) != nil else { return nil }
        cache[name] = b
        return b
    }

    /// Asks the engine to make any that are missing (the same files the CLI plays).
    static func make() async {
        let list = names.map { "'\($0)'" }.joined(separator: ",")
        try? await Engine.shared.python("from utopialab import sounds\nfor n in [\(list)]: sounds._file(n)")
    }
}

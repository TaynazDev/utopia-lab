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
    private let small = AVAudioMixerNode()  // clicks, chimes and keys come and go here, so they never take the stems' place in the main mixer
    private var generation = 0

    init() {
        for n in [sub, pitch, sampler, drumSampler, sfx, music, screech, musicBus, small] as [AVAudioNode] { engine.attach(n) }
        wire()
        engine.connect(sfx, to: small, format: nil)
        engine.connect(music, to: musicBus, format: nil)
        engine.connect(screech, to: musicBus, format: nil)
        musicBus.outputVolume = 0
        if UserDefaults.standard.string(forKey: "selftest") != nil { engine.mainMixerNode.outputVolume = 0 }  // the self-test plays everything, silently
        let dls = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
        try? drumSampler.loadSoundBankInstrument(at: dls, program: 0, bankMSB: UInt8(kAUSampler_DefaultPercussionBankMSB), bankLSB: 0)
        try? engine.start()
    }

    private func running() { wire(); if !engine.isRunning { try? engine.start() } }

    private func isPlugged(_ n: AVAudioNode) -> Bool { !engine.outputConnectionPoints(for: n, outputBus: 0).isEmpty }
    /// The fixed cables. Any that has come out goes back in: starting a player whose sound leads nowhere throws an error
    /// that Swift can't catch, and the app never answers again.
    private func wire() {
        let main = engine.mainMixerNode
        for (from, to) in [(sub, pitch), (pitch, main), (sampler, main), (drumSampler, main), (musicBus, main), (small, main)] as [(AVAudioNode, AVAudioNode)] where !isPlugged(from) {
            engine.connect(from, to: to, format: nil)
        }
    }

    // ---------------------------------------------------------------- stems
    func load(_ paths: [String: String], folder: String) {
        if loaded == folder { return }
        unload()
        for (name, path) in paths {
            guard let f = try? AVAudioFile(forReading: URL(fileURLWithPath: path)) else { continue }
            let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: sub, format: f.processingFormat)
            nodes[name] = n; stems[name] = f
            watch(name, n)
            if volume[name] == nil { volume[name] = 0.8 }
        }
        loaded = folder
        watchMix()
        applyGains()
    }

    func unload() { stop(); for n in nodes.values { n.removeTap(onBus: 0); engine.detach(n) }; nodes = [:]; stems = [:]; loaded = nil }

    /// Whether a player can start: plugged in (again, if it came out) and the engine running.
    private func ready(_ n: AVAudioNode, _ format: AVAudioFormat, to: AVAudioNode) -> Bool {
        if n.engine == nil { engine.attach(n) }
        if !isPlugged(n) { engine.connect(n, to: to, format: format) }
        return engine.isRunning && isPlugged(n)
    }

    private func applyGains() {
        for (name, n) in nodes {
            let audible = soloed.isEmpty ? !muted.contains(name) : soloed.contains(name)
            n.volume = audible ? Audio.gain(volume[name] ?? 0.8) : 0
        }
        sub.outputVolume = Audio.gain(master)
    }
    /// A fader's place (0...1) as a gain: 0.8 is 0 dB, the top is +3.9 dB, like a real fader's throw.
    static func gain(_ v: Float) -> Float { v <= 0.001 ? 0 : powf(v / 0.8, 2) }
    static func dbText(_ v: Float) -> String { v <= 0.001 ? "−∞ dB" : (v >= 0.8 ? "+" : "") + String(format: "%.1f", 40 * log10f(v / 0.8)).replacingOccurrences(of: "-", with: "−") + " dB" }
    /// The master fader, after every stem.
    var master: Float = 0.8 { didSet { applyGains() } }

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
            guard start < f.length, ready(n, f.processingFormat, to: sub) else { continue }
            n.scheduleSegment(f, startingFrame: start, frameCount: AVAudioFrameCount(f.length - start), at: nil) { [weak self] in
                Task { @MainActor in if self?.generation == gen, self?.position ?? 0 >= (self?.length ?? 0) - 0.2 { self?.stop() } }
            }
            n.play(at: when)
        }
        from = t; playing = true; self.only = only
    }
    /// The stems playing now (nil: all of them).
    private(set) var only: Set<String>?
    /// Move the playhead: plays on from there if playing.
    func seek(_ t: Double) { let t = max(0, min(t, length)); if playing { play(from: t, only: only) } else { from = t } }

    func stop() {
        if playing { from = min(position, length) }  // stopping is a pause: PLAY goes on from here
        generation += 1
        for n in nodes.values { n.stop() }
        stopNotes()
        playing = false
        meters.reset()
    }

    /// How long the sound takes to get from here to your ears, in seconds: the speed unit (measured: ~93 ms, even at
    /// normal speed) plus the output device (long on Bluetooth).
    var heardDelay: Double { pitch.latency + engine.outputNode.presentationLatency }
    /// Where the stems are, in song seconds: what you're hearing now.
    var position: Double {
        guard playing, let (_, n) = nodes.first(where: { $0.value.isPlaying }) ?? nodes.first,
              let rt = n.lastRenderTime, let pt = n.playerTime(forNodeTime: rt), pt.sampleTime > 0 else { return from }
        // what's been rendered reaches your ears later: the delay through everything after the player and the
        // output device (long on Bluetooth). Without this the notes and lights run ahead of the sound.
        let heard = Double(pt.sampleTime) / pt.sampleRate - heardDelay * Double(speed)   // at half speed, a real second of delay is half a second of song
        return from + max(0, heard)
    }

    /// The stems mixed as they're set now, written to a WAV. Runs offline, faster than real time.
    func exportMix(to url: URL) throws {
        guard let first = stems.values.first else { return }
        let e = AVAudioEngine(), fmt = first.processingFormat
        var players: [(AVAudioPlayerNode, AVAudioFile, Float)] = []
        for (name, f) in stems {
            let audible = soloed.isEmpty ? !muted.contains(name) : soloed.contains(name)
            let p = AVAudioPlayerNode(); e.attach(p); e.connect(p, to: e.mainMixerNode, format: f.processingFormat)
            players.append((p, f, audible ? Audio.gain(volume[name] ?? 0.8) * Audio.gain(master) : 0))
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
    /// Plays a part's MIDI file from song time t. barOne: where the file's time 0 is (SongData.midiAt).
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


    // ---------------------------------------------------------------- how loud it is right now: meters for the mixer and MIX
    /// What each stem sends, and the whole mix split into six bands, measured as it plays.
    @ObservationIgnored let meters = Meters()
    private func watch(_ name: String, _ n: AVAudioNode) {
        n.removeTap(onBus: 0)
        let m = meters
        n.installTap(onBus: 0, bufferSize: 1024, format: nil) { buf, _ in m.measure(name, buf) }
    }
    private var watchingMix = false
    private func watchMix() {
        guard !watchingMix else { return }
        watchingMix = true
        let m = meters
        sub.installTap(onBus: 0, bufferSize: 2048, format: nil) { buf, _ in m.bands(buf) }
    }

    // ---------------------------------------------------------------- a tape you've picked, before it's slotted
    @ObservationIgnored private var previewers: [AVAudioPlayer] = []
    @ObservationIgnored private var previewPath: String?
    /// The folder playing as a preview, if any.
    var previewing: String? { previewers.contains { $0.isPlaying } ? previewPath : nil }
    /// Plays a song's stems together from the start (nil stops it).
    func preview(_ folder: URL?) {
        for p in previewers { p.stop() }
        previewers = []; previewPath = nil
        guard let folder else { return }
        let ps = Audio.stemOrder.compactMap { try? AVAudioPlayer(contentsOf: folder.appendingPathComponent("stems/\($0).wav")) }
        guard let t0 = ps.first?.deviceCurrentTime else { return }
        for p in ps { p.prepareToPlay(); p.play(atTime: t0 + 0.12) }
        previewers = ps; previewPath = folder.path
    }

    // ---------------------------------------------------------------- the keyboard's keys
    @ObservationIgnored private let keysSynth = AVAudioUnitSampler()
    @ObservationIgnored private var keysProgram: UInt8 = 255
    /// A key on the NOTES keyboard: the part's own sound from the Mac's General MIDI set.
    func noteOn(_ p: Int, part: String) {
        running()
        if keysSynth.engine == nil { engine.attach(keysSynth); engine.connect(keysSynth, to: small, format: nil) }
        let program: UInt8 = part == "808" ? 38 : part == "chords" ? 89 : 80
        if program != keysProgram {
            keysProgram = program
            let dls = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
            try? keysSynth.loadSoundBankInstrument(at: dls, program: program, bankMSB: UInt8(kAUSampler_DefaultMelodicBankMSB), bankLSB: 0)
        }
        keysSynth.startNote(UInt8(max(0, min(127, p))), withVelocity: 96, onChannel: 0)
    }
    func noteOff(_ p: Int) { keysSynth.stopNote(UInt8(max(0, min(127, p))), onChannel: 0) }
    /// The pitch wheel (−1...1, two semitones each way) and the mod wheel (0...1).
    func bend(_ v: Float) { if keysSynth.engine != nil { keysSynth.sendPitchBend(UInt16(max(0, min(16383, 8192 + v * 8191))), onChannel: 0) } }
    func mod(_ v: Float) { if keysSynth.engine != nil { keysSynth.sendController(1, withValue: UInt8(max(0, min(127, v * 127))), onChannel: 0) } }

    // ---------------------------------------------------------------- little sounds made in code: the imp, thuds
    private func oneShot(_ seconds: Double, gain: Float, _ make: (inout [Float]) -> Void) {
        guard soundsOn else { return }
        running()
        let fmt = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!, n = Int(seconds * 44100)
        var x = [Float](repeating: 0, count: n); make(&x)
        let b = AVAudioPCMBuffer(pcmFormat: fmt, frameCapacity: AVAudioFrameCount(n))!; b.frameLength = AVAudioFrameCount(n)
        for i in 0..<n { b.floatChannelData![0][i] = x[i] * gain }
        let node = AVAudioPlayerNode(); engine.attach(node); engine.connect(node, to: small, format: fmt)
        guard ready(node, fmt, to: small) else { engine.detach(node); return }
        node.scheduleBuffer(b) { [weak self] in Task { @MainActor in self?.engine.detach(node) } }
        node.play()
    }
    /// A square wave sliding between pitches, through a soft low-pass.
    private static func chirp(_ x: inout [Float], from t0: Double, len: Double, f: (Double) -> Double, env: (Double) -> Float, cut: Float = 0.35) {
        var ph = 0.0, lp: Float = 0
        let a = Int(t0 * 44100), n = min(x.count - a, Int(len * 44100))
        guard n > 0 else { return }
        for i in 0..<n {
            let t = Double(i) / 44100
            ph += f(t) / 44100; let sq: Float = ph.truncatingRemainder(dividingBy: 1) < 0.5 ? 1 : -1
            lp += (sq - lp) * cut
            x[a + i] += lp * env(t)
        }
    }
    /// A tiny rising squeak, two chirps (the imp, picked up or up to something).
    func squeak() {
        oneShot(0.22, gain: 0.09) { x in
            for (d, f0, f1) in [(0.0, 900.0, 1900.0), (0.09, 1200.0, 2600.0)] {
                Audio.chirp(&x, from: d, len: 0.09, f: { f0 * pow(f1 / f0, min(1, $0 / 0.07)) }, env: { t in Float(min(1, t / 0.01) * exp(-max(0, t - 0.01) * 50)) })
            }
        }
    }
    /// Into the bin: a loud, wobbling squeal that falls away, so you hear him go.
    func eek() {
        oneShot(0.6, gain: 0.16) { x in
            Audio.chirp(&x, from: 0, len: 0.55, f: { t in (t < 0.08 ? 1500 + 1100 * t / 0.08 : 2600 * pow(500.0 / 2600, min(1, (t - 0.08) / 0.42))) + 140 * sin(2 * .pi * 24 * t) },
                        env: { t in Float(t < 0.02 ? t / 0.02 : t < 0.3 ? 1 : max(0, 1 - (t - 0.3) / 0.22)) }, cut: 0.42)
        }
    }
    /// A puff of smoke: a short pop of noise.
    func poof() {
        oneShot(0.25, gain: 0.5) { x in
            var lp: Float = 0, bp: Float = 0
            for i in 0..<x.count {
                let t = Float(i) / 44100, r = Float.random(in: -1...1)
                lp += (r - lp) * 0.04; bp += (r - bp) * 0.25
                x[i] = (bp - lp) * expf(-t * 60) * 0.8 + lp * expf(-t * 22) * 1.6
            }
        }
    }
    /// A soft knock (a hop, a tape landing).
    func thud(_ level: Float) {
        oneShot(0.18, gain: level) { x in
            var lp: Float = 0
            for i in 0..<x.count { let t = Float(i) / 44100; lp += (Float.random(in: -1...1) - lp) * 0.08; x[i] = (lp * 0.8 + sinf(2 * .pi * 90 * t) * 0.7) * expf(-t * 38) }
        }
    }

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
        if sfx.outputFormat(forBus: 0).channelCount != 1 { engine.disconnectNodeOutput(sfx); engine.connect(sfx, to: small, format: click.format) }
        guard ready(sfx, click.format, to: small) else { return }
        sfx.scheduleBuffer(click, at: nil, options: .interrupts); sfx.play()
    }

    /// The CLI's own sounds: done, error, tick. Made by the engine the first time.
    func cli(_ name: String) {
        guard soundsOn, let buf = HomeSounds.buffer(name) else { return }
        running()
        let n = AVAudioPlayerNode(); engine.attach(n); engine.connect(n, to: small, format: buf.format)
        guard ready(n, buf.format, to: small) else { engine.detach(n); return }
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
        guard ready(music, music.outputFormat(forBus: 0), to: musicBus) else { return }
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
        guard ready(screech, b.format, to: musicBus) else { return }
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

/// Live levels, measured on the audio thread and read on the main one.
final class Meters: @unchecked Sendable {
    private let lock = NSLock()
    private var rms: [String: Float] = [:]
    private var band = [Float](repeating: 0, count: 6), total: Float = 0, at = Date.distantPast
    // six band-passes, one per band the MIX view shows: SUB, BASS, LO MID, MID, HI MID, HIGH
    private static let centres: [Float] = [38, 120, 360, 1000, 3500, 11000]
    private var z = [[Float]](repeating: [0, 0, 0, 0], count: 6)

    func measure(_ name: String, _ buf: AVAudioPCMBuffer) {
        guard let d = buf.floatChannelData else { return }
        var s: Float = 0; let n = Int(buf.frameLength), ch = Int(buf.format.channelCount)
        for c in 0..<ch { for i in 0..<n { s += d[c][i] * d[c][i] } }
        let v = n > 0 ? sqrtf(s / Float(n * max(1, ch))) : 0
        lock.lock(); rms[name] = v; lock.unlock()
    }
    func bands(_ buf: AVAudioPCMBuffer) {
        guard let d = buf.floatChannelData else { return }
        let n = Int(buf.frameLength), sr = Float(buf.format.sampleRate)
        var out = [Float](repeating: 0, count: 6), all: Float = 0
        for (k, fc) in Meters.centres.enumerated() {  // RBJ band-pass, Q 0.9
            let w = 2 * Float.pi * min(fc, sr * 0.45) / sr, alpha = sinf(w) / (2 * 0.9), a0 = 1 + alpha
            let b0 = alpha / a0, b2 = -alpha / a0, a1 = -2 * cosf(w) / a0, a2 = (1 - alpha) / a0
            var (x1, x2, y1, y2) = (z[k][0], z[k][1], z[k][2], z[k][3]), e: Float = 0
            for i in 0..<n {
                let x = d[0][i], y = b0 * x + b2 * x2 - a1 * y1 - a2 * y2
                x2 = x1; x1 = x; y2 = y1; y1 = y; e += y * y
            }
            z[k] = [x1, x2, y1, y2]; out[k] = e
        }
        for i in 0..<n { all += d[0][i] * d[0][i] }
        lock.lock(); band = out; total = n > 0 ? all / Float(n) : 0; at = Date(); lock.unlock()
    }
    /// A stem's level now, in dB (−120 when silent).
    func db(_ name: String) -> Float { lock.lock(); defer { lock.unlock() }; let v = rms[name] ?? 0; return v > 0 ? 20 * log10f(v) : -120 }
    func reset() { lock.lock(); rms = [:]; band = [Float](repeating: 0, count: 6); total = 0; lock.unlock() }
    /// The mix now: its mean square, and each band's share of the energy. Nil when nothing's playing.
    func mix() -> (ms: Float, shares: [Float])? {
        lock.lock(); defer { lock.unlock() }
        guard Date().timeIntervalSince(at) < 0.3 else { return nil }
        let sum = band.reduce(0, +)
        return (total, sum > 0 ? band.map { $0 / sum } : band)
    }
}

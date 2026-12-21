// SPDX-License-Identifier: GPL-3.0-or-later
// STEMS: the device turns into a small studio mixer, one channel strip per stem (drums, 808, synths, vocals).
// All four play in sync; the faders, SOLO and MUTE change the mix live, so you can hear what each part does.
// EXPORT saves what you hear. From the prototype's mixer.js.
import AppKit
import AVFoundation
import RealityKit

@MainActor
final class Mixer: Hardware {
    private let SCR = (x: Float(-4.5), z: Float(-11.4), w: Float(39), d: Float(7.6))
    private let RO = (x: Float(20.2), z: Float(-11.4), w: Float(8.6), d: Float(5.0))
    private let STEMS = [("drums", "DRUMS"), ("bass", "808"), ("other", "SYNTHS"), ("vocals", "VOCALS")]
    private let XS: [Float] = [-19.5, -10.5, -1.5, 7.5], MASTER_X: Float = 16.4
    private let NAME_Z: Float = -5.9, KEY_Z: Float = -3.7, Z0: Float = 11.8, Z1: Float = -0.6, SEGS = 14
    private let LABEL_W: CGFloat = 170, LANE_TOP: CGFloat = 18, LANE_H: CGFloat = 104

    private final class Strip {
        let fader: Fader3, segs: [LED], meterX: Float; var level: Float = 0
        init(fader: Fader3, segs: [LED], meterX: Float) { self.fader = fader; self.segs = segs; self.meterX = meterX }
    }
    private var strips: [Strip] = []   // four stems, then the master
    private var selLeds: [LED] = []
    private var scr: Display!, ro: Display!, pwr: LED!
    private var sel = 0, grabbed: Int?, scrubbing = false, confirm = false
    private var saved: (file: String, folder: String, until: Double)?
    private var peaks: [String: [Float]] = [:], peaksFor = "", peakTop: Float = 1

    init(_ s: DeviceScene) {
        super.init(s, id: "stems", W: 52, D: 34, FX: 23, FZ: 13.5, look: [7, 0, 0], v: 46, h: 64)
        scr = screen("scr", x: SCR.x, z: SCR.z, w: SCR.w, d: SCR.d, px: (2340, 456))
        ro = screen("ro", x: RO.x, z: RO.z, w: RO.w, d: RO.d, px: (516, 300))
        pwr = led(x: 24.2, z: -6.4)
        for (i, (_, _)) in STEMS.enumerated() {
            pad(Pad(id, "solo\(i)", x: XS[i] - 1.75, z: KEY_Z, w: 3.0, d: 1.4, white: true, text: "SOLO"))
            pad(Pad(id, "mute\(i)", x: XS[i] + 1.75, z: KEY_Z, w: 3.0, d: 1.4, white: false, text: "MUTE"))
            selLeds.append(led(x: XS[i] - 3.3, z: NAME_Z))
        }
        pad(Pad(id, "play", x: 22.4, z: 1.6, w: 3.8, d: 2.2, white: true, tall: true, text: "PLAY"))
        pad(Pad(id, "export", x: 22.4, z: 5.8, w: 3.8, d: 1.8, white: true, text: "EXPORT"))
        for i in 0...4 {
            let x = i < 4 ? XS[i] - 1.1 : MASTER_X, mx = i < 4 ? XS[i] + 2.2 : MASTER_X + 2.3
            let f = Fader3(id, "fader\(i)", x: x, z0: Z0, z1: Z1)
            parts.addChild(f.cap); parts.addChild(f.track)
            let segs = (0..<SEGS).map { k in led(x: mx, z: Z0 - 0.2 - Float(k) * (Z0 - Z1 - 0.2) / Float(SEGS - 1), w: 0.95, d: 0.52) }
            strips.append(Strip(fader: f, segs: segs, meterX: mx))
        }
    }

    // ---------------------------------------------------------------- the printed top
    override func drawPlate(_ b: Board) {
        b.screen(scr); b.screen(ro)
        for p in pads { b.pad(p) }
        for s in strips {
            let f = s.fader
            b.well(f.x, (Z0 + Z1) / 2, 0.5, Z0 - Z1 + 0.8, 0.25, deep: true)           // the fader's track
            b.well(s.meterX, (Z0 + Z1) / 2 - 0.1, 1.3, Z0 - Z1 + 0.6, 0.3, deep: true)  // the meter's window
            for i in 0...10 { let z = Z0 - (Z0 - Z1) * Float(i) / 10, l: Float = i == 8 ? 0.6 : i % 5 != 0 ? 0.25 : 0.42; b.line(f.x - 1.45, z, f.x - 1.45 - l, z) }
            b.text("0", f.x - 2.5, Z0 - (Z0 - Z1) * 0.8, size: 13); b.text("∞", f.x - 2.3, Z0, size: 13)
        }
        for x in XS.dropFirst().map({ $0 - 4.5 }) + [MASTER_X - 3.6] { b.line(x, -6.8, x, 13.6, width: 3) }  // between the strips
        for (i, (_, name)) in STEMS.enumerated() { b.text(name, XS[i], NAME_Z, size: 19) }
        b.text("MASTER", MASTER_X + 1.1, NAME_Z, size: 19)
        b.logo(-24.4, 15.2, "STEMS")
    }

    // ---------------------------------------------------------------- the stems
    private func has(_ i: Int) -> Bool { i < 4 && song?.stems[STEMS[i].0] != nil && model.audio.stems[STEMS[i].0] != nil }
    private func audible(_ i: Int) -> Bool {
        let a = model.audio, s = STEMS[i].0
        return has(i) && !a.muted.contains(s) && (a.soloed.isEmpty || a.soloed.contains(s))
    }
    private func level(_ i: Int) -> Float { i == 4 ? model.audio.master : model.audio.volume[STEMS[i].0] ?? 0.8 }
    private func setLevel(_ i: Int, _ v: Float) {
        let v = max(0, min(1, v))
        if i == 4 { model.audio.master = v } else { guard has(i) else { return }; model.audio.volume[STEMS[i].0] = v }
        pop(i == 4 ? "MASTER" : STEMS[i].1, Audio.dbText(v))
    }
    /// The waveforms, read once per song (off the main thread), all to one scale so a quiet stem looks quiet.
    private func readPeaks() {
        guard let d = song, peaksFor != d.folder else { return }
        peaksFor = d.folder; peaks = [:]
        let files = d.stems, n = Int(2340 - LABEL_W - 30), folder = d.folder
        Task.detached(priority: .utility) {
            var out: [String: [Float]] = [:]
            for (k, path) in files { out[k] = Mixer.peaks(URL(fileURLWithPath: path), n: n) }
            let read = out
            await MainActor.run { [weak self] in
                guard let self, self.peaksFor == folder else { return }
                self.peaks = read; self.peakTop = max(0.0001, read.values.flatMap { $0 }.max() ?? 1)
            }
        }
    }
    nonisolated static func peaks(_ url: URL, n: Int) -> [Float] {
        guard let f = try? AVAudioFile(forReading: url), f.length > 0, let buf = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: 65536) else { return [] }
        var out = [Float](repeating: 0, count: n), pos: Int64 = 0
        let total = Double(f.length), chans = Int(f.processingFormat.channelCount)
        while pos < f.length {
            guard (try? f.read(into: buf, frameCount: 65536)) != nil, buf.frameLength > 0, let ch = buf.floatChannelData else { break }
            let len = Int(buf.frameLength)
            for c in 0..<chans {
                var j = 0
                while j < len { let v = abs(ch[c][j]), i = Int(Double(pos + Int64(j)) / total * Double(n)); if i < n && v > out[i] { out[i] = v }; j += 4 }
            }
            pos += Int64(len)
        }
        return out
    }

    // ---------------------------------------------------------------- EXPORT: what you hear, saved
    private func exportName() -> String {
        let title = song?.title ?? "track", have = (0..<4).filter(has), on = have.filter(audible), off = have.filter { !audible($0) }
        if on.count == 1 { return title + " " + STEMS[on[0]].1.lowercased() }
        if off.isEmpty { return title + " (stems mix)" }
        if !model.audio.soloed.isEmpty { return title + " " + on.map { STEMS[$0].1.lowercased() }.joined(separator: " + ") }
        return title + " without " + off.map { STEMS[$0].1.lowercased() }.joined(separator: " and ")
    }
    private var exportFolder: URL? { song.map { URL(fileURLWithPath: $0.folder).appendingPathComponent("Stems") } }
    private func exportMix() {
        guard (0..<4).contains(where: audible), let dir = exportFolder else { pop("EXPORT", "nothing to hear"); return }
        if model.options.askSave && !confirm { confirm = true; soonRedraw(); return }
        confirm = false
        let file = exportName() + ".wav", u = dir.appendingPathComponent(file)
        do {
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            try model.audio.exportMix(to: u)
            saved = (file, (dir.path as NSString).abbreviatingWithTildeInPath, CACurrentMediaTime() + 4.5); model.audio.cli("done")
        } catch { pop("EXPORT", "couldn’t save", 2.5) }
        soonRedraw()
    }

    // ---------------------------------------------------------------- open, close, every frame
    override func opening() { readPeaks(); confirm = false; sel = (0..<4).first(where: has) ?? 0 }
    override func closing() { if model.audio.playing { stopSong() }; grabbed = nil; scrubbing = false; confirm = false }

    override func tick(_ dt: Float, appear: Float, lightUp: Float) {
        if song?.folder != peaksFor { readPeaks() }
        let a = model.audio, acc = accent
        for p in pads {
            let i = Int(String(p.id.last ?? "9")) ?? 9
            let on: Bool = p.id.hasPrefix("solo") ? a.soloed.contains(STEMS[i].0) : p.id.hasPrefix("mute") ? a.muted.contains(STEMS[i].0) : p.id == "play" ? a.playing : p.id == "export"
            let usable = p.id.hasPrefix("solo") || p.id.hasPrefix("mute") ? has(i) : true
            p.lit = on && usable ? lightUp * (p.white ? 1 : 0.5) : 0
        }
        updatePads(dt)
        for (i, l) in selLeds.enumerated() { l.set(Rig.led(acc, i == sel && has(i) ? lv(10, lightUp) : 0)) }
        // faders glide to their level; meters follow what each strip actually sends
        let k = 1 - exp(-dt * 18)
        for (i, s) in strips.enumerated() {
            s.fader.value = level(i); s.fader.update(top: top)
            var db: Float = -120
            if a.playing {
                if i < 4 { if audible(i) { db = a.meters.db(STEMS[i].0) + 20 * log10(max(0.0001, Audio.gain(level(i)))) } }
                else {
                    var sum: Float = 0
                    for j in 0..<4 where audible(j) { sum += pow(10, (a.meters.db(STEMS[j].0) + 20 * log10(max(0.0001, Audio.gain(level(j))))) / 10) }
                    db = sum > 0 ? 10 * log10(sum) + 40 * log10(max(0.001, a.master / 0.8)) : -120
                }
            }
            let target = max(0, min(1, (db + 54) / 54))
            s.level += target > s.level ? (target - s.level) * k * 2 : (target - s.level) * k * 0.35   // fast up, slow fall
            let lit = Int((s.level * Float(SEGS)).rounded())
            for (j, seg) in s.segs.enumerated() { seg.set(j < lit ? (j >= SEGS - 2 ? Rig.led(.white, lv(6, lightUp)) : Rig.led(acc, lv(3 + Float(j) * 0.5, lightUp))) : Rig.off) }
        }
        pwr.set(Rig.led(acc, lv(4, lightUp)))
        if redraw(dt) { drawScreen(lightUp); drawReadout(lightUp) }
    }

    // ---------------------------------------------------------------- the screens
    private func drawScreen(_ bright: Float) {
        let p = Paint(2340, 456), W = p.W, H = p.H, len = model.audio.length
        p.glass()
        guard let d = song, len > 0 else {
            p.text(song == nil ? "Slot a tape to mix its stems." : "This tape has no stems yet.", 40, H / 2 + 20, Fonts.vt(64), Draw.dim)
            scr.show(p.image, bright: bright); return
        }
        if confirm || (saved.map { CACurrentMediaTime() < $0.until } ?? false) {
            let file = confirm ? exportName() + ".wav" : saved!.file, folder = confirm ? ((exportFolder?.path ?? "") as NSString).abbreviatingWithTildeInPath : saved!.folder
            p.text(confirm ? "This will be saved to" : "saved " + file, 40, 110, Fonts.vt(58), .white)
            p.text(confirm ? folder + "/" + file : "in " + folder, 40, 194, Fonts.vt(58), hi)
            p.text(confirm ? "EXPORT or OK saves · BACK cancels" : "the mix exactly as you hear it", 40, H - 46, Fonts.vt(44), Draw.dim)
            scr.show(p.image, bright: bright); return
        }
        let x0 = LABEL_W, ww = W - LABEL_W - 30, px = x0 + CGFloat(now / len) * ww
        for i in 0..<4 {
            let y = LANE_TOP + CGFloat(i) * LANE_H, on = audible(i), isSel = i == sel, stem = STEMS[i].0
            if isSel { p.fill(CGRect(x: 8, y: y + 2, width: W - 16, height: LANE_H - 6), nsColor("#1a1922")); p.fill(CGRect(x: 8, y: y + 2, width: 6, height: LANE_H - 6), accent) }
            p.text(STEMS[i].1, 30, y + LANE_H / 2 + 4, Fonts.vt(46), isSel ? .white : on ? Draw.text : nsColor("#56546a"))
            let state = !has(i) ? "none" : model.audio.soloed.contains(stem) ? "SOLO" : model.audio.muted.contains(stem) ? "MUTE" : Audio.dbText(level(i)).replacingOccurrences(of: " dB", with: "")
            p.text(state, 30, y + LANE_H / 2 + 36, Fonts.vt(30), model.audio.soloed.contains(stem) ? hi : nsColor("#6d6a84"))
            guard has(i) else { p.text("no " + STEMS[i].1.lowercased() + " in this song", x0 + 20, y + LANE_H / 2 + 12, Fonts.vt(36), nsColor("#3e3c4e")); continue }
            guard let pk = peaks[stem], !pk.isEmpty else { p.text("reading…", x0 + 20, y + LANE_H / 2 + 12, Fonts.vt(36), nsColor("#3e3c4e")); continue }
            let h = LANE_H - 18, mid = y + 9 + h / 2, lit = CGMutablePath(), dim = CGMutablePath()
            var x = 0
            while x < pk.count {
                let v = CGFloat(pow(pk[x] / peakTop, 0.55)), hh = max(3, v * h * 0.94), r = CGRect(x: x0 + CGFloat(x), y: mid - hh / 2, width: 2, height: hh)
                if x0 + CGFloat(x) < px { lit.addRect(r) } else { dim.addRect(r) }
                x += 3
            }
            p.ctx.setAlpha(on ? 1 : 0.28)
            p.ctx.addPath(dim); p.ctx.setFillColor(nsColor("#67657a").cgColor); p.ctx.fillPath()
            p.ctx.addPath(lit); p.ctx.setFillColor(accent.cgColor); p.ctx.fillPath()
            p.ctx.setAlpha(1)
        }
        p.fill(CGRect(x: px - 1.5, y: LANE_TOP - 6, width: 3, height: LANE_H * 4 + 4), .white)
        _ = d
        scr.show(p.image, bright: bright)
    }
    private func drawReadout(_ bright: Float) {
        let p = Paint(516, 300), W = p.W
        p.glass()
        if let pp = popping {
            p.text(pp.label, 26, 70, Fonts.vt(44), Draw.dim); p.text(pp.value, W - 26, 196, Fonts.vt(96), hi, .right)
        } else {
            p.text(model.audio.playing ? "▶ PLAYING" : "TIME", 26, 70, Fonts.vt(44), Draw.dim)
            p.text(clockTenths(now), W - 26, 190, Fonts.vt(110), hi, .right)
            p.text("of " + clockTenths(model.audio.length) + (song?.bpm.map { " · \(Int($0.rounded())) BPM" } ?? ""), W - 26, 262, Fonts.vt(40), nsColor("#6d6a84"), .right)
        }
        ro.show(p.image, bright: bright)
    }

    // ---------------------------------------------------------------- pointer and keys
    private func togglePlay() { if model.audio.playing { stopSong() } else { playSong(from: now >= model.audio.length - 0.05 ? 0 : now) } }
    private func seekTo(_ p: SIMD3<Float>) {
        let len = model.audio.length; guard len > 0 else { return }
        let u = CGFloat(scr.uv(p).x) * 2340
        model.audio.seek(Double((u - LABEL_W) / (2340 - LABEL_W - 30)) * len)
    }
    private func pressPad(_ pd: Pad) {
        model.audio.tap(); pd.down = true
        switch pd.id {
        case "play": togglePlay()
        case "export": exportMix()
        default:
            guard let i = Int(String(pd.id.last!)), has(i) else { return }
            sel = i; confirm = false
            let s = STEMS[i].0, a = model.audio
            if pd.id.hasPrefix("solo") { if a.soloed.contains(s) { a.soloed.remove(s) } else { a.soloed.insert(s) } }
            else { if a.muted.contains(s) { a.muted.remove(s) } else { a.muted.insert(s) } }
        }
        soonRedraw()
    }
    override func down(_ part: String, _ p: SIMD3<Float>) {
        if let pd = pads.first(where: { $0.id == part }) { pressPad(pd); return }
        if part.hasPrefix("fader"), let i = Int(part.dropFirst(5)) {
            if i < 4 { guard has(i) else { return }; sel = i }
            grabbed = i; drag(p); return
        }
        if part == "scr" && !confirm { scrubbing = true; seekTo(p) }
    }
    override func drag(_ p: SIMD3<Float>) {
        if let i = grabbed { setLevel(i, strips[i].fader.value(at: p.z)) }
        else if scrubbing { seekTo(p) }
    }
    override func up() { grabbed = nil; scrubbing = false; for p in pads { p.down = false } }
    override func scroll(_ part: String, _ dy: Float) {
        if part.hasPrefix("fader"), let i = Int(part.dropFirst(5)) { setLevel(i, level(i) + (dy > 0 ? 0.025 : -0.025)) }
        else if part == "scr" { model.audio.seek(now - (dy > 0 ? 2 : -2)) }
    }
    private func select(_ d: Int) { for k in 1...4 { let i = (sel + d * k + 16) % 4; if has(i) { sel = i; break } }; model.audio.tap() }
    override func key(_ id: String) {
        let s = STEMS[sel].0, a = model.audio
        switch id {
        case "back": if confirm { confirm = false; soonRedraw() } else { close() }
        case "play": togglePlay()
        case "ok": if confirm { exportMix() } else if has(sel) { if a.soloed.contains(s) { a.soloed.remove(s) } else { a.soloed.insert(s) }; a.tap() }
        case "up", "down": setLevel(sel, level(sel) + (id == "up" ? 0.05 : -0.05))
        case "left", "right": select(id == "left" ? -1 : 1)
        case "m": if has(sel) { if a.muted.contains(s) { a.muted.remove(s) } else { a.muted.insert(s) }; a.tap() }
        default: break
        }
    }
}

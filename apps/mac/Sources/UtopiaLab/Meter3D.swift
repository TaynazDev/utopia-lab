// SPDX-License-Identifier: GPL-3.0-or-later
// MIX: the device turns into a loudness meter. A needle dial for LUFS, true peak, range and punch, a column of
// lights per band showing where the energy sits, how wide each band is, and what the mix does, note by note.
// While it plays, the needle and a white light in each column follow the music. From the prototype's mixdown.js.
import AppKit
import RealityKit

@MainActor
final class Meter: Hardware {
    private let DIAL = (x: Float(-12), z: Float(-6.4), w: Float(20), d: Float(12)), PIVOT = (x: Float(-12), z: Float(-1.3)), NEEDLE: Float = 9.2
    private let LO: Float = -24, HI: Float = 0, SWEEP: Float = 1.05
    private let READS = [("tp", Float(5.6), "TRUE PEAK"), ("lra", 13.3, "RANGE"), ("plr", 21.0, "PUNCH")], RZ: Float = -10.9, RW: Float = 6.9, RD: Float = 3.8
    private let BANDS = [("sub", "SUB"), ("bass", "BASS"), ("low mids", "LO MID"), ("mids", "MID"), ("upper mids", "HI MID"), ("highs", "HIGH")]
    private let CX0: Float = 3.2, CDX: Float = 3.86, CTOP: Float = -6.9, CBOT: Float = 3.6, SEGS = 12, WIDTH_Z: Float = 7.3
    private let NOTES = (x: Float(-13), z: Float(7.3), w: Float(18), d: Float(6.8))

    private var dial: Display!, reads: [Display] = [], notesScr: Display!, pwr: LED!
    private let needle = Entity()
    private var cols: [(segs: [LED], dots: [(led: LED, k: Int)], live: Float)] = []
    private var note = 0, needleAt: Float = -24, needleV: Float = 0, live: Float?, hist: [Float] = []
    private var shownFor = ""

    init(_ s: DeviceScene) {
        super.init(s, id: "mix", W: 50, D: 30, FX: 22, FZ: 11.5, look: [7, 0, 0.5], v: 40, h: 62)
        dial = screen("dial", x: DIAL.x, z: DIAL.z, w: DIAL.w, d: DIAL.d, px: (1200, 720))
        reads = READS.map { screen($0.0, x: $0.1, z: RZ, w: RW, d: RD, px: (414, 228)) }
        notesScr = screen("notes", x: NOTES.x, z: NOTES.z, w: NOTES.w, d: NOTES.d, px: (1080, 408))
        pwr = led(x: 22.4, z: 12.8)
        // the needle, on a hub at the dial's bottom
        let arm = ModelEntity(mesh: .generateBox(width: 0.11, height: 0.05, depth: NEEDLE), materials: [Rig.pbr("#16161a", rough: 0.5, metal: 0)])
        arm.position.z = -NEEDLE / 2
        let hub = ModelEntity(mesh: Rig.madeMesh("parts", "hub") ?? .generateCylinder(height: 0.3, radius: 0.58), materials: [Rig.pbr("#202024", rough: 0.4, metal: 0.6)])
        hub.position.y = 0.05
        needle.addChild(arm); needle.addChild(hub); needle.position = [PIVOT.x, top + 0.12, PIVOT.z]
        parts.addChild(needle)
        for i in 0..<BANDS.count {
            let x = CX0 + Float(i) * CDX
            let segs = (0..<SEGS).map { k in led(x: x, z: CBOT - Float(k) * (CBOT - CTOP) / Float(SEGS - 1), w: 1.7, d: 0.58) }
            let dots = (-2...2).map { k in (led(x: x + Float(k) * 0.56, z: WIDTH_Z, w: 0.42, d: 0.42), k) }
            cols.append((segs, dots, 0))
        }
        pad(Pad(id, "up", x: -1.3, z: 5.4, w: 2.2, d: 2.0, white: true, text: "▲"))
        pad(Pad(id, "down", x: -1.3, z: 9.2, w: 2.2, d: 2.0, white: true, text: "▼"))
        pad(Pad(id, "play", x: 18.8, z: 11.4, w: 4.4, d: 2.3, white: true, tall: true, text: "PLAY"))
    }

    private var mix: J? { song?.mix }
    private var lufs: Float? { mix?["lufs"]?.num.map(Float.init) }
    private func share(_ band: String) -> Float { Float(mix?["balance"]?[band]?.num ?? 0) }
    private var notes: [String] { mix?["notes"]?.arr.compactMap(\.str) ?? [] }
    private func angle(_ v: Float) -> Float { -(((max(LO, min(HI, v)) - LO) / (HI - LO)) * 2 - 1) * SWEEP }

    override func drawPlate(_ b: Board) {
        b.well(DIAL.x, DIAL.z, DIAL.w + 1.2, DIAL.d + 1.2, 0.9)
        for r in reads { b.well(r.e.position.x, RZ, RW + 0.8, RD + 0.8, 0.5) }
        b.screen(notesScr)
        for p in pads { b.pad(p) }
        for (i, band) in BANDS.enumerated() {
            let x = CX0 + Float(i) * CDX
            b.well(x, (CTOP + CBOT) / 2, 2.2, CBOT - CTOP + 1.0, 0.3, deep: true); b.well(x, WIDTH_Z, 3.1, 0.9, 0.3, deep: true)
            b.text(band.1, x, CBOT + 1.15, size: 16)
            if mix != nil { b.text("\(Int((share(band.0) * 100).rounded()))%", x, CBOT + 2.0, size: 15) }
        }
        b.text("ENERGY", CX0 - 1.1, CTOP - 1.3, size: 16, .left); b.text("WIDTH", CX0 - 1.1, WIDTH_Z + 1.15, size: 16, .left)
        b.text("MONO · WIDE", CX0 + 5 * CDX + 1.5, WIDTH_Z + 1.15, size: 16, .right)
        b.logo(2.0, 12.2, "MIX")
    }

    // ---------------------------------------------------------------- what's playing: a rough short-term loudness and band split
    private func listen(_ dt: Float) {
        guard model.audio.playing, let now = model.audio.meters.mix() else { live = nil; hist = []; for i in cols.indices { cols[i].live = 0 }; return }
        hist.append(now.ms); if hist.count > Int(3 / max(dt, 0.016)) { hist.removeFirst() }
        let ms = hist.reduce(0, +) / Float(hist.count); live = ms > 0 ? 10 * log10(ms) - 0.7 : LO
        for i in cols.indices where i < now.shares.count { cols[i].live += (now.shares[i] - cols[i].live) * min(1, dt * 8) }
    }

    override func opening() { note = 0 }
    override func closing() { if model.audio.playing { stopSong() } }

    override func tick(_ dt: Float, appear: Float, lightUp: Float) {
        if let d = song, d.folder != shownFor { shownFor = d.folder; note = 0; reprint() }
        listen(dt)
        let target = !isOpen ? LO : live ?? lufs ?? LO, k = min(dt, 0.03)
        needleV += ((target - needleAt) * 60 - needleV * 11) * k; needleAt += needleV * k
        needle.orientation = simd_quatf(angle: angle(needleAt), axis: [0, 1, 0])
        let acc = accent, shares = BANDS.map { share($0.0) }, topS = sqrt(max(shares.max() ?? 0, 1e-6)), playing = model.audio.playing
        for (i, c) in cols.enumerated() {
            let n = mix != nil ? max(1, Int((sqrt(shares[i]) / topS * Float(SEGS)).rounded())) : 0
            let lv0 = playing ? Int((sqrt(c.live) / topS * Float(SEGS)).rounded()) : -1
            for (k, s) in c.segs.enumerated() { s.set(k == lv0 - 1 ? Rig.led(.white, lv(5, lightUp)) : k < n ? Rig.led(acc, lv(2.2 + Float(k) * 0.35, lightUp)) : Rig.off) }
            let w = Float(mix?["width"]?[BANDS[i].0]?.num ?? 0), spread = mix != nil ? (w < 0.02 ? 0 : w < 0.1 ? 1 : 2) : -1   // mono lights the middle, wider out to the sides
            for d in c.dots { d.led.set(abs(d.k) <= spread ? Rig.led(acc, lv(d.k == 0 ? 6 : 3.5, lightUp)) : Rig.off) }
        }
        for p in pads { p.lit = p.id == "play" && playing ? lightUp : 0 }
        updatePads(dt)
        pwr.set(Rig.led(acc, lv(4, lightUp)))
        if redraw(dt, every: 0.1) { drawDial(lightUp); drawReads(lightUp); drawNotes(lightUp) }
    }

    // ---------------------------------------------------------------- the dial, the reads, the notes
    private func drawDial(_ lightUp: Float) {
        let p = Paint(1200, 720), W = p.W, H = p.H, c = p.ctx
        let cx = CGFloat((PIVOT.x - (DIAL.x - DIAL.w / 2)) / DIAL.w) * W, cy = CGFloat((PIVOT.z - (DIAL.z - DIAL.d / 2)) / DIAL.d) * H, R = CGFloat(NEEDLE / DIAL.d) * H
        let grad = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: [nsColor("#fbf6e9").cgColor, nsColor("#e7dcc2").cgColor] as CFArray, locations: [0, 1])!
        c.drawRadialGradient(grad, startCenter: CGPoint(x: cx, y: cy), startRadius: 20, endCenter: CGPoint(x: cx, y: cy), endRadius: R * 1.25, options: [.drawsAfterEndLocation])
        let ink = nsColor("#2b251c")
        func at(_ v: Float, _ r: CGFloat) -> CGPoint { let a = CGFloat(-angle(v)); return CGPoint(x: cx + sin(a) * r, y: cy - cos(a) * r) }
        func band(_ a: Float, _ b: Float, _ r: CGFloat, _ w: CGFloat, _ col: NSColor) {
            c.setLineCap(.butt); c.setLineWidth(w); c.setStrokeColor(col.cgColor)
            c.addArc(center: CGPoint(x: cx, y: cy), radius: r, startAngle: -.pi / 2 + CGFloat(-angle(a)), endAngle: -.pi / 2 + CGFloat(-angle(b)), clockwise: false); c.strokePath()
        }
        band(LO, HI, R * 0.86, 4, ink)
        band(-9, -6, R * 0.9, 26, accent)          // where most trap and drill sits
        band(-6, 0, R * 0.9, 26, nsColor("#c9503f"))  // louder than that: red, like a real meter
        for v in Int(LO)...Int(HI) {
            let major = [-24, -18, -14, -9, -6, 0].contains(v), a = at(Float(v), R * 0.86), b = at(Float(v), R * (major ? 0.74 : 0.8))
            c.setLineCap(.butt); c.setLineWidth(major ? 4 : 2); c.setStrokeColor(ink.cgColor); c.move(to: a); c.addLine(to: b); c.strokePath()
            if major { let t = at(Float(v), R * 0.66); p.text(String(v).replacingOccurrences(of: "-", with: "−"), t.x, t.y + 13, Fonts.cinzel(38), ink, .center) }
        }
        let s1 = at(-14, R), s2 = at(-7.5, R)
        p.text("STREAMING", s1.x, s1.y - 6, Fonts.cinzel(24), ink, .center, kern: 3)
        p.text("TRAP · DRILL", s2.x - 30, s2.y - 12, Fonts.cinzel(24), ink, .center, kern: 3)
        p.text("LUFS", 44, H - 80, Fonts.cinzel(40), ink, kern: 4)
        p.text(live != nil ? "LIVE · ROUGH" : lufs != nil ? "THE WHOLE SONG" : song == nil ? "SLOT A TAPE" : "NO MIX DATA", 44, H - 40, Fonts.cinzel(26), nsColor("#6b604c"), kern: 4)
        if let l = lufs {
            p.text(String(format: "%.1f", l).replacingOccurrences(of: "-", with: "−"), W - 44, H - 80, Fonts.cinzel(40), ink, .right, kern: 4)
            p.text("MEASURED", W - 44, H - 40, Fonts.cinzel(26), nsColor("#6b604c"), .right, kern: 4)
            let a = at(l, R * 0.93), b = at(l, R * 1.04); c.setLineWidth(8); c.setStrokeColor(accent.cgColor); c.move(to: a); c.addLine(to: b); c.strokePath()  // where it measured
        }
        dial.show(p.image, bright: 0.25 + 0.75 * lightUp)
    }
    private func drawReads(_ bright: Float) {
        for (j, r) in READS.enumerated() {
            let p = Paint(414, 228), W = p.W
            p.glass(); p.text(r.2, 20, 46, Fonts.vt(36), Draw.dim)
            var big = "--", unit = "", warn = false
            if let m = mix {
                switch r.0 {
                case "tp": if let v = m["true_peak_db"]?.num { big = signed(v); unit = "dBTP"; warn = v > -1 }
                case "lra": if let v = m["loudness_range_lu"]?.num { big = String(format: "%.1f", v); unit = "LU" }
                default: if let v = m["peak_to_loudness_db"]?.num { big = String(format: "%.1f", v); unit = "dB" }
                }
            }
            p.text(big, W - 20, 168, Fonts.vt(104), warn ? nsColor("#ff8a78") : mix != nil ? hi : nsColor("#3a3850"), .right)
            p.text(warn ? unit + " · over −1" : unit, W - 20, 212, Fonts.vt(34), nsColor("#6d6a84"), .right)
            reads[j].show(p.image, bright: bright)
        }
    }
    private func drawNotes(_ bright: Float) {
        let p = Paint(1080, 408), W = p.W, H = p.H, n = notes
        p.glass()
        p.text(n.isEmpty ? "WHAT THE MIX DOES" : "WHAT THE MIX DOES · \(note + 1)/\(n.count)", 26, 52, Fonts.vt(38), Draw.dim)
        p.wrap(n.indices.contains(note) ? n[note] : song == nil ? "Slot a tape." : "No mix notes for this tape.", Fonts.vt(48), x: 26, y: 112, maxW: W - 52, lh: 50, nsColor("#e9e7f0"), maxLines: 5)
        p.text("▲▼ next note · PLAY to hear it · BACK home", 26, H - 22, Fonts.vt(30), nsColor("#6d6a84"))
        notesScr.show(p.image, bright: bright)
    }

    // ---------------------------------------------------------------- pointer and keys
    private func step(_ d: Int) { let n = notes.count; if n > 0 { note = (note + d + n) % n; model.audio.tap(); soonRedraw() } }
    private func toggle() { if model.audio.playing { stopSong() } else { playSong(from: now >= model.audio.length - 0.05 ? 0 : now) } }
    override func down(_ part: String, _ p: SIMD3<Float>) {
        if let pd = pads.first(where: { $0.id == part }) {
            pd.down = true
            if part == "play" { model.audio.tap(); toggle() } else { step(part == "up" ? -1 : 1) }
        } else if part == "notes" { step(1) }
    }
    override func up() { for p in pads { p.down = false } }
    override func key(_ id: String) {
        switch id {
        case "back": close()
        case "play": model.audio.tap(); toggle()
        case "up", "left": step(-1)
        case "down", "right", "ok": step(1)
        default: break
        }
    }
}

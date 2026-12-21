// SPDX-License-Identifier: GPL-3.0-or-later
// OVERVIEW: the device turns into an arranger. Three displays (BPM, KEY, LENGTH), a pad for each section along a
// timeline, a light per bar per part, and the chord keys you can press to hear. From the prototype's overview.js.
import AppKit
import RealityKit

@MainActor
final class Arranger: Hardware {
    private let DISPLAYS = [("bpm", Float(-17), "BPM"), ("key", -1.5, "KEY"), ("len", 14, "LENGTH")]
    private let DZ: Float = -10.2, DW: Float = 13.6, DD: Float = 5.2
    private let TX0: Float = -22.5, TX1: Float = 27.4, BAR_Z: Float = -5.4, PAD_Z: Float = -2.6, PAD_D: Float = 3.0
    private let ROWS = [("drums", "DRUMS"), ("808", "808"), ("synths", "SYNTHS"), ("vocals", "VOCALS")], ROW_Z0: Float = 1.3, ROW_DZ: Float = 1.25
    private let CX0: Float = -18.5, CDX: Float = 7.4, CZ: Float = 10.2, CW: Float = 6.6, CD: Float = 3.2

    private var displays: [Display] = []
    private var pwr: LED!, playPad: Pad!
    private let songParts = Entity()
    private var sectionPads: [Pad] = [], chordPads: [(pad: Pad, c: ChordName, flash: Double)] = []
    private var barLeds: [LED] = [], rowLeds: [[(led: LED, on: Bool)]] = []
    private var builtFor = "", bars = 0, sel = 0

    init(_ s: DeviceScene) {
        super.init(s, id: "overview", W: 60, D: 30, FX: 27, FZ: 11.5, look: [7, 0, 0.5], v: 42, h: 72)
        displays = DISPLAYS.map { screen($0.0, x: $0.1, z: DZ, w: DW, d: DD, px: (816, 312)) }
        pwr = led(x: 26.2, z: -12.4)
        playPad = pad(Pad(id, "play", x: 15.6, z: CZ, w: 4.2, d: 2.4, white: true, tall: true, text: "PLAY"))
        parts.addChild(songParts)
    }

    private var barW: Float { (TX1 - TX0) / Float(max(1, bars)) }
    private func barX(_ b: Int) -> Float { TX0 + (Float(b) - 0.5) * barW }

    /// The pads and lights made for this song.
    private func build() {
        guard let d = song else { return }
        builtFor = d.folder
        for c in songParts.children.map({ $0 }) { c.removeFromParent() }
        pads.removeAll { $0 !== playPad }
        sectionPads = []; chordPads = []; barLeds = []; rowLeds = []
        bars = max(1, d.sections.map { $0.bars.last ?? 1 }.max() ?? 1)
        for (i, s) in d.sections.enumerated() {
            let a = s.bars.first ?? 1, b = s.bars.last ?? a, n = Float(b - a + 1), w = n * barW - 0.3
            let label = w > 3 ? s.name.uppercased() : String(s.name.prefix(1)).uppercased()
            let p = Pad(id, "sec\(i)", x: TX0 + (Float(a - 1) + n / 2) * barW, z: PAD_Z, w: w, d: PAD_D, white: true, text: label, sub: w > 4 ? (a == b ? "BAR \(a)" : "\(a)–\(b)") : nil, size: w > 6 ? 34 : 26)
            pads.append(p); songParts.addChild(p.e); sectionPads.append(p)
        }
        let sw = min(0.95, barW * 0.7)
        for b in 1...bars { let l = LED(x: barX(b), y: top + 0.05, z: BAR_Z, w: sw, d: 0.46); songParts.addChild(l.e); barLeds.append(l) }
        rowLeds = ROWS.enumerated().map { r, row in
            (1...bars).map { b in
                let sec = d.sections.first { ($0.bars.first ?? 0) <= b && b <= ($0.bars.last ?? 0) }
                let l = LED(x: barX(b), y: top + 0.05, z: ROW_Z0 + Float(r) * ROW_DZ, w: sw, d: 0.46); songParts.addChild(l.e)
                return (l, sec?.parts.contains(row.0) ?? false)
            }
        }
        for (i, c) in d.progression.prefix(4).enumerated() {
            let p = Pad(id, "chord\(i)", x: CX0 + Float(i) * CDX, z: CZ, w: CW, d: CD, white: true, text: c.name.replacingOccurrences(of: " / ", with: "/"), sub: c.roman.isEmpty ? nil : c.roman.replacingOccurrences(of: " / ", with: "/"), size: c.name.count > 5 ? 34 : 46)
            pads.append(p); songParts.addChild(p.e); chordPads.append((p, c, 0))
        }
        sel = 0; reprint()
    }

    override func drawPlate(_ b: Board) {
        for d in displays { b.screen(d) }
        b.well((TX0 + TX1) / 2, PAD_Z, TX1 - TX0 + 0.6, PAD_D + 0.6, 0.6)
        b.well((TX0 + TX1) / 2, BAR_Z, TX1 - TX0 + 0.4, 0.9, 0.3, deep: true)
        b.well((TX0 + TX1) / 2, ROW_Z0 + ROW_DZ * 1.5, TX1 - TX0 + 0.4, ROW_DZ * 4 + 0.2, 0.4, deep: true)
        for c in chordPads { b.pad(c.pad) }
        b.pad(playPad)
        for (r, row) in ROWS.enumerated() { b.text(row.1, TX0 - 0.8, ROW_Z0 + Float(r) * ROW_DZ, .right) }
        b.text("BAR", TX0 - 0.8, BAR_Z, .right); b.text("SECTION", TX0 - 0.8, PAD_Z, .right)
        if bars > 1 { var n = 1; while n <= bars { b.text(String(n), barX(n), ROW_Z0 + ROW_DZ * 3 + 1.05, size: 13); n += bars > 24 ? 4 : 2 } }
        if !chordPads.isEmpty { b.text("CHORDS · PRESS TO HEAR", CX0 - CW / 2, CZ - CD / 2 - 0.85, .left) }
        b.logo(16.2, 13.4, "OVERVIEW")
    }

    // ---------------------------------------------------------------- playing
    private var playing: Bool { model.audio.playing }
    private func barAt(_ t: Double) -> Int { guard let d = song else { return 0 }; return max(1, min(bars, d.bar(at: t))) }
    private func sectionAt(_ b: Int) -> Int { song?.sections.firstIndex { ($0.bars.first ?? 0) <= b && b <= ($0.bars.last ?? 0) } ?? -1 }
    private func playFrom(_ t: Double) { playSong(from: t) }
    private func toggle() { if playing { stopSong() } else { playFrom(now) } }
    private func startOf(_ i: Int) -> Double { guard let d = song, d.sections.indices.contains(i) else { return 0 }; return d.time(ofBar: d.sections[i].bars.first ?? 1) }

    override func opening() { if song?.folder != builtFor { build() } }
    override func closing() { if playing { stopSong() } }

    override func tick(_ dt: Float, appear: Float, lightUp: Float) {
        if let d = song, d.folder != builtFor { build() }
        let t = now, bar = barAt(t), cur = sectionAt(bar), on = playing, acc = accent, clock = CACurrentMediaTime()
        for (i, p) in sectionPads.enumerated() { p.lit = (i == cur && on ? 1 : i == sel && !on ? 0.45 : 0) * lightUp }
        for c in chordPads { let a = clock - c.flash; c.pad.lit = (a < 0.9 ? Float(1 - a / 0.9) : 0) * lightUp }
        playPad.lit = on ? lightUp : 0
        updatePads(dt)
        for (i, l) in barLeds.enumerated() { l.set(Rig.led(acc, i + 1 == bar && (on || t > 0) ? lv(14, lightUp) : 0)) }
        for row in rowLeds { for (i, x) in row.enumerated() { x.led.set(x.on ? Rig.led(acc, lv(i + 1 == bar && on ? 14 : 2.2, lightUp)) : Rig.off) } }
        pwr.set(Rig.led(acc, lv(4, lightUp)))
        if redraw(dt, every: 0.1) { drawDisplays(t, lightUp) }
    }

    private func drawDisplays(_ t: Double, _ bright: Float) {
        let d = song
        for (j, def) in DISPLAYS.enumerated() {
            let p = Paint(816, 312), W = p.W
            p.glass()
            p.text(def.0 == "len" && playing ? "▶ " + clockTenths(t) : def.2, 28, 62, Fonts.vt(46), Draw.dim)
            var big = "--", small = ""
            if let d {
                switch def.0 {
                case "bpm": big = d.bpm.map { String(Int($0.rounded())) } ?? "--"; small = "\(d.beatsPerBar)/4 · \(bars) bars"
                case "key": big = (d.key ?? "--").replacingOccurrences(of: " minor", with: "m").replacingOccurrences(of: " major", with: ""); small = [d.camelot, d.relative.map { "relative " + $0 }].compactMap { $0 }.joined(separator: " · ")
                default:
                    big = d.length.map { clock(Double(Int($0.rounded()))) } ?? "--"
                    small = [d.lufs.map { String(format: "%.1f LUFS", $0) }, d.genre].compactMap { $0 }.joined(separator: " · ")
                    if small.isEmpty { small = "bar \(barAt(t))" }
                }
            }
            p.text(big, W - 28, 200, Fonts.vt(big.count > 7 ? 96 : 150), d != nil ? hi : nsColor("#3a3850"), .right)
            p.text(small, W - 28, 278, Fonts.vt(42), nsColor("#6d6a84"), .right)
            displays[j].show(p.image, bright: bright)
        }
    }

    // ---------------------------------------------------------------- pointer and keys
    override func down(_ part: String, _ p: SIMD3<Float>) {
        if let pd = pads.first(where: { $0.id == part }) {
            pd.down = true
            if part == "play" { model.audio.tap(); toggle() }
            else if part.hasPrefix("sec"), let i = Int(part.dropFirst(3)) { model.audio.tap(); sel = i; playFrom(startOf(i)) }
            else if part.hasPrefix("chord"), let i = Int(part.dropFirst(5)), let d = song, chordPads.indices.contains(i) {
                chordPads[i].flash = CACurrentMediaTime(); model.audio.strike(OverviewView(d: d).chordPitches(chordPads[i].c))
            }
            return
        }
        // the part rows: a click picks that bar
        if (part == "top" || part == "body"), let d = song, p.x >= TX0, p.x <= TX1, p.z >= ROW_Z0 - 0.9, p.z <= ROW_Z0 + ROW_DZ * 3 + 0.9 {
            let b = max(1, min(bars, Int((p.x - TX0) / barW) + 1))
            sel = max(0, sectionAt(b)); model.audio.seek(d.time(ofBar: b))
        }
    }
    override func up() { for p in pads { p.down = false } }
    private func select(_ d: Int) {
        guard !sectionPads.isEmpty else { return }
        sel = (sel + d + sectionPads.count) % sectionPads.count
        model.audio.seek(startOf(sel)); model.audio.tap()
    }
    override func key(_ id: String) {
        switch id {
        case "back": close()
        case "play": model.audio.tap(); toggle()
        case "up", "left": select(-1)
        case "down", "right": select(1)
        case "ok": if sectionPads.indices.contains(sel) { model.audio.tap(); playFrom(startOf(sel)) }
        default: break
        }
    }
}

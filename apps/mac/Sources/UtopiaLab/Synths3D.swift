// SPDX-License-Identifier: GPL-3.0-or-later
// SOUNDS: the device turns into two synth modules, the 808 and the synths. Each has six knobs that turn to what
// the breakdown measured (with a ring of lights showing how far), a screen of tips on how to make the sound,
// AUDITION to hear it on its own, and the Vital presets made for it. From the prototype's sounds.js.
import AppKit
import RealityKit

@MainActor
final class Synths: Hardware {
    private let KZ: Float = -6.6, KR: Float = 1.35, KDX: Float = 4.0, RING: Float = 1.95, DOTS = 11
    private let SZ: Float = 2.0, SW: Float = 24, SD: Float = 6.4, KEYS_Z: Float = 9.4

    private typealias Read = (J) -> (Float, String)
    private final class Module {
        let id: String, name: String, stem: String, part: String, cx: Float, defs: [(String, Read)]
        var knobs: [Knob] = [], rings: [[LED]] = [], texts: [String] = [], values: [Float] = [], tip = 0, flash: (String, Double)?
        var scr: Display!, led: LED!, audition: Pad!, next: Pad!
        init(id: String, name: String, stem: String, part: String, cx: Float, defs: [(String, Read)]) { self.id = id; self.name = name; self.stem = stem; self.part = part; self.cx = cx; self.defs = defs }
    }
    private var mods: [Module] = []
    private var sel = 0, shownFor = ""

    init(_ s: DeviceScene) {
        super.init(s, id: "sounds", W: 58, D: 30, FX: 26, FZ: 11.5, look: [7, 0, 0.5], v: 40, h: 70)
        mods = [Module(id: "808", name: "808", stem: "bass", part: "808", cx: -14.3, defs: Synths.k808),
                Module(id: "synths", name: "SYNTHS", stem: "other", part: "melody", cx: 14.3, defs: Synths.kSynths)]
        for (mi, m) in mods.enumerated() {
            for (i, def) in m.defs.enumerated() {
                let x = m.cx + (Float(i) - 2.5) * KDX, k = Knob(id, "k\(mi)\(i)", x: x, z: KZ, r: KR, h: 1.0)
                parts.addChild(k.g); m.knobs.append(k)
                m.rings.append((0..<DOTS).map { d in
                    let a = Knob.arc(Float(d) / Float(DOTS - 1))
                    return led(x: x + sin(a) * RING, z: KZ - cos(a) * RING, r: 0.12)
                })
                m.texts.append("—"); m.values.append(0); _ = def
            }
            m.scr = screen("scr\(mi)", x: m.cx, z: SZ, w: SW, d: SD, px: (1440, 384))
            m.audition = pad(Pad(id, "audition\(mi)", x: m.cx - 6.2, z: KEYS_Z, w: 7.6, d: 2.4, white: true, text: "AUDITION"))
            m.next = pad(Pad(id, "tip\(mi)", x: m.cx + 2.6, z: KEYS_Z, w: 6.4, d: 2.4, white: true, text: "NEXT TIP"))
            m.led = led(x: m.cx - 11.3, z: -12.0)
        }
    }

    // ---------------------------------------------------------------- what each knob reads from the breakdown
    private static func c01(_ v: Double) -> Float { Float(max(0, min(1, v))) }
    private static func word(_ c: J, _ label: String) -> String? {
        guard let n = c["notes"]?.arr.compactMap(\.str).first(where: { $0.hasPrefix(label + ":") }) else { return nil }
        let rest = n.dropFirst(label.count + 1).trimmingCharacters(in: .whitespaces)
        let w = rest.split(whereSeparator: { ".(:".contains($0) }).first.map(String.init)?.trimmingCharacters(in: .whitespaces)
        return w?.isEmpty == false ? w : nil
    }
    private static func n(_ v: Double) -> String { v == v.rounded() ? String(Int(v)) : String(format: "%.1f", v) }
    private static let k808: [(String, Read)] = [
        ("DRIVE", { c in let h = c["harmonics_db"]?.num ?? -40; return (c01((h + 40) / 40), word(c, "Tone") ?? n(h) + " dB") }),
        ("WIDTH", { c in let w = max(c["sub_width"]?.num ?? 0, c["top_width"]?.num ?? 0); return (c01(w / 0.3), w < 0.02 ? "mono" : "\(Int(w * 100))%") }),
        ("PITCH", { c in if let s = c["pitch_drop"]?["semitones"]?.num { return (c01(s / 12), "+" + n(s) + " st") }; return (0, "none") }),
        ("DROP", { c in if let ms = c["pitch_drop"]?["ms"]?.num { return (c01(ms / 300), n(ms) + " ms") }; return (0, "—") }),
        ("GLIDE", { c in if let g = c["glide_ms"]?.num, g > 0 { return (c01(g / 200), n(g) + " ms") }; return (0, "none") }),
        ("TAIL", { c in if let f = c["fade_db_per_s"]?.num { return (c01(1 + f / 30), n(f) + " dB/s") }; return (0, "—") }),
    ]
    private static let kSynths: [(String, Read)] = [
        ("TONE", { c in let b = c["brightness_hz"]?.num ?? 200; return (c01(log(b / 200) / log(40)), b >= 1000 ? String(format: "%.1f kHz", b / 1000) : n(b) + " Hz") }),
        ("WIDTH", { c in let w = c["width"]?.num ?? 0; return (c01(w / 0.4), w < 0.02 ? "mono" : "\(Int(w * 100))%") }),
        ("UNISON", { c in
            let ct = c["detune"]?["cents"]?.num ?? 0, saw = c["detune"]?["supersaw"].map { if case .bool(let b) = $0 { return b }; return false } ?? false
            let v = saw || ct >= 25 ? 7 : ct >= 5 ? 3 : 1
            return (Float(v) / 9, "\(v) voice" + (v == 1 ? "" : "s"))
        }),
        ("DETUNE", { c in let ct = c["detune"]?["cents"]?.num ?? 0; return (c01(ct / 60), "\(Int(ct.rounded())) ct") }),
        ("LENGTH", { c in let s = c["median_note_s"]?.num ?? 0; return (c01(s), "\(Int((s * 1000).rounded())) ms") }),
        ("PLUCK", { c in if let f = c["pluck"]?["fade_db_s"]?.num { return (c01(f / 50), "\(Int(f.rounded())) dB/s") }; return (0, "—") }),
    ]

    private func read() {
        shownFor = song?.folder ?? ""
        for m in mods {
            m.tip = 0
            for (i, def) in m.defs.enumerated() {
                if let c = song?.sounds[m.id] { let (v, t) = def.1(c); m.values[i] = v; m.texts[i] = t } else { m.values[i] = 0; m.texts[i] = "—" }
            }
        }
        reprint()
    }

    override func drawPlate(_ b: Board) {
        b.line(0, -13.2, 0, 11.2, width: 3)   // the seam between the two modules
        for m in mods {
            b.screen(m.scr); b.pad(m.audition); b.pad(m.next)
            let at = b.P(m.cx - 10.7, -12.0)
            b.p.text(m.name, at.x, at.y + 16, Fonts.cinzel(46), nsColor(b.b.logo), kern: 8)
            for (i, k) in m.knobs.enumerated() {
                b.text(m.defs[i].0, k.x, KZ - 2.75, size: 15)
                b.text(m.texts[i].uppercased(), k.x, KZ + 2.75, size: 15)
                b.well(k.x, KZ, KR * 2 + 0.5, KR * 2 + 0.5, KR + 0.25)
            }
        }
        let at = b.P(0, 13.1); b.p.text("utopia.lab", at.x, at.y + 16, Fonts.logo(50), nsColor(b.b.logo), .center)
    }

    // ---------------------------------------------------------------- hearing it on its own
    private func auditioning(_ m: Module) -> Bool { model.audio.playing && model.audio.only == [m.stem] }
    private func audition(_ m: Module) {
        if auditioning(m) { stopSong(); return }
        guard song?.stems[m.stem] != nil else { m.flash = ("no " + m.name.lowercased() + " stem on this tape", CACurrentMediaTime()); return }
        let first = song?.parts[m.part]?.notes.first?.start ?? 0
        playSong(from: max(0, first - 0.3), only: [m.stem])
    }
    private func presets(_ m: Module) -> [String] {
        (song?.presets ?? [:]).filter { m.id == "808" ? $0.key.hasPrefix("808") : !$0.key.hasPrefix("808") }.sorted { $0.key < $1.key }.map { $0.value.replacingOccurrences(of: ".vital", with: "") }
    }
    private func nextTip(_ m: Module, _ d: Int = 1) { let n = song?.sounds[m.id]?["notes"]?.arr.count ?? 0; if n > 0 { m.tip = (m.tip + d + n) % n }; model.audio.tap(); soonRedraw() }

    override func opening() { if song?.folder != shownFor { read() } }
    override func closing() { if mods.contains(where: auditioning) { stopSong() } }

    override func tick(_ dt: Float, appear: Float, lightUp: Float) {
        if (song?.folder ?? "") != shownFor { read() }
        let acc = accent, ease = 1 - exp(-dt * (isOpen ? 5 : 0))   // the knobs turn to their readings once it's open
        for (mi, m) in mods.enumerated() {
            m.led.set(Rig.led(acc, mi == sel ? lv(10, lightUp) : 0))
            for (i, k) in m.knobs.enumerated() {
                k.value += (m.values[i] - k.value) * ease; k.update(dt, top: top)
                let lit = Int((k.value * Float(DOTS - 1)).rounded())
                for (d, l) in m.rings[i].enumerated() { l.set(song != nil && d <= lit && m.values[i] > 0 ? Rig.led(acc, lv(3 + Float(d) * 0.6, lightUp)) : Rig.off) }
            }
            m.audition.lit = auditioning(m) ? lightUp : 0; m.next.lit = 0
        }
        updatePads(dt)
        if redraw(dt, every: 0.12) { for m in mods { drawScreen(m, lightUp) } }
    }

    private func drawScreen(_ m: Module, _ bright: Float) {
        let p = Paint(1440, 384), W = p.W, H = p.H, c = song?.sounds[m.id], tips = c?["notes"]?.arr.compactMap(\.str) ?? []
        p.glass()
        p.text(auditioning(m) ? "▶ AUDITION · the " + m.name.lowercased() + " on its own" : tips.isEmpty ? "HOW TO MAKE IT" : "HOW TO MAKE IT · \(m.tip + 1)/\(tips.count)", 26, 50, Fonts.vt(38), Draw.dim)
        var text = song == nil ? "Slot a tape." : c == nil ? "No " + m.name.lowercased() + " found in this song." : tips.indices.contains(m.tip) ? tips[m.tip] : ""
        if let f = m.flash, CACurrentMediaTime() - f.1 < 2.2 { text = f.0 }
        p.wrap(text, Fonts.vt(46), x: 26, y: 108, maxW: W - 52, lh: 48, nsColor("#e9e7f0"), maxLines: 5)
        let pre = presets(m)
        if !pre.isEmpty { p.text(p.fit("VITAL · " + pre.joined(separator: " · "), Fonts.vt(32), W - 52), 26, H - 22, Fonts.vt(32), hi) }
        m.scr.show(p.image, bright: bright)
    }

    // ---------------------------------------------------------------- pointer and keys
    override func down(_ part: String, _ p: SIMD3<Float>) {
        if let pd = pads.first(where: { $0.id == part }), let mi = Int(String(part.last!)) {
            pd.down = true; sel = mi
            if part.hasPrefix("tip") { nextTip(mods[mi]) } else { model.audio.tap(); audition(mods[mi]) }
        } else if part.hasPrefix("scr"), let mi = Int(part.dropFirst(3)) { sel = mi; nextTip(mods[mi]) }
        else if part.hasPrefix("k"), part.count == 3, let mi = Int(String(part.dropFirst().first!)), let i = Int(String(part.last!)) {
            sel = mi; mods[mi].knobs[i].value = max(0, mods[mi].knobs[i].value - 0.12); model.audio.tap()   // a nudge springs back: they show readings
        }
    }
    override func up() { for p in pads { p.down = false } }
    override func key(_ id: String) {
        let m = mods[sel]
        switch id {
        case "back": close()
        case "ok", "play": model.audio.tap(); audition(m)
        case "up", "down": nextTip(m, id == "up" ? -1 : 1)
        case "left", "right": sel = (sel + 1) % mods.count; model.audio.tap()
        default: break
        }
    }
}

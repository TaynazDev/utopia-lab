// SPDX-License-Identifier: GPL-3.0-or-later
// NOTES: the device turns into a 37-key keyboard. The part's notes fall down the wide screen onto the keys that
// play them, the keys light as you hear them, and you can play them yourself. From the prototype's keyboard.js.
import AppKit
import RealityKit

@MainActor
final class Keys: Hardware {
    private let NK = 37, X0: Float = -8.5, BEDW: Float = 36, KZ0: Float = -1.25, WD: Float = 10.6, BD: Float = 6.4
    private var WW: Float { BEDW / 22 }
    private var BKW: Float { WW * 0.56 }
    private let SCR = (x: Float(9.5), z: Float(-5.9), w: Float(36), d: Float(5.6))
    private let RO = (x: Float(-21.3), z: Float(-5.7), w: Float(12.6), d: Float(5.2))
    private static let BLACK: Set<Int> = [1, 3, 6, 8, 10]
    private let ZOOMS = [1, 2, 4]
    private let SPEEDS: [(Float, String)] = [(0.5, "½×"), (0.75, "¾×"), (1, "1×")]
    private let COL: [Float] = [-25.6, -21.2, -16.8], WX: [Float] = [-13.3, -11.1]
    private let KNZ: Float = -11.0, KNR: Float = 0.95, KNX: [Float] = [-25.85, -22.55, -19.25, -15.95]
    private let WHZ: Float = 5.0, WHR: Float = 2.6, WHW: Float = 1.15, WHSHOW: Float = 0.9
    private let KNOBS: [(id: String, label: String, steps: Int?)] = [("volume", "VOLUME", nil), ("speed", "SPEED", 3), ("zoom", "ZOOM", 3), ("light", "LIGHT", nil)]

    private final class Key {
        let i: Int, black: Bool, x: Float, hinge = Entity(), mesh: ModelEntity, led: LED
        var p: Float = 0, v: Float = 0, l: Float = 0, rise: Float = 0, shown: Float = -1, shownHex = ""
        init(i: Int, black: Bool, x: Float, mesh: ModelEntity, led: LED) { self.i = i; self.black = black; self.x = x; self.mesh = mesh; self.led = led }
    }
    private var keys: [Key] = []
    private var knobs: [String: Knob] = [:]
    private var wheels: [(id: String, g: Entity, y: Float)] = []
    private var scr: Display!, ro: Display!
    private var pwr: LED!, rx: LED!
    private var part = "808", solo = false, base = 36, home = 36, zoom = 0, clicked: Int?, bend: Float = 0, modw: Float = 0
    private var rxT: Float = 1, flick: Float = 0
    private var grab: (id: String, z: Float, v: Float, moved: Bool)?

    init(_ s: DeviceScene) {
        super.init(s, id: "notes", W: 60, D: 28, FX: 27.5, FZ: 11, look: [7, 0, 1], v: 40, h: 72)
        scr = screen("scr", x: SCR.x, z: SCR.z, w: SCR.w, d: SCR.d, px: (1440, 224))
        ro = screen("ro", x: RO.x, z: RO.z, w: RO.w, d: RO.d, px: (504, 208))
        pwr = led(x: 26.6, z: -10.9); rx = led(x: 23.6, z: -10.9)
        // the keys, on hinges at their back edge
        var w = 0
        for i in 0..<NK {
            let black = Keys.BLACK.contains(i % 12), x = black ? X0 + Float(w) * WW : X0 + (Float(w) + 0.5) * WW
            if !black { w += 1 }
            let made = Rig.madeMesh("parts", black ? "black" : "white")   // Blender keys (Models/parts.py)
            let mesh = ModelEntity(mesh: made ?? (black ? Rig.rounded(BKW, 1.15, BD, radius: 0.09, chamfer: 0.06) : Rig.rounded(WW - 0.1, 1.0, WD, radius: 0.05, chamfer: 0.04)),
                                   materials: [black ? Rig.rubber(white: true) : Rig.pbr("#d3d4d7", rough: 0.5, metal: 0.3)])
            mesh.position.z = (black ? BD : WD) / 2
            Rig.hittable(mesh, id + ":key\(i)", w: black ? BKW : WW - 0.1, h: black ? 1.15 : 1.0, d: black ? BD : WD)
            let k = Key(i: i, black: black, x: x, mesh: mesh, led: led(x: x, z: KZ0 - 0.75, w: black ? 0.5 : 0.8, d: 0.26))
            k.hinge.addChild(mesh); k.hinge.position = [x, black ? top + 0.85 : top + 0.06, KZ0]
            parts.addChild(k.hinge); keys.append(k)
        }
        // the rubber controls on the left
        for (pid, x, z, text, white) in [("808", COL[0], Float(0.1), "808", true), ("chords", COL[1], 0.1, "CHORDS", true), ("melody", COL[2], 0.1, "MELODY", true),
                                          ("play", COL[0], 3.7, "PLAY", true), ("solo", COL[1], 3.7, "SOLO", false), ("midi", COL[2], 3.7, "MIDI", false)] {
            pad(Pad(id, pid, x: x, z: z, w: 3.6, d: 2.2, white: white, tall: pid == "play", text: text))
        }
        pad(Pad(id, "back", x: COL[2], z: 8.5, w: 2.8, d: 2.8, round: true, white: false, text: "BACK"))
        pad(Pad(id, "octdn", x: WX[0], z: 0.1, w: 1.8, d: 1.8, white: false, text: "−"))
        pad(Pad(id, "octup", x: WX[1], z: 0.1, w: 1.8, d: 1.8, white: false, text: "+"))
        for (j, k) in KNOBS.enumerated() { let kn = Knob(id, k.id, x: KNX[j], z: KNZ, r: KNR); parts.addChild(kn.g); knobs[k.id] = kn }
        // pitch and mod wheels: pitch springs back to the middle, mod stays where you leave it
        for (j, wid) in ["pitch", "mod"].enumerated() {
            let g = Entity(); g.position = [WX[j], top - WHR + WHSHOW, WHZ]
            let tread = Rig.madeMesh("parts", "wheel")   // Blender wheel, already turning round x
            let wheel = ModelEntity(mesh: tread ?? .generateCylinder(height: WHW, radius: WHR), materials: [Rig.pbr("#2a2b2f", rough: 0.85, metal: 0.1)])
            if tread == nil { wheel.orientation = simd_quatf(angle: .pi / 2, axis: [0, 0, 1]) }
            wheel.name = id + ":" + wid; wheel.components.set(CollisionComponent(shapes: [tread == nil ? .generateBox(width: WHR * 2, height: WHW, depth: WHR * 2) : .generateBox(width: WHW, height: WHR * 2, depth: WHR * 2)]))
            let mark = ModelEntity(mesh: .generateBox(width: WHW * 0.9, height: 0.05, depth: 0.16), materials: [UnlitMaterial(color: nsColor("#d8d8dc"))])
            mark.position.y = WHR + 0.01
            g.addChild(wheel); g.addChild(mark); parts.addChild(g)
            wheels.append((wid, g, g.position.y))
        }
    }

    // ---------------------------------------------------------------- the printed top
    override func drawPlate(_ b: Board) {
        b.well(SCR.x, SCR.z, SCR.w + 1, SCR.d + 0.9, 0.6); b.well(RO.x, RO.z, RO.w + 0.9, RO.d + 0.9, 0.6)
        b.well(X0 + BEDW / 2, KZ0 + WD / 2 - 0.9, BEDW + 0.8, WD + 2.6, 0.5, deep: true)   // the key bed
        for p in pads { if p.id == "back" { b.well(p.x, p.z, p.w + 0.7, p.d + 0.7, p.w / 2 + 0.35) } else { b.pad(p) } }
        for x in KNX { b.well(x, KNZ, KNR * 2 + 0.6, KNR * 2 + 0.6, KNR + 0.3) }
        for x in WX { b.well(x, WHZ, WHW + 0.55, 6.2, 0.4, deep: true) }
        b.p.ctx.setFillColor(NSColor(white: 0, alpha: 0.72).cgColor)  // the speaker grille, bottom left
        var gz: Float = 7.3
        while gz <= 10.1 { var gx: Float = -27.3; while gx <= -19.4 { let c = b.P(gx, gz); b.p.ctx.fillEllipse(in: CGRect(x: c.x - 5.2, y: c.y - 5.2, width: 10.4, height: 10.4)); gx += 0.47 }; gz += 0.47 }
        for (j, k) in KNOBS.enumerated() {  // ticks round each knob
            let n = k.steps ?? 11, r0 = KNR + 0.42, r1 = KNR + (k.steps != nil ? 0.72 : 0.6)
            for i in 0..<n { let a = Knob.arc(Float(i) / Float(n - 1)), sn = sin(a), c = -cos(a); b.line(KNX[j] + sn * r0, KNZ + c * r0, KNX[j] + sn * r1, KNZ + c * r1) }
            b.text(k.label, KNX[j], -9.2)
        }
        b.logo(X0 - 0.3, -10.75, "NOTES 37")
        b.text("EXPORT", COL[2], 3.7 + 1.95); b.text("OCTAVE", (WX[0] + WX[1]) / 2, -1.55)
        b.text("PITCH", WX[0], 8.75); b.text("MOD", WX[1], 8.75); b.text("RX", 23.6, -12.0); b.text("PWR", 26.6, -12.0)
        for k in keys where (base + k.i) % 12 == 0 { b.text(noteName(base + k.i), k.x, 10.45) }  // the Cs, for the octave the keys play now
    }

    // ---------------------------------------------------------------- the song
    private var notes: [Note] { song?.parts[part]?.notes ?? [] }
    private var partName: String { PARTS.first { $0.0 == part }?.1 ?? part.uppercased() }
    private var playing: Bool { model.audio.playing }
    private func key(for pitch: Int) -> Key? { let i = pitch - base; return keys.indices.contains(i) ? keys[i] : nil }
    /// The lowest C that fits the part on 37 keys.
    private func baseFor() -> Int {
        let ps = notes.flatMap { [$0.pitch] + ($0.slide.map { [$0] } ?? []) }
        guard let lo = ps.min(), let hi = ps.max() else { return 48 }
        var b = (lo / 12) * 12
        while hi > b + 36 && b + 12 <= lo { b += 12 }
        return b
    }
    private var reveal: Float { smooth((rxT - 0.5) / 0.45) }
    private func togglePlay() { if playing { stopSong() } else { playSong(from: now, only: solo ? [stemOf(part)] : nil) } }
    private func setPart(_ p: String) {
        guard p != part, song?.parts[p] != nil else { return }
        part = p; base = baseFor(); home = base; reprint(); rxT = 0.35
        if solo && playing { playSong(from: now, only: [stemOf(part)]) }
    }
    private func octave(_ dir: Int) {
        let b = max(0, min(84, base + dir * 12)); guard b != base else { return }
        base = b; reprint(); flick = 0.35; pop("OCTAVE", noteName(b) + "–" + noteName(b + 36))
    }
    private func seekBars(_ n: Int) { guard let d = song else { return }; model.audio.seek(d.time(ofBar: d.bar(at: now) + n)) }

    // ---------------------------------------------------------------- the knobs
    private func get(_ id: String) -> Float {
        switch id {
        case "volume": return model.audio.master
        case "speed": return Float(SPEEDS.firstIndex { $0.0 == model.audio.speed } ?? 2) / 2
        case "zoom": return Float(zoom) / 2
        default: return (Float(model.options.glow) - 0.3) / 1.5
        }
    }
    private func show(_ id: String) -> String {
        switch id {
        case "volume": return Audio.dbText(model.audio.master)
        case "speed": return SPEEDS.first { $0.0 == model.audio.speed }?.1 ?? "1×"
        case "zoom": return "\(ZOOMS[zoom]) BAR" + (ZOOMS[zoom] > 1 ? "S" : "")
        default: return "\(Int((model.options.glow * 100).rounded()))%"
        }
    }
    private func turn(_ id: String, _ v: Float) {
        guard let k = KNOBS.first(where: { $0.id == id }) else { return }
        var v = max(0, min(1, v)); let before = show(id)
        if let n = k.steps { v = (v * Float(n - 1)).rounded() / Float(n - 1) }
        switch id {
        case "volume": model.audio.master = v
        case "speed": model.audio.speed = SPEEDS[Int((v * 2).rounded())].0
        case "zoom": zoom = Int((v * 2).rounded())
        default: model.options.glow = Double(((0.3 + v * 1.5) * 20).rounded() / 20)
        }
        let after = show(id)
        if after != before { if k.steps != nil { model.audio.tap() }; pop(k.label, after) }
    }

    // ---------------------------------------------------------------- open, close, every frame
    override func opening() {
        if let d = song, song?.parts[part] == nil { part = PARTS.first { d.parts[$0.0] != nil }?.0 ?? "808" }
        base = baseFor(); home = base; rxT = 0; zoom = 0
        if !playing, let first = notes.first?.start, model.audio.from < 0.01 { model.audio.seek(max(0, first - 0.01)) }
        reprint()
    }
    override func closing() { for k in keys { model.audio.noteOff(base + k.i) }; clicked = nil; grab = nil }

    override func tick(_ dt: Float, appear: Float, lightUp: Float) {
        if isOpen && rxT < 1 { rxT = min(1, rxT + dt / 2.6) }
        flick = max(0, flick - dt)
        let t = now, r = isOpen ? reveal : 0, g = glow, acc = accent
        let sounding = Set(playing ? notes.filter { $0.start <= t && t < $0.end }.map(\.pitch) : []), used = Set(notes.map(\.pitch))
        for k in keys {
            k.rise = smooth((appear - 0.1 - Float(k.i) / Float(NK) * 0.45) / 0.3)
            let target: Float = clicked == k.i ? 1 : 0
            k.v += (700 * (target - k.p) - 30 * k.v) * min(dt, 0.03); k.p += k.v * min(dt, 0.03)
            k.hinge.orientation = simd_quatf(angle: 0.035 * k.p, axis: [1, 0, 0])
            k.hinge.position.y = (k.black ? top + 0.85 : top + 0.06) - (1 - k.rise) * 1.6
            k.hinge.isEnabled = k.rise > 0.01
            let on: Float = (sounding.contains(base + k.i) && r > 0.5) || clicked == k.i ? 1 : 0
            k.l += (on - k.l) * min(1, dt * (on > 0 ? 40 : 9))
            // white keys light from under when you hear them; the rubber black keys glow, and the one you hear goes dark
            let level = ((k.black ? (1 - k.l) * 0.7 : k.l * 1.4) * g * k.rise * 20).rounded() / 20
            if level != k.shown || (level > 0 && k.shownHex != model.accentHex) {
                k.shown = level; k.shownHex = model.accentHex
                if k.black { k.mesh.model?.materials = [Rig.rubber(white: true, glow: acc, level: level)] }
                else { var m = Rig.pbr(BODY[model.bodyName]?.albedo ?? "#d3d4d7", rough: 0.5, metal: 0.3); m.emissiveColor = .init(color: acc); m.emissiveIntensity = level; k.mesh.model?.materials = [m] }
            }
            let guide: Float = (sounding.contains(base + k.i) ? 14 : used.contains(base + k.i) ? 1.6 : 0) * r
            k.led.set(Rig.led(acc, lv(guide, lightUp)))
        }
        for p in pads {
            let on: Bool
            switch p.id {
            case "808", "chords", "melody": on = part == p.id
            case "play": on = playing
            case "solo": on = solo
            case "octdn": on = base < home
            case "octup": on = base > home
            default: on = false
            }
            p.lit = on ? (p.white ? 1 : 0.6) * lightUp : 0
        }
        updatePads(dt)
        for (j, k) in KNOBS.enumerated() { if let kn = knobs[k.id] { kn.value = get(k.id); kn.rise = smooth((appear - 0.3 - Float(j) * 0.04) / 0.3); kn.update(dt, top: top) } }
        if grab?.id != "pitch" { bend *= max(0, 1 - dt * 10); model.audio.bend(bend) }
        for w in wheels {
            w.g.position.y = w.y - (1 - smooth((appear - 0.35) / 0.3)) * 1.2
            w.g.orientation = simd_quatf(angle: w.id == "pitch" ? bend * 0.45 : (modw - 0.5) * 0.9, axis: [1, 0, 0])
        }
        let blink = isOpen && (rxT < 1 || flick > 0) ? (sin(Float(CACurrentMediaTime()) * 22) > 0 ? 1 : 0.15) : 0
        rx.set(Rig.led(acc, lv(14 * Float(blink), lightUp))); pwr.set(Rig.led(acc, lv(4, lightUp)))
        if redraw(dt, every: model.audio.playing ? 0.033 : 0.066) { drawScreen(t, lightUp); drawReadout(t, lightUp) }   // smoother while notes fall
    }

    // ---------------------------------------------------------------- the screens
    private func drawScreen(_ t: Double, _ bright: Float) {
        let p = Paint(1440, 224), W = p.W, H = p.H
        p.glass()
        guard let d = song else { scr.show(p.image, bright: bright); return }
        let r = CGFloat(isOpen ? reveal : 0), top: CGFloat = 44, nowY = H - 6, secs = d.barLength * Double(ZOOMS[zoom]), pps = (nowY - top) / CGFloat(secs)
        func ux(_ x: Float) -> CGFloat { CGFloat((x - X0) / BEDW) * W }
        if r > 0 {
            for k in keys where k.black { p.fill(CGRect(x: ux(k.x) - CGFloat(BKW * 20), y: top, width: CGFloat(BKW * 40), height: H - top), nsColor("#111118")) }
            let b0 = d.bar(at: t)
            for b in (b0 - 1)...(b0 + ZOOMS[zoom] + 2) {
                let y = nowY - CGFloat(d.time(ofBar: b) - t) * pps
                guard y >= top, y <= H else { continue }
                p.fill(CGRect(x: 0, y: y, width: W, height: 2), nsColor("#2a2935"))
                if b >= 1 { p.text(String(b), 8, y - 6, Fonts.vt(26), nsColor("#5d5a72")) }
            }
            p.ctx.saveGState(); p.ctx.clip(to: CGRect(x: 0, y: top, width: W, height: H - top))
            for n in notes where n.end >= t - 0.1 && n.start <= t + secs {
                guard let k = key(for: n.pitch) else { continue }
                let cw = CGFloat((k.black ? BKW : WW) * 40 * 0.78), on = n.start <= t && t < n.end
                let y1 = nowY - CGFloat(n.start - t) * pps, y0 = nowY - CGFloat(n.end - t) * pps
                p.fill(CGRect(x: ux(k.x) - cw / 2, y: y0, width: cw, height: max(4, y1 - y0 - 2)), on ? .white : accent, radius: 5)
                if let s = n.slide, let k2 = key(for: s) { p.stroke(CGPoint(x: ux(k.x), y: y0 + 2), CGPoint(x: ux(k2.x), y: y0 - 10), hi, 3) }
            }
            p.ctx.restoreGState()
            p.fill(CGRect(x: 0, y: nowY, width: W, height: 3), hi)
        }
        if r < 1 { p.blocks(from: top, r); p.snow(from: top, density: 0.5 * (1 - r) * (1 - r), cell: 8) }
        if flick > 0 && r >= 1 { p.snow(from: top, density: CGFloat(0.28 * flick / 0.35), cell: 8) }
        // the top line: the signal while it comes in, then the tips, one at a time; long ones scroll
        p.fill(CGRect(x: 0, y: 0, width: W, height: top - 2), Draw.bg); p.fill(CGRect(x: 0, y: top - 2, width: W, height: 2), Draw.rule)
        let f = Fonts.vt(32)
        if rxT < 1 {
            p.signal(12, 36, min(4, Int(rxT * 5.5)), 6, hi)
            p.text("RECEIVING " + d.title.uppercased() + " · " + partName + " " + String(repeating: ".", count: 1 + Int(CACurrentMediaTime() / 0.3) % 3), 80, 32, f, Draw.text)
        } else if let tips = song?.parts[part]?.tips, !tips.isEmpty {
            let clock = CACurrentMediaTime(), txt = tips[Int(clock / 9) % tips.count], tw = p.width(txt, f)
            let x = tw < W - 24 ? 12 : 12 - CGFloat(max(0, (clock.truncatingRemainder(dividingBy: 9) - 1.5) / 6)) * (tw - W + 36)
            p.text(txt, x, 32, f, Draw.text)
        }
        scr.show(p.image, bright: bright)
    }
    private func drawReadout(_ t: Double, _ bright: Float) {
        let p = Paint(504, 208), W = p.W
        p.glass()
        guard let d = song else { ro.show(p.image, bright: bright); return }
        p.text(partName, 20, 54, Fonts.vt(52), hi)
        p.text((solo ? "SOLO · " : "") + (SPEEDS.first { $0.0 == model.audio.speed }?.1 ?? "1×"), W - 20, 54, Fonts.vt(52), Draw.dim, .right)
        if rxT < 1 {
            p.text("SIGNAL", 20, 108, Fonts.vt(40), hi); p.signal(160, 110, min(4, Int(rxT * 5.5)), 8, hi)
            p.snow(from: 128, density: CGFloat(0.35 * (1 - rxT)), cell: 10)
        } else if let pp = popping {
            p.text(pp.label, 20, 108, Fonts.vt(40), hi); p.text(pp.value, 20, 190, Fonts.vt(70), .white)
        } else {
            let flats = (d.key ?? "").contains("♭") || ["F", "B♭", "E♭", "A♭", "D♭", "G♭"].contains { (d.key ?? "").hasPrefix($0 + " major") }
            var on: [String] = []
            for n in notes where n.start <= t && t < n.end { let nm = flatName(n.pitch, flats); if !on.contains(nm) { on.append(nm) } }
            p.text("BAR \(max(1, d.bar(at: t)))", 20, 108, Fonts.vt(40), hi)
            p.text(on.isEmpty || !playing ? "--" : on.joined(separator: " "), 20, 190, Fonts.vt(70), on.isEmpty || !playing ? nsColor("#3a3850") : .white)
        }
        ro.show(p.image, bright: bright)
    }
    private func flatName(_ p: Int, _ flats: Bool) -> String {
        let n = flats ? ["C", "D♭", "D", "E♭", "E", "F", "G♭", "G", "A♭", "A", "B♭", "B"] : NOTE_NAMES
        return n[((p % 12) + 12) % 12]
    }

    // ---------------------------------------------------------------- pointer and keys
    override func down(_ part: String, _ p: SIMD3<Float>) {
        if part.hasPrefix("key"), let i = Int(part.dropFirst(3)) {
            clicked = i; model.audio.noteOn(base + i, part: self.part); model.audio.bend(bend); model.audio.mod(modw); return
        }
        if let pd = pads.first(where: { $0.id == part }) {
            pd.down = true; model.audio.tap()
            switch part {
            case "808", "chords", "melody": setPart(part)
            case "play": togglePlay()
            case "solo": solo.toggle(); if playing { playSong(from: now, only: solo ? [stemOf(self.part)] : nil) }
            case "midi": if let d = song, let mp = d.parts[self.part]?.midi { model.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent(mp)); pop("MIDI", "in Finder") }
            case "back": close()
            case "octdn": octave(-1)
            case "octup": octave(1)
            default: break
            }
            return
        }
        if knobs[part] != nil { grab = (part, p.z, get(part), false); return }
        if part == "pitch" || part == "mod" { grab = (part, p.z, part == "pitch" ? bend : modw, false); return }
        if part == "scr", let d = song {  // a tap on the screen jumps there: higher up is later
            let v = scr.uv(p), nowV = 1 - 6.0 / 224, topV = 44.0 / 224, secs = d.barLength * Double(ZOOMS[zoom])
            model.audio.seek(now + Double((nowV - Double(v.y)) / (nowV - topV)) * secs)
        }
    }
    override func drag(_ p: SIMD3<Float>) {
        guard var g = grab else { return }
        let dz = g.z - p.z
        if abs(dz) > 0.15 { g.moved = true; grab = g }
        switch g.id {
        case "pitch": bend = max(-1, min(1, g.v + dz / 2.5)); model.audio.bend(bend); pop("PITCH", (bend >= 0 ? "+" : "") + String(format: "%.1f", bend * 2))
        case "mod": modw = max(0, min(1, g.v + dz / 3.5)); model.audio.mod(modw); pop("MOD", "\(Int(modw * 100))%")
        default: turn(g.id, g.v + dz / 5)
        }
    }
    override func up() {
        if let c = clicked { model.audio.noteOff(base + c) }
        clicked = nil; for p in pads { p.down = false }
        if let g = grab, !g.moved, let k = KNOBS.first(where: { $0.id == g.id }), let n = k.steps {  // a click steps it round
            turn(k.id, Float((Int((get(k.id) * Float(n - 1)).rounded()) + 1) % n) / Float(n - 1))
        }
        grab = nil
    }
    override func scroll(_ part: String, _ dy: Float) {
        let dir: Float = dy > 0 ? 1 : -1
        if let k = KNOBS.first(where: { $0.id == part }) { turn(part, get(part) + dir * (k.steps != nil ? 1 / Float(k.steps! - 1) : 0.04)) }
        else if part == "mod" { modw = max(0, min(1, modw + dir * 0.05)); model.audio.mod(modw); pop("MOD", "\(Int(modw * 100))%") }
        else if part == "scr" && !playing { model.audio.seek(now - Double(dy) * 0.08) }
    }
    override func key(_ id: String) {
        let have = PARTS.map(\.0).filter { song?.parts[$0] != nil }
        switch id {
        case "up", "down": if let i = have.firstIndex(of: part) { setPart(have[(i + (id == "up" ? -1 : 1) + have.count) % have.count]) }
        case "left", "right": seekBars(id == "left" ? -1 : 1)
        case "ok", "play": model.audio.tap(); togglePlay()
        case "back": close()
        default: break
        }
    }
}

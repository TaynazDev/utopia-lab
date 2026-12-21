// SPDX-License-Identifier: GPL-3.0-or-later
// RECIPE: the device turns into a console for rebuilding the song step by step. A key per step down the left (a
// light by each one you've done), a big screen that reads the step, a progress bar along the top, and DONE to tick
// it off and move on. Ticks are kept per song. From the prototype's rebuild.js.
import AppKit
import RealityKit

@MainActor
final class Console: Hardware {
    private let SCR = (x: Float(6.4), z: Float(-1.4), w: Float(33), d: Float(20.6))
    private let SX: Float = -19.6, SZ0: Float = -10.6, SDZ: Float = 2.42, SW: Float = 14.6, SDD: Float = 2.0
    private let PZ: Float = -13.5, PX0: Float = -10, PX1: Float = 22.8
    private let LINE: CGFloat = 50, TOP_LINES: CGFloat = 160

    private var scr: Display!
    private var upPad: Pad!, downPad: Pad!, donePad: Pad!
    private let songParts = Entity()
    private var stepPads: [(pad: Pad, led: LED)] = [], prog: [(led: LED, i: Int)] = []
    private var builtFor = "", sel = 0, scroll = 0, done: Set<Int> = [], dirty = true
    private var lines: [(t: String, indent: CGFloat, code: Bool, head: Bool)] = []

    init(_ s: DeviceScene) {
        super.init(s, id: "recipe", W: 60, D: 30, FX: 27, FZ: 11.5, look: [7, 0, 0.5], v: 42, h: 72)
        scr = screen("scr", x: SCR.x, z: SCR.z, w: SCR.w, d: SCR.d, px: (1650, 1030))
        upPad = pad(Pad(id, "up", x: -6.6, z: 12.0, w: 3.0, d: 2.2, white: true, text: "▲"))
        downPad = pad(Pad(id, "down", x: -2.6, z: 12.0, w: 3.0, d: 2.2, white: true, text: "▼"))
        donePad = pad(Pad(id, "done", x: 6.4, z: 12.0, w: 8.0, d: 2.4, white: true, tall: true, text: "DONE"))
        parts.addChild(songParts)
    }

    private var steps: [Step] { song?.steps ?? [] }
    private var title: String { song?.title ?? "" }

    private func build() {
        builtFor = song?.folder ?? ""
        for c in songParts.children.map({ $0 }) { c.removeFromParent() }
        pads.removeAll { $0 !== upPad && $0 !== downPad && $0 !== donePad }
        stepPads = []; prog = []
        done = model.ticks(title)
        let n = steps.count, dz = min(SDZ, 24 / Float(max(1, n)))
        var k = 0
        for (i, s) in steps.enumerated() {
            if !s.ref { k += 1 }
            let p = Pad(id, "step\(i)", x: SX, z: SZ0 + Float(i) * dz, w: SW, d: min(SDD, dz - 0.36), white: true, text: (s.ref ? "?  " : "\(k)  ") + s.title.uppercased(), size: 30)
            pads.append(p); songParts.addChild(p.e)
            let l = LED(x: SX - SW / 2 - 1.0, y: top + 0.05, z: p.z, r: 0.2); songParts.addChild(l.e)
            stepPads.append((p, l))
        }
        let real = steps.indices.filter { !steps[$0].ref }, segW = min(2.6, (PX1 - PX0) / Float(max(1, real.count)) - 0.3)
        for (j, i) in real.enumerated() {
            let l = LED(x: PX0 + (Float(j) + 0.5) * (PX1 - PX0) / Float(real.count), y: top + 0.05, z: PZ, w: segW, d: 0.5); songParts.addChild(l.e); prog.append((l, i))
        }
        sel = steps.indices.first { !steps[$0].ref && !done.contains($0) } ?? 0   // open on the first step not done yet
        layout(); reprint()
    }

    override func drawPlate(_ b: Board) {
        b.screen(scr)
        for p in pads { b.well(p.x, p.z, p.w + 0.6, p.d + 0.5, 0.5) }
        if !prog.isEmpty { b.well((PX0 + PX1) / 2, PZ, PX1 - PX0 + 0.5, 1.0, 0.3, deep: true); b.text("PROGRESS", PX0 - 0.8, PZ, size: 16, .right) }
        b.text("STEPS", SX - SW / 2 - 1.3, SZ0 - 2.0, size: 16, .left)
        b.text("SCROLL", (upPad.x + downPad.x) / 2, 13.9, size: 16)
        b.logo(13.8, 12.3, "REBUILD")
    }

    // ---------------------------------------------------------------- the step, laid out in lines
    private func layout() {
        lines = []; scroll = 0; dirty = true
        guard steps.indices.contains(sel) else { return }
        let f = Fonts.vt(46), measure = Paint(4, 4), maxW: CGFloat = 1650 - 70
        var code = false
        for raw in steps[sel].body.components(separatedBy: "\n") {
            if raw.hasPrefix("```") { code.toggle(); continue }
            if code { lines.append((raw, 0, true, false)); continue }
            var line = raw.hasPrefix("- ") ? "• " + raw.dropFirst(2) : raw
            line = line.replacingOccurrences(of: "`", with: "")
            if line.trimmingCharacters(in: .whitespaces).isEmpty { lines.append(("", 0, false, false)); continue }
            let indent: CGFloat = line.hasPrefix("• ") || line.range(of: #"^\d+\. "#, options: .regularExpression) != nil ? 34 : 0
            let head = line.range(of: #"^(What|Why|How|Check):"#, options: .regularExpression) != nil
            var cur = "", first = true
            for w in line.split(separator: " ", omittingEmptySubsequences: false).map(String.init) {
                let t = cur.isEmpty ? w : cur + " " + w
                if !cur.isEmpty && measure.width(t, f) > maxW - (first ? 0 : indent) { lines.append((cur, first ? 0 : indent, false, head && first)); cur = w; first = false } else { cur = t }
            }
            if !cur.isEmpty { lines.append((cur, first ? 0 : indent, false, head && first)) }
        }
    }
    private var page: Int { Int((1030 - TOP_LINES - 40) / LINE) }
    private func choose(_ i: Int) { guard !steps.isEmpty else { return }; sel = max(0, min(steps.count - 1, i)); layout(); model.audio.tap() }
    private func scrollBy(_ n: Int) { scroll = max(0, min(max(0, lines.count - page), scroll + n)); dirty = true }
    private func tickOff() {
        guard steps.indices.contains(sel), !steps[sel].ref else { return }
        let on = !done.contains(sel)
        model.setTick(title, sel, on); done = model.ticks(title); dirty = true
        if on { model.audio.cli("tick") } else { model.audio.tap() }
        if on, let next = steps.indices.first(where: { $0 > sel && !steps[$0].ref && !done.contains($0) }) {  // on to the next one
            Task { @MainActor [weak self] in try? await Task.sleep(for: .milliseconds(650)); if self?.isOpen == true { self?.choose(next) } }
        }
    }

    override func opening() { if song?.folder != builtFor || stepPads.count != steps.count { build() } else { done = model.ticks(title); dirty = true } }

    override func tick(_ dt: Float, appear: Float, lightUp: Float) {
        if (song?.folder ?? "") != builtFor { build() }
        let acc = accent
        for (i, sp) in stepPads.enumerated() {
            sp.pad.lit = i == sel ? 0.55 * lightUp : 0
            sp.led.set(done.contains(i) && !steps[i].ref ? Rig.led(acc, lv(12, lightUp)) : Rig.off)
        }
        for p in prog { p.led.set(done.contains(p.i) ? Rig.led(acc, lv(8, lightUp)) : p.i == sel ? Rig.led(acc, lv(1.2, lightUp)) : Rig.off) }
        donePad.lit = done.contains(sel) ? lightUp : 0
        updatePads(dt)
        if redraw(dt, every: 0.1) && (dirty || appear < 1) { dirty = false; drawScreen(lightUp) }
    }

    private func drawScreen(_ bright: Float) {
        let p = Paint(1650, 1030), W = p.W, H = p.H
        p.glass()
        guard steps.indices.contains(sel) else {
            p.text(song == nil ? "Slot a tape." : "No recipe for this tape yet.", 36, 120, Fonts.vt(54), Draw.dim)
            if song != nil { p.text("utopia analyze writes one: recipe.md, in the song’s folder.", 36, 180, Fonts.vt(40), Draw.dim) }
            scr.show(p.image, bright: bright); return
        }
        let s = steps[sel], real = steps.filter { !$0.ref }.count, ticked = steps.indices.filter { !steps[$0].ref && done.contains($0) }.count
        let n = steps[...sel].filter { !$0.ref }.count
        p.text((s.ref ? "WORDS USED IN THE STEPS" : "STEP \(n) OF \(real)") + " · \(ticked)/\(real) DONE", 36, 52, Fonts.vt(40), Draw.dim)
        p.text(p.fit((done.contains(sel) ? "✓ " : "") + s.title, Fonts.vt(72), W - 72), 36, 118, Fonts.vt(72), done.contains(sel) ? hi : .white)
        p.fill(CGRect(x: 36, y: 138, width: W - 72, height: 2), Draw.rule)
        let rows = page, from = max(0, min(scroll, max(0, lines.count - rows)))
        for (i, l) in lines.dropFirst(from).prefix(rows).enumerated() {
            p.text(l.t, 36 + l.indent + (l.code ? 20 : 0), TOP_LINES + 30 + CGFloat(i) * LINE, Fonts.vt(l.code ? 40 : 46), l.code ? hi : l.head ? .white : nsColor("#c9c5dc"))
        }
        if lines.count > rows {  // a scroll bar on the right
            let track = H - TOP_LINES - 40, bar = max(40, track * CGFloat(rows) / CGFloat(lines.count)), y = TOP_LINES + (track - bar) * CGFloat(from) / CGFloat(lines.count - rows)
            p.fill(CGRect(x: W - 22, y: TOP_LINES, width: 8, height: track), Draw.rule); p.fill(CGRect(x: W - 22, y: y, width: 8, height: bar), hi)
        }
        scr.show(p.image, bright: bright)
    }

    // ---------------------------------------------------------------- pointer and keys
    override func down(_ part: String, _ p: SIMD3<Float>) {
        if let pd = pads.first(where: { $0.id == part }) { pd.down = true }
        switch part {
        case "up": scrollBy(-page + 2); model.audio.tap()
        case "down", "scr": scrollBy(page - 2); model.audio.tap()
        case "done": tickOff()
        default: if part.hasPrefix("step"), let i = Int(part.dropFirst(4)) { choose(i) }
        }
    }
    override func up() { for p in pads { p.down = false } }
    override func scroll(_ part: String, _ dy: Float) { if part == "scr" { scrollBy(dy > 0 ? -3 : 3) } }
    override func key(_ id: String) {
        switch id {
        case "back": close()
        case "up", "down": scrollBy(id == "up" ? -3 : 3)
        case "left", "right": choose(sel + (id == "left" ? -1 : 1))
        case "ok", "play": tickOff()
        default: break
        }
    }
}

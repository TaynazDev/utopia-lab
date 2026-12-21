// SPDX-License-Identifier: GPL-3.0-or-later
// Pictures for the device's surfaces, drawn with CoreGraphics: the LCD, the BPM / KEY / LUFS readouts,
// the printed top plate, key labels and tape labels. The fonts are the prototype's own (VT323, Cinzel,
// Cormorant Garamond, Caveat), loaded from the app's Resources.
import AppKit
import CoreText

enum Fonts {
    static func register() {
        let here = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        let spots = [Bundle.main.resourceURL?.appendingPathComponent("Fonts"),
                     here.appendingPathComponent("../../../../prototypes/device-3d/fonts").standardized].compactMap { $0 }
        for dir in spots {
            let files = (try? FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)) ?? []
            for f in files where f.pathExtension == "woff2" { CTFontManagerRegisterFontsForURL(f as CFURL, .process, nil) }
            if !files.isEmpty { return }
        }
    }
    static func vt(_ s: CGFloat) -> NSFont { NSFont(name: "VT323-Regular", size: s) ?? .monospacedSystemFont(ofSize: s * 0.8, weight: .regular) }
    static func cinzel(_ s: CGFloat) -> NSFont { NSFont(name: "Cinzel-SemiBold", size: s) ?? .systemFont(ofSize: s, weight: .semibold) }
    static func logo(_ s: CGFloat) -> NSFont { NSFont(name: "CormorantGaramondLight-MediumItalic", size: s) ?? NSFont(name: "Georgia-Italic", size: s)! }
    static func hand(_ s: CGFloat) -> NSFont { NSFontManager.shared.font(withFamily: "Caveat", traits: [], weight: 9, size: s) ?? .systemFont(ofSize: s) }
}

func nsColor(_ hex: String, _ a: CGFloat = 1) -> NSColor { let (r, g, b) = utopiaHex(hex); return NSColor(srgbRed: r, green: g, blue: b, alpha: a) }
func utopiaHex(_ s: String) -> (CGFloat, CGFloat, CGFloat) { let (r, g, b) = hex(s); return (CGFloat(r), CGFloat(g), CGFloat(b)) }

/// A picture to draw into, with y running down like the prototype's canvases.
final class Paint {
    let ctx: CGContext, w: Int, h: Int
    init(_ w: Int, _ h: Int) {
        self.w = w; self.h = h
        ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        ctx.translateBy(x: 0, y: CGFloat(h)); ctx.scaleBy(x: 1, y: -1)
    }
    var image: CGImage { ctx.makeImage()! }

    func fill(_ r: CGRect, _ c: NSColor, radius: CGFloat = 0) {
        ctx.setFillColor(c.cgColor)
        if radius > 0 { ctx.addPath(CGPath(roundedRect: r, cornerWidth: radius, cornerHeight: radius, transform: nil)); ctx.fillPath() } else { ctx.fill(r) }
    }
    func width(_ s: String, _ f: NSFont) -> CGFloat { (s as NSString).size(withAttributes: [.font: f]).width }
    enum Align { case left, center, right }
    /// Text with its baseline at y.
    func text(_ s: String, _ x: CGFloat, _ y: CGFloat, _ f: NSFont, _ c: NSColor, _ a: Align = .left, kern: CGFloat = 0) {
        let attrs: [NSAttributedString.Key: Any] = [.font: f, .foregroundColor: c, .kern: kern]
        let size = (s as NSString).size(withAttributes: attrs)
        let x0 = a == .left ? x : a == .center ? x - size.width / 2 : x - size.width
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: true)
        (s as NSString).draw(at: CGPoint(x: x0, y: y - f.ascender), withAttributes: attrs)
        NSGraphicsContext.restoreGraphicsState()
    }
    /// Word-wrapped lines that fit a width.
    func lines(_ s: String, _ f: NSFont, _ maxW: CGFloat) -> [String] {
        var out: [String] = []
        for para in s.components(separatedBy: "\n") {
            var line = ""
            for word in para.split(separator: " ", omittingEmptySubsequences: false).map(String.init) {
                let t = line.isEmpty ? word : line + " " + word
                if !line.isEmpty && width(t, f) > maxW { out.append(line); line = word } else { line = t }
            }
            out.append(line)
        }
        return out
    }
    func fit(_ s: String, _ f: NSFont, _ maxW: CGFloat) -> String {
        if width(s, f) <= maxW { return s }
        var t = s; while !t.isEmpty && width(t + "…", f) > maxW { t.removeLast() }
        return t + "…"
    }
}

@MainActor
enum Draw {
    static let bg = nsColor("#0d0e12"), text = nsColor("#aaa6c4"), hi = NSColor.white, dim = nsColor("#8a86a3"), rule = nsColor("#25242f")

    // ---------------------------------------------------------------- the LCD
    static func lcd(_ ui: DeviceUI, _ m: AppModel, dancer: (pose: [String], x: CGFloat, lift: Int)? = nil) -> CGImage {
        let p = Paint(840, 840), W: CGFloat = 840, H: CGFloat = 840, L: CGFloat = 28, R = W - 28, MW = R - L
        let acc = nsColor(mixHex(m.accentHex, "#ffffff", 0.45))
        p.fill(CGRect(x: 0, y: 0, width: W, height: H), bg)
        let heads: [DeviceUI.View: String] = [.home: "HOME", .analyzing: m.job?.finished == true ? (m.job?.failed == true ? "COULDN'T READ IT" : "DONE") : "ANALYSING"]
        let head = ui.view == .list ? ui.list?.title ?? "" : ui.view == .page ? (ui.page?.title ?? "").replacingOccurrences(of: "RUN:", with: "") : heads[ui.view] ?? "HOME"
        p.text(p.fit(head, Fonts.vt(50), MW * 0.62), L, 52, Fonts.vt(50), acc)
        var right: [String] = []
        if let j = m.job, !j.finished, ui.view != .analyzing { right.append("reading \(Int(j.progress * 100))%") }
        if m.options.music { right.append("♪") }
        p.text(right.joined(separator: " · "), R, 48, Fonts.vt(50), dim, .right)
        let tape = m.audio.playing ? "▶ " + (m.slotted?.title ?? "") : m.slotted.map { $0.title + ($0.meta.isEmpty ? "" : " · " + $0.meta) } ?? "no tape"
        p.text(p.fit(tape, Fonts.vt(40), MW), L, 96, Fonts.vt(40), dim)
        p.fill(CGRect(x: L, y: 114, width: MW, height: 2), rule)

        switch ui.view {
        case .home where ui.art:
            art(p, m, W, H)
        case .home:
            for (i, s) in Screen.menu.enumerated() {
                let on = i == ui.cursor
                p.text((on ? "▸ " : "  ") + s.rawValue, L, 160 + CGFloat(i) * 35, Fonts.vt(48), on ? hi : text)
            }
            p.fill(CGRect(x: L, y: H - 112, width: MW, height: 2), rule)
            var y = H - 60
            for l in p.lines(Screen.menu[ui.cursor].hint, Fonts.vt(46), MW).prefix(2) { p.text(l, L, y, Fonts.vt(46), dim); y += 44 }
        case .list:
            if let l = ui.list { rows(p, l.rows(), l.cursor, acc: acc, L: L, R: R, W: W); hintLine(p, ui.flash ?? l.hint, L, H, ui.flash != nil ? acc : dim) }
        case .page:
            if let pg = ui.page { page(p, pg, m, acc: acc, L: L, MW: MW, W: W, H: H); hintLine(p, ui.flash ?? pg.okLabel ?? "▲▼ scroll · BACK", L, H, ui.flash != nil || pg.okLabel != nil ? acc : dim) }
        case .analyzing:
            analyzing(p, m, acc: acc, L: L, R: R, MW: MW, H: H)
        }
        if ui.view == .home, let f = ui.flash { p.fill(CGRect(x: 0, y: H - 112, width: W, height: 112), bg); p.text(p.fit(f, Fonts.vt(40), MW), L, H - 50, Fonts.vt(40), acc) }
        if let d = dancer {  // the easter egg: a little pixel dancer along the bottom, with a soft glow round him
            let px: CGFloat = 9, oy = H - 112 - CGFloat(d.lift) * px - 100
            for pass in 0..<2 { for (y, row) in d.pose.enumerated() { for (x, ch) in row.enumerated() where ch == "#" {
                let e: CGFloat = pass == 0 ? 2 : 0
                p.fill(CGRect(x: d.x + CGFloat(x) * px - e, y: oy + CGFloat(y) * px - e, width: px + e * 2, height: px + e * 2), pass == 0 ? NSColor(srgbRed: 0.88, green: 0.84, blue: 1, alpha: 0.75) : nsColor("#050507"))
            } } }
        }
        return p.image
    }

    static func hintLine(_ p: Paint, _ s: String, _ L: CGFloat, _ H: CGFloat, _ c: NSColor) {
        p.fill(CGRect(x: L, y: H - 70, width: 840 - 2 * L, height: 2), rule)
        p.text(p.fit(s, Fonts.vt(36), 840 - 2 * L), L, H - 24, Fonts.vt(36), c)
    }

    static func rows(_ p: Paint, _ rows: [DeviceUI.Row], _ cursor: Int, acc: NSColor, L: CGFloat, R: CGFloat, W: CGFloat) {
        let vis = 10, lh: CGFloat = 58, y0: CGFloat = 178, f = Fonts.vt(50), n = rows.count
        let start = max(0, min(cursor - vis / 2, n - vis))
        for j in 0..<min(vis, n) {
            let i = start + j, r = rows[i], y = y0 + CGFloat(j) * lh, on = i == cursor
            if on { p.text("▸", L, y, f, hi) }
            var rw: CGFloat = 0
            if let right = r.right {
                let rt = p.fit(right, f, 300)
                p.text(rt, R - 8, y, f, r.off ? dim : on ? hi : acc, .right); rw = p.width(rt, f) + 24
            }
            p.text(p.fit(r.label, f, R - 8 - rw - (L + 44)), L + 44, y, f, on ? hi : text)
        }
        if n > vis {
            let top = y0 - lh * 0.75, th = CGFloat(vis) * lh
            p.fill(CGRect(x: W - 14, y: top, width: 4, height: th), nsColor("#1c1b25"))
            p.fill(CGRect(x: W - 14, y: top + th * CGFloat(start) / CGFloat(n), width: 4, height: th * CGFloat(vis) / CGFloat(n)), dim)
        }
    }

    static func page(_ p: Paint, _ pg: DeviceUI.Page, _ m: AppModel, acc: NSColor, L: CGFloat, MW: CGFloat, W: CGFloat, H: CGFloat) {
        let f = Fonts.vt(40), lh: CGFloat = 42, top: CGFloat = 166, vis = Int((H - 90 - top) / lh) + 1
        var body: [String]
        if pg.title.hasPrefix("RUN:"), let r = m.run {
            body = r.lines.flatMap { p.lines($0, f, MW) }
            body.append(r.running ? "…" : r.code == 0 ? "✓ done" : "✗ it stopped with an error")
            let from = max(0, body.count - vis)
            for (i, l) in body[from...].enumerated() { p.text(l, L, top + CGFloat(i) * lh, f, i == body.count - from - 1 ? acc : text) }
            return
        }
        body = p.lines(pg.text, f, MW - 20)
        let start = min(pg.scroll, max(0, body.count - vis))
        for (i, l) in body.dropFirst(start).prefix(vis).enumerated() { p.text(l, L, top + CGFloat(i) * lh, f, text) }
        if body.count > vis {
            let th = CGFloat(vis) * lh
            p.fill(CGRect(x: W - 14, y: top - 30, width: 4, height: th), nsColor("#1c1b25"))
            p.fill(CGRect(x: W - 14, y: top - 30 + th * CGFloat(start) / CGFloat(body.count), width: 4, height: th * CGFloat(vis) / CGFloat(body.count)), dim)
        }
    }

    static func analyzing(_ p: Paint, _ m: AppModel, acc: NSColor, L: CGFloat, R: CGFloat, MW: CGFloat, H: CGFloat) {
        guard let j = m.job else { return }
        p.text(p.fit(j.track.lastPathComponent, Fonts.vt(46), MW), L, 166, Fonts.vt(46), NSColor.white)
        for (i, s) in Job.steps.enumerated() {
            let y = 222 + CGFloat(i) * 40, done = i < j.step || j.finished, now = i == j.step && !j.finished
            p.text((done ? "✓ " : now ? "▸ " : "  ") + s, L, y, Fonts.vt(40), done ? acc : now ? .white : dim)
        }
        let pct = Int(j.progress * 100)
        p.text("\(pct)%", R, 222, Fonts.vt(90), acc, .right)
        p.text(clock(Date().timeIntervalSince(j.started)), R, 280, Fonts.vt(40), dim, .right)
        if !j.finished { p.text(Job.quips[min(j.step, Job.quips.count - 1)], L, 222 + 9 * 40 + 20, Fonts.vt(40), text) }
        p.fill(CGRect(x: L, y: H - 180, width: MW, height: 2), rule)
        var y = H - 136
        for l in j.lines.suffix(3) { p.text(p.fit(l, Fonts.vt(34), MW), L, y, Fonts.vt(34), dim); y += 36 }
        p.text(j.finished ? (j.failed ? "BACK goes home" : "OK opens the OVERVIEW") : "BACK hides this: it keeps reading", L, H - 24, Fonts.vt(36), acc)
    }

    /// MUSIC IS ART over drifting lines.
    static func art(_ p: Paint, _ m: AppModel, _ W: CGFloat, _ H: CGFloat) {
        let t = Date().timeIntervalSinceReferenceDate
        for k in 0..<9 {
            let path = CGMutablePath()
            for xi in stride(from: 0, through: Int(W), by: 6) {
                let x = Double(xi), kk = Double(k)
                let y = 164 + kk * 64 + sin(x / 70 + t * (0.6 + kk * 0.13) + kk) * (18 + kk * 3) + sin(x / 23 - t * 1.3) * 4
                xi == 0 ? path.move(to: CGPoint(x: x, y: y)) : path.addLine(to: CGPoint(x: x, y: y))
            }
            p.ctx.addPath(path); p.ctx.setLineWidth(k % 3 == 1 ? 3 : 2)
            p.ctx.setStrokeColor(k % 3 == 1 ? nsColor(m.accentHex).cgColor : nsColor("#aaa6c4", 0.18 + CGFloat(k) * 0.03).cgColor); p.ctx.strokePath()
        }
        p.fill(CGRect(x: 28, y: H / 2 - 60, width: W - 56, height: 120), nsColor("#0d0e12", 0.82))
        p.text("MUSIC IS ART", W / 2, H / 2 + 26, Fonts.vt(84), .white, .center)
    }

    // ---------------------------------------------------------------- BPM / KEY / LUFS
    static func readouts(_ m: AppModel) -> CGImage {
        let p = Paint(384, 540), W: CGFloat = 384, H: CGFloat = 540, acc = nsColor(mixHex(m.accentHex, "#ffffff", 0.45))
        p.fill(CGRect(x: 0, y: 0, width: W, height: H), bg)
        let s = m.slotted, live = m.job.map { !$0.finished } ?? false, step = m.job?.step ?? 99
        let spin = { (n: Int) in String(Int.random(in: 0..<n)) }
        let rows: [(String, String?, Bool)] = [
            ("BPM", live && step < 3 ? spin(200) : s?.bpm.map { String(Int($0.rounded())) }, live && step < 3),
            ("KEY", live && step < 4 ? ["A", "B", "C", "D", "E", "F", "G"].randomElement()! : s?.shortKey, live && step < 4),
            ("LUFS", live && step < 8 ? "-" + spin(14) + "." + spin(10) : s?.lufs.map { String(format: "%.1f", $0) }, live && step < 8),
        ]
        for (i, r) in rows.enumerated() {
            let y = CGFloat(i) * H / 3, rh = H / 3
            if i > 0 { p.fill(CGRect(x: 24, y: y, width: W - 48, height: 2), rule) }
            p.text(r.0, 26, y + rh * 0.3, Fonts.vt(40), dim)
            p.text(r.1 ?? "--", W - 26, y + rh * 0.88, Fonts.vt(100), r.2 ? nsColor("#5d5a72") : r.1 == nil ? nsColor("#3a3850") : acc, .right)
        }
        return p.image
    }

    // ---------------------------------------------------------------- the printed top plate
    static let PX: CGFloat = 40
    static func plate(_ b: Body, plateW: CGFloat, plateD: CGFloat, keys: [KeySpec]) -> CGImage {
        let p = Paint(Int(plateW * PX), Int(plateD * PX))
        let P = { (x: CGFloat, z: CGFloat) in CGPoint(x: (x + plateW / 2) * PX, y: (z + plateD / 2) * PX) }
        p.fill(CGRect(x: 0, y: 0, width: CGFloat(p.w), height: CGFloat(p.h)), nsColor(b.albedo))
        if b.brushed { for y in 0..<p.h { p.fill(CGRect(x: 0, y: CGFloat(y), width: CGFloat(p.w), height: 1), Bool.random() ? NSColor(white: 1, alpha: .random(in: 0...0.07)) : NSColor(white: 0, alpha: .random(in: 0...0.07))) } }
        if b.grain { for _ in 0..<(p.w * p.h / 60) { p.fill(CGRect(x: .random(in: 0..<CGFloat(p.w)), y: .random(in: 0..<CGFloat(p.h)), width: 1.4, height: 1.4), NSColor(white: 1, alpha: .random(in: 0...0.05))) } }
        func well(_ x: CGFloat, _ z: CGFloat, _ w: CGFloat, _ d: CGFloat, _ r: CGFloat) {
            let o = P(x - w / 2, z - d / 2), rect = CGRect(x: o.x, y: o.y, width: w * PX, height: d * PX)
            p.fill(rect, nsColor(b.well), radius: r * PX)
            p.ctx.saveGState()
            p.ctx.addPath(CGPath(roundedRect: rect, cornerWidth: r * PX, cornerHeight: r * PX, transform: nil)); p.ctx.clip()
            p.ctx.setShadow(offset: CGSize(width: 0, height: 6), blur: 16, color: NSColor(white: 0, alpha: 0.7).cgColor)
            p.ctx.setStrokeColor(NSColor(white: 0, alpha: 0.6).cgColor); p.ctx.setLineWidth(12)
            p.ctx.addPath(CGPath(roundedRect: rect, cornerWidth: r * PX, cornerHeight: r * PX, transform: nil)); p.ctx.strokePath()
            p.ctx.restoreGState()
        }
        well(Layout.lcd.x, Layout.lcd.z, Layout.lcd.w + 1, Layout.lcd.d + 1, 0.7)
        well(Layout.ro.x, Layout.ro.z, Layout.ro.w + 0.8, Layout.ro.d + 0.8, 0.6)
        well(0, 8.6, 7.1, 7.1, 3.55)
        for k in keys { k.round ? well(k.x, k.z, k.r * 2 + 0.7, k.r * 2 + 0.7, k.r + 0.35) : well(k.x, k.z, k.w + 0.6, k.d + 0.6, k.pill ? (k.d + 0.6) / 2 : 0.6) }
        well(Layout.slot.x, Layout.slot.z, Layout.slot.w + 1.6, 2.2, 0.6)
        let s = P(Layout.slot.x - Layout.slot.w / 2, Layout.slot.z - 0.28)
        p.fill(CGRect(x: s.x, y: s.y, width: Layout.slot.w * PX, height: 0.56 * PX), nsColor("#030304"), radius: 0.28 * PX)
        let lg = P(-17.6, -13.4); p.text("utopia.lab", lg.x, lg.y + 14, Fonts.logo(46), nsColor(b.logo))
        for k in keys where !k.label.isEmpty {
            let lp = P(k.x, k.round ? k.z + k.r + 0.85 : k.z + k.d / 2 + 0.85)
            p.text(k.label, lp.x, lp.y + 6, Fonts.cinzel(15), nsColor(b.ink), .center, kern: 4)
        }
        return p.image
    }

    // ---------------------------------------------------------------- key labels and tape labels
    static func keyLabel(_ k: KeySpec) -> CGImage {
        let s: CGFloat = 64, w = k.round ? k.r * 2 : k.w, d = k.round ? k.r * 2 : k.d
        let p = Paint(Int(w * s), Int(d * s)), W = CGFloat(p.w), H = CGFloat(p.h)
        let ink = k.dark ? nsColor("#c6c7cc") : nsColor("#2a2a2e")
        if let sym = k.symbol, let img = NSImage(systemSymbolName: sym, accessibilityDescription: nil)?.withSymbolConfiguration(.init(pointSize: min(W, H) * 0.42, weight: .medium)) {
            let tinted = NSImage(size: img.size, flipped: false) { r in img.draw(in: r); ink.set(); r.fill(using: .sourceAtop); return true }
            NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(cgContext: p.ctx, flipped: true)
            tinted.draw(in: CGRect(x: W / 2 - img.size.width / 2, y: H / 2 - img.size.height / 2, width: img.size.width, height: img.size.height))
            NSGraphicsContext.restoreGraphicsState()
        } else if k.id == "plus" {
            p.text("+", W / 2, H / 2 + 50, .systemFont(ofSize: 150, weight: .light), ink, .center)
        } else if !k.text.isEmpty {
            let f = Fonts.cinzel(k.text.count > 2 ? 36 : 50)
            p.text(k.text, W / 2, H / 2 + 14, f, ink, .center, kern: 4)
        }
        return p.image
    }

    /// A tape's top edge, the part you read when it stands in the tray.
    static func tapeSpine(_ title: String, tint: String) -> CGImage {
        let p = Paint(950, 76), W: CGFloat = 950
        p.fill(CGRect(x: 0, y: 4, width: W, height: 68), nsColor(tint), radius: 10)
        p.text(p.fit(title, Fonts.hand(60), W - 60), 30, 58, Fonts.hand(60), nsColor("#24212b"))
        return p.image
    }

    /// The tray's top: a slot for every tape, all the way down to the cupholder. w runs from just inside the
    /// tray's left edge to just over the device's edge.
    static func trayTop(_ b: Body, w: CGFloat, d: CGFloat) -> CGImage {
        let p = Paint(Int(w * PX), Int(d * PX)), vis = w - CGFloat(Layout.over)
        p.fill(CGRect(x: 0, y: 0, width: CGFloat(p.w), height: CGFloat(p.h)), nsColor(b.albedo))
        for k in 0..<Layout.slots {
            let y = (CGFloat(-Layout.tray.d / 2 + 1.4 + Float(k) * 1.3) + d / 2) * PX
            p.fill(CGRect(x: 0.8 * PX, y: y - 0.42 * PX, width: (vis - 1.6) * PX, height: 0.84 * PX), nsColor("#060607"), radius: 0.3 * PX)
        }
        return p.image
    }

    /// Where the tray's top is solid (white) and where the cupholder's hole goes through it (black).
    static func trayHole(w: CGFloat, d: CGFloat) -> CGImage {
        let p = Paint(Int(w * PX / 4), Int(d * PX / 4)), s = PX / 4
        p.fill(CGRect(x: 0, y: 0, width: CGFloat(p.w), height: CGFloat(p.h)), .white)
        let c = CGPoint(x: (CGFloat(Layout.cup.x - (Layout.tray.x - Layout.tray.w / 2)) - 0.1) * s, y: (CGFloat(Layout.cup.z - Layout.tray.z) + d / 2) * s), r = CGFloat(Layout.cup.r + 0.03) * s
        p.fill(CGRect(x: c.x - r, y: c.y - r, width: r * 2, height: r * 2), .black, radius: r)
        return p.image
    }

    static func tapeLabel(_ title: String, _ meta: String, tint: String) -> CGImage {
        let p = Paint(640, 410), W: CGFloat = 640
        p.fill(CGRect(x: 18, y: 24, width: W - 36, height: 210), nsColor(tint), radius: 10)
        p.fill(CGRect(x: 18, y: 190, width: W - 36, height: 8), nsColor(mixHex(tint, "#000000", 0.25)))
        p.text(p.fit(title, Fonts.hand(84), W - 80), 40, 120, Fonts.hand(84), nsColor("#24212b"))
        p.text(p.fit(meta, Fonts.hand(44), W - 80), 44, 176, Fonts.hand(44), nsColor("#4a4553"))
        for cx in [0.33, 0.67] { p.fill(CGRect(x: W * cx - 34, y: 268, width: 68, height: 68), nsColor("#d6d0c2"), radius: 34); p.fill(CGRect(x: W * cx - 14, y: 288, width: 28, height: 28), nsColor("#1d1d21"), radius: 14) }
        return p.image
    }
}

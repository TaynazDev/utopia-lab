// SPDX-License-Identifier: GPL-3.0-or-later
// Drawing shared by the big views' screens: the dark glass, wrapped words, static, the signal bars.
import AppKit

extension Paint {
    var W: CGFloat { CGFloat(w) }
    var H: CGFloat { CGFloat(h) }
    /// The screen's dark glass.
    func glass() { fill(CGRect(x: 0, y: 0, width: W, height: H), nsColor("#0d0e12")) }
    func stroke(_ a: CGPoint, _ b: CGPoint, _ c: NSColor, _ width: CGFloat) {
        ctx.setStrokeColor(c.cgColor); ctx.setLineWidth(width); ctx.setLineCap(.round)
        ctx.move(to: a); ctx.addLine(to: b); ctx.strokePath()
    }
    /// Words wrapped to a width, from a baseline down. Gives back where the next line would go.
    @discardableResult
    func wrap(_ s: String, _ f: NSFont, x: CGFloat, y: CGFloat, maxW: CGFloat, lh: CGFloat, _ c: NSColor, maxLines: Int = 99) -> CGFloat {
        var y = y
        for (i, l) in lines(s, f, maxW).enumerated() where i < maxLines { text(l, x, y, f, c); y += lh }
        return y
    }
    /// Grey snow, as if the signal were weak. Moves on every 50 ms.
    func snow(from y0: CGFloat, density: CGFloat, cell: CGFloat) {
        let seed = CGFloat(Int(CACurrentMediaTime() * 20))
        var y = y0
        while y < H {
            var x: CGFloat = 0
            while x < W {
                if hash2(x + seed * 13, y + seed * 7) <= density {
                    let v = (40 + hash2(y, x + seed) * 90) / 255
                    fill(CGRect(x: x, y: y, width: cell, height: cell), NSColor(srgbRed: v, green: v, blue: v + 12 / 255, alpha: 1))
                }
                x += cell
            }
            y += cell
        }
    }
    /// The picture resolving out of the dark, block by block (r from 0 to 1).
    func blocks(from y0: CGFloat, _ r: CGFloat, cell: CGFloat = 16) {
        var y = y0
        while y < H { var x: CGFloat = 0; while x < W { if hash2(x, y) > r { fill(CGRect(x: x, y: y, width: cell, height: cell), nsColor("#0d0e12")) }; x += cell }; y += cell }
    }
    /// Four signal bars, n lit.
    func signal(_ x: CGFloat, _ y: CGFloat, _ n: Int, _ h: CGFloat, _ lit: NSColor) {
        for i in 0..<4 { fill(CGRect(x: x + CGFloat(i) * 14, y: y - CGFloat(i + 1) * h, width: 10, height: CGFloat(i + 1) * h), i < n ? lit : nsColor("#2b2a36")) }
    }
}

/// A steady pseudo-random number in 0...1 for a point.
func hash2(_ a: CGFloat, _ b: CGFloat) -> CGFloat { let s = sin(a * 127.1 + b * 311.7) * 43758.5453; return s - s.rounded(.down) }

/// Minutes, seconds and tenths: 1:21.4.
func clockTenths(_ t: Double) -> String { let t = max(0, t), m = Int(t / 60), s = t - Double(m) * 60; return "\(m):" + String(format: "%04.1f", s) }

/// A signed number: +0.5, −3.0.
func signed(_ v: Double, _ d: Int = 1) -> String { (v > 0 ? "+" : v < 0 ? "−" : "") + String(format: "%.\(d)f", abs(v)) }

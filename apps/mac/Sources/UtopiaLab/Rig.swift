// SPDX-License-Identifier: GPL-3.0-or-later
// The parts all the hardware is made of: rubber pads, LEDs, screens, knobs and faders, the printed top they sit
// on, and the shapes and materials they share. The device and every big view it turns into are built from these.
// Simple shapes for now: Blender models replace them later, and the names and places stay.
import AppKit
import RealityKit
import SwiftUI

@MainActor
enum Rig {
    static let off = nsColor("#141417")

    static func pbr(_ hex: String, rough: Float, metal: Float) -> PhysicallyBasedMaterial {
        var m = PhysicallyBasedMaterial()
        m.baseColor = .init(tint: nsColor(hex)); m.roughness = .init(floatLiteral: rough); m.metallic = .init(floatLiteral: metal)
        return m
    }
    static func rubber(white: Bool, glow: NSColor? = nil, level: Float = 0) -> PhysicallyBasedMaterial {
        var m = pbr(white ? "#e4e2dc" : "#2d2e32", rough: white ? 0.78 : 0.82, metal: 0)
        m.sheen = .init(tint: white ? .white : nsColor("#55565c"))
        m.emissiveColor = .init(color: glow ?? .black); m.emissiveIntensity = glow == nil ? 0 : level
        return m
    }
    static func texture(_ cg: CGImage) -> TextureResource? { try? TextureResource(image: cg, options: .init(semantic: .color)) }
    /// A printed or lit picture with see-through parts, laid on top of something.
    static func decal(_ cg: CGImage) -> UnlitMaterial? {
        guard let t = texture(cg) else { return nil }
        var m = UnlitMaterial(); m.color = .init(tint: .white, texture: .init(t)); m.blending = .transparent(opacity: 1.0)
        return m
    }
    /// An LED's colour: off, up to the light colour at 1, towards white past it.
    static func led(_ accent: NSColor, _ v: Float) -> NSColor {
        if v <= 0.001 { return off }
        let a = accent.usingColorSpace(.sRGB) ?? accent, o = off.usingColorSpace(.sRGB)!
        if v <= 1 { let t = CGFloat(v); return NSColor(srgbRed: o.redComponent + (a.redComponent - o.redComponent) * t, green: o.greenComponent + (a.greenComponent - o.greenComponent) * t, blue: o.blueComponent + (a.blueComponent - o.blueComponent) * t, alpha: 1) }
        let t = CGFloat(min(1, v - 1)) * 0.65
        return NSColor(srgbRed: a.redComponent + (1 - a.redComponent) * t, green: a.greenComponent + (1 - a.greenComponent) * t, blue: a.blueComponent + (1 - a.blueComponent) * t, alpha: 1)
    }

    /// A box with rounded corners seen from above and a soft edge, lying flat and centred.
    static func rounded(_ w: Float, _ h: Float, _ d: Float, radius: Float, chamfer: Float = 0.1, openTop: Bool = false) -> MeshResource {
        let r = min(radius, w / 2 - 0.001, d / 2 - 0.001)
        let path = Path(roundedRect: CGRect(x: -CGFloat(w) / 2, y: -CGFloat(d) / 2, width: CGFloat(w), height: CGFloat(d)), cornerRadius: CGFloat(max(0.01, r)))
        var o = MeshResource.ShapeExtrusionOptions()
        let ch = min(chamfer, h / 3); o.extrusionMethod = .linear(depth: h - 2 * ch); o.chamferRadius = ch; o.boundaryResolution = .uniformSegmentsPerSpan(segmentCount: 8)
        if openTop { o.materialAssignment = .init(front: 1, back: 1, extrusion: 0, frontChamfer: 0, backChamfer: 0) }   // the flat faces take material 1 (see-through): something else lies on top
        guard let mesh = try? MeshResource(extruding: path, extrusionOptions: o) else { return .generateBox(width: w, height: h, depth: d, cornerRadius: min(r, h / 2)) }
        var contents = mesh.contents
        let c = mesh.bounds.center, turn = simd_quatf(angle: -.pi / 2, axis: [1, 0, 0])
        contents.models = MeshModelCollection(contents.models.map { model in
            var mm = model
            mm.parts = MeshPartCollection(model.parts.map { part in
                var p = part
                p.positions = MeshBuffer(part.positions.map { turn.act($0 - c) })
                if let n = part.normals { p.normals = MeshBuffer(n.map { turn.act($0) }) }
                return p
            })
            return mm
        })
        return (try? MeshResource.generate(from: contents)) ?? mesh
    }
    /// A shape turned on a lathe: the profile is (radius, height) points, round the y axis.
    /// Walk it outward along the bottom, up the outside, inward over the top, so the faces look out.
    static func lathe(_ pts: [SIMD2<Float>], segments n: Int = 48, uvByHeight: Bool = false) -> MeshResource {
        var pos: [SIMD3<Float>] = [], nor: [SIMD3<Float>] = [], uv: [SIMD2<Float>] = [], idx: [UInt32] = []
        let ys = pts.map(\.y), y0 = ys.min() ?? 0, yh = max(0.001, (ys.max() ?? 1) - y0)
        for s in 0..<(pts.count - 1) {
            let a = pts[s], b = pts[s + 1], d = b - a
            guard simd_length(d) > 1e-5 else { continue }
            let n2 = simd_normalize(SIMD2(d.y, -d.x)), base = UInt32(pos.count)
            for i in 0...n {
                let t = Float(i) / Float(n) * 2 * .pi, c = cos(t), sn = -sin(t)
                for (k, q) in [a, b].enumerated() {
                    pos.append([q.x * c, q.y, q.x * sn]); nor.append(simd_normalize([n2.x * c, n2.y, n2.x * sn] + [0, 1e-6, 0]))
                    uv.append([Float(i) / Float(n), uvByHeight ? 1 - (q.y - y0) / yh : 1 - Float(s + k) / Float(pts.count - 1)])
                }
            }
            for i in 0..<n { let v = base + UInt32(i * 2); idx += [v, v + 2, v + 1, v + 1, v + 2, v + 3] }
        }
        var desc = MeshDescriptor()
        desc.positions = MeshBuffers.Positions(pos); desc.normals = MeshBuffers.Normals(nor); desc.textureCoordinates = MeshBuffers.TextureCoordinates(uv)
        desc.primitives = .triangles(idx)
        return (try? MeshResource.generate(from: [desc])) ?? .generateSphere(radius: 0.1)
    }
    /// A flat ring (a washer): for the cupholder and the bin's lip.
    static func ring(_ outer: Float, _ inner: Float, _ h: Float) -> MeshResource {
        lathe([[inner, 0], [outer, 0], [outer, h], [inner, h], [inner, 0]], segments: 64)
    }
    /// A hit shape that matches a part, for pointing at it.
    static func hittable(_ e: Entity, _ name: String, w: Float, h: Float, d: Float) {
        e.name = name
        e.components.set(CollisionComponent(shapes: [.generateBox(width: w, height: h, depth: d)]))
    }
}

/// A rubber key, flat or round, white or dark. Lights up through its rubber; sinks when pressed.
@MainActor
final class Pad {
    let id: String, x: Float, z: Float, w: Float, d: Float, h: Float, white: Bool
    let e = ModelEntity()
    var lit: Float = 0, down = false, rise: Float = 1
    private var p: Float = 0, v: Float = 0, shownLevel: Float = -1, shownAccent = "", label: ModelEntity?
    private let round: Bool

    init(_ owner: String, _ id: String, x: Float, z: Float, w: Float, d: Float, round: Bool = false, white: Bool = true, tall: Bool = false, text: String = "", sub: String? = nil, size: CGFloat? = nil) {
        self.id = id; self.x = x; self.z = z; self.w = w; self.d = d; self.white = white; self.round = round
        h = tall ? 0.95 : 0.55
        e.model = ModelComponent(mesh: Pad.made(w, h, d, round: round) ?? Rig.rounded(w, h, d, radius: round ? w / 2 : min(0.32, d / 2 - 0.02, w / 2 - 0.02), chamfer: 0.1), materials: [Rig.rubber(white: white)])
        Rig.hittable(e, owner + ":" + id, w: w, h: h + 0.4, d: d)
        relabel(text, sub: sub, size: size)
    }
    /// The Blender cap (Models/parts.py) at this size: its halves slide apart, so the corners and rounded top stay the same.
    static func made(_ w: Float, _ h: Float, _ d: Float, round: Bool) -> MeshResource? {
        let dy = (h - 0.55) / 2
        if round { return Rig.madeMesh("parts", "pad_round", scale: [w, 1, w]) { [$0.x, $0.y + ($0.y > 0 ? dy : -dy), $0.z] } }
        guard w >= 0.7, d >= 0.7 else { return nil }
        let dx = (w - 0.7) / 2, dz = (d - 0.7) / 2
        return Rig.madeMesh("parts", "pad") { [$0.x + ($0.x > 0 ? dx : -dx), $0.y + ($0.y > 0 ? dy : -dy), $0.z + ($0.z > 0 ? dz : -dz)] }
    }
    func relabel(_ text: String, sub: String? = nil, size: CGFloat? = nil) {
        label?.removeFromParent(); label = nil
        guard !text.isEmpty, let mat = Rig.decal(Board.padLabel(w: w, d: d, text: text, sub: sub, white: white, size: size)) else { return }
        let lw = round ? w * 0.86 : min(w * 0.94, w - 0.3), ld = round ? lw : min(d * 0.94, d - 0.3)   // inside the flat top
        let l = ModelEntity(mesh: .generatePlane(width: lw, depth: ld, cornerRadius: round ? lw / 2 : 0.2), materials: [mat])
        l.position.y = h / 2 + 0.004; e.addChild(l); label = l
    }
    func update(_ dt: Float, top: Float, accent: NSColor, accentHex: String, glow: Float) {
        let dt = min(dt, 0.03), target: Float = down ? 1 : 0
        v += (900 * (target - p) - 22 * v) * dt; p += v * dt
        e.position = [x, top + h / 2 - max(-0.05, p) * 0.28 - (1 - rise) * 1.3, z]
        e.isEnabled = rise > 0.01
        let level = (lit * glow * 20).rounded() / 20
        if level != shownLevel || (level > 0 && accentHex != shownAccent) {
            shownLevel = level; shownAccent = accentHex
            e.model?.materials = [Rig.rubber(white: white, glow: level > 0 ? accent : nil, level: (white ? 1.5 : 0.9) * level)]
        }
    }
}

/// A little light: a dot or a bar.
@MainActor
final class LED {
    let e: ModelEntity
    private var last = -1
    init(x: Float, y: Float, z: Float, w: Float = 0, d: Float = 0, r: Float = 0.16) {
        e = ModelEntity(mesh: w > 0 ? .generateBox(width: w, height: 0.08, depth: d) : .generateSphere(radius: r), materials: [UnlitMaterial(color: Rig.off)])
        e.position = [x, y, z]
    }
    func set(_ c: NSColor) {
        let s = c.usingColorSpace(.sRGB) ?? c, k = Int(s.redComponent * 255) << 16 | Int(s.greenComponent * 255) << 8 | Int(s.blueComponent * 255)
        if k != last { last = k; e.model?.materials = [UnlitMaterial(color: c)] }
    }
}

/// A screen set into the top: a picture that's drawn again whenever it changes.
@MainActor
final class Display {
    let e: ModelEntity, w: Float, d: Float, px: (Int, Int)
    private var tex: TextureResource?, lastBright: Float = -1
    init(_ owner: String, _ id: String, x: Float, z: Float, w: Float, d: Float, px: (Int, Int), y: Float) {
        self.w = w; self.d = d; self.px = px
        e = ModelEntity(mesh: .generatePlane(width: w, depth: d, cornerRadius: 0.15), materials: [UnlitMaterial(color: .black)])
        e.position = [x, y, z]
        Rig.hittable(e, owner + ":" + id, w: w, h: 0.2, d: d)
    }
    func show(_ img: CGImage, bright: Float = 1) {
        let b = (bright * 20).rounded() / 20
        if let tex { try? tex.replace(withImage: img, options: .init(semantic: .color)) }
        else { tex = Rig.texture(img); lastBright = -1 }
        if b != lastBright, let tex {
            lastBright = b
            var m = UnlitMaterial(applyPostProcessToneMap: false); m.color = .init(tint: NSColor(white: CGFloat(b), alpha: 1), texture: .init(tex))
            e.model?.materials = [m]
        }
    }
    /// Where on the screen a point (in the owner's space) falls, 0...1 across and down.
    func uv(_ p: SIMD3<Float>) -> SIMD2<Float> { [(p.x - (e.position.x - w / 2)) / w, (p.z - (e.position.z - d / 2)) / d] }
}

/// A knob: ridged rubber with a white line on top. Turns from 7 o'clock to 5 o'clock.
@MainActor
final class Knob {
    let id: String, x: Float, z: Float, r: Float
    let g = Entity()
    var value: Float = 0, rise: Float = 1
    private var shown: Float = 0
    init(_ owner: String, _ id: String, x: Float, z: Float, r: Float = 0.95, h: Float = 1.1) {
        self.id = id; self.x = x; self.z = z; self.r = r
        let body = ModelEntity(mesh: Rig.madeMesh("parts", "knob", scale: [r, h, r]) ?? Rig.lathe([[0, 0], [r * 1.06, 0], [r, h], [r * 0.72, h], [r * 0.72, h + 0.04], [0, h + 0.04]], segments: 40), materials: [Rig.pbr("#232428", rough: 0.55, metal: 0.25)])
        body.name = owner + ":" + id
        body.components.set(CollisionComponent(shapes: [ShapeResource.generateBox(width: r * 2, height: h + 0.3, depth: r * 2).offsetBy(translation: [0, h / 2, 0])]))
        let notch = ModelEntity(mesh: .generateBox(width: 0.14, height: 0.05, depth: r * 0.7), materials: [UnlitMaterial(color: .white)])
        notch.position = [0, h + 0.05, -r * 0.55]
        g.addChild(body); body.addChild(notch)
    }
    static func arc(_ f: Float) -> Float { (-135 + 270 * f) * .pi / 180 }
    func update(_ dt: Float, top: Float) {
        shown += (value - shown) * min(1, dt * 14)
        g.position = [x, top - (1 - rise) * 1.4, z]
        g.orientation = simd_quatf(angle: -Knob.arc(shown), axis: [0, 1, 0])
        g.isEnabled = rise > 0.01
    }
}

/// A fader: a rubber cap on a long track. z0 is the bottom (quiet), z1 the top.
@MainActor
final class Fader3 {
    let id: String, x: Float, z0: Float, z1: Float
    let cap: ModelEntity, track: Entity
    var value: Float = 0.8
    init(_ owner: String, _ id: String, x: Float, z0: Float, z1: Float) {
        self.id = id; self.x = x; self.z0 = z0; self.z1 = z1
        cap = ModelEntity(mesh: Rig.madeMesh("parts", "fader") ?? Rig.rounded(2.4, 1.0, 1.25, radius: 0.3, chamfer: 0.12), materials: [Rig.rubber(white: false)])
        let line = ModelEntity(mesh: .generateBox(width: 2.1, height: 0.02, depth: 0.14), materials: [UnlitMaterial(color: nsColor("#e9e7f0"))])
        line.position.y = 0.51; cap.addChild(line)
        Rig.hittable(cap, owner + ":" + id, w: 2.4, h: 1.2, d: 1.25)
        track = Entity(); Rig.hittable(track, owner + ":" + id, w: 2.6, h: 0.3, d: abs(z0 - z1) + 1.4)
        track.position = [x, 0, (z0 + z1) / 2]
    }
    func update(top: Float) { cap.position = [x, top + 0.5, z0 - (z0 - z1) * value]; track.position.y = top + 0.05 }
    func value(at z: Float) -> Float { max(0, min(1, (z0 - z) / (z0 - z1))) }
}

/// The printed top of a piece of hardware: its finish, the wells its parts sit in, and the words on it.
/// Drawn in the device's own units (40 pixels each), so the prints sit under their parts.
@MainActor
struct Board {
    static let PX: CGFloat = 40
    let p: Paint, b: Body, W: CGFloat, D: CGFloat
    init(_ b: Body, w: Float, d: Float) {
        self.b = b; W = CGFloat(w - 0.2); D = CGFloat(d - 0.2)
        p = Paint(Int(W * Board.PX), Int(D * Board.PX))
        p.fill(CGRect(x: 0, y: 0, width: CGFloat(p.w), height: CGFloat(p.h)), nsColor(b.albedo))
        if b.brushed { for y in stride(from: 0, to: p.h, by: 1) { p.fill(CGRect(x: 0, y: CGFloat(y), width: CGFloat(p.w), height: 1), NSColor(white: (y * 7919) % 2 == 0 ? 1 : 0, alpha: CGFloat((y * 104729) % 70) / 1000)) } }
    }
    func P(_ x: Float, _ z: Float) -> CGPoint { CGPoint(x: (CGFloat(x) + W / 2) * Board.PX, y: (CGFloat(z) + D / 2) * Board.PX) }
    func well(_ x: Float, _ z: Float, _ w: Float, _ d: Float, _ r: Float, deep: Bool = false) {
        let o = P(x - w / 2, z - d / 2), rect = CGRect(x: o.x, y: o.y, width: CGFloat(w) * Board.PX, height: CGFloat(d) * Board.PX), rr = CGFloat(r) * Board.PX
        p.fill(rect, deep ? nsColor("#0b0b0d") : nsColor(b.well), radius: rr)
        p.ctx.saveGState()
        p.ctx.addPath(CGPath(roundedRect: rect, cornerWidth: rr, cornerHeight: rr, transform: nil)); p.ctx.clip()
        p.ctx.setShadow(offset: CGSize(width: 0, height: 6), blur: 16, color: NSColor(white: 0, alpha: 0.7).cgColor)
        p.ctx.setStrokeColor(NSColor(white: 0, alpha: 0.6).cgColor); p.ctx.setLineWidth(12)
        p.ctx.addPath(CGPath(roundedRect: rect, cornerWidth: rr, cornerHeight: rr, transform: nil)); p.ctx.strokePath()
        p.ctx.restoreGState()
    }
    func pad(_ k: Pad) { well(k.x, k.z, k.w + 0.6, k.d + 0.6, min(0.6, (k.d + 0.6) / 2)) }
    func screen(_ s: Display) { well(s.e.position.x, s.e.position.z, s.w + 0.9, s.d + 0.9, 0.6) }
    func text(_ s: String, _ x: Float, _ z: Float, size: CGFloat = 17, _ a: Paint.Align = .center, logo: Bool = false) {
        let at = P(x, z), f = Fonts.cinzel(size)
        p.text(s, at.x, at.y + size * 0.36, f, nsColor(logo ? b.logo : b.ink), a, kern: 4)
    }
    func logo(_ x: Float, _ z: Float, _ word: String) {
        let at = P(x, z); p.text("utopia.lab", at.x, at.y + 16, Fonts.logo(54), nsColor(b.logo))
        p.text(word, at.x + p.width("utopia.lab", Fonts.logo(54)) + 18, at.y + 8, Fonts.cinzel(17), nsColor(b.ink), kern: 4)
    }
    func line(_ x0: Float, _ z0: Float, _ x1: Float, _ z1: Float, width: CGFloat = 2.4) {
        p.ctx.setStrokeColor(nsColor(b.ink).cgColor); p.ctx.setLineWidth(width)
        p.ctx.move(to: P(x0, z0)); p.ctx.addLine(to: P(x1, z1)); p.ctx.strokePath()
    }
    var image: CGImage { p.image }

    /// The words on a rubber key, on a see-through picture laid over it.
    static func padLabel(w: Float, d: Float, text: String, sub: String?, white: Bool, size: CGFloat?) -> CGImage {
        let p = Paint(max(16, Int(w * 64)), max(16, Int(d * 64))), W = CGFloat(p.w), H = CGFloat(p.h)
        let ink = white ? nsColor("#2a2a2e") : nsColor("#c6c7cc"), sz = size ?? (text.count > 4 ? 30 : text.count == 1 ? 60 : 38)
        let f = Fonts.cinzel(sz), shown = p.fit(text, f, W - 10)
        p.text(shown, W / 2, H / 2 + sz * 0.36 - (sub == nil ? 0 : 16), f, ink, .center, kern: text.count > 6 ? 1 : 4)
        if let sub { p.text(p.fit(sub, Fonts.cinzel(26), W - 10), W / 2, H / 2 + 38, Fonts.cinzel(26), nsColor("#6b6a70"), .center, kern: 2) }
        return p.image
    }
}

/// Something the device turns into: a body of its own size in the device's finish, a printed top, and parts that
/// rise out of it. The device's half of the change (keys sinking, the body stretching) is in DeviceScene.morph.
@MainActor
class Hardware {
    let id: String
    let W: Float, D: Float, FX: Float, FZ: Float
    let look: SIMD3<Float>, v: Float, h: Float   // the camera's view of it, as the prototype frames it
    let root = Entity(), parts = Entity()
    private let body = ModelEntity(), plate = ModelEntity(), strip = ModelEntity()
    unowned let s: DeviceScene
    var m: Float = 0, dir: Float = 0, isOpen = false
    private var lastBody = "", lastAccent = ""
    var top: Float { Layout.TOP }
    var model: AppModel { s.model! }
    var ui: DeviceUI { s.ui! }

    init(_ s: DeviceScene, id: String, W: Float, D: Float, FX: Float, FZ: Float, look: SIMD3<Float>, v: Float, h: Float) {
        self.s = s; self.id = id; self.W = W; self.D = D; self.FX = FX; self.FZ = FZ; self.look = look; self.v = v; self.h = h
        root.addChild(body); root.addChild(plate); root.addChild(strip); root.addChild(parts)
        body.position.y = Layout.FOOT + Layout.DH / 2
        // the Blender case (Models/device.py), stretched to this hardware's size
        body.model = ModelComponent(mesh: Rig.madeMesh("device", "case", scale: [W / Layout.DW, 1, D / Layout.DD]) ?? Rig.slabMesh(W, D), materials: [Rig.pbr("#2a2b2f", rough: 0.42, metal: 0.6)])
        Rig.hittable(body, id + ":body", w: W, h: Layout.DH, d: D)
        plate.model = ModelComponent(mesh: .generatePlane(width: W - 0.2, depth: D - 0.2, cornerRadius: 1.3), materials: [Rig.pbr("#2c2d31", rough: 0.42, metal: 0.6)])
        plate.position.y = Layout.TOP + 0.002
        Rig.hittable(plate, id + ":top", w: W, h: 0.2, d: D)
        for (x, z) in [(-FX, -FZ), (FX, -FZ), (-FX, FZ), (FX, FZ)] {
            let f = ModelEntity(mesh: .generateCylinder(height: Layout.FOOT, radius: 1.15), materials: [Rig.pbr("#111113", rough: 0.95, metal: 0)])
            f.position = [x, Layout.FOOT / 2, z]; root.addChild(f)
        }
        strip.model = ModelComponent(mesh: .generateBox(width: W - 6, height: 0.16, depth: 0.16), materials: [UnlitMaterial(color: .white)])
        strip.position = [0, Layout.FOOT - 0.05, D / 2 - 0.9]
        root.isEnabled = false
    }

    // what each one adds
    func drawPlate(_ b: Board) {}
    func tick(_ dt: Float, appear: Float, lightUp: Float) {}
    func down(_ part: String, _ p: SIMD3<Float>) {}
    func drag(_ p: SIMD3<Float>) {}
    func up() {}
    func scroll(_ part: String, _ dy: Float) {}
    /// The device's keys, from the computer keyboard: up, down, left, right, ok, back, play, m.
    func key(_ id: String) {}
    func opening() {}
    func closing() {}

    func open() { guard dir <= 0, m < 1 else { return }; dir = 1; root.isEnabled = true; restyle(force: true); opening(); model.audio.tap() }
    func close() { guard dir >= 0, m > 0 else { return }; dir = -1; isOpen = false; closing(); model.audio.tap() }
    func restyle(force: Bool = false) {
        let m = model
        if force || m.bodyName != lastBody {
            lastBody = m.bodyName
            let b = BODY[m.bodyName] ?? BODY["graphite"]!
            body.model?.materials = [Rig.pbr(b.side, rough: b.rough, metal: b.metal)]
            let board = Board(b, w: W, d: D); drawPlate(board)
            var pm = Rig.pbr(b.albedo, rough: b.rough, metal: b.metal)
            if let t = Rig.texture(board.image) { pm.baseColor = .init(tint: .white, texture: .init(t)) }
            plate.model?.materials = [pm]
        }
        let ak = m.accentHex + "\(m.options.underglow)"
        if force || ak != lastAccent { lastAccent = ak; strip.model?.materials = [UnlitMaterial(color: m.options.underglow ? nsColor(m.accentHex) : Rig.off)] }
    }
    /// Draw the top again (when its print depends on the song).
    func reprint() { lastBody = ""; restyle() }

    // ---- what every view uses
    var pads: [Pad] = []
    private var popUp: (label: String, value: String, until: Double)?
    private var redrawIn: Float = 0
    var glow: Float { Float(model.options.glow) }
    var accent: NSColor { nsColor(model.accentHex) }
    /// The screens' bright accent.
    var hi: NSColor { nsColor(mixHex(model.accentHex, "#ffffff", 0.45)) }
    /// An LED's level from the prototype's brightness (2 a soft glow, 14 blazing), with the LIGHT setting.
    func lv(_ k: Float, _ lightUp: Float = 1) -> Float { min(1.7, k * glow * lightUp / 6) }
    @discardableResult func pad(_ p: Pad) -> Pad { pads.append(p); parts.addChild(p.e); return p }
    func updatePads(_ dt: Float) { let a = accent, h = model.accentHex, g = glow; for p in pads { p.update(dt, top: top, accent: a, accentHex: h, glow: g) } }
    func pop(_ label: String, _ value: String, _ secs: Double = 1.4) { popUp = (label, value, CACurrentMediaTime() + secs) }
    var popping: (label: String, value: String)? { if let p = popUp, CACurrentMediaTime() < p.until { return (p.label, p.value) }; return nil }
    func screen(_ id: String, x: Float, z: Float, w: Float, d: Float, px: (Int, Int)) -> Display {
        let s = Display(self.id, id, x: x, z: z, w: w, d: d, px: px, y: top + 0.01); root.addChild(s.e); return s
    }
    func led(x: Float, z: Float, w: Float = 0, d: Float = 0, r: Float = 0.16) -> LED { let l = LED(x: x, y: top + 0.05, z: z, w: w, d: d, r: r); parts.addChild(l.e); return l }
    /// Time to draw the screens again? About 15 times a second.
    func redraw(_ dt: Float, every: Float = 0.066) -> Bool { redrawIn -= dt; if redrawIn > 0 { return false }; redrawIn = every; return true }
    func soonRedraw() { redrawIn = 0 }
    var song: SongData? { model.data }
    var now: Double { model.audio.playing ? model.audio.position : model.audio.from }
    func playSong(from t: Double, only: Set<String>? = nil) { model.audio.preview(nil); model.audio.play(from: t, only: only); model.updateMusic() }
    func stopSong() { model.audio.stop(); model.updateMusic() }

    /// One frame: the morph, then the hardware's own parts.
    func step(_ dt: Float) {
        if dir != 0 {
            m = max(0, min(1, m + dir * dt / 1.7))
            if m >= 1 && dir > 0 { dir = 0; isOpen = true }
            if m <= 0 && dir < 0 { dir = 0; root.isEnabled = false; s.closed(self) }
        }
        guard m > 0 else { return }
        root.isEnabled = m >= 0.5
        guard m >= 0.5 else { return }
        restyle()
        let appear = (m - 0.5) / 0.5
        plate.components.set(OpacityComponent(opacity: smooth(appear / 0.25)))
        let rise = smooth((appear - 0.25) / 0.5)
        parts.position.y = -1.3 * (1 - rise); parts.isEnabled = rise > 0
        tick(dt, appear: appear, lightUp: smooth((appear - 0.6) / 0.3))
    }
    /// Where a pointer ray meets this one's top, in its own space.
    func onTop(_ o: SIMD3<Float>, _ d: SIMD3<Float>, lift: Float = 0.5) -> SIMD3<Float>? {
        let lo = root.convert(position: o, from: nil), ld = root.convert(direction: d, from: nil)
        guard abs(ld.y) > 1e-5 else { return nil }
        let t = (top + lift - lo.y) / ld.y
        return t > 0 ? lo + ld * t : nil
    }
}

func smooth(_ v: Float) -> Float { let x = max(0, min(1, v)); return x * x * (3 - 2 * x) }

extension Rig {
    static func slabMesh(_ w: Float, _ d: Float) -> MeshResource { rounded(w, Layout.DH, d, radius: 1.4, chamfer: 0.12) }
}

extension Entity {
    /// Runs a step on this entity and everything under it.
    func visit(_ f: (Entity) -> Void) { f(self); for c in children { c.visit(f) } }
}

extension Rig {
    /// A model file made in Blender (Models/NAME.usdz in the app), loaded once; nil without it.
    @MainActor static func made(_ name: String) -> Entity? {
        if let e = madeCache[name] { return e }
        guard let u = Bundle.main.url(forResource: name, withExtension: "usdz", subdirectory: "Models"),
              let e = try? Entity.load(contentsOf: u) else { return nil }
        madeCache[name] = e; return e
    }
    @MainActor private static var madeCache: [String: Entity] = [:]

    /// One part's mesh from a Blender file, with the file's turns baked in, so it sits like a mesh made in Swift.
    @MainActor static func madeMesh(_ file: String, _ part: String, scale k: SIMD3<Float> = .one, slide: ((SIMD3<Float>) -> SIMD3<Float>)? = nil) -> MeshResource? {
        guard let root = made(file), let p = root.findEntity(named: part) else { return nil }
        var found: ModelEntity?
        p.visit { if found == nil, let m = $0 as? ModelEntity, m.model != nil { found = m } }
        guard let me = found, let mesh = me.model?.mesh else { return nil }
        let m = me.transformMatrix(relativeTo: root)
        let n3 = simd_float3x3(SIMD3(m.columns.0.x, m.columns.0.y, m.columns.0.z), SIMD3(m.columns.1.x, m.columns.1.y, m.columns.1.z), SIMD3(m.columns.2.x, m.columns.2.y, m.columns.2.z))
        var contents = mesh.contents
        contents.models = MeshModelCollection(contents.models.map { model in
            var mm = model
            mm.parts = MeshPartCollection(model.parts.map { part in
                var q = part
                q.positions = MeshBuffer(part.positions.map { let v = m * SIMD4($0, 1), p = SIMD3(v.x, v.y, v.z) * k; return slide?(p) ?? p })   // slide: moves whole pieces, so normals stay
                if let n = part.normals { q.normals = MeshBuffer(n.map { simd_normalize((n3 * $0) / k) }) }   // stretched shapes: normals shrink the other way
                q.materialIndex = 0
                return q
            })
            return mm
        })
        return try? MeshResource.generate(from: contents)
    }
}

// SPDX-License-Identifier: GPL-3.0-or-later
// The device, in RealityKit: the same layout as the three.js prototype (apps/windows/device/main.js),
// built from simple shapes for now. Blender models replace the shapes later; the names and places stay.
//
// In a window it's just the device, with a tray on its left for the tapes and a cupholder under the tray that
// holds the bin. In full screen the desk comes back: the tray slides into the device, the tapes go on a stack,
// and the bin lifts out of its holder and grows into a proper bin on the desk.
import AppKit
import RealityKit
import SwiftUI

/// Where things are on the device, in the prototype's units (the device is 40 wide).
enum Layout {
    static let DW: Float = 40, DD: Float = 34, DH: Float = 3.6, FOOT: Float = 0.7
    static var TOP: Float { FOOT + DH }
    static let lcd = (x: CGFloat(-9.3), z: CGFloat(-3.4), w: CGFloat(17), d: CGFloat(17))
    static let ro = (x: CGFloat(14.4), z: CGFloat(10.2), w: CGFloat(6.4), d: CGFloat(9.0))
    static let slot = (x: CGFloat(9.6), z: CGFloat(-13.4), w: CGFloat(11))
    static let plus = (x: Float(0), z: Float(8.6))
    static let TW: Float = 10, TT: Float = 1.0, TH: Float = 6.4   // a tape
    static let devAt: SIMD3<Float> = [7, 0, -1]
    // the window's add-ons, on the device's left: the tray, and the cupholder in front of it (the device's space)
    static let tray = (x: Float(-26.5), z: Float(0), w: Float(13.0), d: Float(34.0))
    static var slots: Int { Int((cup.z - cup.r - 1.2 - (-tray.d / 2 + 1.4)) / 1.3) + 1 }
    static let cup = (x: Float(-26.5), z: Float(10.5), r: Float(3.0), h: Float(3.5))
    // the desk, in full screen (the room's space)
    static let bin = (x: Float(-26), z: Float(13), r: Float(3.6), h: Float(6.5))
    static let stack = (x: Float(-27), z: Float(-6))
    static let LIFT: Float = 8
}

struct KeySpec {
    let id: String
    var dark = false, x: CGFloat, z: CGFloat, w: CGFloat = 0, d: CGFloat = 0, r: CGFloat = 0, round = false, pill = false
    var text = "", label = "", symbol: String? = nil, dot = false
    var h: Float { ["play", "music", "eject", "tidy"].contains(id) ? 0.95 : 0.55 }
}

let KEYS: [KeySpec] = [
    KeySpec(id: "eject", dark: true, x: 2.0, z: -13.4, w: 2.4, d: 1.6, symbol: "eject.fill"),
    KeySpec(id: "tidy", dark: true, x: -3.6, z: -13.4, w: 4.2, d: 1.5, text: "TIDY"),
    KeySpec(id: "analyze", x: 9.75, z: -9.9, w: 16.2, d: 2.7, label: "ANALYZE", symbol: "waveform"),
    KeySpec(id: "recipe", x: 9.75, z: -5.9, w: 16.2, d: 2.7, label: "RECIPE", symbol: "list.bullet"),
    KeySpec(id: "reaper", x: 9.75, z: -1.9, w: 16.2, d: 2.7, label: "REAPER", symbol: "slider.horizontal.3"),
    KeySpec(id: "fl", x: 9.75, z: 2.1, w: 16.2, d: 2.7, label: "FL STUDIO", symbol: "folder"),
    KeySpec(id: "up", dark: true, x: -15.2, z: 7.6, w: 2.6, d: 2.3, symbol: "chevron.up"),
    KeySpec(id: "down", dark: true, x: -15.2, z: 10.8, w: 2.6, d: 2.3, symbol: "chevron.down"),
    KeySpec(id: "back", dark: true, x: -10.8, z: 10.4, r: 1.65, round: true, text: "BACK", label: "HOME"),
    KeySpec(id: "ok", x: -6.6, z: 8.0, r: 1.65, round: true, text: "OK", label: "SELECT"),
    KeySpec(id: "plus", x: 0, z: 8.6, r: 2.5, round: true),
    KeySpec(id: "play", dark: true, x: -2.7, z: 13.7, w: 3.2, d: 1.1, pill: true, label: "PLAY", dot: true),
    KeySpec(id: "music", dark: true, x: 2.7, z: 13.7, w: 3.2, d: 1.1, pill: true, label: "MUSIC", dot: true),
    KeySpec(id: "art", x: 7.6, z: 7.4, w: 3.0, d: 1.7, text: "ART"),
    KeySpec(id: "ask", x: 7.6, z: 10.6, w: 3.0, d: 1.7, text: "ASK", label: "CLAUDE"),
]

struct Body { let albedo, side: String; let rough, metal: Float; let ink, well, logo: String; var brushed = false, grain = false }
let BODY: [String: Body] = [
    "graphite": Body(albedo: "#2c2d31", side: "#2a2b2f", rough: 0.42, metal: 0.6, ink: "#a5a6ad", well: "#19191c", logo: "#e9e7f0"),
    "light": Body(albedo: "#d3d4d7", side: "#c9cacd", rough: 0.4, metal: 0.55, ink: "#3c3d42", well: "#b2b3b8", logo: "#1e1e22"),
    "silver": Body(albedo: "#cfd2d5", side: "#c6c9cc", rough: 0.32, metal: 1.0, ink: "#2f3135", well: "#9fa2a7", logo: "#1c1d20", brushed: true),
    "starlight": Body(albedo: "#e2d9c8", side: "#d9cfbc", rough: 0.34, metal: 0.92, ink: "#4a4337", well: "#bfb4a0", logo: "#2a251d", grain: true),
    "space grey": Body(albedo: "#606267", side: "#5a5c61", rough: 0.38, metal: 0.9, ink: "#dcdde0", well: "#3c3e42", logo: "#f2f2f4", grain: true),
    "midnight": Body(albedo: "#2a2346", side: "#251f3f", rough: 0.58, metal: 0.12, ink: "#b9b0dc", well: "#18142b", logo: "#efeaff"),
    "cherry": Body(albedo: "#a3262c", side: "#981f26", rough: 0.5, metal: 0.08, ink: "#ffd9d6", well: "#6d1419", logo: "#fff2ef"),
    "sage": Body(albedo: "#8fa68e", side: "#879e86", rough: 0.6, metal: 0.04, ink: "#27322a", well: "#6c8270", logo: "#1d261f"),
    "cream": Body(albedo: "#e8dfcc", side: "#ded4bf", rough: 0.6, metal: 0.03, ink: "#4a4135", well: "#c9bea6", logo: "#2b251c"),
    "cobalt": Body(albedo: "#2546a8", side: "#203f9b", rough: 0.36, metal: 0.75, ink: "#d6e0ff", well: "#162c6e", logo: "#f1f4ff", grain: true),
]
let TINTS = ["#efe9dc", "#e4dff2", "#dfe5e8", "#f0e3cf"]

func uiColor(_ h: String) -> NSColor { nsColor(h) }
func tex(_ cg: CGImage) -> TextureResource? {
    do { return try TextureResource(image: cg, options: .init(semantic: .color)) } catch { FileHandle.standardError.write("texture: \(error)\n".data(using: .utf8)!); return nil }
}

/// Builds and runs the scene. Plain class: RealityKit entities aren't observable.
@MainActor
final class DeviceScene {
    let root = Entity()
    let dev = Entity()
    let camera = PerspectiveCamera()
    weak var model: AppModel?
    weak var ui: DeviceUI?
    var onKey: ((String) -> Void)?   // presses one of the device's keys, the same as clicking it
    var sub: EventSubscription?
    private(set) var built = false
    private(set) var sceneRoot = Entity()

    private var topParts: Entity?
    /// The case and top parts made in Blender (Models/device.py), loaded once. Without it the body is a plain slab.
    static let deviceModel: Entity? = {
        guard let u = Bundle.main.url(forResource: "device", withExtension: "usdz", subdirectory: "Models") else { return nil }
        return try? Entity.load(contentsOf: u)
    }()
    /// A part of the Blender device, keeping the turn the file puts on its root (Blender is z-up).
    static func part(_ name: String) -> Entity? {
        guard let made = deviceModel, let p = made.findEntity(named: name) else { return nil }
        let m = p.transformMatrix(relativeTo: made), c = p.clone(recursive: true)
        c.transform = Transform(matrix: m); return c
    }
    private var bodyEntity = ModelEntity(), plateEntity = ModelEntity(), lcdEntity = ModelEntity(), roEntity = ModelEntity()
    private var led = ModelEntity(), ring = ModelEntity(), strip = ModelEntity()
    private var feet: [ModelEntity] = []
    private var keys: [String: (spec: KeySpec, top: ModelEntity, ledRing: ModelEntity, dot: ModelEntity?)] = [:]
    private var lcdTex: TextureResource?, roTex: TextureResource?
    private var lastBody = "", lastAccent = "", lastRing: Double = -1, lastDim: Float = -1
    private var aspect: Float = 1.5, refreshIn: Float = 0
    private var plusSpin: Float = 0

    // ---------------------------------------------------------------- build
    func build(_ m: AppModel, _ ui: DeviceUI) async {
        model = m; self.ui = ui
        root.scale = SIMD3(repeating: 0.01)
        // light: a warm sun with soft shadows, a cool rim, and a studio-ish sky for the metal to reflect
        let sun = DirectionalLight()
        sun.light.intensity = 2600; sun.light.color = uiColor("#fff3e4")
        sun.shadow = DirectionalLightComponent.Shadow(maximumDistance: 1.6, depthBias: 1.5)
        sun.look(at: .zero, from: [-0.34, 0.7, 0.4], relativeTo: nil)
        let rim = DirectionalLight(); rim.light.intensity = 700; rim.light.color = uiColor("#b8b0ff")
        rim.look(at: .zero, from: [0.45, 0.3, -0.45], relativeTo: nil)
        let scene = Entity(); scene.addChild(sun); scene.addChild(rim); scene.addChild(root)
        if let env = try? await EnvironmentResource(equirectangular: studioSky()) {
            let ibl = Entity(); ibl.components.set(ImageBasedLightComponent(source: .single(env), intensityExponent: 0.6))
            scene.addChild(ibl)
            root.components.set(ImageBasedLightReceiverComponent(imageBasedLight: ibl))
        }
        sceneRoot = scene

        desk.model = ModelComponent(mesh: .generatePlane(width: 400, depth: 400), materials: [pbr("#1e1d22", rough: 0.94, metal: 0)])
        Rig.hittable(desk, "desk:", w: 400, h: 0.1, d: 400)
        root.addChild(desk)

        dev.position = Layout.devAt; dev.orientation = simd_quatf(angle: 0.05, axis: [1, 0, 0])
        root.addChild(dev)
        if let c = Self.part("case") {
            bodyEntity = ModelEntity(); bodyEntity.addChild(c)   // the Blender case (Models/device.py)
            if let t = Self.part("top") { t.position.y += Layout.TOP; dev.addChild(t); topParts = t }
        } else { bodyEntity = ModelEntity(mesh: slab(Layout.DW, Layout.DH, Layout.DD, 1.4), materials: [pbr("#2a2b2f", rough: 0.42, metal: 0.6)]) }
        bodyEntity.position.y = Layout.FOOT + Layout.DH / 2
        Rig.hittable(bodyEntity, "dev:body", w: Layout.DW, h: Layout.DH, d: Layout.DD)
        dev.addChild(bodyEntity)
        for (x, z) in [(-16.5, -13.5), (16.5, -13.5), (-16.5, 13.5), (16.5, 13.5)] as [(Float, Float)] {
            let f = ModelEntity(mesh: .generateCylinder(height: Layout.FOOT, radius: 1.15), materials: [pbr("#111113", rough: 0.95, metal: 0)])
            f.position = [x, Layout.FOOT / 2, z]; dev.addChild(f); feet.append(f)
        }
        plateEntity = ModelEntity(mesh: .generatePlane(width: Layout.DW - 0.2, depth: Layout.DD - 0.2, cornerRadius: 1.3), materials: [pbr("#2c2d31", rough: 0.42, metal: 0.6)])
        plateEntity.position.y = Layout.TOP + 0.002; dev.addChild(plateEntity)
        Rig.hittable(plateEntity, "dev:top", w: Layout.DW, h: 0.2, d: Layout.DD)

        lcdEntity = ModelEntity(mesh: .generatePlane(width: Float(Layout.lcd.w), depth: Float(Layout.lcd.d), cornerRadius: 0.2), materials: [UnlitMaterial(color: .black)])
        lcdEntity.position = [Float(Layout.lcd.x), Layout.TOP + 0.01, Float(Layout.lcd.z)]; dev.addChild(lcdEntity)
        roEntity = ModelEntity(mesh: .generatePlane(width: Float(Layout.ro.w), depth: Float(Layout.ro.d), cornerRadius: 0.15), materials: [UnlitMaterial(color: .black)])
        roEntity.position = [Float(Layout.ro.x), Layout.TOP + 0.01, Float(Layout.ro.z)]; dev.addChild(roEntity)

        led = ModelEntity(mesh: .generateSphere(radius: 0.28), materials: [UnlitMaterial(color: .white)])
        led.position = [17.4, Layout.TOP + 0.1, -13.4]; dev.addChild(led)
        ring.position = [Layout.plus.x, Layout.TOP + 0.03, Layout.plus.z]; dev.addChild(ring)
        strip = ModelEntity(mesh: .generateBox(width: Layout.DW - 5, height: 0.16, depth: 0.16), materials: [UnlitMaterial(color: .white)])
        strip.position = [0, Layout.FOOT - 0.05, Layout.DD / 2 - 0.9]; dev.addChild(strip)

        for k in KEYS { addKey(k) }
        buildTray()
        buildBin()
        for v in [Keys(self), Mixer(self), Arranger(self), Meter(self), Synths(self), Console(self)] as [Hardware] {
            v.root.position = dev.position; v.root.orientation = dev.orientation
            root.addChild(v.root); views[v.id] = v
        }
        imp = Imp(self)
        built = true
    }

    private func addKey(_ k: KeySpec) {
        let w = Float(k.round ? k.r * 2 : k.w), d = Float(k.round ? k.r * 2 : k.d), h = k.h
        let mesh: MeshResource = Rig.madeMesh("keys", "key_" + k.id) ?? (k.round ? Rig.rounded(w, h, d, radius: w / 2, chamfer: 0.12) : Rig.rounded(w, h, d, radius: k.pill ? d / 2 - 0.02 : min(0.32, d / 2), chamfer: 0.1))   // Blender caps (Models/keys.py) first
        let top = ModelEntity(mesh: mesh, materials: [rubber(dark: k.dark, glow: nil)])
        top.name = "key:" + k.id
        top.position = [Float(k.x), Layout.TOP + h / 2, Float(k.z)]
        top.components.set(CollisionComponent(shapes: [.generateBox(width: w, height: h + 0.4, depth: d)]))
        if let t = tex(Draw.keyLabel(k)) {
            var mat = UnlitMaterial(); mat.color = .init(tint: .white, texture: .init(t)); mat.blending = .transparent(opacity: 1.0)
            let label = ModelEntity(mesh: .generatePlane(width: w * 0.94, depth: d * 0.94, cornerRadius: k.round ? w * 0.47 : 0.2), materials: [mat])
            label.position.y = h / 2 + 0.004
            top.addChild(label)
        }
        dev.addChild(top)
        let ringMesh: MeshResource = k.round ? .generateCylinder(height: 0.12, radius: w / 2 + 0.24) : Rig.rounded(w + 0.48, 0.12, d + 0.48, radius: (k.pill ? d / 2 - 0.02 : min(0.32, d / 2)) + 0.24, chamfer: 0.02)
        let lr = ModelEntity(mesh: ringMesh, materials: [UnlitMaterial(color: uiColor("#141417"))])
        lr.position = [Float(k.x), Layout.TOP + 0.06, Float(k.z)]; dev.addChild(lr)
        var dot: ModelEntity?
        if k.dot {
            let e = ModelEntity(mesh: .generateSphere(radius: 0.2), materials: [UnlitMaterial(color: uiColor("#141417"))])
            e.position = [Float(k.x + (k.x < 0 ? -1 : 1) * (k.w / 2 + 0.75)), Layout.TOP + 0.08, Float(k.z)]; dev.addChild(e); dot = e
        }
        keys[k.id] = (k, top, lr, dot)
    }

    // ---------------------------------------------------------------- the tray, the cupholder and the bin
    private let desk = ModelEntity()
    private let tray = Entity(), trayBody = ModelEntity(), trayTop = ModelEntity(), canInside = ModelEntity(), canFloor = ModelEntity()
    private let cup = Entity(), can = ModelEntity(), basket = Entity()

    private var trayMade = false
    private func buildTray() {
        let T = Layout.tray, h = Layout.DH - 0.01, w = T.w, cx = T.x
        // the tray: one block in the device's finish, tucked in under its side, with a slot per tape and a round
        // hole at the front the bin sits in, like a cupholder
        trayBody.model = ModelComponent(mesh: Rig.rounded(w, h, T.d, radius: 1.0, chamfer: 0.12, openTop: true), materials: [pbr("#2a2b2f", rough: 0.42, metal: 0.6), Self.unseen])
        trayBody.position = [cx, Layout.FOOT + h / 2, T.z]
        Rig.hittable(trayBody, "tray:body", w: w, h: h, d: T.d)
        tray.addChild(trayBody)
        if let block = Rig.madeMesh("tray", "tray"), let grooves = Rig.madeMesh("tray", "tray_dark") {
            // the Blender tray (Models/tray.py): real grooves and a real hole, so no painted top
            trayMade = true
            trayBody.model = ModelComponent(mesh: block, materials: [pbr("#2a2b2f", rough: 0.42, metal: 0.6)])
            trayBody.addChild(ModelEntity(mesh: grooves, materials: [pbr("#060607", rough: 0.9, metal: 0)]))
        } else {
            trayTop.model = ModelComponent(mesh: .generatePlane(width: T.w - 0.2, depth: T.d - 0.2, cornerRadius: 0.9), materials: [pbr("#2c2d31", rough: 0.42, metal: 0.6)])
            trayTop.position = [T.x, Layout.FOOT + h + 0.003, T.z]
            tray.addChild(trayTop)
        }
        dev.addChild(tray)
    }

    /// A material that draws nothing: the tray body's top and bottom faces, so the cupholder hole looks right through.
    static var unseen: UnlitMaterial { var u = UnlitMaterial(color: .clear); u.blending = .transparent(opacity: .init(floatLiteral: 0)); return u }

    private func buildBin() {
        // one bin, two looks: a solid can in the cupholder, and an open mesh bin on the desk. Both are 1 wide and
        // 1 tall, so the cup's scale is its size.
        can.model = ModelComponent(mesh: Rig.lathe([[0, 0], [1, 0], [1, 1.0], [0.9, 1.0]], segments: 64), materials: [pbr("#5a5b63", rough: 0.5, metal: 0.3)])
        canInside.model = ModelComponent(mesh: Rig.lathe([[0.9, 1.0], [0.9, 0.08]], segments: 64, uvByHeight: true), materials: [pbr("#3a3b40", rough: 0.6, metal: 0.2)])
        canFloor.model = ModelComponent(mesh: Rig.lathe([[0.9, 0.08], [0, 0.08]], segments: 64), materials: [pbr("#0c0c0e", rough: 0.8, metal: 0)])
        can.addChild(canInside); can.addChild(canFloor)
        cup.addChild(can)
        let grid = Paint(1024, 256)
        for gx in stride(from: 0, to: 1024, by: 40) { grid.fill(CGRect(x: gx, y: 0, width: 9, height: 256), .white) }
        for gy in stride(from: 0, to: 256, by: 28) { grid.fill(CGRect(x: 0, y: gy, width: 1024, height: 7), .white) }
        var mesh = pbr("#5a5b63", rough: 0.45, metal: 0.35)
        if let t = Rig.texture(grid.image) { mesh.blending = .transparent(opacity: .init(scale: 1, texture: .init(t))); mesh.opacityThreshold = 0.5 }
        mesh.faceCulling = .none
        let wall = ModelEntity(mesh: Rig.lathe([[0.8, 0], [1, 1]], segments: 64, uvByHeight: true), materials: [mesh])
        let lip = ModelEntity(mesh: Rig.ring(1.04, 0.96, 0.04), materials: [pbr("#5a5b63", rough: 0.45, metal: 0.35)]); lip.position.y = 0.98
        let floor = ModelEntity(mesh: .generateCylinder(height: 0.01, radius: 0.8), materials: [pbr("#5a5b63", rough: 0.45, metal: 0.35)])
        if let wire = Rig.madeMesh("bin", "basket") {   // the Blender wire basket (Models/bin.py)
            basket.addChild(ModelEntity(mesh: wire, materials: [pbr("#5a5b63", rough: 0.4, metal: 0.85)]))
        } else { basket.addChild(wall); basket.addChild(lip); basket.addChild(floor) }
        cup.addChild(basket)
        root.addChild(cup)
    }

    // ---------------------------------------------------------------- window or full screen
    var full = false
    private var fullT: Float = 0, shownFullT: Float = -1

    /// The bin's place and size: in the cupholder (window), on the desk (full screen), and the flight between.
    private func binPose(_ f: Float) -> (pos: SIMD3<Float>, r: Float, h: Float, desk: Float) {
        let C = Layout.cup, B = Layout.bin
        let inHolder = tray.convert(position: [C.x, Layout.TOP - C.h - 0.01, C.z], to: root)
        let lifted = inHolder + [0, C.h + 6, 0], above = SIMD3<Float>(B.x, B.h + 8, B.z), onDesk = SIMD3<Float>(B.x, 0, B.z)
        let a = smooth(f / 0.3), b = smooth((f - 0.25) / 0.4), c = smooth((f - 0.6) / 0.4)
        var p = inHolder + (lifted - inHolder) * a
        p += (above - lifted) * b
        p += (onDesk - above) * c
        return (p, C.r + (B.r - C.r) * c, C.h + (B.h - C.h) * c, c)
    }
    private func applyMode() {
        let f = fullT
        desk.isEnabled = false
        // full screen: the tapes come out into a stack, then the empty tray slides into the device and is gone
        let slide = smooth((f - 0.35) / 0.5)
        tray.position = [slide * (Layout.tray.w + 1.5), 0, 0]
        tray.isEnabled = slide < 0.999 && big == nil
        let bp = binPose(f)
        cup.position = bp.pos; cup.scale = [bp.r, bp.h, bp.r]
        can.components.set(OpacityComponent(opacity: 1 - bp.desk))
        basket.components.set(OpacityComponent(opacity: bp.desk))
        can.isEnabled = bp.desk < 0.999; basket.isEnabled = bp.desk > 0.001
    }
    func setFull(_ on: Bool) {
        guard on != full else { return }
        full = on
        // the tapes move first (to the stack, or back into the tray); the tray and the bin follow in tick()
        for (id, t) in tapes where t.place == .rack || t.place == .stack || t.place == .desk { tapes[id]?.place = home }
        relayout(stagger: true)
    }

    // ---------------------------------------------------------------- materials and shapes
    func pbr(_ hex: String, rough: Float, metal: Float) -> PhysicallyBasedMaterial { Rig.pbr(hex, rough: rough, metal: metal) }
    func rubber(dark: Bool, glow: NSColor?) -> PhysicallyBasedMaterial {
        var m = pbr(dark ? "#2d2e32" : "#e4e2dc", rough: dark ? 0.82 : 0.78, metal: 0)
        m.sheen = .init(tint: dark ? uiColor("#55565c") : .white)
        m.emissiveColor = .init(color: glow ?? .black); m.emissiveIntensity = glow == nil ? 0 : 1.4
        return m
    }
    func slab(_ w: Float, _ h: Float, _ d: Float, _ r: Float) -> MeshResource { Rig.rounded(w, h, d, radius: r, chamfer: 0.12) }
    /// The progress ring around +: an arc from the top, clockwise.
    func arc(_ pct: Double) -> MeshResource? {
        guard pct > 0.002 else { return nil }
        let n = max(2, Int(96 * pct)), r0: Float = 3.05, r1: Float = 3.35
        var pos: [SIMD3<Float>] = [], idx: [UInt32] = []
        for i in 0...n {
            let a = Float.pi / 2 - Float(Double(i) / Double(n) * pct * 2 * .pi)
            pos.append([cos(a) * r0, 0, -sin(a) * r0]); pos.append([cos(a) * r1, 0, -sin(a) * r1])
            if i < n { let b = UInt32(i * 2); idx += [b, b + 1, b + 2, b + 1, b + 3, b + 2] }
        }
        var desc = MeshDescriptor(); desc.positions = MeshBuffers.Positions(pos); desc.normals = MeshBuffers.Normals(Array(repeating: [0, 1, 0], count: pos.count))
        desc.primitives = .triangles(idx + idx.reversed())
        return try? MeshResource.generate(from: [desc])
    }
    func studioSky() -> CGImage {
        let p = Paint(512, 256)
        let g = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: [uiColor("#d8d4e6").cgColor, uiColor("#8c8996").cgColor, uiColor("#2a2830").cgColor, uiColor("#141317").cgColor] as CFArray, locations: [0, 0.35, 0.5, 1])!
        p.ctx.drawLinearGradient(g, start: .zero, end: CGPoint(x: 0, y: 256), options: [])
        for (x, y, w, h) in [(60, 40, 120, 40), (300, 30, 90, 60), (420, 70, 60, 30)] as [(CGFloat, CGFloat, CGFloat, CGFloat)] { p.fill(CGRect(x: x, y: y, width: w, height: h), NSColor(white: 1, alpha: 0.95), radius: 8) }
        return p.image
    }

    // ---------------------------------------------------------------- every frame
    func tick(_ dt: Float) {
        guard built, root.scene != nil, let m = model else { return }
        let dt = min(dt, 0.05)
        // window ↔ full screen
        let target: Float = full ? 1 : 0
        if fullT != target { fullT = target > fullT ? min(1, fullT + dt / 1.6) : max(0, fullT - dt / 1.6) }
        if fullT != shownFullT { shownFullT = fullT; applyMode() }
        // a big view opening, open or closing
        if let b = big {
            b.step(dt)
            let mm = b.m
            morph(smooth(mm / 0.22), smooth((mm - 0.18) / 0.32), b)
        }
        imp?.tick(dt)
        holdTick(dt)
        frameCamera()
        refreshIn -= dt
        if refreshIn <= 0 { refreshIn = 0.08; refresh(m, ui) }
        if plusSpin != 0, case .none = grip {  // a + looks the same every quarter turn: let it settle
            let snap = (plusSpin / (.pi / 2)).rounded() * (.pi / 2)
            plusSpin += (snap - plusSpin) * min(1, dt * 10); if abs(snap - plusSpin) < 0.002 { plusSpin = snap }
            keys["plus"]?.top.orientation = simd_quatf(angle: plusSpin, axis: [0, 1, 0])
        }
    }

    func refresh(_ m: AppModel, _ ui: DeviceUI?, force: Bool = false) {
        guard built, root.scene != nil else { return }
        let force = force || lastBody.isEmpty
        let accent = uiColor(m.accentHex)
        if force || m.bodyName != lastBody {
            lastBody = m.bodyName
            let b = BODY[m.bodyName] ?? BODY["graphite"]!
            let side = pbr(b.side, rough: b.rough, metal: b.metal)
            if bodyEntity.model != nil { bodyEntity.model?.materials = [side] }
            for e in [bodyEntity, topParts?.findEntity(named: "frames")].compactMap({ $0 }) {
                e.visit { x in if let me = x as? ModelEntity, var mc = me.model { mc.materials = mc.materials.map { _ in side }; me.model = mc } }
            }
            trayBody.model?.materials = trayMade ? [pbr(b.side, rough: b.rough, metal: b.metal)] : [pbr(b.side, rough: b.rough, metal: b.metal), Self.unseen]
            can.model?.materials = [pbr(b.side, rough: b.rough, metal: b.metal)]
            // inside the cupholder: the body's colour, falling into shadow the deeper it goes
            var inside = pbr("#ffffff", rough: 0.8, metal: 0); inside.faceCulling = .none
            let g = Paint(8, 256), top = nsColor(b.side)
            for y in 0..<256 { let t = CGFloat(y) / 255; g.fill(CGRect(x: 0, y: y, width: 8, height: 1), top.blended(withFraction: min(1, 0.35 + t * 0.8), of: .black) ?? .black) }
            if let t = tex(g.image) { inside.baseColor = .init(tint: .white, texture: .init(t)) }
            canInside.model?.materials = [inside]
            var floor = pbr("#000000", rough: 0.9, metal: 0); floor.baseColor = .init(tint: top.blended(withFraction: 0.9, of: .black) ?? .black); floor.faceCulling = .none
            canFloor.model?.materials = [floor]
            var pm = pbr(b.albedo, rough: b.rough, metal: b.metal)
            if let t = tex(Draw.plate(b, plateW: CGFloat(Layout.DW - 0.2), plateD: CGFloat(Layout.DD - 0.2), keys: KEYS)) { pm.baseColor = .init(tint: .white, texture: .init(t)) }
            plateEntity.model?.materials = [pm]
            var tm = pbr(b.albedo, rough: b.rough, metal: b.metal)
            let tw = CGFloat(Layout.tray.w - 0.2), td = CGFloat(Layout.tray.d - 0.2)
            if let t = tex(Draw.trayTop(b, w: tw, d: td)), let k = tex(Draw.trayHole(w: tw, d: td)) {
                tm.baseColor = .init(tint: .white, texture: .init(t)); tm.blending = .transparent(opacity: .init(scale: 1, texture: .init(k))); tm.opacityThreshold = 0.5  // the hole shows through
            }
            trayTop.model?.materials = [tm]
        }
        let accentKey = m.accentHex + "\(m.options.underglow)"
        if force || accentKey != lastAccent {
            lastAccent = accentKey
            led.model?.materials = [UnlitMaterial(color: accent)]
            strip.model?.materials = [UnlitMaterial(color: m.options.underglow ? accent : uiColor("#141417"))]
            lastRing = -1
            for id in tapes.keys { paintTape(id) }
        }
        // the progress ring: the analysis
        let pct = m.job.map { $0.finished ? 0 : $0.progress } ?? 0
        if abs(pct - lastRing) > 0.004 {
            lastRing = pct
            if let mesh = arc(pct) { ring.model = ModelComponent(mesh: mesh, materials: [UnlitMaterial(color: accent)]); ring.isEnabled = big == nil } else { ring.isEnabled = false }
        }
        // which keys are lit
        let view = ui?.view ?? .home
        let lit: [String: Bool] = [
            "analyze": view == .analyzing || ui?.command == "analyze", "recipe": ui?.command == "recipe", "reaper": ui?.command == "reaper", "fl": ui?.command == "fl",
            "plus": true, "ok": view != .home, "music": m.options.music, "play": m.audio.playing || m.audio.previewing != nil, "art": ui?.art == true, "ask": ui?.command == "ask",
        ]
        let level = Float(m.options.glow)
        for (id, k) in keys {
            let on = lit[id] ?? false
            if let dot = k.dot { dot.model?.materials = [UnlitMaterial(color: on ? accent : uiColor("#141417"))]; continue }
            let glowDark = k.spec.dark && m.options.glowDark, white = !k.spec.dark
            let glow = (white && on) || glowDark
            let want = "\(glow)\(m.accentHex)\(level)"
            if k.top.name.hasSuffix("|" + want) { continue }
            k.top.name = "key:" + id + "|" + want
            var mat = rubber(dark: k.spec.dark, glow: glow ? accent : nil)
            if glow { mat.emissiveIntensity = (glowDark && !on ? 0.4 : 1.4) * level }
            k.top.model?.materials = [mat]
            k.ledRing.model?.materials = [UnlitMaterial(color: glow ? accent : uiColor("#141417"))]
        }
        // the screens (not while it's turned into something else)
        if let ui, big == nil { draw(ui, m) }
        tapesFollow(m)
    }

    private func draw(_ ui: DeviceUI, _ m: AppModel) {
        let lcd = Draw.lcd(ui, m, dancer: imp?.dancer), ro = Draw.readouts(m)
        let opts = TextureResource.CreateOptions(semantic: .color)
        if let t = lcdTex { try? t.replace(withImage: lcd, options: opts) } else if let t = tex(lcd) { lcdTex = t; lastDim = -1 }
        if let t = roTex { try? t.replace(withImage: ro, options: opts) } else if let t = tex(ro) { roTex = t; lastDim = -1 }
        dimScreens(1)
    }
    /// The LCD and the readouts, dimmed as the device turns into something else.
    private func dimScreens(_ v: Float) {
        let v = (v * 20).rounded() / 20
        guard v != lastDim else { return }
        lastDim = v
        for (e, t) in [(lcdEntity, lcdTex), (roEntity, roTex)] {
            guard let t else { continue }
            var mat = UnlitMaterial(applyPostProcessToneMap: false); mat.color = .init(tint: NSColor(white: CGFloat(v), alpha: 1), texture: .init(t))
            e.model?.materials = [mat]
        }
    }

    // ---------------------------------------------------------------- big views: the device turns into them
    private(set) var views: [String: Hardware] = [:]
    private(set) var big: Hardware?
    private var imp: Imp?

    @discardableResult
    func open(_ id: String) -> Bool {
        guard let v = views[id] else { return false }
        if let b = big { if b === v { return true }; return false }
        big = v; held = nil; grip = .none
        v.open()
        return true
    }
    func close() { big?.close() }
    /// A big view has turned back into the device.
    func closed(_ v: Hardware) {
        guard big === v else { return }
        big = nil
        morph(0, 0, nil)
        lastRing = -1; lastDim = -1
        ui?.home()
        relayout(stagger: false)
    }

    /// The device's half of the change: keys sink, the screens go dark, the body stretches to the new size.
    private func morph(_ sink: Float, _ stretch: Float, _ to: Hardware?) {
        for (_, k) in keys {
            let h = k.spec.h
            k.top.position.y = Layout.TOP + h / 2 - sink * (h + 0.1)
            k.top.isEnabled = stretch == 0
            k.ledRing.isEnabled = sink < 0.35; k.dot?.isEnabled = sink < 0.35
        }
        dimScreens(1 - sink)
        led.isEnabled = sink < 0.35; strip.isEnabled = sink < 0.35
        ring.isEnabled = sink < 0.35 && lastRing > 0.002
        lcdEntity.isEnabled = stretch == 0; roEntity.isEnabled = stretch == 0
        if let id = model?.slotted?.id, let t = tapes[id], t.place == .slot {
            var p = slotPose(); p.translation.y -= sink * 2.2
            t.e.transform = p; t.e.isEnabled = stretch == 0
        }
        let W = to?.W ?? Layout.DW, D = to?.D ?? Layout.DD
        bodyEntity.scale = [1 + (W / Layout.DW - 1) * stretch, 1, 1 + (D / Layout.DD - 1) * stretch]
        let fx = to?.FX ?? 16.5, fz = to?.FZ ?? 13.5
        for f in feet { f.position.x = (f.position.x < 0 ? -1 : 1) * (16.5 + (fx - 16.5) * stretch); f.position.z = (f.position.z < 0 ? -1 : 1) * (13.5 + (fz - 13.5) * stretch) }
        plateEntity.components.set(OpacityComponent(opacity: 1 - min(1, stretch * 1.6)))
        plateEntity.isEnabled = stretch < 0.65
        topParts?.components.set(OpacityComponent(opacity: 1 - min(1, stretch * 1.6))); topParts?.isEnabled = stretch < 0.65
        tray.isEnabled = sink < 0.1 && fullT < 0.999
        if fullT < 0.5 { cup.isEnabled = sink < 0.1 }
        dev.isEnabled = stretch < 1
    }

    // ---------------------------------------------------------------- the camera
    private struct View3 { var look: SIMD3<Float>; var v: Float; var h: Float }
    /// The window looks straight down at the device and tray, framed edge to edge at the height of their tops
    /// (they span x -26…27 and z -18…16), so the window is exactly their shape.
    private let windowView = View3(look: [0.5, Layout.TOP, -1], v: 34, h: 52)
    static let windowAspect: CGFloat = 52.0 / 34.0
    private let deskView = View3(look: [-5, 0, 2], v: 54, h: 74)
    private var shownCam: SIMD4<Float> = .zero

    func frame(aspect: Float) { self.aspect = aspect; shownCam = .zero; frameCamera() }
    private func frameCamera() {
        let f = smooth(fullT)
        var look = windowView.look + (deskView.look - windowView.look) * f, v = windowView.v + (deskView.v - windowView.v) * f, h = windowView.h + (deskView.h - windowView.h) * f
        var tilt = f   // 0: straight down (the window); 1: the angled view (full screen and the big views)
        if let b = big {
            let c = smooth(b.m)
            look += (b.look - look) * c; v += (b.v - v) * c; h += (b.h - h) * c; tilt = max(tilt, c)
        }
        let key = SIMD4<Float>(look.x + look.z * 1000 + look.y * 1e6, v, h + tilt * 1e-3, aspect)
        guard key != shownCam else { return }
        shownCam = key
        let down = SIMD3<Float>(0, 1, 0.002), angled = simd_normalize(SIMD3<Float>(0, 0.9, 0.44))   // a hair off vertical, so "up" on screen is the device's back
        let dir = simd_normalize(down + (angled - down) * tilt), fov: Float = 30
        let t = tan(fov / 2 * .pi / 180), dist = max(v / 2 / t, h / max(aspect, 0.1) / 2 / t)
        camera.camera.fieldOfViewInDegrees = fov
        camera.camera.near = 0.01; camera.camera.far = 10
        camera.look(at: look * 0.01, from: (look + dir * dist) * 0.01, relativeTo: nil)
    }

    // ---------------------------------------------------------------- tapes
    enum Place { case rack, stack, desk, slot, held, bin }
    private struct Tape { let e: ModelEntity; var place: Place; var desk = Transform(); var title: String; var tint: String }
    private var tapes: [String: Tape] = [:]
    private var tapeOrder: [String] = []
    private var lastSlot: String?
    var selected: String? { didSet { if oldValue != selected { for id in [oldValue, selected].compactMap({ $0 }) { paintTape(id) } } } }
    private var home: Place { full ? .stack : .rack }   // the tray in a window, a stack beside the device in full screen

    private func tapesFollow(_ m: AppModel) {
        let songs = Array(m.songs.prefix(Layout.slots)), ids = songs.map(\.id)
        var changed = false
        if ids != tapeOrder {
            for (id, t) in tapes where !ids.contains(id) { t.e.removeFromParent(); tapes[id] = nil; if selected == id { selected = nil } }
            for (i, s) in songs.enumerated() where tapes[s.id] == nil {
                let shell = ModelEntity()
                if let body = Self.tapeModel?.clone(recursive: true) { body.name = "body"; shell.addChild(body) }
                else { shell.model = ModelComponent(mesh: .generateBox(width: Layout.TW, height: Layout.TT, depth: Layout.TH, cornerRadius: 0.2), materials: [pbr("#1d1d21", rough: 0.45, metal: 0)]) }
                shell.name = "tape:" + s.id
                shell.components.set(CollisionComponent(shapes: [.generateBox(width: Layout.TW, height: Layout.TT, depth: Layout.TH)]))
                let tint = TINTS[i % TINTS.count]
                if let mat = Rig.decal(Draw.tapeLabel(s.title, s.meta, tint: tint, reels: Self.tapeModel == nil)) {
                    let label = ModelEntity(mesh: .generatePlane(width: Layout.TW - 0.4, depth: Layout.TH - 0.4), materials: [mat])
                    label.position.y = Layout.TT / 2 + 0.01; shell.addChild(label)
                }
                if let mat = Rig.decal(Draw.tapeSpine(s.title, tint: tint)) {  // the edge you read in the tray
                    let spine = ModelEntity(mesh: .generatePlane(width: Layout.TW - 0.5, height: Layout.TT - 0.25), materials: [mat])
                    spine.position.z = -Layout.TH / 2 - 0.01; spine.orientation = simd_quatf(angle: .pi, axis: [1, 0, 0]); shell.addChild(spine)
                    let front = spine.clone(recursive: false)   // the same label on the front edge: the side you read in the stack
                    front.position.z = Layout.TH / 2 + 0.01; front.orientation = simd_quatf(); shell.addChild(front)
                }
                // new tapes come in on the pile, or straight into the tray
                shell.transform = pose(home, index: 0)
                (home == .rack ? tray : root).addChild(shell)
                tapes[s.id] = Tape(e: shell, place: home, title: s.title, tint: tint)
            }
            tapeOrder = ids; changed = true
        }
        let slotted = m.slotted?.id
        if slotted != lastSlot {
            if let was = lastSlot, tapes[was]?.place == .slot { tapes[was]?.place = full ? .desk : home; if full { tapes[was]?.desk = randomDeskPose() } }
            if let now = slotted, tapes[now] != nil, tapes[now]?.place != .held { tapes[now]?.place = .slot }
            lastSlot = slotted; changed = true
        }
        // a tape left in the bin when its question went away goes back
        if let ui, ui.page?.title != "THROW AWAY?" { for (id, t) in tapes where t.place == .bin && !binning { tapes[id]?.place = home; changed = true } }
        if changed { relayout(stagger: false) }
    }

    /// Where a tape in a place sits, in the space of what holds it (the device for the tray and slot, else the room).
    private func pose(_ place: Place, index k: Int) -> Transform {
        switch place {
        case .rack:  // standing in the tray, front to back, the top edge showing
            let T = Layout.tray
            return Transform(scale: .one, rotation: simd_quatf(angle: .pi / 2, axis: [1, 0, 0]), translation: [T.x, Layout.TOP - 1.3, T.z - T.d / 2 + 1.4 + Float(k) * 1.3])
        case .stack:  // leaning, a little crooked, like a real desk
            let jit = Float((k * 37) % 13) / 12 - 0.5
            return Transform(scale: .one, rotation: simd_quatf(angle: 0.12 + jit * 0.2, axis: [0, 1, 0]), translation: [Layout.stack.x + jit * 1.2, Layout.TT / 2 + Float(k) * Layout.TT * 1.02, Layout.stack.z + jit * 0.8])
        case .slot: return slotPose()
        default: return Transform()
        }
    }
    private func slotPose() -> Transform {  // standing in the slot, label to the front, most of it inside
        Transform(scale: .one, rotation: simd_quatf(angle: .pi / 2, axis: [1, 0, 0]), translation: [Float(Layout.slot.x), Layout.TOP + Layout.TH / 2 - 1.9, Float(Layout.slot.z)])
    }
    private func randomDeskPose() -> Transform {
        for _ in 0..<40 {
            let x = Float.random(in: -42 ... -15), z = Float.random(in: -16...24)
            if let p = clearSpot(x, z, strict: true) { return Transform(scale: .one, rotation: simd_quatf(angle: .random(in: -0.6...0.6), axis: [0, 1, 0]), translation: [p.x, Layout.TT / 2, p.y]) }
        }
        return Transform(scale: .one, rotation: simd_quatf(angle: 0.3, axis: [0, 1, 0]), translation: [-38, Layout.TT / 2, 20])
    }
    /// Keep a tape off the device, the stack and the bin. strict: say no instead of moving it.
    private func clearSpot(_ x0: Float, _ z0: Float, strict: Bool = false) -> SIMD2<Float>? {
        var x = x0, z = z0
        let d0 = Layout.devAt.x - Layout.DW / 2 - 5.5, d1 = Layout.devAt.x + Layout.DW / 2 + 5.5, e0 = Layout.devAt.z - Layout.DD / 2 - 3.8, e1 = Layout.devAt.z + Layout.DD / 2 + 3.8
        if x > d0 && x < d1 && z > e0 && z < e1 {
            if strict { return nil }
            let opts = [(d0, z, x - d0), (d1, z, d1 - x), (x, e0, z - e0), (x, e1, e1 - z)].sorted { $0.2 < $1.2 }
            x = opts[0].0; z = opts[0].1
        }
        let B = Layout.bin, keep = B.r + 5.5, bd = hypot(x - B.x, z - B.z)
        if bd < keep { if strict { return nil }; let a = atan2(z - B.z, x - B.x); x = B.x + cos(a) * keep; z = B.z + sin(a) * keep }
        if strict && hypot(x - Layout.stack.x, z - Layout.stack.z) < 8 { return nil }
        return [x, z]
    }

    /// Every tape to its place: the slot, the tray or the stack in order, the desk where it was left.
    private func relayout(stagger: Bool) {
        var rack = 0, stack = 0, n = 0
        for id in tapeOrder {
            guard var t = tapes[id] else { continue }
            if t.place == .rack && full { t.place = .stack }
            if (t.place == .stack || t.place == .desk) && !full { t.place = .rack }
            tapes[id] = t
            let parent: Entity, to: Transform
            switch t.place {
            case .held, .bin: continue
            case .slot: parent = dev; to = slotPose()
            case .rack: parent = tray; to = pose(.rack, index: rack); rack += 1
            case .stack: parent = root; to = pose(.stack, index: stack); stack += 1
            case .desk: parent = root; to = t.desk
            }
            if t.e.parent !== parent { t.e.setParent(parent, preservingWorldTransform: true) }
            if simd_distance(t.e.transform.translation, to.translation) < 0.01 { continue }
            let delay = stagger ? Double(n) * 0.07 : 0; n += 1
            let e = t.e
            if delay > 0 { Task { @MainActor in try? await Task.sleep(for: .seconds(delay)); e.move(to: to, relativeTo: parent, duration: 0.5, timingFunction: .easeInOut) } }
            else { e.move(to: to, relativeTo: parent, duration: 0.45, timingFunction: .easeInOut) }
        }
    }

    private func paintTape(_ id: String) {
        guard let t = tapes[id], let m = model else { return }
        var mat = pbr("#1d1d21", rough: 0.45, metal: 0)
        if selected == id { mat.emissiveColor = .init(color: uiColor(m.accentHex)); mat.emissiveIntensity = 0.9 }
        guard let body = t.e.findEntity(named: "body") else { t.e.model?.materials = [mat]; return }
        // the Blender tape: every part glows when picked, apart from the clear window
        body.visit { e in
            guard let me = e as? ModelEntity, var mc = me.model else { return }
            if Self.tapeLooks[ObjectIdentifier(me)] == nil { Self.tapeLooks[ObjectIdentifier(me)] = mc.materials }
            guard let look = Self.tapeLooks[ObjectIdentifier(me)] else { return }
            mc.materials = look.map { l in
                guard selected == id, var p = l as? PhysicallyBasedMaterial, p.blending == .opaque else { return l }
                p.emissiveColor = .init(color: uiColor(m.accentHex)); p.emissiveIntensity = 0.5; return p
            }
            me.model = mc
        }
    }

    /// The cassette made in Blender (Models/tape.py), loaded once. Without it tapes are plain boxes.
    static let tapeModel: Entity? = {
        guard let u = Bundle.main.url(forResource: "tape", withExtension: "usdz", subdirectory: "Models") else { return nil }
        return try? Entity.load(contentsOf: u)
    }()
    private static var tapeLooks: [ObjectIdentifier: [any RealityKit.Material]] = [:]

    func tidy() {
        guard full else { relayout(stagger: true); return }
        var n = 0
        for id in tapeOrder where tapes[id]?.place == .desk { tapes[id]?.place = .stack; n += 1 }
        relayout(stagger: true)
        if n == 0 { ui?.say("nothing to tidy") }
    }

    /// The eject key: out of the slot, back into the tray (window) or somewhere on the desk (full screen).
    func ejected(_ id: String?) {
        guard let id, tapes[id]?.place == .slot else { return }
        if full { tapes[id]?.place = .desk; tapes[id]?.desk = randomDeskPose() } else { tapes[id]?.place = .rack }
        lastSlot = nil
        relayout(stagger: false)
    }

    // ---------------------------------------------------------------- the bin: throw a tape in, and the LCD asks
    private var binning = false
    /// The bin's mouth, in the room's space, and how wide it is.
    func binMouth() -> (pos: SIMD3<Float>, r: Float) { let p = binPose(fullT); return ([p.pos.x, p.pos.y + p.h, p.pos.z], p.r) }
    var impRef: Imp? { imp }
    private func trash(_ id: String) {
        guard let t = tapes[id], let s = model?.songs.first(where: { $0.id == id }), let ui, let m = model else { return }
        tapes[id]?.place = .bin; binning = true
        let (mouth, _) = binMouth()
        t.e.setParent(root, preservingWorldTransform: true)
        // on its end, leaning on the rim, the top poking out like paper in a bin. Small enough to fit the cup.
        let k: Float = full ? 1 : 0.8, half = Layout.TW / 2 * k, depth = binPose(fullT).h
        let tilt = simd_quatf(angle: 0.4, axis: [0, 1, 0]) * simd_quatf(angle: 0.12, axis: [1, 0, 0]) * simd_quatf(angle: .pi / 2, axis: [0, 0, 1])
        let over = Transform(scale: .init(repeating: k), rotation: tilt, translation: mouth + [0, half + 2, 0])
        var into = over; into.translation.y = mouth.y - depth + 0.3 + half
        t.e.move(to: over, relativeTo: root, duration: 0.3, timingFunction: .easeOut)
        Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(320))
            t.e.move(to: into, relativeTo: self.root, duration: 0.2, timingFunction: .easeIn)
            try? await Task.sleep(for: .milliseconds(220))
            m.audio.tap()
            self.binning = false
            ui.read("THROW AWAY?", "Throw away “\(s.title)”?\n\nIts whole breakdown goes too: stems, MIDI, rebuilds. It goes to the Bin in Finder, so you can still put it back from there.",
                    ok: { [weak self] in self?.tapes[id]?.place = .held; m.trash(s); self?.selected = nil; ui.home() },
                    okLabel: "OK throws it away · BACK keeps it",
                    back: { [weak self] in self?.tapes[id]?.place = self?.home ?? .rack; self?.relayout(stagger: false); ui.home() })
        }
    }

    // ---------------------------------------------------------------- the pointer: keys, tapes, and what a big view has
    enum Pointer { case down, move, up }
    private enum Grip { case none, big, imp, dial(last: Float, acc: Float), tape, window(m0: CGPoint, o0: CGPoint) }
    private struct Held { let id: String; let start: CGPoint; var moved = false; var target: SIMD3<Float>; var off: SIMD3<Float>; var vel: SIMD3<Float> = .zero; var last = CACurrentMediaTime(); var tilt: SIMD2<Float> = .zero; var yaw: Float }
    private var grip: Grip = .none
    private var held: Held?
    private var lastPoint = CGPoint.zero

    private func ray(_ p: CGPoint, _ size: CGSize) -> (SIMD3<Float>, SIMD3<Float>) {
        let a = Float(size.width / max(1, size.height)), t = tan(camera.camera.fieldOfViewInDegrees / 2 * .pi / 180)
        let x = (Float(p.x / max(1, size.width)) * 2 - 1) * t * a, y = (1 - Float(p.y / max(1, size.height)) * 2) * t
        return (camera.position(relativeTo: nil), simd_normalize(camera.orientation(relativeTo: nil).act(simd_normalize([x, y, -1]))))
    }
    private func hit(_ o: SIMD3<Float>, _ d: SIMD3<Float>) -> String? {
        guard let sc = root.scene else { return nil }
        for h in sc.raycast(origin: o, direction: d, length: 20, query: .all, mask: .all, relativeTo: nil).sorted(by: { $0.distance < $1.distance }) {
            var e: Entity? = h.entity
            while let x = e, !x.name.contains(":") { e = x.parent }
            if let n = e?.name { return n }
        }
        return nil
    }
    /// Where a ray meets a level plane, in the room's space.
    private func onPlane(_ o: SIMD3<Float>, _ d: SIMD3<Float>, y: Float) -> SIMD3<Float>? {
        let lo = root.convert(position: o, from: nil), ld = root.convert(direction: d, from: nil)
        guard abs(ld.y) > 1e-6 else { return nil }
        let t = (y - lo.y) / ld.y
        return t > 0 ? lo + ld * t : nil
    }
    /// Where a ray meets the device's top, in the device's space.
    private func onDevice(_ o: SIMD3<Float>, _ d: SIMD3<Float>) -> SIMD3<Float>? {
        let lo = dev.convert(position: o, from: nil), ld = dev.convert(direction: d, from: nil)
        guard abs(ld.y) > 1e-6 else { return nil }
        let t = (Layout.TOP - lo.y) / ld.y
        return t > 0 ? lo + ld * t : nil
    }

    func pointer(_ ph: Pointer, _ p: CGPoint, _ size: CGSize) {
        guard built else { return }
        let (o, d) = ray(p, size); lastPoint = p
        switch ph {
        case .down:
            grip = .none
            if let imp, imp.grab(o, d, hit(o, d)) { grip = .imp; return }
            guard let name = hit(o, d), !["dev:body", "dev:top", "tray:body"].contains(name) else {
                if !full, let w = NSApp.keyWindow { grip = .window(m0: NSEvent.mouseLocation, o0: w.frame.origin) }   // it floats: pick it up to move it
                return
            }
            if let b = big {
                if b.isOpen, name.hasPrefix(b.id + ":"), let lp = b.onTop(o, d) { grip = .big; b.down(String(name.dropFirst(b.id.count + 1)), lp) }
                return
            }
            if name.hasPrefix("key:") {
                let id = String(name.dropFirst(4).split(separator: "|").first ?? "")
                if id == "plus", ui?.onDial == true, let a = plusAngle(o, d) { grip = .dial(last: a, acc: 0); press(id); return }
                onKey?(id); return
            }
            if name.hasPrefix("tape:") {
                let id = String(name.dropFirst(5))
                guard let t = tapes[id], t.place != .bin, let lp = onPlane(o, d, y: Layout.LIFT) else { return }
                let at = t.e.position(relativeTo: root)
                let yaw = t.place == .rack || t.place == .slot ? 0 : atan2(-(t.e.orientation(relativeTo: root).act([1, 0, 0])).z, t.e.orientation(relativeTo: root).act([1, 0, 0]).x)
                held = Held(id: id, start: p, target: lp, off: [at.x - lp.x, 0, at.z - lp.z] * (t.place == .rack || t.place == .slot ? 0.3 : 1), yaw: yaw)
                grip = .tape
            }
        case .move:
            switch grip {
            case .big: if let b = big, let lp = b.onTop(o, d) { b.drag(lp) }
            case .imp: imp?.drag(onPlane(o, d, y: Layout.LIFT))
            case .dial(let last, var acc):
                guard let a = plusAngle(o, d) else { return }
                var da = a - last; da = atan2(sin(da), cos(da)); acc += da
                plusSpin -= da; keys["plus"]?.top.orientation = simd_quatf(angle: plusSpin, axis: [0, 1, 0])
                while acc >= 0.3 { acc -= 0.3; ui?.dial(1) }
                while acc <= -0.3 { acc += 0.3; ui?.dial(-1) }
                grip = .dial(last: a, acc: acc)
            case .tape:
                guard var h = held, let lp = onPlane(o, d, y: Layout.LIFT) else { return }
                let now = CACurrentMediaTime(), dt = Float(max(0.001, now - h.last))
                h.vel += ((lp - h.target) / dt - h.vel) * 0.5; h.target = lp; h.last = now
                if !h.moved && hypot(p.x - h.start.x, p.y - h.start.y) > 5 {
                    h.moved = true
                    if let t = tapes[h.id] {
                        if t.place == .slot { model?.eject(); lastSlot = nil }
                        t.e.stopAllAnimations()
                        t.e.setParent(root, preservingWorldTransform: true)
                        tapes[h.id]?.place = .held
                        relayout(stagger: false)
                    }
                }
                held = h
            case .window(let m0, let o0):
                let p = NSEvent.mouseLocation
                NSApp.keyWindow?.setFrameOrigin(CGPoint(x: o0.x + p.x - m0.x, y: o0.y + p.y - m0.y))
            case .none: break
            }
        case .up:
            defer { grip = .none }
            switch grip {
            case .big: big?.up()
            case .imp: imp?.release()
            case .tape: drop(o, d)
            default: break
            }
        }
    }
    /// The wheel over the device: a big view's screens and dials, or the + dial in OPTIONS.
    func scroll(_ p: CGPoint, _ size: CGSize, dy: Float) {
        guard built else { return }
        let (o, d) = ray(p, size)
        guard let name = hit(o, d) else { return }
        if let b = big, b.isOpen, name.hasPrefix(b.id + ":") { b.scroll(String(name.dropFirst(b.id.count + 1)), dy); return }
        if name.hasPrefix("key:plus"), ui?.onDial == true { ui?.dial(dy > 0 ? 1 : -1) }
    }
    private func plusAngle(_ o: SIMD3<Float>, _ d: SIMD3<Float>) -> Float? {
        guard let p = onDevice(o, d) else { return nil }
        return atan2(p.z - Layout.plus.z, p.x - Layout.plus.x)
    }
    func press(_ id: String) {
        guard let k = keys[id] else { return }
        let up = Transform(scale: .one, rotation: k.top.orientation, translation: [Float(k.spec.x), Layout.TOP + k.spec.h / 2, Float(k.spec.z)])
        var down = up; down.translation.y -= k.spec.h * 0.45
        k.top.move(to: down, relativeTo: dev, duration: 0.06, timingFunction: .easeOut)
        Task { @MainActor in try? await Task.sleep(for: .milliseconds(90)); k.top.move(to: up, relativeTo: self.dev, duration: 0.16, timingFunction: .easeOut) }
    }

    /// The held tape hangs under the pointer and swings a little as it moves.
    private func holdTick(_ dt: Float) {
        guard var h = held, h.moved, let t = tapes[h.id] else { return }
        let want = h.target + h.off
        var p = t.e.position(relativeTo: root)
        p += (want - p) * min(1, dt * 22)
        h.tilt += ([max(-0.55, min(0.55, h.vel.z * 0.006)), max(-0.55, min(0.55, -h.vel.x * 0.006))] - h.tilt) * min(1, dt * 10)
        h.vel *= max(0, 1 - dt * 6)
        held = h
        let q = simd_quatf(angle: h.yaw, axis: [0, 1, 0]) * simd_quatf(angle: h.tilt.x, axis: [1, 0, 0]) * simd_quatf(angle: h.tilt.y, axis: [0, 0, 1])
        t.e.transform = Transform(scale: .one, rotation: q, translation: p)
    }

    private func drop(_ o: SIMD3<Float>, _ d: SIMD3<Float>) {
        guard let h = held, let t = tapes[h.id], let m = model else { held = nil; return }
        held = nil
        guard h.moved else { click(h.id); return }
        let lift = onPlane(o, d, y: Layout.LIFT) ?? h.target, floor = onPlane(o, d, y: Layout.TT / 2) ?? lift
        let (mouth, r) = binMouth()
        if hypot(lift.x - mouth.x, lift.z - mouth.z) < r + 1.4 || hypot(floor.x - mouth.x, floor.z - mouth.z) < r + 0.8 { selected = h.id; trash(h.id); return }
        if let lp = onDevice(o, d), abs(lp.x) < Layout.DW / 2, abs(lp.z) < Layout.DD / 2, let s = m.songs.first(where: { $0.id == h.id }) {
            tapes[h.id]?.place = .slot; m.audio.tap(); m.slot(s); selected = h.id; ui?.say("\(s.title) is in"); lastSlot = s.id
            relayout(stagger: false); return
        }
        if !full || (lift.x < -20 && lift.z < 6) { tapes[h.id]?.place = home; relayout(stagger: false); return }
        // left on the desk, where it was dropped
        let spot = clearSpot(floor.x, floor.z) ?? [floor.x, floor.z]
        let under = tapes.values.filter { $0.place == .desk && $0.e !== t.e && hypot($0.desk.translation.x - spot.x, $0.desk.translation.z - spot.y) < 7.5 }
        let y = (under.map(\.desk.translation.y).max() ?? -Layout.TT / 2) + Layout.TT
        tapes[h.id]?.place = .desk
        tapes[h.id]?.desk = Transform(scale: .one, rotation: simd_quatf(angle: h.yaw, axis: [0, 1, 0]), translation: [spot.x, max(Layout.TT / 2, y), spot.y])
        relayout(stagger: false)
        m.audio.tap()
    }
    /// A click on a tape: the first picks it (PLAY plays it), the second slots it, or ejects the one in the slot.
    private func click(_ id: String) {
        guard let m = model, let s = m.songs.first(where: { $0.id == id }) else { return }
        m.audio.tap()
        if selected == id {
            if m.slotted?.id == id { onKey?("eject") } else { if m.audio.previewing != nil { m.audio.preview(nil) }; m.slot(s); ui?.say("\(s.title) is in") }
        } else {
            selected = id
            ui?.say(m.slotted?.id == id ? "\(s.title): click again to eject" : "\(s.title): PLAY hears it, click again to slot it")
        }
    }
}

/// The window's content: the device, and in full screen the desk it sits on.
struct DeviceView: View {
    @Environment(AppModel.self) private var m
    let ui: DeviceUI
    @State private var scene = DeviceScene()
    @State private var monitors: [Any] = []
    @State private var size = CGSize(width: 1000, height: 660)
    @State private var origin = CGPoint.zero
    @State private var down = false
    @State private var fullBG = false   // see-through in a window; full screen needs something behind it

    var body: some View {
        GeometryReader { geo in
            RealityView { content in
                await scene.build(m, ui)
                content.add(scene.sceneRoot)
                content.add(scene.camera)
                scene.frame(aspect: Float(geo.size.width / max(1, geo.size.height)))
                scene.sub = content.subscribe(to: SceneEvents.Update.self) { e in
                    let dt = Float(e.deltaTime)
                    MainActor.assumeIsolated { scene.tick(dt) }
                }
            }
            .realityViewCameraControls(.none)
            .gesture(DragGesture(minimumDistance: 0)
                .onChanged { v in
                    if !down { down = true; scene.pointer(.down, v.startLocation, geo.size) }
                    scene.pointer(.move, v.location, geo.size)
                }
                .onEnded { v in down = false; scene.pointer(.up, v.location, geo.size) })
            .onChange(of: geo.size, initial: true) { size = geo.size; scene.frame(aspect: Float(geo.size.width / max(1, geo.size.height))) }
            .onAppear { origin = geo.frame(in: .global).origin }
            .onChange(of: geo.frame(in: .global).origin) { origin = geo.frame(in: .global).origin }
        }
        .background(fullBG ? Color(nsColor: uiColor("#141317")) : .clear)
        .ignoresSafeArea()   // right up under the title bar: the device fills the whole window
        .task {
            scene.onKey = { id in press(id) }
            ui.openBig = { [scene] id in scene.open(id) }
            ui.closeBig = { [scene] in scene.close() }
            // the window is exactly the device and tray's shape, seen from above, whatever size it was left at
            if let w = NSApp.windows.first(where: { $0.isVisible }), !w.styleMask.contains(.fullScreen) {
                var f = w.frame; let h = (f.width / DeviceScene.windowAspect).rounded()
                f.origin.y += f.height - h; f.size.height = h; w.setFrame(f, display: true)
                w.contentAspectRatio = NSSize(width: DeviceScene.windowAspect * 100, height: 100)
            }
            if NSApp.windows.contains(where: { $0.styleMask.contains(.fullScreen) }) { scene.setFull(true); fullBG = true }
            if UserDefaults.standard.bool(forKey: "desk") { scene.setFull(true) }
            let monkey = UserDefaults.standard.integer(forKey: "monkey")
            if monkey > 0, SelfTest.folder != nil {
                try? await Task.sleep(for: .seconds(3))
                var seed = UInt64(max(1, UserDefaults.standard.integer(forKey: "seed"))), n = 0
                func rnd(_ k: Int) -> Int { seed = (seed &* 1103515245 &+ 12345) % 2147483648; return Int(seed >> 8) % k }
                let keys = ["up", "down", "up", "down", "ok", "ok", "ok", "back", "play", "recipe", "reaper", "fl", "analyze", "ask", "art", "music", "eject", "tidy"], start = Date()
                func say(_ s: String) { print(s); fflush(stdout) }
                while Date().timeIntervalSince(start) < Double(monkey) {
                    let k = keys[rnd(keys.count)]
                    if k == "ok", scene.big != nil || ui.view != .home { continue }
                    FileHandle.standardError.write("\(k)".data(using: .utf8)!); press(k); n += 1; FileHandle.standardError.write(String(format: " %.1f\n", Date().timeIntervalSince(start)).data(using: .utf8)!)
                    if rnd(25) == 0, scene.big == nil, m.slotted == nil, let s = m.songs.first { m.slot(s) }
                    try? await Task.sleep(for: .milliseconds(rnd(7) == 0 ? 1400 : 60))
                }
                for _ in 0..<8 { press("back"); try? await Task.sleep(for: .milliseconds(900)) }
                let dark = CGDisplayIsAsleep(CGMainDisplayID()) != 0  // nothing moves on a screen that's off, so a view can't finish closing
                let home = ui.view == .home && (scene.big == nil || dark)
                if dark { say("SKIP whether the big views close: the screen is off") }
                say((home ? "PASS " : "FAIL ") + "\(n) random buttons, then BACK gets home  (\(ui.view), \(scene.big == nil ? "no big view" : "a big view is stuck"))"); say(home ? "ALL PASSED" : "1 FAILED")
                NSApp.terminate(nil)
            }
            if let seq = UserDefaults.standard.string(forKey: "keys") {  // for checking: -keys down,down,ok presses keys at start
                try? await Task.sleep(for: .seconds(2.5))
                for k in seq.split(separator: ",").map(String.init) {
                    let bits = k.split(separator: "@").map(String.init), f = bits.dropFirst().compactMap { Double($0) }
                    switch bits[0] {
                    case "left": key(123)
                    case "right": key(124)
                    case "full": scene.setFull(true); fullBG = true
                    case "window": scene.setFull(false); fullBG = false
                    case "wait": try? await Task.sleep(for: .seconds(f.first ?? 1))
                    case "egg": scene.summonImp()
                    case "tap" where f.count == 2:  // tap@0.5@0.4: click there, as a fraction of the window
                        let p = CGPoint(x: f[0] * size.width, y: f[1] * size.height)
                        scene.pointer(.down, p, size); scene.pointer(.up, p, size)
                    case "drag" where f.count == 4:  // drag@x0@y0@x1@y1
                        let a = CGPoint(x: f[0] * size.width, y: f[1] * size.height), b = CGPoint(x: f[2] * size.width, y: f[3] * size.height)
                        scene.pointer(.down, a, size)
                        for i in 1...20 { let t = CGFloat(i) / 20; scene.pointer(.move, CGPoint(x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t), size); try? await Task.sleep(for: .milliseconds(30)) }
                        scene.pointer(.up, b, size)
                    case "space": key(49)
                    case "esc": key(53)
                    default: press(bits[0])
                    }
                    try? await Task.sleep(for: .milliseconds(bits[0] == "ok" ? 1200 : 400))
                }
            }
        }
        .onAppear {
            monitors.append(NSEvent.addLocalMonitorForEvents(matching: .keyDown) { e in key(e.keyCode, e) ? nil : e } as Any)
            monitors.append(NSEvent.addLocalMonitorForEvents(matching: .scrollWheel) { e in
                guard let w = e.window, let content = w.contentView else { return e }
                let p = CGPoint(x: e.locationInWindow.x - origin.x, y: content.bounds.height - e.locationInWindow.y - origin.y)
                guard p.x >= 0, p.y >= 0, p.x <= size.width, p.y <= size.height else { return e }
                let dy = Float(e.hasPreciseScrollingDeltas ? e.scrollingDeltaY / 10 : e.scrollingDeltaY)
                if abs(dy) > 0.01 { scene.scroll(p, size, dy: dy) }
                return e
            } as Any)
        }
        .onDisappear { for mo in monitors { NSEvent.removeMonitor(mo) }; monitors = [] }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.willEnterFullScreenNotification)) { _ in fullBG = true }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didEnterFullScreenNotification)) { _ in scene.setFull(true) }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.willExitFullScreenNotification)) { _ in scene.setFull(false) }
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didExitFullScreenNotification)) { _ in fullBG = false }
        .dropDestination(for: URL.self) { urls, _ in if let u = urls.first { ui.add(u) }; return true }
        .onChange(of: m.screen) { if m.screen == .home && ui.view != .home { ui.view = .home; ui.list = nil; ui.page = nil } }
    }

    /// What each key does. The computer keyboard presses the same keys.
    private func press(_ id: String) {
        scene.press(id)
        defer { if UserDefaults.standard.string(forKey: "keys") != nil { FileHandle.standardError.write("press \(id) -> view \(ui.view) list \(ui.list?.title ?? "-") page \(ui.page?.title ?? "-") screen \(m.screen)\n".data(using: .utf8)!) } }
        if let b = scene.big { if b.isOpen { b.key(id) }; return }
        switch id {
        case "analyze", "recipe", "reaper", "fl", "ask": ui.command = id
        default: break
        }
        switch id {
        case "up": ui.up()
        case "down": ui.down()
        case "ok": ui.ok()
        case "back": ui.back()
        case "plus": if ui.onDial { ui.dial(1) } else { m.audio.tap(); ui.pick() }
        case "analyze": m.audio.tap(); ui.openAnalyze()
        case "recipe": m.audio.tap(); ui.openRecipe()
        case "reaper": m.audio.tap(); ui.openRebuildCommand(fl: false)
        case "fl": m.audio.tap(); ui.openRebuildCommand(fl: true)
        case "ask": m.audio.tap(); ui.openAsk()
        case "play":
            m.audio.tap()
            if m.audio.previewing != nil { m.audio.preview(nil) }
            else if let id = scene.selected, id != m.slotted?.id, let s = m.songs.first(where: { $0.id == id }) { m.audio.stop(); m.audio.preview(s.folder); ui.say("▶ \(s.title)") }
            else { m.togglePlay() }
        case "music": m.audio.tap(); m.toggleMusic()
        case "art": m.audio.tap(); ui.art.toggle(); if ui.art { ui.home() }
        case "eject": let was = m.slotted?.id; m.eject(); scene.ejected(was); ui.say("ejected")
        case "tidy": m.audio.tap(); scene.tidy(); ui.say("tidied up")
        default: break
        }
    }

    private func key(_ code: UInt16, _ e: NSEvent? = nil) -> Bool {
        if let e, e.modifierFlags.contains(.command) { return false }
        if let b = scene.big {  // a big view takes the keys: the arrows, Enter, space, Delete and Escape
            guard b.isOpen else { return true }
            switch code {
            case 126: b.key("up"); case 125: b.key("down"); case 123: b.key("left"); case 124: b.key("right")
            case 36, 76: b.key("ok"); case 49: b.key("play"); case 51, 53: b.key("back")
            default: if let c = e?.charactersIgnoringModifiers?.lowercased(), c.count == 1 { b.key(c) } else { return false }
            }
            return true
        }
        switch code {
        case 126: press("up")
        case 125: press("down")
        case 123: ui.dial(-1)
        case 124: ui.dial(1)
        case 36, 76: press("ok")
        case 51, 53: press("back")
        case 49: press("play")
        default: return false
        }
        return true
    }
}

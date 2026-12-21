// SPDX-License-Identifier: GPL-3.0-or-later
// The device, in RealityKit: the same layout as the three.js prototype (prototypes/device-3d/main.js),
// built from simple shapes for now. Blender models replace the shapes later; the names and places stay.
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
    private var bodyEntity = ModelEntity(), plateEntity = ModelEntity(), lcdEntity = ModelEntity(), roEntity = ModelEntity()
    private var led = ModelEntity(), ring = ModelEntity(), strip = ModelEntity()
    private var keys: [String: (spec: KeySpec, top: ModelEntity, ledRing: ModelEntity, dot: ModelEntity?)] = [:]
    private var lcdTex: TextureResource?, roTex: TextureResource?
    private var tapes: [String: ModelEntity] = [:]
    private var tapeOrder: [String] = []
    private var lastBody = "", lastAccent = "", lastRing: Double = -1, lastSlot: String?
    private var tidyNeeded = true

    func build(_ m: AppModel) async {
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

        let desk = ModelEntity(mesh: .generatePlane(width: 400, depth: 400), materials: [pbr("#1e1d22", rough: 0.94, metal: 0)])
        root.addChild(desk)

        dev.position = [7, 0, -1]; dev.orientation = simd_quatf(angle: 0.05, axis: [1, 0, 0])
        root.addChild(dev)
        bodyEntity = ModelEntity(mesh: slab(Layout.DW, Layout.DH, Layout.DD, 1.4), materials: [pbr("#2a2b2f", rough: 0.42, metal: 0.6)])
        bodyEntity.position.y = Layout.FOOT + Layout.DH / 2
        dev.addChild(bodyEntity)
        for (x, z) in [(-16.5, -13.5), (16.5, -13.5), (-16.5, 13.5), (16.5, 13.5)] as [(Float, Float)] {
            let f = ModelEntity(mesh: .generateCylinder(height: Layout.FOOT, radius: 1.15), materials: [pbr("#111113", rough: 0.95, metal: 0)])
            f.position = [x, Layout.FOOT / 2, z]; dev.addChild(f)
        }
        plateEntity = ModelEntity(mesh: .generatePlane(width: Layout.DW - 0.2, depth: Layout.DD - 0.2, cornerRadius: 1.3), materials: [pbr("#2c2d31", rough: 0.42, metal: 0.6)])
        plateEntity.position.y = Layout.TOP + 0.002; dev.addChild(plateEntity)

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
        dev.addChild(slotMarker)
        built = true
    }
    private(set) var built = false
    private(set) var sceneRoot = Entity()
    private let slotMarker = Entity()

    private func addKey(_ k: KeySpec) {
        let w = Float(k.round ? k.r * 2 : k.w), d = Float(k.round ? k.r * 2 : k.d), h = k.h
        let mesh: MeshResource = k.round ? rounded(w, h, d, radius: w / 2, chamfer: 0.12) : rounded(w, h, d, radius: k.pill ? d / 2 - 0.02 : min(0.32, d / 2), chamfer: 0.1)
        let top = ModelEntity(mesh: mesh, materials: [rubber(dark: k.dark, glow: nil)])
        top.name = "key:" + k.id
        top.position = [Float(k.x), Layout.TOP + h / 2, Float(k.z)]
        top.components.set(InputTargetComponent())
        top.components.set(CollisionComponent(shapes: [.generateBox(width: w, height: h + 0.4, depth: d)]))
        if let t = tex(Draw.keyLabel(k)) {
            var mat = UnlitMaterial(); mat.color = .init(tint: .white, texture: .init(t)); mat.blending = .transparent(opacity: 1.0)
            let label = ModelEntity(mesh: .generatePlane(width: w * 0.94, depth: d * 0.94, cornerRadius: k.round ? w * 0.47 : 0.2), materials: [mat])
            label.position.y = h / 2 + 0.004
            top.addChild(label)
        }
        dev.addChild(top)
        let ringMesh: MeshResource = k.round ? .generateCylinder(height: 0.12, radius: w / 2 + 0.24) : .generateBox(width: w + 0.48, height: 0.12, depth: d + 0.48, cornerRadius: 0.05)
        let lr = ModelEntity(mesh: ringMesh, materials: [UnlitMaterial(color: uiColor("#141417"))])
        lr.position = [Float(k.x), Layout.TOP + 0.06, Float(k.z)]; dev.addChild(lr)
        var dot: ModelEntity?
        if k.dot {
            let e = ModelEntity(mesh: .generateSphere(radius: 0.2), materials: [UnlitMaterial(color: uiColor("#141417"))])
            e.position = [Float(k.x + (k.x < 0 ? -1 : 1) * (k.w / 2 + 0.75)), Layout.TOP + 0.08, Float(k.z)]; dev.addChild(e); dot = e
        }
        keys[k.id] = (k, top, lr, dot)
    }

    // ---------------------------------------------------------------- materials and shapes
    func pbr(_ hex: String, rough: Float, metal: Float) -> PhysicallyBasedMaterial {
        var m = PhysicallyBasedMaterial()
        m.baseColor = .init(tint: uiColor(hex)); m.roughness = .init(floatLiteral: rough); m.metallic = .init(floatLiteral: metal)
        return m
    }
    func rubber(dark: Bool, glow: NSColor?) -> PhysicallyBasedMaterial {
        var m = pbr(dark ? "#2d2e32" : "#e4e2dc", rough: dark ? 0.82 : 0.78, metal: 0)
        m.sheen = .init(tint: dark ? uiColor("#55565c") : .white)
        m.emissiveColor = .init(color: glow ?? .black); m.emissiveIntensity = glow == nil ? 0 : 1.4
        return m
    }
    /// A flat-topped slab with rounded corners and a soft edge (the prototype's slab()).
    func slab(_ w: Float, _ h: Float, _ d: Float, _ r: Float) -> MeshResource { rounded(w, h, d, radius: r, chamfer: 0.12) }
    func rounded(_ w: Float, _ h: Float, _ d: Float, radius: Float, chamfer: Float) -> MeshResource {
        let path = Path(roundedRect: CGRect(x: -CGFloat(w) / 2, y: -CGFloat(d) / 2, width: CGFloat(w), height: CGFloat(d)), cornerRadius: CGFloat(radius))
        var o = MeshResource.ShapeExtrusionOptions()
        let ch = min(chamfer, h / 3); o.extrusionMethod = .linear(depth: h - 2 * ch); o.chamferRadius = ch; o.boundaryResolution = .uniformSegmentsPerSpan(segmentCount: 8)
        guard let mesh = try? MeshResource(extruding: path, extrusionOptions: o) else { return .generateBox(width: w, height: h, depth: d, cornerRadius: min(radius, h / 2)) }
        // the shape is drawn flat and pushed out along z: stand it on its back so it lies on the desk, centred
        var contents = mesh.contents
        let b = mesh.bounds, c = b.center
        let turn = simd_quatf(angle: -.pi / 2, axis: [1, 0, 0])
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

    // ---------------------------------------------------------------- every frame (a few times a second)
    func refresh(_ m: AppModel, _ ui: DeviceUI?, force: Bool = false) {
        guard built, root.scene != nil else { return }
        let force = force || lastBody.isEmpty
        let accent = uiColor(m.accentHex)
        if force || m.options.body != lastBody {
            lastBody = m.options.body
            let b = BODY[m.options.body] ?? BODY["graphite"]!
            bodyEntity.model?.materials = [pbr(b.side, rough: b.rough, metal: b.metal)]
            var pm = pbr(b.albedo, rough: b.rough, metal: b.metal)
            if let t = tex(Draw.plate(b, plateW: CGFloat(Layout.DW - 0.2), plateD: CGFloat(Layout.DD - 0.2), keys: KEYS)) { pm.baseColor = .init(tint: .white, texture: .init(t)) }
            plateEntity.model?.materials = [pm]
        }
        let accentKey = m.accentHex + "\(m.options.underglow)"
        if force || accentKey != lastAccent {
            lastAccent = accentKey
            led.model?.materials = [UnlitMaterial(color: accent)]
            strip.model?.materials = [UnlitMaterial(color: m.options.underglow ? accent : uiColor("#141417"))]
            lastRing = -1
        }
        // the progress ring: the analysis, or where a dial sits
        let pct = m.job.map { $0.finished ? 0 : $0.progress } ?? 0
        if abs(pct - lastRing) > 0.004 {
            lastRing = pct
            if let mesh = arc(pct) { ring.model = ModelComponent(mesh: mesh, materials: [UnlitMaterial(color: accent)]); ring.isEnabled = true } else { ring.isEnabled = false }
        }
        // which keys are lit
        let view = ui?.view ?? .home
        let lit: [String: Bool] = [
            "analyze": view == .analyzing || ui?.command == "analyze", "recipe": ui?.command == "recipe", "reaper": ui?.command == "reaper", "fl": ui?.command == "fl",
            "plus": true, "ok": view != .home, "music": m.options.music, "play": m.audio.playing, "art": ui?.art == true, "ask": ui?.command == "ask",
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
        // the screens
        if let ui { draw(ui, m) }
        tapesFollow(m)
    }

    private func draw(_ ui: DeviceUI, _ m: AppModel) {
        let lcd = Draw.lcd(ui, m), ro = Draw.readouts(m)
        let opts = TextureResource.CreateOptions(semantic: .color)
        if let t = lcdTex { try? t.replace(withImage: lcd, options: opts) } else if let t = tex(lcd) { lcdTex = t; var mat = UnlitMaterial(applyPostProcessToneMap: false); mat.color = .init(texture: .init(t)); lcdEntity.model?.materials = [mat] }
        if let t = roTex { try? t.replace(withImage: ro, options: opts) } else if let t = tex(ro) { roTex = t; var mat = UnlitMaterial(applyPostProcessToneMap: false); mat.color = .init(texture: .init(t)); roEntity.model?.materials = [mat] }
    }

    // ---------------------------------------------------------------- tapes: a pile beside the device, one in the slot
    private func tapesFollow(_ m: AppModel) {
        let ids = m.songs.prefix(10).map(\.id)
        if ids != tapeOrder {
            for (id, e) in tapes where !ids.contains(id) { e.removeFromParent(); tapes[id] = nil }
            for (i, s) in m.songs.prefix(10).enumerated() where tapes[s.id] == nil {
                let shell = ModelEntity(mesh: .generateBox(width: Layout.TW, height: Layout.TT, depth: Layout.TH, cornerRadius: 0.2), materials: [pbr("#1d1d21", rough: 0.45, metal: 0)])
                shell.name = "tape:" + s.id
                shell.components.set(InputTargetComponent()); shell.generateCollisionShapes(recursive: false)
                if let t = tex(Draw.tapeLabel(s.title, s.meta, tint: TINTS[i % TINTS.count])) {
                    var mat = UnlitMaterial(); mat.color = .init(tint: .white, texture: .init(t)); mat.blending = .transparent(opacity: 1.0)
                    let label = ModelEntity(mesh: .generatePlane(width: Layout.TW - 0.4, depth: Layout.TH - 0.4), materials: [mat])
                    label.position.y = Layout.TT / 2 + 0.01
                    shell.addChild(label)
                }
                root.addChild(shell)
                tapes[s.id] = shell
            }
            tapeOrder = ids; tidyNeeded = true
        }
        let slotted = m.slotted?.id
        if slotted != lastSlot || tidyNeeded {
            lastSlot = slotted; tidyNeeded = false
            var k = 0
            for id in tapeOrder {
                guard let e = tapes[id] else { continue }
                if id == slotted {  // standing in the slot, label to the front, most of it inside
                    e.setParent(dev, preservingWorldTransform: true)
                    var t = Transform(); t.translation = [Float(Layout.slot.x), Layout.TOP + Layout.TH / 2 - 1.9, Float(Layout.slot.z)]
                    t.rotation = simd_quatf(angle: .pi / 2, axis: [1, 0, 0])
                    e.move(to: t, relativeTo: dev, duration: 0.45, timingFunction: .easeInOut)
                } else {  // the pile: leaning, a little crooked, like a real desk
                    e.setParent(root, preservingWorldTransform: true)
                    let jit = Float((k * 37) % 13) / 12 - 0.5
                    var t = Transform(); t.translation = [-27 + jit * 1.2, Layout.TT / 2 + Float(k) * Layout.TT * 1.02, -6 + jit * 0.8]
                    t.rotation = simd_quatf(angle: 0.12 + jit * 0.2, axis: [0, 1, 0])
                    e.move(to: t, relativeTo: root, duration: 0.45, timingFunction: .easeInOut)
                    k += 1
                }
            }
        }
    }

    func tidy() { tidyNeeded = true }

    /// A key sinks, then springs back.
    func press(_ id: String) {
        guard let k = keys[id] else { return }
        let up = Transform(scale: .one, rotation: k.top.orientation, translation: [Float(k.spec.x), Layout.TOP + k.spec.h / 2, Float(k.spec.z)])
        var down = up; down.translation.y -= k.spec.h * 0.45
        k.top.move(to: down, relativeTo: dev, duration: 0.06, timingFunction: .easeOut)
        Task { @MainActor in try? await Task.sleep(for: .milliseconds(90)); k.top.move(to: up, relativeTo: self.dev, duration: 0.16, timingFunction: .easeOut) }
    }

    /// The camera: looking down at the desk at an angle, framing the device and the pile (VIEWS[0] in the prototype).
    func frame(aspect: Float) {
        let look = SIMD3<Float>(-1, 0, 2), dir = simd_normalize(SIMD3<Float>(0, 0.9, 0.44)), fov: Float = 30
        let t = tan(fov / 2 * .pi / 180), dist = max(48 / 2 / t, 66 / max(aspect, 0.1) / 2 / t)
        camera.camera.fieldOfViewInDegrees = fov
        camera.camera.near = 0.01; camera.camera.far = 10
        camera.look(at: look * 0.01, from: (look + dir * dist) * 0.01, relativeTo: nil)
    }
}

/// The window's content: the device on the desk.
struct DeviceView: View {
    @Environment(AppModel.self) private var m
    let ui: DeviceUI
    @State private var scene = DeviceScene()
    @State private var monitor: Any?

    var body: some View {
        GeometryReader { geo in
            RealityView { content in
                await scene.build(m)
                content.add(scene.sceneRoot)
                content.add(scene.camera)
                scene.frame(aspect: Float(geo.size.width / max(1, geo.size.height)))
            }
            .realityViewCameraControls(.none)
            .gesture(SpatialTapGesture().targetedToAnyEntity().onEnded { v in tap(v.entity) })
            .onChange(of: geo.size) { scene.frame(aspect: Float(geo.size.width / max(1, geo.size.height))) }
        }
        .background(Color(nsColor: uiColor("#141317")))
        .task {
            if let seq = UserDefaults.standard.string(forKey: "keys") {  // for checking: -keys down,down,ok presses keys at start
                try? await Task.sleep(for: .seconds(2.5))
                for k in seq.split(separator: ",").map(String.init) {
                    switch k { case "left": ui.dial(-1); case "right": ui.dial(1); default: press(k) }
                    scene.refresh(m, ui)
                    try? await Task.sleep(for: .milliseconds(k == "ok" ? 1200 : 300))
                }
            }
            while !Task.isCancelled {
                scene.refresh(m, ui)
                try? await Task.sleep(for: .milliseconds(80))
            }
        }
        .onAppear { monitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { e in key(e) ? nil : e } }
        .onDisappear { if let monitor { NSEvent.removeMonitor(monitor) } }
        .dropDestination(for: URL.self) { urls, _ in if let u = urls.first { ui.add(u) }; return true }
        .onChange(of: m.screen) { if m.screen == .home && ui.view != .home { ui.view = .home; ui.list = nil; ui.page = nil } }
    }

    private func tap(_ e: Entity) {
        var n: Entity? = e
        while let x = n, !(x.name.hasPrefix("key:") || x.name.hasPrefix("tape:")) { n = x.parent }
        guard let name = n?.name else { return }
        if name.hasPrefix("tape:") {
            let id = String(name.dropFirst(5))
            if let s = m.songs.first(where: { $0.id == id }) {
                if m.slotted?.id == id { press("eject") } else { m.audio.tap(); m.slot(s); ui.say("\(s.title) is in") }
            }
            return
        }
        press(String(name.dropFirst(4).split(separator: "|").first ?? ""))
    }

    /// What each key does. The computer keyboard presses the same keys.
    private func press(_ id: String) {
        scene.press(id)
        defer { if UserDefaults.standard.string(forKey: "keys") != nil { FileHandle.standardError.write("press \(id) -> view \(ui.view) list \(ui.list?.title ?? "-") page \(ui.page?.title ?? "-") screen \(m.screen)\n".data(using: .utf8)!) } }
        switch id {
        case "analyze", "recipe", "reaper", "fl", "ask": ui.command = id; fallthrough
        case "_": break
        default: break
        }
        switch id {
        case "up": ui.up()
        case "down": ui.down()
        case "ok": ui.ok()
        case "back": ui.back()
        case "plus": if ui.view == .list, let l = ui.list, l.rows().indices.contains(l.cursor), l.rows()[l.cursor].dial != nil { ui.dial(1) } else { m.audio.tap(); ui.pick() }
        case "analyze": m.audio.tap(); ui.openAnalyze()
        case "recipe": m.audio.tap(); ui.openRecipe()
        case "reaper": m.audio.tap(); ui.openRebuildCommand(fl: false)
        case "fl": m.audio.tap(); ui.openRebuildCommand(fl: true)
        case "ask": m.audio.tap(); ui.openAsk()
        case "play": m.audio.tap(); m.togglePlay()
        case "music": m.audio.tap(); m.toggleMusic()
        case "art": m.audio.tap(); ui.art.toggle(); if ui.art { ui.home() }
        case "eject": m.eject(); ui.say("ejected")
        case "tidy": m.audio.tap(); scene.tidy(); ui.say("tidied up")
        default: break
        }
    }

    private func key(_ e: NSEvent) -> Bool {
        if e.modifierFlags.contains(.command) { return false }
        switch e.keyCode {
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

// SPDX-License-Identifier: GPL-3.0-or-later
// The easter eggs, from the prototype (prototypes/device-3d/imp.js and main.js).
//
// The imp: a little pixel guy built from blocks who drops onto the device and walks along its front edge. Every few
// seconds he hops and gets up to something: repaints the device (a new body and light colour), flips the music,
// moves the menu cursor, or just squeals. Grab him and throw him off, or drop him in the bin and he goes poof in a
// puff of smoke. Either way your colours come back. Let go gently and he drops and carries on.
//
// The dancer: now and then a little pixel dancer does a short dance along the bottom of the LCD.
import AppKit
import RealityKit

@MainActor
final class Imp {
    // the mockup's frames: two walking, one flailing (held or flying). # body, o eyes
    static let FRAMES = [
        ["..####..", ".######.", ".#o##o#.", ".######.", "..####..", ".#.##.#.", "#..##..#", "..#..#..", ".##..##."],
        ["..####..", ".######.", ".#o##o#.", ".######.", "..####..", "#..##..#", ".#.##.#.", "...##...", "..#..#.."],
        ["#.####.#", "########", ".#o##o#.", ".######.", "..####..", "...##...", "...##...", "..#..#..", ".#....#."],
    ]
    static let VOX: Float = 0.46, W: Float = 8 * VOX, H: Float = 9 * VOX
    static let G: Float = 130, HOP: Float = 30, WALK: Float = 2.2, THROW: Float = 14  // gravity, a hop, walking speed, a throw
    static let COLOURS = ["#ff5c8a", "#2fd3a0", "#ffb020", "#4da3ff", "#ff7a3d"]
    static let EVERY: [String: ClosedRange<Double>] = ["often": 20...45, "normal": 180...720]

    unowned let s: DeviceScene
    private let root = Entity(), lean = Entity(), body = Entity()
    private var frames: [Entity] = []
    private struct State { var mode = "fall", x: Float = 0, y: Float = 0, z: Float = 0, vx: Float = 0, vy: Float = 0, vz: Float = 0, dir: Float = 1, th: Float = 0, om: Float = 0, frame = 0, ft: Float = 0 }
    private var m: State?
    private var held: (vel: SIMD3<Float>, last: Double, moved: Bool, p: SIMD3<Float>?)?
    private var act = 0.0, spawn = 0.0, colourWas = false
    private var puffs: [(e: ModelEntity, v: SIMD3<Float>, s0: Float, t: Float, life: Float)] = []
    private var smoke: UnlitMaterial?

    init(_ s: DeviceScene) {
        self.s = s
        lean.orientation = simd_quatf(angle: -0.55, axis: [1, 0, 0])  // leaning back a little, so the camera up high sees his face
        root.addChild(lean); lean.addChild(body)
        let cube = MeshResource.generateBox(width: Imp.VOX, height: Imp.VOX, depth: Imp.VOX * 2), rimCube = MeshResource.generateBox(width: Imp.VOX * 1.3, height: Imp.VOX * 1.3, depth: Imp.VOX * 2.3)
        let ink = Rig.pbr("#0a0a0d", rough: 0.55, metal: 0.1), eye = UnlitMaterial(color: .white)
        var rim = UnlitMaterial(color: nsColor("#e9e3ff")); rim.faceCulling = .front  // only its far side: a light edge round him
        for rows in Imp.FRAMES {
            let f = Entity()
            for (y, row) in rows.enumerated() { for (x, ch) in row.enumerated() where ch != "." {
                let at: SIMD3<Float> = [(Float(x) - 3.5) * Imp.VOX, Float(8 - y) * Imp.VOX + Imp.VOX / 2, 0]
                let v = ModelEntity(mesh: cube, materials: [ch == "o" ? eye : ink]); v.position = at; f.addChild(v)
                let r = ModelEntity(mesh: rimCube, materials: [rim]); r.position = at; f.addChild(r)
            } }
            f.isEnabled = false; body.addChild(f); frames.append(f)
        }
        let hit = Entity(); hit.position.y = Imp.H / 2
        Rig.hittable(hit, "imp:", w: Imp.W + 0.8, h: Imp.H + 0.8, d: 1.6); body.addChild(hit)
        root.isEnabled = false
        s.dev.addChild(root)
        if let t = Rig.texture(Imp.smokeImage()) { var mat = UnlitMaterial(); mat.color = .init(tint: .white, texture: .init(t)); mat.blending = .transparent(opacity: 0.6); smoke = mat }
        later(); laterDance()
    }

    private var eggs: String { s.model?.options.eggs ?? "off" }
    private func later() { spawn = Imp.EVERY[eggs].map { CACurrentMediaTime() + .random(in: $0) } ?? .infinity }
    func summon() { if m == nil { arrive() } }
    private var FRONT: Float { Layout.DD / 2 - 1.7 }
    private var EDGE: Float { Layout.DW / 2 - 2.4 }
    private func arrive() {
        m = State(mode: "fall", x: .random(in: -EDGE...EDGE), y: Layout.TOP + 26, z: FRONT, dir: Bool.random() ? -1 : 1)
        root.isEnabled = true; act = CACurrentMediaTime() + .random(in: 2.2...3.8)
    }
    /// What's under him: the device's top, the tray's top, the desk (full screen), or nothing (a window has no desk).
    private func floor(_ x: Float, _ z: Float) -> Float {
        if abs(x) < Layout.DW / 2 && abs(z) < Layout.DD / 2 { return Layout.TOP }
        let T = Layout.tray
        if !s.full && abs(x - T.x) < T.w / 2 && abs(z - T.z) < T.d / 2 { return Layout.TOP - 0.25 }
        return s.full ? 0 : -200
    }
    private func leave() {
        m = nil; held = nil; root.isEnabled = false
        if colourWas { colourWas = false; s.model?.impColours(nil) }
        later()
    }
    private func mischief(_ force: Int? = nil) {  // the mockup's four tricks, one per hop
        guard let mdl = s.model else { return }
        let pick = force ?? Int.random(in: 0..<4)
        if pick == 0 { mdl.toggleMusic() }
        if pick == 1 { colourWas = true; mdl.impColours(Imp.COLOURS.randomElement()!) }
        if pick == 2, let ui = s.ui, ui.view == .home { ui.cursor = Int.random(in: 0..<Screen.menu.count) }
        if pick == 3 { mdl.audio.squeak() } else { mdl.audio.thud(0.18) }
        m?.mode = "fall"; m?.vy = Imp.HOP
    }

    func tick(_ dt: Float) {
        let now = CACurrentMediaTime()
        tickPuffs(dt)
        tickDance(now)
        guard var st = m else {
            if now > spawn { if s.big == nil { arrive() } else { spawn = now + 5 } }
            return
        }
        if s.big != nil && held == nil { leave(); return }  // a big view opening scares him off
        if let h = held {
            st.frame = 2
            let target = max(-70, min(70, h.vel.x * 2.2))
            st.om += (150 * (target - st.th) - 9 * st.om) * dt; st.th += st.om * dt  // he dangles and swings
        } else if st.mode == "walk" {
            st.x += st.dir * Imp.WALK * dt; if st.x < -EDGE { st.dir = 1 }; if st.x > EDGE { st.dir = -1 }
            st.th += (0 - st.th) * min(1, dt * 6)
            st.ft += dt; st.frame = Int(st.ft * 4) % 2
            if now > act { act = now + .random(in: 2.2...3.8); m = st; mischief(); st = m ?? st }
        } else if st.mode == "fall" {
            st.vy -= Imp.G * dt; st.y += st.vy * dt; st.x += st.vx * dt; st.z += st.vz * dt
            st.vx *= pow(0.3, dt); st.vz *= pow(0.3, dt); st.th *= pow(0.05, dt)
            if st.vy > 2 { st.frame = 2 }
            let fy = floor(st.x, st.z)
            if st.vy < 0 && st.y <= fy { st.y = fy; st.vy = 0; st.vx = 0; st.vz = 0; st.mode = "walk"; if fy == Layout.TOP { st.z = max(-Layout.DD / 2 + 1.5, min(Layout.DD / 2 - 1.5, st.z)) } }
            if st.y < -40 { leave(); return }
        } else if st.mode == "fly" {
            st.vy -= Imp.G * 0.5 * dt; st.x += st.vx * dt; st.y += st.vy * dt; st.z += st.vz * dt; st.th += st.om * dt; st.frame = 2
            if hypot(st.x, st.z) > 90 || st.y > 70 || st.y < -40 { leave(); return }
        }
        m = st
        root.position = [st.x, st.y, st.z]
        if held == nil && st.mode != "walk", inBin() { poof(); return }
        body.orientation = simd_quatf(angle: -st.th * .pi / 180, axis: [0, 0, 1])
        body.scale = [st.mode == "walk" && st.dir < 0 && held == nil ? -1 : 1, 1, 1]
        for (i, f) in frames.enumerated() { f.isEnabled = i == st.frame }
    }

    /// In the bin: the cup in its holder, or the bin on the desk.
    private func inBin() -> Bool {
        let w = root.position(relativeTo: s.root) + [0, Imp.H / 2, 0]
        let b = s.binMouth()
        return hypot(w.x - b.pos.x, w.z - b.pos.z) < b.r + 0.6 && w.y < b.pos.y + 2 && w.y > b.pos.y - 8
    }
    private func poof() {
        guard let mdl = s.model else { return }
        let at = root.position(relativeTo: s.root) + [0, Imp.H / 2, 0]
        mdl.audio.eek()
        Task { @MainActor in try? await Task.sleep(for: .milliseconds(260)); mdl.audio.poof() }  // the squeal first, then the pop
        if let smoke {
            for _ in 0..<22 {
                let e = ModelEntity(mesh: .generatePlane(width: 1, height: 1), materials: [smoke])
                e.components.set(BillboardComponent())
                let a = Float.random(in: 0..<(2 * .pi)), out = Float.random(in: 2...7)
                e.position = at + [cos(a) * 0.4, .random(in: 0...1.2), sin(a) * 0.4]
                e.components.set(OpacityComponent(opacity: 0))
                s.root.addChild(e)
                puffs.append((e, [cos(a) * out, .random(in: 3...9), sin(a) * out], .random(in: 1...2.2), 0, .random(in: 0.9...1.7)))
            }
        }
        leave()
    }
    private func tickPuffs(_ dt: Float) {
        puffs = puffs.compactMap { p in
            var p = p; p.t += dt
            let k = p.t / p.life
            if k >= 1 { p.e.removeFromParent(); return nil }
            p.v *= pow(0.15, dt); p.v.y += 1.5 * dt; p.e.position += p.v * dt
            p.e.scale = .init(repeating: p.s0 * (1 + 3.5 * sqrt(k)))
            p.e.components.set(OpacityComponent(opacity: k < 0.12 ? k / 0.12 : 1 - (k - 0.12) / 0.88))
            return p
        }
    }

    // grabbing him: the pointer moves on a level plane, like the tapes; a quick fling throws him
    func grab(_ o: SIMD3<Float>, _ d: SIMD3<Float>, _ hit: String?) -> Bool {
        guard let st = m, st.mode != "fly", hit == "imp:" else { return false }
        held = (.zero, CACurrentMediaTime(), false, nil)
        s.model?.audio.squeak(); return true
    }
    func drag(_ point: SIMD3<Float>?) {  // point: on the lift plane, in the room's space
        guard var h = held, let point, var st = m else { return }
        let p = s.dev.convert(position: point, from: s.root), now = CACurrentMediaTime(), dt = Float(max(0.001, now - h.last))
        if let q = h.p { h.vel += ((p - q) / dt - h.vel) * 0.5 }
        h.p = p; h.last = now; h.moved = true; held = h
        st.x = p.x; st.y = p.y - Imp.H * 0.8; st.z = p.z; st.mode = "fall"; st.vy = 0; m = st  // hanging from your fingers by his head
    }
    func release() {
        guard let h = held, var st = m else { held = nil; return }
        held = nil
        let v = h.vel, speed = hypot(v.x, v.z)
        if inBin() { m = st; poof(); return }
        if h.moved && speed > Imp.THROW {  // thrown: he spins off and is gone
            let k = max(1.6, 40 / speed)
            st.mode = "fly"; st.vx = v.x * k; st.vz = v.z * k; st.vy = max(28, v.y + 22); st.om = v.x > 0 ? 720 : -720
            s.model?.audio.squeak()
        } else {
            st.mode = "fall"; st.vx = v.x * 0.3; st.vz = v.z * 0.3; st.vy = h.moved ? 0 : Imp.HOP * 0.7
            if !h.moved { s.model?.audio.squeak() }
        }
        m = st
    }

    static func smokeImage() -> CGImage {
        let p = Paint(128, 128)
        let g = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB), colors: [NSColor(srgbRed: 0.86, green: 0.84, blue: 0.92, alpha: 0.9).cgColor, NSColor(srgbRed: 0.8, green: 0.78, blue: 0.86, alpha: 0.35).cgColor, NSColor(white: 1, alpha: 0).cgColor] as CFArray, locations: [0, 0.45, 1])!
        p.ctx.drawRadialGradient(g, startCenter: CGPoint(x: 64, y: 64), startRadius: 0, endCenter: CGPoint(x: 64, y: 64), endRadius: 64, options: [])
        return p.image
    }

    // ---------------------------------------------------------------- the dancer
    static let DANCE = [
        ["...###...", "...###...", "....#....", "..#####..", ".#.###.#.", ".#.###.#.", "...###...", "...#.#...", "...#.#...", "..##.##.."],
        [".#.###.#.", ".#.###.#.", "..#.#.#..", "...###...", "...###...", "...###...", "...###...", "...#.#...", "..#...#..", ".##...##."],
        ["..###....", "..###....", "#..#.....", ".#####...", "...###.#.", "...###..#", "...###...", "...#.#...", "..#..#...", ".##..##.."],
        ["....###..", "....###..", "#....#...", ".#.#####.", "...###...", "...###...", "...###...", "...#.#...", "...#..#..", "..##..##."],
        [".........", ".........", "...###...", "...###...", ".#..#..#.", "..#####..", "...###...", "..##.##..", ".#.....#.", "##.....##"],
        ["#..###..#", ".#.###.#.", "..#.#.#..", "...###...", "...###...", "...###...", "..#...#..", ".#.....#.", ".........", "........."],
    ]
    static let SEQ: [(Int, Int)] = [(0, 0), (1, 0), (0, 0), (1, 0), (2, 0), (3, 0), (2, 0), (3, 0), (4, 1), (5, -3), (4, 1), (5, -3), (1, 0), (0, 0)]
    private var dance: (start: Double, x: CGFloat)?, nextDance = 0.0
    /// The pose and place to draw on the LCD, while he's dancing.
    var dancer: (pose: [String], x: CGFloat, lift: Int)? {
        guard let d = dance else { return nil }
        let i = max(0, min(Imp.SEQ.count - 1, Int((CACurrentMediaTime() - d.start) / 0.25)))
        return (Imp.DANCE[Imp.SEQ[i].0], d.x, Imp.SEQ[i].1)
    }
    private func laterDance() {
        let r: ClosedRange<Double>? = ["often": 8.0...25.0, "normal": 40.0...240.0][eggs]
        nextDance = r.map { CACurrentMediaTime() + .random(in: $0) } ?? .infinity
    }
    private func tickDance(_ now: Double) {
        if let d = dance, now - d.start >= Double(Imp.SEQ.count) * 0.25 { dance = nil; laterDance() }
        if dance == nil, now > nextDance {
            if s.big == nil && s.ui?.view == .home && s.ui?.art == false { dance = (now, .random(in: 40...660)) } else { nextDance = now + 4 }
        }
        if eggs == "off" { dance = nil; nextDance = .infinity; if m == nil { spawn = .infinity } } else if nextDance == .infinity && dance == nil { laterDance() } else if spawn == .infinity && m == nil { later() }
    }
    func danceNow() { dance = (CACurrentMediaTime(), 300) }
}

extension DeviceScene {
    func summonImp() { impRef?.summon() }
}

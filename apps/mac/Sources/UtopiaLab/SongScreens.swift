// SPDX-License-Identifier: GPL-3.0-or-later
// The screens about the slotted song. Plain for now: each will become 3D hardware the device morphs into.
import AppKit
import SwiftUI

let NOTE_NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
func noteName(_ p: Int) -> String { NOTE_NAMES[((p % 12) + 12) % 12] + String(p / 12 - 1) }
let PARTS = [("808", "808"), ("chords", "CHORDS"), ("melody", "MELODY")]
/// Which stem a part lives in.
func stemOf(_ part: String) -> String { part == "808" ? "bass" : "other" }

// ---------------------------------------------------------------- OVERVIEW
struct OverviewView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Head(title: "OVERVIEW", sub: "the whole song at a glance")
                HStack(spacing: 22) {
                    Fact("BPM", d.bpm.map { String(Int($0.rounded())) }); Fact("KEY", d.key); Fact("CAMELOT", d.camelot)
                    Fact("RELATIVE", d.relative); Fact("LENGTH", d.length.map(clock)); Fact("LUFS", d.lufs.map { String(format: "%.1f", $0) }); Fact("GENRE", d.genre)
                }
                GroupBox("SECTIONS · press one to play from there") {
                    let total = max(1, d.sections.map { $0.bars.last ?? 0 }.max() ?? 1)
                    GeometryReader { g in
                        HStack(spacing: 3) {
                            ForEach(Array(d.sections.enumerated()), id: \.offset) { _, s in
                                let bars = (s.bars.last ?? 1) - (s.bars.first ?? 1) + 1
                                Button { m.audio.play(from: d.time(ofBar: s.bars.first ?? 1)); m.updateMusic() } label: {
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text(s.name.uppercased()).font(.system(.caption, design: .monospaced)).lineLimit(1)
                                        Text("bars \(s.bars.first ?? 0)–\(s.bars.last ?? 0)").font(.caption2).foregroundStyle(.secondary)
                                        ForEach(["drums", "808", "synths", "vocals"], id: \.self) { p in
                                            HStack(spacing: 4) { Circle().fill(s.parts.contains(p) ? m.accent : .gray.opacity(0.25)).frame(width: 7, height: 7); Text(p).font(.caption2) }
                                        }
                                    }
                                    .padding(6).frame(width: max(50, g.size.width * CGFloat(bars) / CGFloat(total) - 3), alignment: .leading)
                                    .background(RoundedRectangle(cornerRadius: 5).fill(.white.opacity(0.06)))
                                }.buttonStyle(.plain)
                            }
                        }
                    }.frame(height: 110).padding(4)
                }
                GroupBox("CHORDS · press one to hear it") {
                    HStack {
                        ForEach(Array(d.progression.enumerated()), id: \.offset) { _, c in
                            Button { m.audio.strike(chordPitches(c)) } label: {
                                VStack { Text(c.name).font(.title2); Text(c.roman).font(.caption).foregroundStyle(.secondary) }.frame(width: 80, height: 54)
                            }
                        }
                        if d.progression.isEmpty { Text("no chord progression in this song").foregroundStyle(.secondary) }
                    }.padding(4)
                }
            }.padding(20)
        }
    }

    /// A chord's own notes from the song (chords.mid where it starts), or a plain triad from its name.
    func chordPitches(_ c: ChordName) -> [Int] {
        if let bar = c.bar, let notes = d.parts["chords"]?.notes {
            let t = d.time(ofBar: bar), here = notes.filter { $0.start <= t + 0.15 && $0.end > t + 0.05 }.map(\.pitch)
            if here.count >= 2 { return Array(Set(here)).sorted() }
        }
        let root = NOTE_NAMES.firstIndex(of: String(c.name.prefix(c.name.dropFirst().first.map { "♯♭#b".contains($0) } == true ? 2 : 1))) ?? 0
        let minor = c.name.contains("m") && !c.name.contains("maj")
        return [48 + root, 48 + root + (minor ? 3 : 4), 48 + root + 7]
    }
}

struct Fact: View {
    @Environment(AppModel.self) private var m
    let name: String; let value: String?
    init(_ n: String, _ v: String?) { name = n; value = v }
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(name).font(.system(size: 10, weight: .semibold)).foregroundStyle(.secondary)
            Text(value ?? "--").font(.system(.title3, design: .monospaced)).foregroundStyle(m.accent)
        }
    }
}

// ---------------------------------------------------------------- NOTES: a piano roll that follows the song
struct NotesView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    @State private var part = "808"
    @State private var startBar = 1
    @State private var solo = false
    var body: some View {
        let p = d.parts[part]
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Head(title: "NOTES", sub: "\(p?.notes.count ?? 0) notes · \(PARTS.first { $0.0 == part }?.1 ?? part)")
                Spacer()
                Picker("", selection: $part) { ForEach(PARTS.filter { d.parts[$0.0] != nil }, id: \.0) { Text($0.1).tag($0.0) } }.pickerStyle(.segmented).frame(width: 260)
            }
            HStack {
                Button { play() } label: { Label(m.audio.playing ? "Stop" : "Play from bar \(startBar)", systemImage: m.audio.playing ? "stop.fill" : "play.fill") }
                Button("Just the notes") { notesOnly() }.disabled(p == nil)
                Toggle("SOLO", isOn: $solo).toggleStyle(.button).help("hear only this part's stem")
                Picker("speed", selection: Binding(get: { m.audio.speed }, set: { m.audio.speed = $0 })) { Text("½×").tag(Float(0.5)); Text("¾×").tag(Float(0.75)); Text("1×").tag(Float(1)) }
                    .pickerStyle(.segmented).frame(width: 150)
                Spacer()
                Stepper("bar \(startBar)", value: $startBar, in: 1...max(1, d.bar(at: d.length ?? 60)))
                Button("Export MIDI…") { export() }.disabled(p == nil)
            }
            if let p {
                Roll(d: d, notes: p.notes, startBar: $startBar, stem: solo ? stemOf(part) : nil)
                    .frame(maxWidth: .infinity, minHeight: 260)
                    .background(Color(white: 0.06)).clipShape(RoundedRectangle(cornerRadius: 6))
                if !p.tips.isEmpty {
                    GroupBox("HOW TO PLAY IT") { VStack(alignment: .leading, spacing: 4) { ForEach(p.tips, id: \.self) { Text("· " + $0).font(.callout) } }.frame(maxWidth: .infinity, alignment: .leading).padding(4) }
                }
            } else { Text("This song has no \(part) notes.").foregroundStyle(.secondary) }
        }
        .padding(20)
        .onChange(of: solo) { if m.audio.playing && m.audio.notesPart == nil { play(); play() } }
    }

    func play() {
        if m.audio.playing { m.audio.stop() } else { m.audio.play(from: d.time(ofBar: startBar), only: solo ? [stemOf(part)] : nil) }
        m.updateMusic()
    }
    func notesOnly() {
        guard let p = d.parts[part] else { return }
        m.audio.playNotes(midi: URL(fileURLWithPath: d.folder).appendingPathComponent(p.midi), part: part, from: d.time(ofBar: startBar), barOne: d.midiAt ?? d.barOne)
        m.updateMusic()
    }
    func export() {
        guard let p = d.parts[part] else { return }
        let s = NSSavePanel(); s.nameFieldStringValue = "\(d.title) \(part).mid"
        if s.runModal() == .OK, let u = s.url {
            try? FileManager.default.removeItem(at: u)
            do { try FileManager.default.copyItem(at: URL(fileURLWithPath: d.folder).appendingPathComponent(p.midi), to: u) } catch { m.message = error.localizedDescription }
        }
    }
}

/// Eight bars of notes, the playhead running through them; it turns the page as the song plays. Click to move.
struct Roll: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    let notes: [Note]
    @Binding var startBar: Int
    let stem: String?
    let bars = 8
    var body: some View {
        GeometryReader { geo in
        TimelineView(.animation(minimumInterval: 1 / 30, paused: !m.audio.playing)) { _ in
            let now = m.audio.notesPart != nil ? d.barOne + m.audio.notesPosition : m.audio.position
            let playingBar = d.bar(at: now)
            let first = m.audio.playing ? max(1, startBar + ((playingBar - startBar) / bars) * bars) : startBar
            Canvas { g, size in
                let t0 = d.time(ofBar: first), span = d.barLength * Double(bars)
                let lo = (notes.map(\.pitch).min() ?? 36) - 2, hi = (notes.map(\.pitch).max() ?? 60) + 2
                let rows = CGFloat(max(1, hi - lo + 1)), rh = size.height / rows
                let x = { (t: Double) in CGFloat((t - t0) / span) * size.width }
                for r in 0..<Int(rows) where [1, 3, 6, 8, 10].contains((lo + r) % 12) {  // dark rows for the black keys
                    g.fill(Path(CGRect(x: 0, y: size.height - CGFloat(r + 1) * rh, width: size.width, height: rh)), with: .color(.white.opacity(0.025)))
                }
                for b in 0...bars * d.beatsPerBar {
                    let bx = x(t0 + Double(b) * d.barLength / Double(d.beatsPerBar))
                    g.fill(Path(CGRect(x: bx, y: 0, width: b % d.beatsPerBar == 0 ? 1.5 : 0.5, height: size.height)), with: .color(.white.opacity(b % d.beatsPerBar == 0 ? 0.18 : 0.07)))
                    if b % d.beatsPerBar == 0 && b < bars * d.beatsPerBar {
                        g.draw(Text("\(first + b / d.beatsPerBar)").font(.caption2).foregroundStyle(.secondary), at: CGPoint(x: bx + 12, y: 8))
                    }
                }
                for n in notes where n.end > t0 && n.start < t0 + span {
                    let y = size.height - CGFloat(n.pitch - lo + 1) * rh
                    let rect = CGRect(x: x(n.start), y: y + 1, width: max(3, x(n.end) - x(n.start) - 1), height: max(3, rh - 2))
                    let on = m.audio.playing && n.start <= now && n.end > now
                    g.fill(Path(roundedRect: rect, cornerRadius: 3), with: .color(on ? .white : m.accent))
                    if rect.width > 26 && rh > 9 { g.draw(Text(noteName(n.pitch)).font(.system(size: min(11, rh - 2))).foregroundStyle(.black), at: CGPoint(x: rect.minX + 4, y: rect.midY), anchor: .leading) }
                    if let s = n.slide {  // a slide: a line to where it ends up
                        let y2 = size.height - CGFloat(s - lo + 1) * rh + rh / 2
                        var p = Path(); p.move(to: CGPoint(x: rect.maxX, y: rect.midY)); p.addLine(to: CGPoint(x: rect.maxX + 6, y: y2))
                        g.stroke(p, with: .color(m.accent), lineWidth: 1.5)
                    }
                }
                if m.audio.playing, now >= t0, now <= t0 + span {
                    g.fill(Path(CGRect(x: x(now) - 1, y: 0, width: 2, height: size.height)), with: .color(.white))
                }
            }
            .contentShape(Rectangle())
            .gesture(SpatialTapGesture().onEnded { v in  // click: play from there (the bar it's in, when stopped)
                let t = d.time(ofBar: first) + d.barLength * Double(bars) * Double(v.location.x / max(1, geo.size.width))
                if m.audio.playing && m.audio.notesPart == nil { m.audio.play(from: t, only: stem.map { [$0] }) } else { startBar = max(1, d.bar(at: t)) }
            })
        }
        }
    }
}

// ---------------------------------------------------------------- STEMS: a mixer
struct StemsView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Head(title: "STEMS", sub: "every stem on its own fader, all in sync")
            HStack(alignment: .top, spacing: 18) {
                ForEach(Audio.stemOrder.filter { d.stems[$0] != nil }, id: \.self) { s in
                    VStack(spacing: 10) {
                        Text(Audio.stemNames[s] ?? s).font(.system(.caption, design: .monospaced))
                        Fader(value: Binding(get: { Double(m.audio.volume[s] ?? 0.8) }, set: { m.audio.volume[s] = Float($0) }))
                            .frame(width: 44, height: 200)
                        Text("\(Int((m.audio.volume[s] ?? 0.8) * 100))").font(.caption).monospacedDigit()
                        HStack(spacing: 4) {
                            Toggle("M", isOn: Binding(get: { m.audio.muted.contains(s) }, set: { if $0 { m.audio.muted.insert(s) } else { m.audio.muted.remove(s) } })).toggleStyle(.button)
                            Toggle("S", isOn: Binding(get: { m.audio.soloed.contains(s) }, set: { if $0 { m.audio.soloed.insert(s) } else { m.audio.soloed.remove(s) } })).toggleStyle(.button)
                        }
                    }
                    .padding(12).background(RoundedRectangle(cornerRadius: 8).fill(.white.opacity(0.05)))
                }
            }
            Transport(d: d)
            HStack {
                Button("Export the mix…") {
                    let s = NSSavePanel(); s.nameFieldStringValue = "\(d.title) (my mix).wav"
                    if s.runModal() == .OK, let u = s.url { do { try m.audio.exportMix(to: u); m.reveal(u) } catch { m.message = error.localizedDescription } }
                }
                Button("Show the stems in Finder") { m.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent("stems")) }
                Button("Reset") { m.audio.muted = []; m.audio.soloed = []; for s in d.stems.keys { m.audio.volume[s] = 0.8 } }
            }
        }.padding(20)
    }
}

/// A vertical fader: drag the cap up and down.
struct Fader: View {
    @Environment(AppModel.self) private var m
    @Binding var value: Double
    var body: some View {
        GeometryReader { g in
            let h = g.size.height - 20, y = (1 - value) * h
            ZStack(alignment: .top) {
                RoundedRectangle(cornerRadius: 3).fill(.black.opacity(0.5)).frame(width: 6).frame(maxHeight: .infinity).padding(.vertical, 10)
                RoundedRectangle(cornerRadius: 3).fill(m.accent).frame(width: 6, height: max(0, h - y)).offset(y: 10 + y)
                RoundedRectangle(cornerRadius: 4).fill(Color(white: 0.85)).frame(width: 40, height: 20).overlay(Rectangle().fill(.black.opacity(0.6)).frame(height: 2)).offset(y: y)
            }
            .frame(maxWidth: .infinity)
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 0).onChanged { v in value = min(1, max(0, 1 - (v.location.y - 10) / h)) })
        }
    }
}

/// Play / stop and where you are, with a slider to move.
struct Transport: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    @State private var drag: Double?
    var body: some View {
        TimelineView(.periodic(from: .now, by: 0.1)) { _ in
            let pos = drag ?? m.audio.position, len = max(1, m.audio.length)
            HStack {
                Button { m.togglePlay() } label: { Image(systemName: m.audio.playing ? "stop.fill" : "play.fill") }.keyboardShortcut(.space, modifiers: [])
                Text("\(clock(pos)) · bar \(d.bar(at: pos))").monospacedDigit().frame(width: 110, alignment: .leading)
                Slider(value: Binding(get: { pos }, set: { drag = $0 }), in: 0...len) { editing in
                    if !editing, let t = drag { m.audio.play(from: t); drag = nil; m.updateMusic() }
                }
                Text(clock(len)).monospacedDigit()
            }
        }
    }
}

// ---------------------------------------------------------------- MIX
struct MixView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    let bands = ["sub", "bass", "low mids", "mids", "upper mids", "highs"]
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Head(title: "MIX", sub: "how loud, how wide, where the bass sits")
                HStack(spacing: 26) {
                    Fact("LUFS", d.mix["lufs"]?.text); Fact("TRUE PEAK dB", d.mix["true_peak_db"]?.text)
                    Fact("RANGE LU", d.mix["loudness_range_lu"]?.text); Fact("PEAK TO LOUD dB", d.mix["peak_to_loudness_db"]?.text)
                }
                HStack(alignment: .top, spacing: 20) {
                    Bars(title: "WHERE THE ENERGY IS", values: bands.map { ($0, d.mix["balance"]?[$0]?.num ?? 0) })
                    Bars(title: "HOW WIDE", values: bands.map { ($0, d.mix["width"]?[$0]?.num ?? 0) })
                }
                GroupBox("WHAT IT MEANS") {
                    VStack(alignment: .leading, spacing: 6) { ForEach(d.mix["notes"]?.arr.compactMap(\.str) ?? [], id: \.self) { Text("· " + $0) } }
                        .frame(maxWidth: .infinity, alignment: .leading).padding(4)
                }
            }.padding(20)
        }
    }
}

struct Bars: View {
    @Environment(AppModel.self) private var m
    let title: String; let values: [(String, Double)]
    var body: some View {
        GroupBox(title) {
            let top = max(0.0001, values.map(\.1).max() ?? 1)
            VStack(alignment: .leading, spacing: 6) {
                ForEach(values, id: \.0) { name, v in
                    HStack {
                        Text(name).font(.caption).frame(width: 74, alignment: .leading)
                        GeometryReader { g in RoundedRectangle(cornerRadius: 3).fill(m.accent).frame(width: max(2, g.size.width * v / top)) }.frame(height: 10)
                        Text(String(format: "%.0f%%", v * 100)).font(.caption).monospacedDigit().frame(width: 40, alignment: .trailing)
                    }
                }
            }.padding(4)
        }
    }
}

// ---------------------------------------------------------------- SOUNDS
struct SoundsView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Head(title: "SOUNDS", sub: "the 808 and synths, knob by knob")
                ForEach(["808", "synths"], id: \.self) { which in
                    if let s = d.sounds[which] {
                        GroupBox(which.uppercased()) {
                            VStack(alignment: .leading, spacing: 8) {
                                LazyVGrid(columns: [GridItem(.adaptive(minimum: 170), alignment: .leading)], alignment: .leading, spacing: 8) {
                                    ForEach(s.obj.filter { $0.key != "notes" }.sorted { $0.key < $1.key }, id: \.key) { k, v in
                                        VStack(alignment: .leading) { Text(k.replacingOccurrences(of: "_", with: " ")).font(.caption).foregroundStyle(.secondary); Text(knob(v)).font(.system(.body, design: .monospaced)) }
                                    }
                                }
                                ForEach(s["notes"]?.arr.compactMap(\.str) ?? [], id: \.self) { Text("· " + $0).font(.callout) }
                                if let first = d.hits[which]?.first?.arr, first.count >= 2, let t = first[0].num, let l = first[1].num {
                                    Button("AUDITION: hear a clean hit") { m.audio.audition(which == "808" ? "bass" : "other", at: t, length: l) }
                                }
                            }.frame(maxWidth: .infinity, alignment: .leading).padding(4)
                        }
                    }
                }
                GroupBox("VITAL PRESETS") {
                    VStack(alignment: .leading) {
                        ForEach(d.presets.sorted { $0.key < $1.key }, id: \.key) { k, file in
                            HStack { Text(k); Spacer(); Text(file).font(.caption).foregroundStyle(.secondary)
                                Button("Show") { m.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent("Vital").appendingPathComponent(file)) } }
                        }
                        if d.presets.isEmpty { Text("no presets for this song").foregroundStyle(.secondary) }
                    }.padding(4)
                }
            }.padding(20)
        }
    }
    func knob(_ v: J) -> String {
        if case .obj(let o) = v { return o.sorted { $0.key < $1.key }.map { "\($0.key) \($0.value.text)" }.joined(separator: " · ") }
        return v.text
    }
}

// ---------------------------------------------------------------- RECIPE: step by step, ticking each off
struct RecipeView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    @State private var at = 0
    @State private var done: Set<Int> = []
    var body: some View {
        let steps = d.steps
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Head(title: "RECIPE", sub: "\(done.count) of \(steps.filter { !$0.ref }.count) steps done")
                Spacer()
                ProgressView(value: Double(done.count), total: Double(max(1, steps.filter { !$0.ref }.count))).frame(width: 160)
            }
            if steps.isEmpty { Text("This song has no recipe yet. Analyze it again to make one.").foregroundStyle(.secondary) } else {
                HSplitView {
                    List(Array(steps.enumerated()), id: \.offset, selection: Binding(get: { at }, set: { at = $0 ?? 0 })) { i, s in
                        HStack {
                            Image(systemName: s.ref ? "book" : done.contains(i) ? "checkmark.circle.fill" : "circle").foregroundStyle(done.contains(i) ? m.accent : .secondary)
                            Text(s.title)
                        }.tag(i)
                    }.frame(minWidth: 220, maxWidth: 280)
                    VStack(alignment: .leading, spacing: 10) {
                        ScrollView { Text(steps[min(at, steps.count - 1)].body).textSelection(.enabled).frame(maxWidth: 680, alignment: .leading).padding(16) }
                        HStack {
                            Button("◀") { at = max(0, at - 1) }.keyboardShortcut(.leftArrow, modifiers: [])
                            Button("▶") { at = min(steps.count - 1, at + 1) }.keyboardShortcut(.rightArrow, modifiers: [])
                            Spacer()
                            if !steps[min(at, steps.count - 1)].ref {
                                Button(done.contains(at) ? "UNDO" : "DONE") {
                                    let on = !done.contains(at); m.setTick(d.title, at, on); done = m.ticks(d.title); m.audio.tap()
                                    if on, let next = (steps.indices.filter { !steps[$0].ref && !done.contains($0) }.first { $0 > at } ?? steps.indices.first { !steps[$0].ref && !done.contains($0) }) { at = next }
                                }.keyboardShortcut(.return, modifiers: [])
                            }
                        }.padding(.horizontal, 16).padding(.bottom, 10)
                    }
                }
            }
        }
        .padding(20)
        .onAppear { done = m.ticks(d.title); at = steps.indices.first { !steps[$0].ref && !done.contains($0) } ?? 0 }
    }
}

// ---------------------------------------------------------------- LEARN: a lesson per part
struct LearnView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    @State private var part = "808"
    @State private var reading: Step?
    var body: some View {
        let lessons = PARTS.filter { d.parts[$0.0] != nil }
        HSplitView {
            List(lessons, id: \.0, selection: Binding(get: { part }, set: { part = $0 ?? "808"; reading = nil; m.audio.stop() })) { p in
                VStack(alignment: .leading) { Text("the " + p.1.lowercased()); Text("\(d.parts[p.0]?.notes.count ?? 0) notes").font(.caption).foregroundStyle(.secondary) }.tag(p.0)
            }.frame(minWidth: 180, maxWidth: 240)
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Head(title: "LEARN · THE \(part == "808" ? "808" : part.uppercased())", sub: "hear it in the song, on its own, then as just the notes. Where they differ is where to listen harder.")
                    let first = d.parts[part]?.notes.first?.start ?? 0
                    HStack {
                        Button("in the song") { m.audio.play(from: max(0, first - 0.3)); m.updateMusic() }
                        Button(part == "808" ? "on its own" : "synths alone") { m.audio.play(from: max(0, first - 0.3), only: [stemOf(part)]); m.updateMusic() }
                        Button("just the notes") { if let p = d.parts[part] { m.audio.playNotes(midi: URL(fileURLWithPath: d.folder).appendingPathComponent(p.midi), part: part, from: first, barOne: d.midiAt ?? d.barOne); m.updateMusic() } }
                        Button("stop") { m.audio.stop(); m.updateMusic() }
                        Button("how to make it") { reading = d.steps.first { $0.title.lowercased().contains(part == "808" ? "808" : "chord") } }
                    }
                    ForEach(d.parts[part]?.tips ?? [], id: \.self) { Text("· " + $0) }
                    if let r = reading { GroupBox(r.title) { Text(r.body).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading).padding(4) } }
                }.padding(20).frame(maxWidth: 760, alignment: .leading)
            }
        }
    }
}

// ---------------------------------------------------------------- SAMPLE
struct SampleView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    @State private var source = "808"
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Head(title: "SAMPLE", sub: "cut a hit into a Vital sampler preset that plays it across the keyboard, in tune")
                Picker("from", selection: $source) { ForEach(["808", "synths", "drums", "vocals", "guitar", "piano", "full"], id: \.self) { Text($0).tag($0) } }
                    .pickerStyle(.segmented).frame(width: 520)
                Button("Open the sampler") { m.sample(from: source) }.disabled(m.run?.running == true)
                Text("It opens the engine's floating sampler: the song scrolls under a window, you pick the moment by ear, and KEEP saves the preset to this song's Vital folder.")
                    .foregroundStyle(.secondary).frame(maxWidth: 620, alignment: .leading)
                if let hits = d.hits[source], !hits.isEmpty {
                    GroupBox("CLEAN HITS IT SUGGESTS") {
                        VStack(alignment: .leading, spacing: 4) {
                            ForEach(Array(hits.enumerated()), id: \.offset) { i, h in
                                let a = h.arr
                                if a.count >= 3, let t = a[0].num, let l = a[1].num {
                                    HStack {
                                        Button { m.audio.audition(stemOf(source == "808" ? "808" : "chords"), at: t, length: l) } label: { Image(systemName: "play.fill") }
                                        Text("\(i + 1). \(clock(t)).\(Int((t * 10).truncatingRemainder(dividingBy: 10))) · \(String(format: "%.2f", l)) s · \(a[2].text)").monospacedDigit()
                                    }
                                }
                            }
                        }.frame(maxWidth: .infinity, alignment: .leading).padding(4)
                    }
                }
            }.padding(20)
        }
    }
}

// ---------------------------------------------------------------- REBUILDS, REAPER, FL, ASK
struct RebuildsView: View {
    @Environment(AppModel.self) private var m
    var body: some View {
        VStack(alignment: .leading) {
            Head(title: "REBUILDS", sub: "your remakes, next to the real thing")
            List(m.songs) { s in
                let rpp = (try? FileManager.default.contentsOfDirectory(at: s.folder, includingPropertiesForKeys: nil))?.first { $0.pathExtension == "RPP" }
                let fl = s.folder.appendingPathComponent("FL Studio")
                let hasFL = FileManager.default.fileExists(atPath: fl.path)
                HStack {
                    Text(s.title).font(.headline)
                    Spacer()
                    if let rpp { Button("Open in REAPER") { NSWorkspace.shared.open(rpp) } }
                    if hasFL { Button("FL Studio folder") { m.reveal(fl) } }
                    if rpp == nil && !hasFL { Text("none yet").foregroundStyle(.secondary) }
                    Button("Build…") { m.slot(s); m.screen = .reaper }
                }
            }
        }.padding(20)
    }
}

struct RebuildCommandView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    let fl: Bool
    var body: some View {
        @Bindable var m = m
        VStack(alignment: .leading, spacing: 12) {
            Head(title: fl ? "FL STUDIO" : "REAPER", sub: fl
                 ? "a folder to drag into FL Studio: the original and stems as WAVs, the 808, chords and melody as MIDI, one MIDI per drum, Vital presets and a step-by-step guide. Everything starts at bar 1."
                 : "a REAPER project: the song's tempo, the original (muted), the stems, a MIDI track per part with Vital on it, and a region for each section, all on the grid.")
            .frame(maxWidth: 700, alignment: .leading)
            Toggle(fl ? "open the folder when done" : "open REAPER when done", isOn: fl ? $m.options.flOpen : $m.options.reaperOpen)
            Button(fl ? "Make the FL Studio folder" : "Build the REAPER project") { fl ? m.buildFL() : m.buildReaper() }
                .controlSize(.large).disabled(m.run?.running == true)
            Text(m.commandLine((fl ? ["fl"] : ["reaper"]) + [d.title] + ((fl ? m.options.flOpen : m.options.reaperOpen) ? ["--open"] : [])))
                .font(.system(.caption, design: .monospaced)).foregroundStyle(m.accent)
            if !fl, let r = d.rebuilds.reaper { Button("Open \(r)") { NSWorkspace.shared.open(URL(fileURLWithPath: d.folder).appendingPathComponent(r)) } }
            if fl, d.rebuilds.fl != nil { Button("Show the FL Studio folder") { m.reveal(URL(fileURLWithPath: d.folder).appendingPathComponent("FL Studio")) } }
        }.padding(20)
    }
}

struct AskView: View {
    @Environment(AppModel.self) private var m
    let d: SongData
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Head(title: "ASK CLAUDE", sub: "write a breakdown of \(d.title) to give to Claude. With the SKILL added, Claude reads it and coaches you through the rebuild.")
            Button("Write the breakdown") { m.askClaude() }.controlSize(.large).disabled(m.run?.running == true)
            Button("Get the skill") { m.open(.skill) }
        }.padding(20)
    }
}

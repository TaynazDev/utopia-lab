// SPDX-License-Identifier: GPL-3.0-or-later
// What the app knows about songs: the library on disk, and one song's full results from the engine.
import Foundation

/// One analysed song in the library: a folder with a report.json.
struct Song: Identifiable, Hashable {
    var id: String { folder.path }
    let title: String
    let folder: URL
    var bpm: Double?
    var key: String?
    var lufs: Double?
    var length: Double?
    var made: Date

    var meta: String {
        [bpm.map { "\(Int($0.rounded())) BPM" }, key, length.map(clock)].compactMap { $0 }.joined(separator: " · ")
    }
    var shortKey: String? { key.map { $0.replacingOccurrences(of: " minor", with: "m").replacingOccurrences(of: " major", with: "") } }

    static func read(_ folder: URL) -> Song? {
        let report = folder.appendingPathComponent("report.json")
        guard let data = try? Data(contentsOf: report),
              let j = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        let tempo = j["tempo"] as? [String: Any], key = j["key"] as? [String: Any], mix = j["mix"] as? [String: Any], src = j["source"] as? [String: Any]
        let made = (try? report.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
        return Song(title: folder.lastPathComponent, folder: folder, bpm: tempo?["bpm"] as? Double, key: key?["name"] as? String,
                    lufs: mix?["lufs"] as? Double, length: src?["duration"] as? Double, made: made)
    }

    /// Every analysed song under these folders (one level down), newest first.
    static func scan(_ roots: [URL]) -> [Song] {
        var seen = Set<String>(), out: [Song] = []
        for root in roots {
            let kids = (try? FileManager.default.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)) ?? []
            for k in kids where !seen.contains(k.path) {
                if let s = read(k) { out.append(s); seen.insert(k.path) }
            }
        }
        return out.sorted { $0.made > $1.made }
    }
}

func clock(_ s: Double) -> String {
    guard s.isFinite else { return "-:--" }
    return "\(Int(s) / 60):" + String(format: "%02d", Int(s) % 60)
}

/// One note: start, end (seconds), MIDI pitch, and the pitch it slides to.
struct Note: Decodable, Hashable {
    let start: Double, end: Double, pitch: Int, slide: Int?
    init(from d: Decoder) throws {
        var c = try d.unkeyedContainer()
        start = try c.decode(Double.self); end = try c.decode(Double.self); pitch = try c.decode(Int.self)
        slide = try c.decodeIfPresent(Int.self)
    }
}

struct Part: Decodable { let notes: [Note]; let tips: [String]; let midi: String }
struct SongSection: Decodable, Hashable { let bars: [Int]; let parts: [String]; let name: String }
struct ChordName: Decodable, Hashable { let bar: Int?; let name: String; let roman: String }
struct ChordSpan: Decodable, Hashable { let start: Double; let end: Double; let name: String }
struct Step: Decodable, Hashable { let title: String; let body: String; let ref: Bool }
struct Rebuilds: Decodable { let reaper: String?; let fl: String? }

/// A loose JSON value, for the report's mix and sound blocks, which grow over time.
enum J: Decodable, Hashable {
    case num(Double), str(String), bool(Bool), arr([J]), obj([String: J]), null
    init(from d: Decoder) throws {
        let c = try d.singleValueContainer()
        if c.decodeNil() { self = .null }
        else if let b = try? c.decode(Bool.self) { self = .bool(b) }
        else if let n = try? c.decode(Double.self) { self = .num(n) }
        else if let s = try? c.decode(String.self) { self = .str(s) }
        else if let a = try? c.decode([J].self) { self = .arr(a) }
        else { self = .obj(try c.decode([String: J].self)) }
    }
    subscript(_ k: String) -> J? { if case .obj(let o) = self { return o[k] }; return nil }
    var num: Double? { if case .num(let n) = self { return n }; return nil }
    var str: String? { if case .str(let s) = self { return s }; return nil }
    var arr: [J] { if case .arr(let a) = self { return a }; return [] }
    var obj: [String: J] { if case .obj(let o) = self { return o }; return [:] }
    var text: String {
        switch self {
        case .num(let n): return n == n.rounded() && abs(n) < 1e6 ? String(Int(n)) : String(format: "%.2f", n)
        case .str(let s): return s
        case .bool(let b): return b ? "yes" : "no"
        case .arr(let a): return a.map(\.text).joined(separator: ", ")
        case .obj: return "…"
        case .null: return "–"
        }
    }
}

/// A song's full results, from `python -m utopialab.appdata song <folder>`.
struct SongData: Decodable {
    let title: String
    let folder: String
    let bpm: Double?
    let barOne: Double
    /// Where the MIDI files' time 0 is, in song seconds: bar 1, or earlier when the song has a pickup.
    let midiAt: Double?
    let beatsPerBar: Int
    let length: Double?
    let source: String?
    let key: String?
    let camelot: String?
    let relative: String?
    let genre: String?
    let lufs: Double?
    let stems: [String: String]
    let parts: [String: Part]
    let drums: [J]
    let sections: [SongSection]
    let progression: [ChordName]
    let chords: [ChordSpan]
    let steps: [Step]
    let rebuilds: Rebuilds
    let midi: [String]
    let mix: J
    let sounds: J
    let presets: [String: String]
    let hits: [String: [J]]

    var barLength: Double { 60.0 / (bpm ?? 120) * Double(beatsPerBar) }
    func time(ofBar bar: Int) -> Double { barOne + Double(bar - 1) * barLength }
    func bar(at t: Double) -> Int { Int(((t - barOne) / barLength).rounded(.down)) + 1 }
}

/// The library's reading matter: the guide, the skill's install steps, your tutorials, the genres.
struct LibraryData: Decodable {
    struct Chapter: Decodable, Hashable { let n: String; let word: String; let title: String; let body: String }
    struct Tutorial: Decodable, Hashable { let name: String; let title: String; let body: String }
    struct Sub: Decodable, Hashable { let tempo: [Int]; let minor: Bool; let tips: [String] }
    let guide: [Chapter]
    let skill: [String]
    let tutorials: [Tutorial]
    let genres: [String: [String: Sub]]
    let styles: [String]
}

/// Songs' results are cached by the report's date, so a song opens at once the second time.
enum Cache {
    static var dir: URL {
        let d = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("utopia.lab", isDirectory: true)
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }

    static func song(_ s: Song) async throws -> SongData {
        let file = dir.appendingPathComponent(s.title + "-" + String(Int(s.made.timeIntervalSince1970)) + "-v2.json")   // v2: MIDI parts placed from the bar their file starts on
        if let d = try? Data(contentsOf: file), let v = try? JSONDecoder().decode(SongData.self, from: d) { return v }
        let data = try await Engine.shared.appdata(["song", s.folder.path])
        let v = try JSONDecoder().decode(SongData.self, from: data)
        try? data.write(to: file)
        return v
    }
}

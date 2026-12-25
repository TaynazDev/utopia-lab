// SPDX-License-Identifier: GPL-3.0-or-later
// Runs the real utopia.lab engine: the `utopia` command, and `python -m utopialab.appdata` for the data
// the app shows. Nothing here draws anything.
import Foundation

struct EngineMissing: LocalizedError {
    var errorDescription: String? { "Can't find the utopia command. Set its path in OPTIONS." }
}

final class Engine: @unchecked Sendable {
    static let shared = Engine()

    /// The `utopia` command: OPTIONS' path, then $UTOPIA_BIN, then the usual places.
    var utopia: URL? {
        let fm = FileManager.default, home = fm.homeDirectoryForCurrentUser.path
        var spots = [UserDefaults.standard.string(forKey: "enginePath"), ProcessInfo.processInfo.environment["UTOPIA_BIN"]].compactMap { $0 }
        spots += ["\(home)/Projects/utopia-lab/.venv/bin/utopia", "\(home)/utopia-lab/.venv/bin/utopia", "\(home)/.local/bin/utopia",
                  "/opt/homebrew/bin/utopia", "/usr/local/bin/utopia"]
        return spots.map { URL(fileURLWithPath: ($0 as NSString).expandingTildeInPath) }.first { fm.isExecutableFile(atPath: $0.path) }
    }

    /// The Python that runs `utopia`: read from its first line, so pipx and venv installs both work.
    var python: URL? {
        guard let u = utopia else { return nil }
        let sibling = u.deletingLastPathComponent().appendingPathComponent("python")
        if FileManager.default.isExecutableFile(atPath: sibling.path) { return sibling }
        guard let text = try? String(contentsOf: u, encoding: .utf8), let first = text.split(separator: "\n").first, first.hasPrefix("#!") else { return nil }
        let path = first.dropFirst(2).trimmingCharacters(in: .whitespaces).split(separator: " ").first.map(String.init) ?? ""
        return FileManager.default.isExecutableFile(atPath: path) ? URL(fileURLWithPath: path) : nil
    }

    private var env: [String: String] {
        var e = ProcessInfo.processInfo.environment
        e["UTOPIA_SOUNDS"] = "off"  // the app plays its own sounds
        if UserDefaults.standard.string(forKey: "selftest") != nil { e["UTOPIA_OPEN"] = "off" }  // a test never opens Finder, REAPER or a browser
        e["NO_COLOR"] = "1"; e["PYTHONUNBUFFERED"] = "1"; e["TERM"] = "dumb"
        let bin = utopia?.deletingLastPathComponent().path ?? ""
        e["PATH"] = [bin, "/opt/homebrew/bin", "/usr/local/bin", e["PATH"] ?? "/usr/bin:/bin"].joined(separator: ":")
        return e
    }

    /// Runs `utopia <args>`, handing over each line it prints (both streams), and returns its exit code.
    /// The Process is handed back first so a caller can stop it.
    func run(_ args: [String], started: ((Process) -> Void)? = nil, line: @escaping @Sendable (String) -> Void) async throws -> Int32 {
        guard let exe = utopia else { throw EngineMissing() }
        return try await launch(exe, args, started: started, line: line)
    }

    /// Runs a command and collects what it prints on stdout.
    func output(_ args: [String]) async throws -> (Int32, String) {
        let box = Box()
        let code = try await run(args) { box.add($0) }
        return (code, box.text)
    }

    /// JSON from the engine's appdata helper: `song <folder>` or `library`.
    func appdata(_ args: [String]) async throws -> Data {
        guard let py = python else { throw EngineMissing() }
        let p = Process(); p.executableURL = py; p.arguments = ["-m", "utopialab.appdata"] + args; p.environment = env
        let out = Pipe(), err = Pipe(); p.standardOutput = out; p.standardError = err
        try p.run()
        let data = try await Task.detached { out.fileHandleForReading.readDataToEndOfFile() }.value
        p.waitUntilExit()
        if p.terminationStatus != 0 {
            let msg = String(data: err.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
            throw NSError(domain: "utopia", code: Int(p.terminationStatus), userInfo: [NSLocalizedDescriptionKey: msg.split(separator: "\n").last.map(String.init) ?? "the engine failed"])
        }
        return data
    }

    /// Runs a bit of Python with the engine importable (used to make the home music files).
    func python(_ code: String) async throws {
        guard let py = python else { throw EngineMissing() }
        _ = try await launch(py, ["-c", code], line: { _ in })
    }

    private func launch(_ exe: URL, _ args: [String], started: ((Process) -> Void)? = nil, line: @escaping @Sendable (String) -> Void) async throws -> Int32 {
        let p = Process(); p.executableURL = exe; p.arguments = args; p.environment = env
        let pipe = Pipe(); p.standardOutput = pipe; p.standardError = pipe
        p.standardInput = FileHandle.nullDevice  // never a terminal: the engine doesn't stop to ask
        try p.run()
        started?(p)
        let reader = Task.detached {
            var pending = Data()
            let h = pipe.fileHandleForReading
            while true {
                let chunk = h.availableData
                if chunk.isEmpty { break }
                pending.append(chunk)
                while let i = pending.firstIndex(where: { $0 == 10 || $0 == 13 }) {
                    let piece = pending[pending.startIndex..<i]; pending = pending[(i + 1)...]
                    if let s = String(data: piece, encoding: .utf8) { let c = Engine.clean(s); if !c.isEmpty { line(c) } }
                }
            }
            if let s = String(data: pending, encoding: .utf8) { let c = Engine.clean(s); if !c.isEmpty { line(c) } }
        }
        await withCheckedContinuation { (c: CheckedContinuation<Void, Never>) in
            p.terminationHandler = { _ in c.resume() }
            if !p.isRunning { p.terminationHandler = nil; c.resume() }
        }
        _ = await reader.value
        return p.terminationStatus
    }

    static func clean(_ s: String) -> String {
        s.replacingOccurrences(of: "\u{1B}\\[[0-9;?]*[A-Za-z]", with: "", options: .regularExpression)
            .trimmingCharacters(in: .whitespaces)
    }
}

final class Box: @unchecked Sendable {
    private var lines: [String] = []; private let lock = NSLock()
    func add(_ s: String) { lock.lock(); lines.append(s); lock.unlock() }
    var text: String { lock.lock(); defer { lock.unlock() }; return lines.joined(separator: "\n") }
}

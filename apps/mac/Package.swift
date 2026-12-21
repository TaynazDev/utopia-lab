// swift-tools-version: 6.0
// utopia.lab for the Mac. Functionality first: every feature works in a plain window, and the
// logic (Model, Engine, Audio) stays apart from the views so the 3D device can go on top later.
import PackageDescription

let package = Package(
    name: "UtopiaLab",
    platforms: [.macOS(.v15)],
    targets: [
        .executableTarget(name: "UtopiaLab", path: "Sources/UtopiaLab"),
    ],
    swiftLanguageModes: [.v5]
)

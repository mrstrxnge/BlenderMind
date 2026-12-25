// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "BlenderMindFoundation",
    platforms: [.macOS(.v14)],
    products: [.executable(name: "BlenderMindFoundation", targets: ["BlenderMindFoundation"])],
    targets: [.executableTarget(name: "BlenderMindFoundation")]
)

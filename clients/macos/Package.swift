// swift-tools-version: 5.10
import PackageDescription

let package = Package(
    name: "AgenticRemoteAssistance",
    platforms: [.macOS(.v14)],
    products: [.executable(name: "AgenticRemoteAssistance", targets: ["AgenticRemoteAssistance"])],
    targets: [
        .executableTarget(name: "AgenticRemoteAssistance", path: "Sources/AgenticRemoteAssistance")
    ]
)

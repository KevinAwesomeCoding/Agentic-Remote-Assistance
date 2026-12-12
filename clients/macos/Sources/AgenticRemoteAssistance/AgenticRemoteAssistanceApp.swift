import SwiftUI

struct StandaloneGame: Identifiable {
    let id: String
    let name: String
}

struct OwnedInstallation {
    let game: StandaloneGame
    let folderURL: URL
}

@MainActor
final class AppModel: ObservableObject {
    @Published var remoteSupport = MacRemoteSupportController()
    @Published var ownedInstallations: [OwnedInstallation] = []
}

@main
struct AgenticRemoteAssistanceApp: App {
    @StateObject private var model = AppModel()

    var body: some Scene {
        WindowGroup("Agentic Remote Assistance") {
            MacRemoteSupportWindow(model: model)
                .preferredColorScheme(.dark)
        }
        .defaultSize(width: 660, height: 760)
    }
}

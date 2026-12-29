import AVFoundation
import SwiftUI

@main
struct HeparinApp: App {
    @StateObject private var server = Server()
    init() { try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .moviePlayback) }
    var body: some Scene {
        WindowGroup { Home().environmentObject(server).tint(Color(red: 0.88, green: 0.3, blue: 0.36)) }
    }
}

struct Home: View {
    @EnvironmentObject var server: Server
    @Environment(\.scenePhase) private var phase
    @StateObject private var stage = Stage()
    var body: some View {
        Group {
            if server.base == nil { FindServer() } else {
                TabView {
                    ChannelList(play: { stage.show(.channel($0), on: server) }).tabItem { Label("Watch", systemImage: "tv") }
                    GuideGrid(play: { stage.show(.channel($0), on: server) }).tabItem { Label("Guide", systemImage: "calendar") }
                    RecordingList(play: { stage.show(.recording($0), on: server) }).tabItem { Label("Recordings", systemImage: "recordingtape") }
                    ServerPage().tabItem { Label("Server", systemImage: "desktopcomputer") }
                }
            }
        }
        // The lists are kept up to date while they can be seen.
        .task(id: "\(server.base?.absoluteString ?? "")\(phase == .active)") {
            guard phase == .active, server.base != nil else { return }
            while !Task.isCancelled { await server.load(); try? await Task.sleep(for: .seconds(server.trouble == nil ? 60 : 5)) }
        }
    }
}

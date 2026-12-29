import SwiftUI

let clock: DateFormatter = { let f = DateFormatter(); f.dateStyle = .none; f.timeStyle = .short; return f }()
let day: DateFormatter = { let f = DateFormatter(); f.dateStyle = .medium; f.timeStyle = .short; f.doesRelativeDateFormatting = true; return f }()
func time(_ t: Double) -> String { clock.string(from: Date(timeIntervalSince1970: t)) }

struct Logo: View {
    let channel: Channel
    #if os(tvOS)
    private let w: CGFloat = 110, h: CGFloat = 74
    #else
    private let w: CGFloat = 52, h: CGFloat = 38
    #endif
    var body: some View {
        let letters = Text(String(channel.name.filter { $0.isLetter || $0.isNumber }.prefix(2)).uppercased()).font(.caption.bold()).foregroundStyle(.white)
        ZStack {
            RoundedRectangle(cornerRadius: 6).fill(Color(white: 0.2))
            if let url = URL(string: channel.logo), url.scheme?.hasPrefix("http") == true {
                AsyncImage(url: url) { p in if let i = p.image { i.resizable().scaledToFit().padding(3) } else { letters } }
            } else { letters }
        }.frame(width: w, height: h).accessibilityHidden(true)
    }
}

struct ChannelList: View {
    @EnvironmentObject var server: Server
    let play: (Channel) -> Void
    @State private var search = ""
    @State private var group = ""
    private var groups: [String] { Array(Set(server.channels.map(\.group))).filter { !$0.isEmpty }.sorted { $0.localizedStandardCompare($1) == .orderedAscending } }
    private var shown: [Channel] {
        server.channels.filter { c in
            (group.isEmpty || c.group == group) && (search.isEmpty || c.number == search || c.name.localizedStandardContains(search) || (server.shows(c).first.map { "\($0.title) \($0.which)".localizedStandardContains(search) } ?? false))
        }
    }
    var body: some View {
        NavigationStack {
            TimelineView(.periodic(from: .now, by: 30)) { _ in
                List(shown) { c in Button { play(c) } label: { row(c) }.buttonStyle(.plain) }.listStyle(.plain)
            }
            .overlay { if shown.isEmpty { Nothing(loaded: server.loaded, trouble: server.trouble, text: server.channels.isEmpty ? "There are no channels yet." : "No channel or show matches.") } }
            .navigationTitle("Watch")
            .searchable(text: $search, prompt: "Search channels and shows")
            .refreshable { await server.load() }
            .toolbar {
                if groups.count > 1 {
                    Picker("Group", selection: $group) { Text("All groups").tag(""); ForEach(groups, id: \.self) { Text($0).tag($0) } }.pickerStyle(.menu)
                }
            }
        }
    }
    private func row(_ c: Channel) -> some View {
        let on = server.shows(c).first
        return HStack(spacing: 12) {
            Text(c.number).monospacedDigit().foregroundStyle(.secondary).frame(minWidth: 30, alignment: .trailing)
            Logo(channel: c)
            VStack(alignment: .leading, spacing: 2) {
                Text(c.name).lineLimit(1)
                if let on {
                    Text(on.which.isEmpty ? on.title : "\(on.title) \u{b7} \(on.which)").font(.subheadline).foregroundStyle(.secondary).lineLimit(1)
                    ProgressView(value: min(max((Date().timeIntervalSince1970 - on.from) / max(on.to - on.from, 1), 0), 1)).accessibilityHidden(true)
                }
            }
            Spacer(minLength: 0)
        }.padding(.vertical, 2).contentShape(Rectangle())
    }
}

struct RecordingList: View {
    @EnvironmentObject var server: Server
    let play: (Recording) -> Void
    var body: some View {
        NavigationStack {
            List(server.recordings) { r in
                Button { play(r) } label: {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(r.sub.isEmpty ? r.called : "\(r.called): \(r.sub)").lineLimit(2)
                        Text("\(day.string(from: Date(timeIntervalSince1970: r.from))) \u{b7} \(r.name) \u{b7} \(r.state == "recording" ? "recording now" : length(r.ms))").font(.subheadline).foregroundStyle(.secondary)
                    }.padding(.vertical, 2).frame(maxWidth: .infinity, alignment: .leading).contentShape(Rectangle())
                }.buttonStyle(.plain)
            }
            .listStyle(.plain)
            .overlay { if server.recordings.isEmpty { Nothing(loaded: server.loaded, trouble: server.trouble, text: "There are no recordings yet. Plan them in a browser, on Heparin's Recordings page.") } }
            .navigationTitle("Recordings")
            .refreshable { await server.load() }
        }
    }
    private func length(_ ms: Double) -> String { let m = max(Int(ms / 60000), 1); return m < 60 ? "\(m) min" : "\(m / 60) h \(m % 60) min" }
}

struct Nothing: View {
    let loaded: Bool, trouble: String?, text: String
    var body: some View {
        VStack(spacing: 8) {
            if let trouble { Text("Your computer can't be reached").font(.headline); Text(trouble).foregroundStyle(.secondary) } else if !loaded { ProgressView() } else { Text(text).foregroundStyle(.secondary) }
        }.multilineTextAlignment(.center).padding(32)
    }
}

/// Finds the program at home, or takes its address.
struct FindServer: View {
    @EnvironmentObject var server: Server
    @State private var address = ""
    @State private var wrong: String?
    @State private var busy = false
    var body: some View {
        NavigationStack {
            Form {
                Section {
                    if server.found.isEmpty { HStack(spacing: 12) { ProgressView(); Text("Looking for Heparin at home\u{2026}").foregroundStyle(.secondary) } }
                    ForEach(server.found) { p in Button(p.name) { go { await server.use(p) } } }
                } header: { Text("On your network") } footer: { Text("Heparin has to be running on your computer, with \u{201c}Let them watch\u{201d} turned on in its settings.") }
                Section("Or its address") {
                    TextField("192.168.1.20:8090", text: $address).keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled().onSubmit(connect)
                    Button("Connect", action: connect).disabled(address.isEmpty)
                }
                if let wrong { Section { Text(wrong).foregroundStyle(.red) } }
            }
            .disabled(busy).navigationTitle("Heparin")
        }
        .onAppear { server.search() }.onDisappear { server.stopSearch() }
    }
    private func connect() { let a = address; go { await server.use(address: a) } }
    private func go(_ does: @escaping () async -> String?) { busy = true; wrong = nil; Task { wrong = await does(); busy = false } }
}

struct ServerPage: View {
    @EnvironmentObject var server: Server
    var body: some View {
        NavigationStack {
            Form {
                Section {
                    LabeledContent("Address", value: server.base?.absoluteString ?? "")
                    LabeledContent("Channels", value: "\(server.channels.count)")
                    LabeledContent("Version", value: Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "")
                    if let t = server.trouble { Text(t).foregroundStyle(.red) }
                } footer: { Text("Settings, channels and recordings are changed in a browser at this address.") }
                Section { Button("Use another computer", role: .destructive) { server.forget() } }
            }.navigationTitle("Server")
        }
    }
}

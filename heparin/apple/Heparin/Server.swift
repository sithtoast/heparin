import Foundation
import Network

struct Channel: Decodable, Identifiable, Hashable { let id, number, name, logo, group, guide: String }

/// Something in the guide: from when to when, what, and which episode.
struct Show: Decodable, Hashable {
    let from, to: Double, title, which: String
    init(from decoder: Decoder) throws {
        var c = try decoder.unkeyedContainer()
        from = try c.decode(Double.self); to = try c.decode(Double.self); title = try c.decode(String.self)
        which = c.isAtEnd ? "" : try c.decode(String.self)
    }
}

/// The same with all that the guide knows about it.
struct Told: Decodable, Hashable {
    let from, to: Double, title, sub, about, episode, day, rating, picture, kinds: String
    init(from decoder: Decoder) throws {
        var c = try decoder.unkeyedContainer()
        from = try c.decode(Double.self); to = try c.decode(Double.self); title = try c.decode(String.self)
        sub = try c.decode(String.self); about = try c.decode(String.self); episode = try c.decode(String.self)
        _ = try c.decode(Bool.self)
        // The rest is only there if the guide has any of it.
        func more() throws -> String { c.isAtEnd ? "" : try c.decode(String.self) }
        day = try more(); rating = try more(); picture = try more(); kinds = try more()
    }
    var which: String { [episode.range(of: #"^S\d"#, options: .regularExpression) != nil ? episode : "", sub].filter { !$0.isEmpty }.joined(separator: " ") }
    var date: Date? { let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.timeZone = TimeZone(identifier: "UTC"); f.dateFormat = "yyyy-MM-dd"; return day.count == 10 ? f.date(from: day) : nil }
    var facts: String { ["\(time(from)) to \(time(to))", more].filter { !$0.isEmpty }.joined(separator: " \u{b7} ") }
    /// The same without the times.
    var more: String {
        var first = String(day.prefix(4))
        if let date { let f = DateFormatter(); f.timeZone = TimeZone(identifier: "UTC"); f.dateStyle = .medium; f.timeStyle = .none; first = "First shown \(f.string(from: date))" }
        return [first, rating, kinds].filter { !$0.isEmpty }.joined(separator: " \u{b7} ")
    }
}

struct Recording: Decodable, Identifiable, Hashable {
    let id: Int, title, name, sub, about, state, channel: String, from, ends, ms: Double
    var called: String { title.isEmpty ? name : title }
}

/// What's planned to be recorded, and what's there.
struct Plans: Decodable, Equatable {
    struct Item: Decodable, Equatable { let key, channel, name, title, why: String, from, to: Double, clash: Bool }
    struct Rule: Decodable, Equatable { let id: Int, title, channel: String, timed: Bool }
    let may_change, looking: Bool, planned: [Item], rules: [Rule], tapes: [Recording]
}

/// The program at home, and what it has.
@MainActor final class Server: ObservableObject {
    struct Place: Identifiable, Hashable { let id: String, name: String }
    @Published private(set) var base: URL?
    @Published private(set) var channels: [Channel] = []
    @Published private(set) var soon: [String: [Show]] = [:]
    @Published private(set) var recordings: [Recording] = []
    @Published private(set) var plans: Plans?
    @Published private(set) var trouble: String?
    @Published private(set) var loaded = false
    @Published private(set) var found: [Place] = []
    private var ends: [String: [NWEndpoint]] = [:]
    private var browser: NWBrowser?

    init() {
        let given = ProcessInfo.processInfo.environment["HEPARIN_SERVER"] ?? UserDefaults.standard.string(forKey: "server")
        base = given.flatMap(URL.init(string:))
    }

    private struct Channels: Decodable { let channels: [Channel] }

    private static let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral; c.timeoutIntervalForRequest = 10; c.waitsForConnectivity = false
        return URLSession(configuration: c)
    }()

    nonisolated static func read(_ url: URL, patience: Double = 10) async throws -> Data {
        let (data, reply) = try await session.data(for: URLRequest(url: url, timeoutInterval: patience))
        guard (reply as? HTTPURLResponse)?.statusCode == 200 else { throw Wrong(text: String(decoding: data.prefix(300), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)) }
        return data
    }
    struct Wrong: LocalizedError { let text: String; var errorDescription: String? { text } }

    func load() async {
        guard let base else { return }
        do {
            let c = try JSONDecoder().decode(Channels.self, from: try await Self.read(base.appending(path: "api/channels"))).channels
            guard self.base == base else { return }
            if c != channels { channels = c }
            trouble = nil; loaded = true
            if let d = try? await Self.read(base.appending(path: "api/soon")), let s = try? JSONDecoder().decode([String: [Show]].self, from: d), s != soon { soon = s }
            await loadPlans()
        } catch is CancellationError {} catch {
            guard (error as? URLError)?.code != .cancelled, self.base == base else { return }
            trouble = error.localizedDescription
            await findAgain(base)
        }
    }

    func loadPlans() async {
        guard let base, let d = try? await Self.read(base.appending(path: "api/recordings")), let p = try? JSONDecoder().decode(Plans.self, from: d), self.base == base else { return }
        let all = p.tapes.filter { $0.ms > 0 }.sorted { $0.from > $1.from }
        if all != recordings { recordings = all }
        if p != plans { plans = p }
    }

    /// Changes what's planned or recorded: `record`, `rule`, `unrule`, `skip` or `stop`. Says what's wrong, or nothing.
    func change(_ path: String, _ what: [String: Any]) async -> String? {
        guard let base, let body = try? JSONSerialization.data(withJSONObject: what) else { return "That didn't work." }
        var r = URLRequest(url: base.appending(path: "api/\(path)"), timeoutInterval: 15)
        r.httpMethod = "POST"; r.httpBody = body; r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        var wrong: String?
        do {
            let (data, reply) = try await Self.session.data(for: r)
            if (reply as? HTTPURLResponse)?.statusCode != 200 { let t = String(decoding: data.prefix(300), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines); wrong = t.isEmpty ? "That didn't work." : t.prefix(1).uppercased() + t.dropFirst() + "." }
        } catch { wrong = error.localizedDescription }
        await loadPlans()
        // It takes some seconds until the shows of a new series are found.
        if wrong == nil, plans?.looking == true { Task { for _ in 0..<20 where plans?.looking == true { try? await Task.sleep(for: .seconds(1.5)); await loadPlans() } } }
        return wrong
    }

    /// What's on this channel now and later.
    func shows(_ c: Channel) -> [Show] { let now = Date().timeIntervalSince1970; return (soon[c.guide] ?? []).filter { $0.to > now } }

    /// Looks for the program at home. It says there where it is.
    func search() {
        guard browser == nil else { return }
        let b = NWBrowser(for: .bonjour(type: "_heparin._tcp", domain: nil), using: .tcp)
        b.browseResultsChangedHandler = { [weak self] results, _ in
            Task { @MainActor in
                guard let self else { return }
                self.ends = [:]
                self.found = results.compactMap { r in
                    guard case .service(let name, let type, let domain, _) = r.endpoint else { return nil }
                    // A computer can be there in several ways, some of which lead nowhere, such as to its virtual machines.
                    let ways = r.interfaces.sorted { Self.rank($0) < Self.rank($1) }
                    self.ends[name] = ways.isEmpty ? [r.endpoint] : ways.map { .service(name: name, type: type, domain: domain, interface: $0) }
                    return Place(id: name, name: name)
                }.sorted { $0.name < $1.name }
            }
        }
        b.start(queue: .main); browser = b
    }
    func stopSearch() { browser?.cancel(); browser = nil; ends = [:]; found = [] }

    private nonisolated static func rank(_ i: NWInterface) -> Int {
        switch i.type { case .wiredEthernet: 0; case .wifi: 1; case .loopback: 3; default: 2 }
    }

    /// Finds out the address of a program that was found, and uses it.
    func use(_ place: Place) async -> String? {
        let (url, wrong) = await reach(place.id)
        guard let url else { return wrong }
        take(url, name: place.id); return nil
    }

    /// Tries each way to a program that was found, until one answers.
    private func reach(_ name: String) async -> (URL?, String?) {
        guard let ways = ends[name] else { return (nil, "It isn't there any more.") }
        var wrong = "It can't be reached. Is a firewall on that computer holding it back?"
        for end in ways {
            guard let address = await Self.address(of: end) else { continue }
            let (url, why) = await Self.check(address, patience: 4)
            if let url { return (url, nil) }
            if let why { wrong = why }
        }
        return (nil, wrong)
    }

    private static func address(of end: NWEndpoint) async -> String? {
        let o = NWProtocolTCP.Options(); o.connectionTimeout = 4
        let p = NWParameters(tls: nil, tcp: o)
        // An address of the newer kind can be one that only works for a while.
        (p.defaultProtocolStack.internetProtocol as? NWProtocolIP.Options)?.version = .v4
        let c = NWConnection(to: end, using: p)
        return await withCheckedContinuation { go in
            var done = false
            let finish = { (a: String?) in if !done { done = true; go.resume(returning: a); c.cancel() } }
            c.stateUpdateHandler = { s in
                switch s {
                case .ready:
                    if case .hostPort(let host, let port)? = c.currentPath?.remoteEndpoint { finish("\(String("\(host)".split(separator: "%")[0])):\(port)") } else { finish(nil) }
                case .failed, .waiting, .cancelled: finish(nil)
                default: break
                }
            }
            c.start(queue: .main)
            // Looking for its address can take for ever.
            DispatchQueue.main.asyncAfter(deadline: .now() + 6) { finish(nil) }
        }
    }

    /// Takes an address that someone typed, or says what's wrong with it.
    func use(address: String) async -> String? {
        let (url, wrong) = await Self.check(address, patience: 10)
        guard let url else { return wrong }
        take(url, name: nil); return nil
    }

    private static func check(_ address: String, patience: Double) async -> (URL?, String?) {
        var text = address.trimmingCharacters(in: .whitespacesAndNewlines)
        if !text.contains("://") { text = "http://" + text }
        guard var parts = URLComponents(string: text), let host = parts.host, !host.isEmpty else { return (nil, "That isn't an address.") }
        if parts.port == nil { parts.port = 8090 }
        parts.path = ""; parts.query = nil; parts.fragment = nil
        guard let url = parts.url else { return (nil, "That isn't an address.") }
        do { _ = try JSONDecoder().decode(Channels.self, from: try await read(url.appending(path: "api/channels"), patience: patience)); return (url, nil) }
        catch { return (nil, "It doesn't answer: \(error.localizedDescription)") }
    }

    private func take(_ url: URL, name: String?) {
        if url != base { channels = []; soon = [:]; recordings = []; plans = nil; loaded = false }
        trouble = nil; base = url
        UserDefaults.standard.set(url.absoluteString, forKey: "server"); UserDefaults.standard.set(name, forKey: "place")
    }

    /// The router may have given that computer another address, so it's looked for by its name.
    private func findAgain(_ old: URL) async {
        guard browser == nil, let name = UserDefaults.standard.string(forKey: "place") else { return }
        search()
        // Without a base, the page that looks for computers goes on with this search.
        defer { if base != nil { stopSearch() } }
        for _ in 0..<20 where ends[name] == nil { try? await Task.sleep(for: .milliseconds(200)) }
        guard let url = await reach(name).0, base == old else { return }
        take(url, name: name)
    }
    func forget() { UserDefaults.standard.removeObject(forKey: "server"); UserDefaults.standard.removeObject(forKey: "place"); base = nil; channels = []; recordings = []; plans = nil; soon = [:]; trouble = nil }
}

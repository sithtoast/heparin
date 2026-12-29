import AVKit
import SwiftUI

enum Playing: Identifiable {
    case channel(Channel), recording(Recording)
    var id: String { switch self { case .channel(let c): c.id; case .recording(let r): "\(r.id)" } }
}

/// Shows the system's own player, which can pause and go back in live TV, and send it to a TV or a small window.
@MainActor final class Stage: NSObject, ObservableObject, AVPlayerViewControllerDelegate {
    private var view: AVPlayerViewController?, play: Playback?, small = false

    func show(_ what: Playing, on server: Server) {
        guard let base = server.base, let top = Self.top else { return }
        end()
        let about = switch what {
        case .channel(let c): (server.shows(c).first?.title ?? c.name, c.name)
        case .recording(let r): (r.called, r.sub.isEmpty ? r.name : r.sub)
        }
        let p = Playback(), v = AVPlayerViewController()
        v.player = p.player; v.delegate = self; v.allowsPictureInPicturePlayback = true
        let words = UIHostingController(rootView: Words(play: p))
        words.view.backgroundColor = .clear; words.view.isUserInteractionEnabled = false
        v.loadViewIfNeeded()
        if let over = v.contentOverlayView { words.view.frame = over.bounds; words.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]; over.addSubview(words.view); v.addChild(words); words.didMove(toParent: v) }
        view = v; play = p
        top.present(v, animated: true)
        p.start(what, base: base, about: about)
    }
    private func end() { play?.stop(); play = nil; view = nil; small = false }

    private static var top: UIViewController? {
        var t = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow ?? ($0 as? UIWindowScene)?.windows.first }.first?.rootViewController
        while let next = t?.presentedViewController, !next.isBeingDismissed { t = next }
        return t
    }

    #if os(iOS)
    nonisolated func playerViewController(_ v: AVPlayerViewController, willEndFullScreenPresentationWithAnimationCoordinator c: UIViewControllerTransitionCoordinator) {
        // It can be swiped away only half.
        MainActor.assumeIsolated { _ = c.animate(alongsideTransition: nil) { x in if !x.isCancelled { MainActor.assumeIsolated { if v === self.view && !self.small { self.end() } } } } }
    }
    #else
    nonisolated func playerViewControllerDidEndDismissalTransition(_ v: AVPlayerViewController) { MainActor.assumeIsolated { if v === self.view && !self.small { self.end() } } }
    #endif
    #if os(tvOS)
    // The player says what's on itself then, and more about it under Info.
    nonisolated func playerViewController(_ v: AVPlayerViewController, willTransitionToVisibilityOfTransportBar visible: Bool, with c: AVPlayerViewControllerAnimationCoordinator) {
        MainActor.assumeIsolated { if visible { play?.card = nil } }
    }
    #endif
    nonisolated func playerViewControllerWillStartPictureInPicture(_ v: AVPlayerViewController) { MainActor.assumeIsolated { small = true } }
    nonisolated func playerViewController(_ v: AVPlayerViewController, failedToStartPictureInPictureWithError e: Error) { MainActor.assumeIsolated { small = false } }
    nonisolated func playerViewControllerDidStopPictureInPicture(_ v: AVPlayerViewController) {
        MainActor.assumeIsolated { small = false; if v === view && v.presentingViewController == nil { end() } }
    }
    nonisolated func playerViewController(_ v: AVPlayerViewController, restoreUserInterfaceForPictureInPictureStopWithCompletionHandler done: @escaping (Bool) -> Void) {
        MainActor.assumeIsolated {
            guard v === view, v.presentingViewController == nil, let top = Self.top else { done(true); return }
            top.present(v, animated: true) { done(true) }
        }
    }
}

/// What's on, over the picture of a TV for some seconds, when it begins.
struct Card: View {
    let on: Told, channel: Channel, next: Told?, picture: UIImage?
    var body: some View {
        HStack(alignment: .bottom, spacing: 40) {
            if let picture { Image(uiImage: picture).resizable().scaledToFit().frame(width: 220).frame(maxHeight: 330, alignment: .bottom).clipShape(RoundedRectangle(cornerRadius: 12)) }
            VStack(alignment: .leading, spacing: 8) {
                Text("\(channel.number)  \(channel.name)").font(.callout).opacity(0.8)
                Text(on.title).font(.title2.bold()).lineLimit(2)
                if !on.which.isEmpty { Text(on.which).font(.headline).lineLimit(2) }
                Text(on.facts).font(.callout).opacity(0.8).lineLimit(1)
                if !on.about.isEmpty { Text(on.about).font(.body).lineLimit(4) }
                if let next { Text("Next, at \(time(next.from)): \(next.title)").font(.callout).opacity(0.8).lineLimit(1) }
            }.frame(maxWidth: 1200, alignment: .leading)
            Spacer(minLength: 0)
        }
        .foregroundStyle(.white).padding(.horizontal, 90).padding(.bottom, 70).padding(.top, 160)
        .background(LinearGradient(stops: [.init(color: .clear, location: 0), .init(color: .black.opacity(0.85), location: 0.5)], startPoint: .top, endPoint: .bottom))
    }
}

/// Says what's going on while there's no picture.
struct Words: View {
    @ObservedObject var play: Playback
    var body: some View {
        // Above the middle, where the player has its buttons.
        GeometryReader { g in
            if let says = play.says {
                Text(says).multilineTextAlignment(.center).padding(14).background(.black.opacity(0.7), in: RoundedRectangle(cornerRadius: 10)).foregroundStyle(.white)
                    .padding(.horizontal, 32).position(x: g.size.width / 2, y: g.size.height * 0.28)
            }
            #if os(tvOS)
            if let card = play.card { card.frame(width: g.size.width, height: g.size.height, alignment: .bottom).transition(.opacity) }
            #endif
        }.ignoresSafeArea().animation(.easeInOut(duration: 0.3), value: play.card == nil)
    }
}

/// Plays one thing until it's stopped, and tries again when it breaks off.
@MainActor final class Playback: ObservableObject {
    let player = AVPlayer()
    @Published private(set) var says: String?
    private var what: Playing?, base: URL?, about = ("", ""), tries = 0, place: Double?
    /// What's on, while it's shown over the picture.
    @Published var card: Card?
    private var shows: [Told] = [], asked = Date.distantPast, aired: Told?, art: (String, UIImage)?, hide: Task<Void, Never>?, follows: Task<Void, Never>?
    private var steady: NSKeyValueObservation?, watch: [NSKeyValueObservation] = [], notes: [NSObjectProtocol] = [], loop: Task<Void, Never>?, retry: Task<Void, Never>?
    /// With this the computer knows that this one still needs the channel, also while it's paused.
    private let mark = String((0..<12).map { _ in "abcdefghijklmnopqrstuvwxyz0123456789".randomElement()! })

    func start(_ w: Playing, base b: URL, about a: (String, String)) {
        guard what == nil else { return }
        what = w; base = b; about = a
        try? AVAudioSession.sharedInstance().setActive(true)
        player.allowsExternalPlayback = true
        steady = player.observe(\.timeControlStatus) { [weak self] p, _ in Task { @MainActor in if p.timeControlStatus == .playing { self?.tries = 0; self?.says = nil } } }
        begin()
        if case .channel(let c) = w { follows = Task { [weak self] in while !Task.isCancelled { await self?.follow(c); try? await Task.sleep(for: .seconds(1)) } } }
        loop = Task { [weak self] in while !Task.isCancelled { await self?.tend(); try? await Task.sleep(for: .seconds(self?.waiting == true ? 2 : 6)) } }
    }

    private func begin() {
        guard let what, let base else { return }
        says = tries == 0 ? "Starting\u{2026}" : says
        watch = []; notes.forEach(NotificationCenter.default.removeObserver); notes = []
        let path = switch what { case .channel(let c): "live/\(c.id)/index.m3u8"; case .recording(let r): "recording/\(r.id)/index.m3u8" }
        let item = AVPlayerItem(url: base.appending(path: path))
        item.externalMetadata = words()
        if case .channel = what { item.configuredTimeOffsetFromLive = CMTime(seconds: 5, preferredTimescale: 600); item.automaticallyPreservesTimeOffsetFromLive = false }
        // Without this, one that's still being made would begin at its end.
        var from: Double?
        if case .recording(let r) = what { from = place ?? UserDefaults.standard.double(forKey: "at:\(r.id)") }
        watch.append(item.observe(\.status) { [weak self] i, _ in Task { @MainActor in
            guard let self, self.player.currentItem === i else { return }
            if i.status == .failed { self.again(i.error) }
            if i.status == .readyToPlay { if let at = from { from = nil; await i.seek(to: CMTime(seconds: at, preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero) }; self.player.play() }
        } })
        notes.append(NotificationCenter.default.addObserver(forName: AVPlayerItem.failedToPlayToEndTimeNotification, object: item, queue: .main) { [weak self] n in
            let e = n.userInfo?[AVPlayerItemFailedToPlayToEndTimeErrorKey] as? Error
            Task { @MainActor in self?.again(e) }
        })
        player.replaceCurrentItem(with: item)
        if from == nil { player.play() }
    }

    /// What the player itself says about it, here and on a TV that it's sent to.
    private func words() -> [AVMetadataItem] {
        func one(_ id: AVMetadataIdentifier, _ value: NSCopying & NSObjectProtocol, _ kind: CFString? = nil) -> AVMetadataItem {
            let m = AVMutableMetadataItem(); m.identifier = id; m.value = value; m.extendedLanguageTag = "und"
            if let kind { m.dataType = kind as String }
            return m
        }
        guard let on = aired, case .channel(let c)? = what else { return [one(.commonIdentifierTitle, about.0 as NSString), one(.iTunesMetadataTrackSubTitle, about.1 as NSString)] }
        var all = [one(.commonIdentifierTitle, on.title as NSString), one(.iTunesMetadataTrackSubTitle, (on.which.isEmpty ? c.name : "\(on.which) \u{b7} \(c.name)") as NSString)]
        let more = [on.about, on.facts].filter { !$0.isEmpty }.joined(separator: "\n")
        all.append(one(.commonIdentifierDescription, more as NSString))
        if !on.kinds.isEmpty { all.append(one(.quickTimeMetadataGenre, on.kinds as NSString)) }
        if !on.rating.isEmpty { all.append(one(.iTunesMetadataContentRating, on.rating as NSString)) }
        if let date = on.date { all.append(one(.quickTimeMetadataCreationDate, ISO8601DateFormatter().string(from: date) as NSString)) }
        if let art, art.0 == on.picture, let d = art.1.jpegData(compressionQuality: 0.9) { all.append(one(.commonIdentifierArtwork, d as NSData, kCMMetadataBaseDataType_JPEG)) }
        return all
    }

    /// The time of day when what's on the screen was on, which can be a while ago.
    private var moment: Double { (player.currentItem?.currentDate() ?? Date()).timeIntervalSince1970 }

    /// Follows what's on: asks for the guide of the channel now and then, and says when something new begins.
    private func follow(_ c: Channel) async {
        guard let base else { return }
        let find = { (at: Double) in self.shows.first { $0.from <= at && $0.to > at } }
        let old = Date().timeIntervalSince(asked)
        if old > 180 || (old > 20 && find(moment) == nil) {
            asked = Date()
            if let d = try? await Server.read(base.appending(path: "api/shows/\(c.id)")), let s = try? JSONDecoder().decode([Told].self, from: d) { shows = s.sorted { $0.from < $1.from } }
        }
        // It's said once there's a picture to say it over.
        guard !Task.isCancelled, what != nil, player.timeControlStatus == .playing else { return }
        let on = find(moment)
        guard on != aired else { return }
        let begins = on?.from != aired?.from || on?.title != aired?.title
        aired = on
        if let on, !on.picture.isEmpty, art?.0 != on.picture, let url = URL(string: on.picture, relativeTo: base), let d = try? await Server.read(url, patience: 6), let i = UIImage(data: d) { art = (on.picture, i) }
        guard !Task.isCancelled, what != nil, aired == on else { return }
        player.currentItem?.externalMetadata = words()
        guard begins else { return }
        hide?.cancel()
        card = on.map { o in Card(on: o, channel: c, next: shows.first { $0.from >= o.to }, picture: art?.0 == o.picture ? art?.1 : nil) }
        hide = Task { try? await Task.sleep(for: .seconds(9)); if !Task.isCancelled { card = nil } }
    }

    private func again(_ error: Error?) {
        guard what != nil, retry == nil else { return }
        if case .recording = what, player.currentTime().seconds > 1 { place = player.currentTime().seconds }
        tries += 1
        retry = Task {
            says = "\(await why() ?? error?.localizedDescription ?? "It broke off.")\nTrying again\u{2026}"
            try? await Task.sleep(for: .seconds(min(Double(tries), 5)))
            retry = nil
            if !Task.isCancelled { begin() }
        }
    }

    /// What the computer says is wrong with the channel, if anything.
    private func why() async -> String? {
        struct State: Decodable { let trouble: String }
        guard case .channel(let c)? = what, let base, let d = try? await Server.read(base.appending(path: "api/state/\(c.id)")), let s = try? JSONDecoder().decode(State.self, from: d), !s.trouble.isEmpty else { return nil }
        return "The source has trouble: \(s.trouble)."
    }

    private func tend() async {
        guard let what, let base else { return }
        switch what {
        case .channel(let c): _ = try? await Server.read(base.appending(path: "live/\(c.id)/kept.json").appending(queryItems: [URLQueryItem(name: mark, value: nil)]))
            // A slow source gets time, but whoever waits is told what it's about.
            if waiting, retry == nil, let w = await why(), waiting { says = "\(w)\nStill trying\u{2026}" }
        case .recording(let r): keep(r)
        }
    }
    private var waiting: Bool { player.timeControlStatus == .waitingToPlayAtSpecifiedRate }
    /// Remembers where someone stopped watching. What's nearly over begins anew the next time.
    private func keep(_ r: Recording) {
        let at = player.currentTime().seconds
        if at > 10 { UserDefaults.standard.set(r.state != "recording" && at * 1000 > r.ms - 20000 ? 0 : at, forKey: "at:\(r.id)") }
    }

    func stop() {
        loop?.cancel(); retry?.cancel(); follows?.cancel(); hide?.cancel(); card = nil; steady = nil; watch = []; notes.forEach(NotificationCenter.default.removeObserver); notes = []
        if case .recording(let r)? = what { keep(r) }
        player.pause(); player.replaceCurrentItem(with: nil)
        if case .channel(let c)? = what, let base {
            let url = base.appending(path: "live/\(c.id)/leave").appending(queryItems: [URLQueryItem(name: mark, value: nil)])
            Task.detached { _ = try? await Server.read(url) }
        }
        what = nil
    }
}

import AVKit
import SwiftUI

enum Playing: Identifiable {
    case channel(Channel), recording(Recording)
    var id: String { switch self { case .channel(let c): c.id; case .recording(let r): "\(r.id)" } }
}

/// Shows the system's own player, which can pause and go back in live TV, and send it to a TV or a small window.
@MainActor final class Stage: NSObject, ObservableObject, AVPlayerViewControllerDelegate {
    private var view: AVPlayerViewController?, play: Playback?, small = false
    /// The channel that was watched last, and the one before it.
    private var now: Channel?, before: Channel?

    func show(_ what: Playing, on server: Server) {
        guard let base = server.base, let top = Self.top else { return }
        end()
        let about = Self.about(what, server)
        let p = Playback(), v = AVPlayerViewController()
        view = v; play = p
        v.player = p.player; v.delegate = self; v.allowsPictureInPicturePlayback = true
        let words = UIHostingController(rootView: Words(play: p))
        words.view.backgroundColor = .clear; words.view.isUserInteractionEnabled = false
        v.loadViewIfNeeded()
        if let over = v.contentOverlayView { words.view.frame = over.bounds; words.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]; over.addSubview(words.view); v.addChild(words); words.didMove(toParent: v) }
        #if os(tvOS)
        if case .channel(let c) = what { remember(c); buttons(on: server) }
        #endif
        top.present(v, animated: true)
        p.start(what, base: base, about: about)
    }
    private static func about(_ what: Playing, _ server: Server) -> (String, String) {
        switch what {
        case .channel(let c): (server.shows(c).first?.title ?? c.name, c.name)
        case .recording(let r): (r.called, r.sub.isEmpty ? r.name : r.sub)
        }
    }
    #if os(tvOS)
    private func remember(_ c: Channel) { if now?.id != c.id { before = now; now = c } }
    /// Buttons in the player's own bar. What's on comes when the bar goes away, so that the two never share the screen.
    private func buttons(on server: Server) {
        var all = [UIAction(title: "What's on", image: UIImage(systemName: "text.below.photo")) { [weak self] _ in self?.play?.inform() }]
        if let c = before { all.insert(UIAction(title: "Back to \(c.number) \(c.name)", image: UIImage(systemName: "arrow.uturn.backward")) { [weak self] _ in self?.back(to: c, on: server) }, at: 0) }
        view?.transportBarCustomMenuItems = all
    }
    /// Goes to the channel before this one, in the same player.
    private func back(to c: Channel, on server: Server) {
        guard let play, let base = server.base else { return }
        remember(c); play.stop()
        play.start(.channel(c), base: base, about: Self.about(.channel(c), server))
        buttons(on: server)
    }
    #endif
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
        MainActor.assumeIsolated { play?.bar = visible }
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

/// How what's on looks over the picture, as it's chosen on the Settings page.
enum Look: String, Decodable { case amiga, satellite, hotdog, web, recorder, clean }

/// What's on, over the picture of a TV for some seconds, when it begins. What it's about is only there when someone asks (`more`).
struct Card: View {
    let look: Look, on: Told, channel: Channel, next: Told?, picture: UIImage?, now: Double, more: Bool
    /// What kinds of video and sound it has, for those who ask.
    var signs: [String] = []
    /// Whose video chip works for it, or nothing.
    var chip = ""
    /// Why something else is on than what was planned, or nothing.
    var instead = ""
    var about: String { more ? on.about : "" }
    var body: some View {
        switch look {
        case .amiga: AmigaCard(card: self)
        case .satellite: SatelliteCard(card: self)
        case .hotdog: HotDogCard(card: self)
        case .web: WebCard(card: self)
        case .recorder: RecorderCard(card: self)
        case .clean: clean
        }
    }
    /// The picture, as large as it can be within this width and one and a half times that in height.
    func art(_ picture: UIImage, _ width: CGFloat) -> some View {
        let s = picture.size, by = min(width / max(s.width, 1), width * 1.5 / max(s.height, 1))
        return Image(uiImage: picture).resizable().frame(width: s.width * by, height: s.height * by)
    }
    /// The colour of whoever made the video chip, and one to write on it with.
    static func maker(_ chip: String) -> (back: Color, words: Color) {
        if chip.hasPrefix("NVIDIA") { return (Color(red: 0x76 / 255, green: 0xb9 / 255, blue: 0), .black) }
        if chip.hasPrefix("AMD") { return (Color(red: 0xd0 / 255, green: 0x10 / 255, blue: 0x1a / 255), .white) }
        if chip.hasPrefix("Intel") { return (Color(red: 0, green: 0x71 / 255, blue: 0xc5 / 255), .white) }
        return (Color(red: 0xd8 / 255, green: 0xd8 / 255, blue: 0xdc / 255), .black)
    }
    /// The signs in a row, each in its frame.
    @ViewBuilder func badges(_ color: Color, edge: Color? = nil, back: Color = .clear, line: CGFloat = 2, round: CGFloat = 6, face: Font = .system(size: 24, weight: .semibold)) -> some View {
        if !instead.isEmpty { Text(instead).font(face).foregroundStyle(back == .clear ? color : back).lineLimit(3).fixedSize(horizontal: false, vertical: true).padding(.top, 4) }
        if more && !signs.isEmpty {
            HStack(spacing: 12) {
                ForEach(signs, id: \.self) { s in
                    Text(s).lineLimit(1).fixedSize().padding(.horizontal, 10).padding(.vertical, 1).background(back, in: RoundedRectangle(cornerRadius: round))
                        .overlay(RoundedRectangle(cornerRadius: round).strokeBorder(edge ?? color, lineWidth: line))
                }
                if !chip.isEmpty {
                    let c = Self.maker(chip)
                    Text(chip).lineLimit(1).fixedSize().foregroundStyle(c.words).padding(.horizontal, 10).padding(.vertical, 1).background(c.back, in: RoundedRectangle(cornerRadius: round))
                        .overlay(RoundedRectangle(cornerRadius: round).strokeBorder(.white, lineWidth: line))
                }
            }.font(face).foregroundStyle(color).padding(.top, 4)
        }
    }
    var gone: Double { min(max((now - on.from) / max(on.to - on.from, 1), 0), 1) }

    private var clean: some View {
        HStack(alignment: .bottom, spacing: 40) {
            if let picture { art(picture, more ? 180 : 120).clipShape(RoundedRectangle(cornerRadius: 12)) }
            VStack(alignment: .leading, spacing: 8) {
                Text("\(channel.number)  \(channel.name)").font(.callout).opacity(0.8)
                Text(on.title).font(.title2.bold()).lineLimit(2)
                if !on.which.isEmpty { Text(on.which).font(.headline).lineLimit(2) }
                Text(on.facts).font(.callout).opacity(0.8).lineLimit(1)
                badges(.white)
                if !about.isEmpty { Text(about).font(.body).lineLimit(3).fixedSize(horizontal: false, vertical: true) }
                if let next { Text("Next, at \(time(next.from)): \(next.title)").font(.callout).opacity(0.8).lineLimit(1) }
            }.frame(maxWidth: 1200, alignment: .leading)
            Spacer(minLength: 0)
        }
        .foregroundStyle(.white).padding(.horizontal, 90).padding(.bottom, 60).padding(.top, 90)
        .background(LinearGradient(stops: [.init(color: .clear, location: 0), .init(color: .black.opacity(0.85), location: 0.5)], startPoint: .top, endPoint: .bottom))
    }
}

private func shade(_ rgb: UInt32) -> Color { Color(.sRGB, red: Double(rgb >> 16) / 255, green: Double(rgb >> 8 & 255) / 255, blue: Double(rgb & 255) / 255) }

/// A window as on the guide channel, with the same letters. `web/letters.py` makes the font of them. All of it is made of dots that
/// are two points wide, as large as there; a letter is 16 of them high.
struct AmigaCard: View {
    let card: Card
    private static let dot: CGFloat = 2, white = Color.white, blue = shade(0x0055aa), orange = shade(0xff8800), pale = shade(0xb0d0f0), night = shade(0x000022)
    private static let letters: Bool = {
        guard let url = Bundle.main.url(forResource: "letters", withExtension: "ttf") else { return false }
        return CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
    }()
    private func font(_ size: CGFloat = 1) -> Font { Self.letters ? .custom("HeparinLetters", fixedSize: 16 * Self.dot * size) : .system(size: 14 * Self.dot * size, design: .monospaced) }
    private func d(_ n: CGFloat) -> CGFloat { n * Self.dot }

    var body: some View {
        VStack(spacing: 0) {
            bar
            HStack(alignment: .top, spacing: d(16)) {
                if let picture = card.picture { card.art(picture, card.more ? 180 : 84).border(Self.white, width: d(2)) }
                VStack(alignment: .leading, spacing: d(3)) {
                    Text(card.on.title).font(font(1.5)).foregroundStyle(Self.orange).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true)
                    if !card.on.which.isEmpty { Text(card.on.which).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true) }
                    Text(card.more ? card.on.facts : "\(time(card.on.from)) to \(time(card.on.to))").foregroundStyle(Self.pale).lineLimit(1)
                    card.badges(Self.white, round: 0, face: font())
                    if !card.about.isEmpty { Text(card.about).lineLimit(3).fixedSize(horizontal: false, vertical: true) }
                    GeometryReader { g in Self.orange.frame(width: (g.size.width - d(4)) * card.gone).padding(d(2)) }.frame(height: d(14)).border(Self.white, width: d(2)).padding(.top, d(5))
                }.frame(maxWidth: .infinity, alignment: .leading)
            }.padding(d(10))
            if let next = card.next {
                Text("\(time(next.from))  \(next.title)").lineLimit(1).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, d(10)).padding(.top, d(6)).padding(.bottom, d(4)).background(Self.night)
            }
        }
        .font(font()).foregroundStyle(Self.white).padding(d(2)).background(Self.blue).border(Self.white, width: d(2))
        .frame(maxWidth: card.more ? 1740 : 1000).frame(maxWidth: .infinity).padding(.horizontal, 90).padding(.bottom, 60)
    }

    /// The window's bar: the button that closes it, the channel, the time, and the two that change which window is in front.
    private var bar: some View {
        HStack(spacing: 0) {
            ZStack { Rectangle().strokeBorder(Self.blue, lineWidth: d(2)).frame(width: d(11), height: d(10)); Self.night.frame(width: d(3), height: d(2)) }.frame(width: d(18))
            Self.blue.frame(width: d(2))
            Text("\(card.channel.number) \(card.channel.name)").lineLimit(1).padding(.horizontal, d(6))
            VStack(spacing: d(4)) { Self.blue.frame(height: d(3)); Self.blue.frame(height: d(3)) }.frame(minWidth: 0, maxWidth: .infinity)
            Text(time(card.now)).lineLimit(1).fixedSize().padding(.horizontal, d(6))
            order(dark: 0); order(dark: 1)
        }.foregroundStyle(Self.blue).frame(height: d(18)).background(Self.white)
    }
    private func order(dark: Int) -> some View {
        HStack(spacing: 0) {
            Self.blue.frame(width: d(2))
            ZStack(alignment: .topLeading) {
                ForEach(0..<2, id: \.self) { n in
                    ZStack { n == dark ? Self.night : Self.white; Rectangle().strokeBorder(Self.blue, lineWidth: d(1)) }.frame(width: d(11), height: d(8)).offset(x: d(n == 0 ? 3 : 7), y: d(n == 0 ? 3 : 7))
                }
            }.frame(width: d(21), height: d(18), alignment: .topLeading)
        }
    }
}

/// Like the boxes for satellite TV of around 2000.
struct SatelliteCard: View {
    let card: Card
    private static let blue = shade(0x0d3f80), dark = shade(0x06264f), light = shade(0x86b6ea), mid = shade(0x1b5ba6), yellow = shade(0xffd447), pale = shade(0xc3dcf7)
    private static let day: DateFormatter = { let f = DateFormatter(); f.setLocalizedDateFormatFromTemplate("EEEMd"); return f }()
    private func font(_ size: CGFloat, bold: Bool = false) -> Font { .custom(bold ? "Arial-BoldMT" : "ArialMT", fixedSize: size) }

    var body: some View {
        VStack(spacing: 0) {
            Self.light.frame(height: 5)
            HStack(spacing: 28) {
                Text(card.channel.number).font(font(38, bold: true)).foregroundStyle(Self.yellow)
                Text(card.channel.name).font(font(30, bold: true)).lineLimit(1)
                Spacer(minLength: 20)
                Text("\(Self.day.string(from: Date(timeIntervalSince1970: card.now)))  \(time(card.now))").lineLimit(1).fixedSize()
            }.padding(.horizontal, 90).padding(.vertical, 6).background(Self.dark)
            HStack(alignment: .top, spacing: 40) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(card.on.title).font(font(40, bold: true)).foregroundStyle(Self.yellow).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true)
                    if !card.on.which.isEmpty { Text(card.on.which).font(font(29, bold: true)).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true) }
                    if !card.on.more.isEmpty { Text(card.on.more).foregroundStyle(Self.pale).lineLimit(1) }
                    card.badges(Self.yellow)
                    if !card.about.isEmpty { Text(card.about).lineLimit(3).fixedSize(horizontal: false, vertical: true) }
                }.frame(maxWidth: .infinity, alignment: .leading)
                if let picture = card.picture { card.art(picture, card.more ? 140 : 84).border(Self.light, width: 3) }
            }.padding(.horizontal, 90).padding(.vertical, 14)
            GeometryReader { g in
                HStack(spacing: 4) {
                    cell(card.on, on: true).frame(width: card.next == nil ? g.size.width : (g.size.width - 4) * 0.6)
                    if let next = card.next { cell(next, on: false) }
                }
            }.frame(height: 56).padding(.horizontal, 90).padding(.bottom, 50)
        }
        .font(font(29)).foregroundStyle(.white).background(Self.blue)
    }
    private func cell(_ s: Told, on: Bool) -> some View {
        HStack(spacing: 24) { Text("\(time(s.from)) - \(time(s.to))").fixedSize(); Text(s.title); Spacer(minLength: 0) }
            .font(font(27, bold: on)).lineLimit(1).padding(.horizontal, 18).frame(maxHeight: .infinity).background(on ? Self.light : Self.mid).foregroundStyle(on ? shade(0x031a38) : .white)
    }
}

/// A window of Windows 3.1, in its color scheme "Hot Dog Stand". Its lines are two points wide.
struct HotDogCard: View {
    let card: Card
    private static let red = shade(0xff0000), yellow = shade(0xffff00), gray = shade(0xc0c0c0), dim = shade(0x808080), line: CGFloat = 2
    private func font(_ size: CGFloat) -> Font { .custom("Arial-BoldMT", fixedSize: size) }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 0) {
                ZStack { Self.gray; Self.dim.frame(width: 26, height: 8).offset(x: 2, y: 2); Color.white.frame(width: 26, height: 8).border(.black, width: Self.line) }.frame(width: 44)
                Text("\(card.channel.number) \(card.channel.name)").lineLimit(1).padding(.horizontal, 16).frame(maxWidth: .infinity)
                button(up: false); Color.black.frame(width: Self.line); button(up: true)
            }.frame(height: 42).background(.black)
            HStack(alignment: .top, spacing: 28) {
                if let picture = card.picture { card.art(picture, card.more ? 170 : 90).border(.black, width: Self.line) }
                VStack(alignment: .leading, spacing: 5) {
                    Text(card.on.title).font(font(46)).foregroundStyle(Self.yellow).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true)
                    if !card.on.which.isEmpty { Text(card.on.which).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true) }
                    Text(card.more ? card.on.facts : "\(time(card.on.from)) to \(time(card.on.to))").lineLimit(1)
                    card.badges(.black, back: Self.yellow, round: 0)
                    if !card.about.isEmpty { Text(card.about).lineLimit(3).fixedSize(horizontal: false, vertical: true) }
                    GeometryReader { g in HStack(spacing: 0) { Self.yellow.frame(width: (g.size.width - 3 * Self.line) * card.gone); Color.black.frame(width: Self.line); Color.white }.padding(Self.line) }
                        .frame(height: 26).border(.black, width: Self.line).padding(.top, 8)
                }.frame(maxWidth: .infinity, alignment: .leading)
            }.padding(.horizontal, 22).padding(.vertical, 16)
            Color.black.frame(height: Self.line)
            HStack(spacing: 28) {
                Text(card.next.map { "\(time($0.from))  \($0.title)" } ?? "").frame(maxWidth: .infinity, alignment: .leading)
                Text(time(card.now)).fixedSize()
            }.lineLimit(1).foregroundStyle(.black).padding(.horizontal, 22).padding(.vertical, 8).background(Self.yellow)
        }
        .font(font(29)).foregroundStyle(.white).padding(Self.line).border(.black, width: Self.line).padding(6).background(Self.red).border(.black, width: Self.line)
        .frame(maxWidth: card.more ? 1740 : 1000).frame(maxWidth: .infinity).padding(.horizontal, 90).padding(.bottom, 60)
    }
    /// The one that makes the window as large as the screen, or an icon of it.
    private func button(up: Bool) -> some View {
        ZStack {
            Self.gray
            VStack(spacing: 0) { Color.white.frame(height: Self.line); Spacer(minLength: 0); Self.dim.frame(height: Self.line) }
            HStack(spacing: 0) { Color.white.frame(width: Self.line); Spacer(minLength: 0); Self.dim.frame(width: Self.line) }
            Path { p in p.move(to: CGPoint(x: 0, y: up ? 9 : 0)); p.addLine(to: CGPoint(x: 18, y: up ? 9 : 0)); p.addLine(to: CGPoint(x: 9, y: up ? 0 : 9)); p.closeSubpath() }.fill(.black).frame(width: 18, height: 9)
        }.frame(width: 44)
    }
}

/// Like the boxes that put the web on TVs around 2000: slate with golden words, and round corners.
struct WebCard: View {
    let card: Card
    private static let gold = shade(0xf8c848), dark = shade(0x1e2538), night = shade(0x10141f), pale = shade(0xb8c4d8)
    private func font(_ size: CGFloat, bold: Bool = false) -> Font { .custom(bold ? "Arial-BoldMT" : "ArialMT", fixedSize: size) }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 28) {
                Text("\(card.channel.number)  \(card.channel.name)").foregroundStyle(Self.gold).shadow(color: .black, radius: 0, x: 2, y: 2).frame(maxWidth: .infinity, alignment: .leading)
                Text(time(card.now)).fixedSize()
            }.font(font(29, bold: true)).lineLimit(1).padding(.horizontal, 32).padding(.vertical, 10).background(Self.dark)
            Self.gold.frame(height: 4)
            HStack(alignment: .top, spacing: 28) {
                if let picture = card.picture { card.art(picture, card.more ? 170 : 90).clipShape(RoundedRectangle(cornerRadius: 12)).overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(Self.gold, lineWidth: 5)) }
                VStack(alignment: .leading, spacing: 5) {
                    Text(card.on.title).font(font(44, bold: true)).shadow(color: .black.opacity(0.55), radius: 0, x: 3, y: 3).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true)
                    if !card.on.which.isEmpty { Text(card.on.which).font(font(29, bold: true)).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true) }
                    Text(card.more ? card.on.facts : "\(time(card.on.from)) to \(time(card.on.to))").foregroundStyle(Self.pale).lineLimit(1)
                    card.badges(Self.gold)
                    if !card.about.isEmpty { Text(card.about).lineLimit(3).fixedSize(horizontal: false, vertical: true) }
                    GeometryReader { g in LinearGradient(colors: [shade(0xffe08a), shade(0xd89a1c)], startPoint: .top, endPoint: .bottom).frame(width: g.size.width * card.gone) }
                        .frame(height: 20).background(shade(0x141a28)).clipShape(Capsule()).padding(.top, 10)
                }.frame(maxWidth: .infinity, alignment: .leading)
            }.padding(.horizontal, 32).padding(.vertical, 18)
            if let next = card.next {
                Text("Next, at \(time(next.from)): \(next.title)").foregroundStyle(shade(0xd5deee)).lineLimit(1).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 32).padding(.vertical, 10).background(Self.dark)
            }
        }
        .font(font(29)).foregroundStyle(.white).background(LinearGradient(colors: [shade(0x465778), shade(0x222a3e)], startPoint: .top, endPoint: .bottom))
        .clipShape(RoundedRectangle(cornerRadius: 30)).overlay(RoundedRectangle(cornerRadius: 30).strokeBorder(LinearGradient(colors: [shade(0x8c9cbc), Self.night], startPoint: .topLeading, endPoint: .bottomTrailing), lineWidth: 4))
        .frame(maxWidth: card.more ? 1740 : 1000).frame(maxWidth: .infinity).padding(.horizontal, 90).padding(.bottom, 60)
    }
}

/// Like the first recorders with a hard disk: a green bar with a mark at each quarter, between the times when it begins and ends.
struct RecorderCard: View {
    let card: Card
    private static let yellow = shade(0xffe060), pale = shade(0xced0f6), edge = shade(0x96a0f0)
    private func font(_ size: CGFloat, _ weight: Font.Weight = .medium) -> Font { .system(size: size, weight: weight, design: .rounded) }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 20) {
                Text(card.channel.number).padding(.horizontal, 18).background(Self.yellow, in: Capsule()).foregroundStyle(shade(0x18144a)).fixedSize()
                Text(card.channel.name).frame(maxWidth: .infinity, alignment: .leading)
                Text(time(card.now)).fixedSize()
            }.font(font(29, .bold)).lineLimit(1)
            HStack(alignment: .top, spacing: 28) {
                if let picture = card.picture { card.art(picture, card.more ? 170 : 90).clipShape(RoundedRectangle(cornerRadius: 10)).overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(Self.edge, lineWidth: 3)) }
                VStack(alignment: .leading, spacing: 5) {
                    Text(card.on.title).font(font(44, .bold)).foregroundStyle(Self.yellow).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true)
                    if !card.on.which.isEmpty { Text(card.on.which).font(font(29, .bold)).lineLimit(card.more ? 2 : 1).fixedSize(horizontal: false, vertical: true) }
                    if !card.on.more.isEmpty { Text(card.on.more).foregroundStyle(Self.pale).lineLimit(1) }
                    card.badges(Self.yellow)
                    if !card.about.isEmpty { Text(card.about).lineLimit(3).fixedSize(horizontal: false, vertical: true) }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack(spacing: 20) {
                Text(time(card.on.from)).fixedSize()
                GeometryReader { g in
                    ZStack(alignment: .leading) {
                        LinearGradient(colors: [shade(0x7be08c), shade(0x1f9a45)], startPoint: .top, endPoint: .bottom).frame(width: g.size.width * card.gone)
                        ForEach(1..<4, id: \.self) { i in Color.white.opacity(0.8).frame(width: 2).offset(x: g.size.width * Double(i) / 4) }
                        Color.white.frame(width: 5).offset(x: (g.size.width - 5) * card.gone)
                    }
                }.frame(height: 30).background(shade(0x0e0a28)).clipShape(RoundedRectangle(cornerRadius: 7)).overlay(RoundedRectangle(cornerRadius: 7).strokeBorder(.white, lineWidth: 3))
                Text(time(card.on.to)).fixedSize()
            }.font(font(26)).lineLimit(1)
            if let next = card.next { Text("\(time(next.from))  \(next.title)").foregroundStyle(Self.pale).lineLimit(1) }
        }
        .font(font(28)).foregroundStyle(.white).padding(.horizontal, 32).padding(.vertical, 18)
        .background(LinearGradient(stops: [.init(color: shade(0x4a3ca8), location: 0), .init(color: shade(0x141854), location: 0.6), .init(color: shade(0x0e3c5c), location: 1)], startPoint: .top, endPoint: .bottom).opacity(0.96))
        .clipShape(RoundedRectangle(cornerRadius: 30)).overlay(RoundedRectangle(cornerRadius: 30).strokeBorder(Self.edge, lineWidth: 3))
        .frame(maxWidth: card.more ? 1740 : 1000).frame(maxWidth: .infinity).padding(.horizontal, 90).padding(.bottom, 60)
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
    @Published private(set) var card: Card?
    /// Whether the player's own bar is there. It says what's on itself then.
    var bar = false { didSet { if bar { card = nil } else if wish { wish = false; show(20, more: true) } } }
    private var wish = false
    private var look = Look.amiga, shows: [Told] = [], asked = Date.distantPast, aired: Told?, art: (String, UIImage)?, hide: Task<Void, Never>?, follows: Task<Void, Never>?
    private var steady: NSKeyValueObservation?, watch: [NSKeyValueObservation] = [], notes: [NSObjectProtocol] = [], loop: Task<Void, Never>?, retry: Task<Void, Never>?
    /// With this the computer knows that this one still needs the channel, also while it's paused.
    private let mark = String((0..<12).map { _ in "abcdefghijklmnopqrstuvwxyz0123456789".randomElement()! })

    func start(_ w: Playing, base b: URL, about a: (String, String)) {
        guard what == nil else { return }
        what = w; base = b; about = a
        // It may have played another channel before.
        tries = 0; says = nil; place = nil; shows = []; asked = .distantPast; aired = nil; art = nil; wish = false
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
            struct Chosen: Decodable { let look: Look }
            if let d = try? await Server.read(base.appending(path: "api/look"), patience: 4), let l = try? JSONDecoder().decode(Chosen.self, from: d) { look = l.look }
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
        if begins && !bar { show(9) }
    }
    /// Someone asks what's on.
    func inform() { if bar { wish = true } else { show(20, more: true) } }
    private func show(_ seconds: Double, more: Bool = false) {
        guard case .channel(let c)? = what else { return }
        hide?.cancel(); signs?.cancel()
        card = aired.map { o in Card(look: look, on: o, channel: c, next: shows.first { $0.from >= o.to }, picture: art?.0 == o.picture ? art?.1 : nil, now: moment, more: more) }
        if card != nil, let base { signs = Task { if let s = await Self.state(base, c.id), !Task.isCancelled { card?.signs = s.signs(at: moment); card?.chip = s.chip(at: moment); card?.instead = s.instead(at: moment) } } }
        hide = Task { try? await Task.sleep(for: .seconds(seconds)); if !Task.isCancelled { card = nil } }
    }

    private var signs: Task<Void, Never>?
    /// What the computer says about a channel.
    private struct State: Decodable {
        struct Part: Decodable { let from: Double, what: [String], chip: String? }
        struct Swap: Decodable { let at, to: Double, title, episode, instead, instead_episode, why: String, early: Bool }
        let carries: [Part], replaced: [Swap]?
        /// What kinds of video and sound it had at that moment.
        func signs(at: Double) -> [String] { (carries.last { $0.from <= at } ?? carries.first)?.what ?? [] }
        /// Whose video chip worked for it then.
        func chip(at: Double) -> String { (carries.last { $0.from <= at } ?? carries.first)?.chip ?? "" }
        /// What was planned then and couldn't be played, and why.
        func instead(at: Double) -> String {
            guard let s = replaced?.filter({ $0.at <= at && $0.to > at }).max(by: { $0.at < $1.at }) else { return "" }
            func name(_ title: String, _ episode: String) -> String { "\u{201c}\(title)\u{201d}\(episode.isEmpty ? "" : " (\(episode))")" }
            let old = name(s.title, s.episode)
            return s.early ? "This is on instead of \(old): \(s.why)." : s.instead.isEmpty ? "\(old) can\u{2019}t be shown right now: \(s.why)." : "\(name(s.instead, s.instead_episode)) is on instead of \(old): \(s.why)."
        }
    }
    private static func state(_ base: URL, _ id: String) async -> State? {
        guard let d = try? await Server.read(base.appending(path: "api/state/\(id)"), patience: 4) else { return nil }
        return try? JSONDecoder().decode(State.self, from: d)
    }

    private func again(_ error: Error?) {
        guard what != nil, retry == nil else { return }
        if case .recording = what, player.currentTime().seconds > 1 { place = player.currentTime().seconds }
        tries += 1
        retry = Task {
            let w = await why()
            guard !Task.isCancelled else { return }
            says = "\(w ?? error?.localizedDescription ?? "It broke off.")\nTrying again\u{2026}"
            try? await Task.sleep(for: .seconds(min(Double(tries), 5)))
            guard !Task.isCancelled else { return }
            retry = nil
            begin()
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
        loop?.cancel(); retry?.cancel(); retry = nil; follows?.cancel(); hide?.cancel(); signs?.cancel(); card = nil; steady = nil; watch = []; notes.forEach(NotificationCenter.default.removeObserver); notes = []
        if case .recording(let r)? = what { keep(r) }
        player.pause(); player.replaceCurrentItem(with: nil)
        if case .channel(let c)? = what, let base {
            let url = base.appending(path: "live/\(c.id)/leave").appending(queryItems: [URLQueryItem(name: mark, value: nil)])
            Task.detached { _ = try? await Server.read(url) }
        }
        what = nil
    }
}

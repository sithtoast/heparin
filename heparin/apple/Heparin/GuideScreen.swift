import SwiftUI

/// Something in the guide on a channel, with all that's known about it once that's there.
struct Slot: Identifiable, Hashable {
    let channel: Channel, from, to: Double, title, which: String, told: Told?
    var id: String { "\(channel.id) \(from)" }
    init(_ s: Show, on c: Channel) { channel = c; from = s.from; to = s.to; title = s.title; which = s.which; told = nil }
    init(_ s: Told, on c: Channel) { channel = c; from = s.from; to = s.to; title = s.title; which = s.which; told = s }
}

/// What's planned for a show, or being recorded.
struct Plan {
    var item: Plans.Item?, tape: Recording?, rule: Plans.Rule?, part: Plans.Item?
    init(_ s: Slot, in p: Plans?) {
        guard let p else { return }
        let c = s.channel.id, all = p.planned.filter { $0.channel == c && $0.from == s.from && $0.title == s.title }
        let item = all.first { $0.why.isEmpty } ?? all.first
        self.item = item
        tape = p.tapes.first { $0.state == "recording" && $0.channel == c && $0.from <= s.from + 60 && $0.ends >= s.to && $0.title == s.title }
        rule = p.rules.first { !$0.timed && ($0.channel.isEmpty || $0.channel == c) && $0.title.compare(s.title, options: [.caseInsensitive, .diacriticInsensitive]) == .orderedSame }
        // One by time covers what's on then.
        part = p.planned.first { $0.why.isEmpty && $0.key != item?.key && $0.channel == c && $0.from <= s.from && $0.to >= s.to }
    }
    var planned: Bool { item?.why.isEmpty == true }
    var marked: Bool { tape != nil || planned || part != nil }
}

private let half: Double = 1800
#if os(tvOS)
private let tall: CGFloat = 86, gap: CGFloat = 6, edge: CGFloat = 40
#else
private let tall: CGFloat = 58, gap: CGFloat = 2, edge: CGFloat = 0
#endif

/// All channels with what they show, by time. A show can be recorded from here.
struct GuideGrid: View {
    @EnvironmentObject var server: Server
    let play: (Channel) -> Void
    /// The first moment that's shown, if it isn't now.
    @State private var from: Double = 0
    @State private var group = ""
    @State private var search = ""
    @State private var one: Slot?
    @State private var next: Channel?
    @State private var full: [String: (at: Date, shows: [Told])] = [:]
    private enum Spot: Hashable { case show(String), later(String), earlier(String) }
    @FocusState private var focus: Spot?

    private var groups: [String] { Array(Set(server.channels.map(\.group))).filter { !$0.isEmpty }.sorted { $0.localizedStandardCompare($1) == .orderedAscending } }
    private func slots(_ c: Channel) -> [Slot] { full[c.id].map { $0.shows.map { Slot($0, on: c) } } ?? (server.soon[c.guide] ?? []).map { Slot($0, on: c) } }
    private var shown: [Channel] {
        let listed = { (c: Channel) in !(server.soon[c.guide] ?? []).isEmpty }, some = server.channels.contains(where: listed)
        return server.channels.filter { c in
            (!some || listed(c)) && (group.isEmpty || c.group == group) && (search.isEmpty || c.number == search || c.name.localizedStandardContains(search) || server.shows(c).contains { "\($0.title) \($0.which)".localizedStandardContains(search) })
        }
    }

    var body: some View {
        NavigationStack {
            TimelineView(.periodic(from: .now, by: 30)) { t in
                GeometryReader { g in grid(now: t.date.timeIntervalSince1970, width: g.size.width) }
            }
            .overlay { if shown.isEmpty { Nothing(loaded: server.loaded, trouble: server.trouble, text: server.channels.isEmpty ? "There are no channels yet." : "No channel or show matches.") } }
            #if os(tvOS)
            .toolbar(.hidden, for: .navigationBar)
            #else
            .navigationTitle("Guide").navigationBarTitleDisplayMode(.inline)
            .searchable(text: $search, prompt: "Search channels and shows")
            .toolbar { if groups.count > 1 { Picker("Group", selection: $group) { Text("All groups").tag(""); ForEach(groups, id: \.self) { Text($0).tag($0) } }.pickerStyle(.menu) } }
            #endif
        }
        .sheet(item: $one, onDismiss: { if let c = next { next = nil; play(c) } }) { s in
            ShowPage(slot: s, shows: full[s.channel.id]?.shows) { next = s.channel; one = nil }
        }
    }

    /// How many half hours fit.
    private func halves(_ width: CGFloat) -> Int { width < 560 ? 3 : width < 900 ? 4 : 6 }
    private func who(_ width: CGFloat) -> CGFloat {
        #if os(tvOS)
        360
        #else
        width < 560 ? 92 : 170
        #endif
    }

    private func grid(now: Double, width: CGFloat) -> some View {
        let first = (now / half).rounded(.down) * half, start = max(from, first), n = halves(width), end = start + Double(n) * half
        let side = who(width), room = max(width - side - gap - 2 * edge, 50)
        return VStack(spacing: 0) {
            bar(first: first, start: start, n: n)
            HStack(spacing: 0) {
                Color.clear.frame(width: side + gap + edge, height: 1)
                ForEach(0..<n, id: \.self) { k in Text(time(start + Double(k) * half)).font(.caption.bold()).monospacedDigit().lineLimit(1).frame(width: room / CGFloat(n), alignment: .leading) }
                Spacer(minLength: 0)
            }.padding(.vertical, 6)
            Divider()
            ScrollView {
                LazyVStack(spacing: gap) { ForEach(shown) { c in line(c, now: now, first: first, start: start, end: end, side: side, room: room) } }
            }
        }
        .onChange(of: focus) { _, spot in
            // On a TV, going past the edge leads to another time.
            switch spot {
            case .later(let id)?: turn(1, id, first: first, start: start, n: n)
            case .earlier(let id)?: turn(-1, id, first: first, start: start, n: n)
            default: break
            }
        }
    }
    private func go(_ t: Double, first: Double) { from = t <= first ? 0 : t }
    private func turn(_ way: Double, _ id: String, first: Double, start: Double, n: Int) {
        let to = max(first, start + way * Double(n - 1) * half), end = to + Double(n) * half
        go(to, first: first)
        guard let c = server.channels.first(where: { $0.id == id }) else { return }
        let all = slots(c).filter { $0.to > to && $0.from < end }
        guard let s = way > 0 ? all.first : all.last else { return }
        Task { try? await Task.sleep(for: .milliseconds(60)); focus = .show(s.id) }
    }

    private func bar(first: Double, start: Double, n: Int) -> some View {
        let step = Double(n - 1) * half, today = Calendar.current.startOfDay(for: Date(timeIntervalSince1970: first))
        let at = Calendar.current.dateComponents([.day], from: today, to: Calendar.current.startOfDay(for: Date(timeIntervalSince1970: start))).day ?? 0
        let days = Binding(get: { at }, set: { k in
            if let d = Calendar.current.date(byAdding: .day, value: k - at, to: Date(timeIntervalSince1970: start)) { go(d.timeIntervalSince1970, first: first) }
        })
        return HStack(spacing: 12) {
            Picker("Day", selection: days) { ForEach(0..<14, id: \.self) { k in Text(name(k, from: today)).tag(k) } }.pickerStyle(.menu).labelsHidden().fixedSize()
            Button { go(start - step, first: first) } label: { Image(systemName: "chevron.left") }.disabled(start <= first).accessibilityLabel("Earlier")
            Button("Now") { from = 0 }.disabled(start <= first)
            Button { go(start + step, first: first) } label: { Image(systemName: "chevron.right") }.accessibilityLabel("Later")
            Spacer(minLength: 0)
            #if os(tvOS)
            if groups.count > 1 { Picker("Group", selection: $group) { Text("All groups").tag(""); ForEach(groups, id: \.self) { Text($0).tag($0) } }.pickerStyle(.menu).labelsHidden().fixedSize() }
            #endif
        }
        .lineLimit(1).padding(.vertical, 6)
        #if os(iOS)
        .buttonStyle(.bordered).padding(.horizontal, 10)
        #else
        .focusSection()
        #endif
    }
    private static let long: DateFormatter = { let f = DateFormatter(); f.setLocalizedDateFormatFromTemplate("EEEdMMM"); return f }()
    private func name(_ k: Int, from today: Date) -> String {
        k == 0 ? "Today" : k == 1 ? "Tomorrow" : Self.long.string(from: Calendar.current.date(byAdding: .day, value: k, to: today) ?? today)
    }

    /// A channel, with what it shows. What the guide has for all days comes once it's in sight.
    private func line(_ c: Channel, now: Double, first: Double, start: Double, end: Double, side: CGFloat, room: CGFloat) -> some View {
        HStack(spacing: 0) {
            Button { play(c) } label: {
                HStack(spacing: 10) {
                    if side > 120 { Logo(channel: c) }
                    VStack(alignment: .leading, spacing: 1) { Text(c.number).font(.caption).monospacedDigit().opacity(0.7); Text(c.name).font(side > 120 ? .callout : .caption).lineLimit(1) }
                    Spacer(minLength: 0)
                }.padding(.horizontal, 6)
            }.buttonStyle(Tile(back: .clear)).frame(width: side).accessibilityLabel("Watch \(c.number) \(c.name)")
            if edge > 0 { chevron(.earlier(c.id), "chevron.left", there: start > first) } else { Color.clear.frame(width: gap) }
            HStack(spacing: 0) {
                let all = pieces(slots(c), start: start, end: end, room: room)
                if all.isEmpty { Text("No listings").font(.callout).foregroundStyle(.secondary).padding(.leading, 8).frame(width: room, alignment: .leading) }
                ForEach(all) { p in
                    if let s = p.slot { cell(s, now: now, early: s.from < start).frame(width: max(p.width - gap, 1)).padding(.trailing, min(gap, max(p.width - 1, 0))) } else { Color.clear.frame(width: p.width) }
                }
            }.frame(width: room, alignment: .leading)
            if edge > 0 { chevron(.later(c.id), "chevron.right", there: true) }
            Spacer(minLength: 0)
        }
        .frame(height: tall)
        #if os(tvOS)
        .focusSection()
        #endif
        .task(id: c.id) { await fetch(c) }
    }
    private func chevron(_ spot: Spot, _ image: String, there: Bool) -> some View {
        Group { if there { Button {} label: { Image(systemName: image).font(.caption).frame(maxWidth: .infinity) }.buttonStyle(Tile(back: .clear)).focused($focus, equals: spot).accessibilityHidden(true) } else { Color.clear } }.frame(width: edge)
    }
    private func cell(_ s: Slot, now: Double, early: Bool) -> some View {
        let plan = Plan(s, in: server.plans), on = s.from <= now && s.to > now
        return Button { one = s } label: {
            VStack(alignment: .leading, spacing: 1) {
                HStack(spacing: 6) {
                    if plan.marked { Image(systemName: plan.tape == nil ? "circle" : "circle.fill").font(.caption2.bold()).foregroundStyle(.red) }
                    Text(s.title).font(.callout.weight(on ? .semibold : .regular)).lineLimit(1)
                }
                if !s.which.isEmpty { Text(s.which).font(.caption).opacity(0.7).lineLimit(1) }
            }.padding(.horizontal, 8).frame(maxWidth: .infinity, alignment: .leading)
        }
        .buttonStyle(Tile(back: plan.marked ? .red.opacity(0.22) : .secondary.opacity(on ? 0.32 : 0.14)))
        .focused($focus, equals: .show(s.id))
        .accessibilityLabel([s.title, s.which, "\(time(s.from)) to \(time(s.to))", plan.tape != nil ? "being recorded" : plan.marked ? "will be recorded" : ""].filter { !$0.isEmpty }.joined(separator: ", "))
    }

    private struct Piece: Identifiable { let id: Double, slot: Slot?, width: CGFloat }
    /// What a channel shows between two moments, with holes where the guide has nothing.
    private func pieces(_ all: [Slot], start: Double, end: Double, room: CGFloat) -> [Piece] {
        var out: [Piece] = [], at = start
        for s in all where s.to > at && s.from < end {
            if s.from > at { out.append(Piece(id: at - 0.5, slot: nil, width: room * (s.from - at) / (end - start))); at = s.from }
            let to = min(s.to, end)
            out.append(Piece(id: s.from, slot: s, width: room * (to - at) / (end - start)))
            at = to
        }
        return out
    }

    private func fetch(_ c: Channel) async {
        guard !c.guide.isEmpty, let base = server.base else { return }
        if let f = full[c.id], Date().timeIntervalSince(f.at) < 600 { return }
        guard let d = try? await Server.read(base.appending(path: "api/shows/\(c.id)")), let s = try? JSONDecoder().decode([Told].self, from: d), !Task.isCancelled else { return }
        full[c.id] = (Date(), s.sorted { $0.from < $1.from })
    }
}

/// A flat button, which is white while a remote is on it.
private struct Tile: ButtonStyle {
    let back: Color
    func makeBody(configuration c: Configuration) -> some View { Face(back: back, pressed: c.isPressed, label: c.label) }
    private struct Face<L: View>: View {
        @Environment(\.isFocused) private var focused
        let back: Color, pressed: Bool, label: L
        var body: some View {
            label.frame(maxHeight: .infinity).foregroundStyle(focused ? Color.black : Color.primary)
                .background(focused ? Color.white : back, in: RoundedRectangle(cornerRadius: 6)).opacity(pressed ? 0.6 : 1).contentShape(Rectangle())
        }
    }
}

/// A show from the guide: what it's about, and whether it's recorded.
struct ShowPage: View {
    @EnvironmentObject var server: Server
    @Environment(\.dismiss) private var dismiss
    let slot: Slot, shows: [Told]?, watch: () -> Void
    @State private var busy = false
    @State private var wrong: String?

    private var told: Told? { slot.told ?? shows?.first { $0.from == slot.from && $0.title == slot.title } }
    private var over: Bool { slot.to <= Date().timeIntervalSince1970 }

    var body: some View {
        let plan = Plan(slot, in: server.plans), may = server.plans?.may_change == true, shared = plan.item?.why == "shared"
        #if os(tvOS)
        VStack(alignment: .leading, spacing: 30) { about(plan); buttons(plan, may: may, shared: shared) }.frame(maxWidth: 1200, alignment: .leading).padding(60)
        #else
        NavigationStack {
            ScrollView { VStack(alignment: .leading, spacing: 20) { about(plan); buttons(plan, may: may, shared: shared) }.frame(maxWidth: .infinity, alignment: .leading).padding(20) }
                .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Close") { dismiss() } } }
        }.presentationDetents([.medium, .large])
        #endif
    }

    private func about(_ plan: Plan) -> some View {
        HStack(alignment: .top, spacing: 20) {
            if let p = told?.picture, !p.isEmpty, let url = URL(string: p, relativeTo: server.base) {
                #if os(tvOS)
                AsyncImage(url: url) { i in i.image?.resizable().scaledToFit() }.frame(width: 240, height: 360, alignment: .top)
                #else
                AsyncImage(url: url) { i in i.image?.resizable().scaledToFit() }.frame(width: 100, height: 150, alignment: .top)
                #endif
            }
            VStack(alignment: .leading, spacing: 8) {
                Text(slot.title).font(.title2.bold())
                if !slot.which.isEmpty { Text(slot.which).font(.headline) }
                Text("\(slot.channel.number) \(slot.channel.name) \u{b7} \(day.string(from: Date(timeIntervalSince1970: slot.from))) to \(time(slot.to))").foregroundStyle(.secondary)
                if let m = told?.more, !m.isEmpty { Text(m).foregroundStyle(.secondary) }
                if let a = told?.about, !a.isEmpty { Text(a) }
                let s = says(plan)
                if !s.isEmpty { Text(s).font(.callout.weight(.semibold)).padding(.top, 4) }
                if let wrong { Text(wrong).foregroundStyle(.red) }
            }
        }
    }

    private func says(_ p: Plan) -> String {
        var all: [String] = []
        if over { all.append("It's over.") } else if p.tape != nil { all.append("It's being recorded.") } else if let i = p.item {
            switch i.why {
            case "": all.append(i.clash ? "It will be recorded, but that's more at once than your provider allows. It starts as soon as a channel is free." : "It will be recorded.")
            case "shared": all.append("It's shared with you, so it can only be watched.")
            case "skipped": all.append("You took this one out.")
            case "had": all.append("It's recorded already, or comes earlier.")
            case "again": all.append("It's a repeat, so it's left out.")
            case "same": all.append("It's recorded from another channel.")
            default: break
            }
        } else if let w = p.part { all.append("It will be recorded with \(w.title.isEmpty ? w.name : w.title), \(time(w.from)) to \(time(w.to)).") }
        if let r = p.rule, p.item?.why != "shared" { all.append(r.channel.isEmpty ? "Every episode on any channel is recorded." : "Every episode on this channel is recorded.") }
        if waits(p) { all.append("Looking in the guide\u{2026}") }
        if server.plans?.may_change == false, !over { all.append("To record from here, turn on \u{201c}Let them change channels and recordings\u{201d} in Heparin's Settings, on its computer.") }
        return all.joined(separator: " ")
    }
    /// A new series is on, and its shows aren't found yet.
    private func waits(_ p: Plan) -> Bool { p.rule != nil && p.item == nil && p.tape == nil && !over && server.plans?.looking == true }

    @ViewBuilder private func buttons(_ p: Plan, may: Bool, shared: Bool) -> some View {
        let on = !over && slot.from <= Date().timeIntervalSince1970
        #if os(tvOS)
        let box = AnyLayout(HStackLayout(spacing: 30))
        #else
        let box = AnyLayout(VStackLayout(spacing: 10))
        #endif
        box {
            if may && !over && !shared {
                if let t = p.tape { button("Stop recording", "stop", ["id": t.id]) }
                else if let i = p.item { i.why.isEmpty ? button("Don't record", "skip", ["key": i.key, "skip": true]) : button("Record it", "skip", ["key": i.key, "skip": false]) }
                else if p.part == nil && !waits(p) { button("Record", "record", ["channel": slot.channel.id, "title": slot.title, "sub": told?.sub ?? "", "about": told?.about ?? "", "episode": told?.episode ?? "", "from": Int(slot.from), "to": Int(slot.to)]) }
                if let r = p.rule { button("End the series", "unrule", ["id": r.id]) } else { button("Every episode", "rule", ["title": slot.title, "channel": slot.channel.id]) }
            }
            if on { wide(Button { watch() } label: { label("Watch") }) }
            #if os(tvOS)
            Button("Close") { dismiss() }
            #endif
        }.disabled(busy)
    }
    private func label(_ text: String) -> some View {
        #if os(tvOS)
        Text(text)
        #else
        Text(text).frame(maxWidth: .infinity)
        #endif
    }
    private func wide(_ b: some View) -> some View {
        #if os(tvOS)
        b
        #else
        b.buttonStyle(.bordered).controlSize(.large)
        #endif
    }
    private func button(_ text: String, _ path: String, _ what: [String: Any]) -> some View {
        wide(Button { busy = true; Task { wrong = await server.change(path, what); busy = false } } label: { label(text) })
    }
}

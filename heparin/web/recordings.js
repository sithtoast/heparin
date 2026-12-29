"use strict";
let shelf = null, channels = [], everything = false, allPlanned = false, picked = null, editing = null, listed = null;
const WEEK = [1, 2, 3, 4, 5, 6, 7].map(d => new Date(2024, 0, d));
const dayName = new Intl.DateTimeFormat(undefined, { weekday: "short" }), dateName = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short" });

/** "Today, 20:00", or with the date. */
function when(t) {
  const d = new Date(t * 1000), days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 86400000);
  const name = { 0: "Today", 1: "Tomorrow", "-1": "Yesterday" }[days] || (d.getFullYear() === new Date().getFullYear() ? dateName.format(d) : d.toLocaleDateString());
  return `${name}, ${time(t)}`;
}
const lasts = ms => { const m = Math.round(ms / 60000); return ms < 60000 ? `${Math.round(ms / 1000)} s` : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`; };
const big = b => b < 1e9 ? `${Math.round(b / 1e6)} MB` : `${(b / 1e9).toFixed(1)} GB`;
const called = t => t.title || t.name || "Recording";
const more = t => [/^S\d/.test(t.episode) && t.episode, t.sub].filter(Boolean).join(" \u00b7 ");

async function change(path, what, done) {
  try { await send(path, what); await load(); if (done) toast(done); return true; }
  catch (e) { await load(); toast(`That didn't work: ${e.message}`, true); return false; }
}

function sure(what, text, yes) {
  $("surewhat").textContent = what; $("suretext").textContent = text; $("sureyes").textContent = yes;
  const d = $("sure"); d.returnValue = ""; d.showModal();
  return new Promise(r => d.addEventListener("close", () => r(d.returnValue === "yes"), { once: true }));
}

function row(name, sub, about, bad, ...does) {
  return make("li", {}, make("div", { class: "words" }, make("span", { class: "name", text: name }, ), sub && make("span", { class: "sub", text: sub }), make("span", { class: "on", text: about }), bad && make("span", { class: "bad", text: bad })), make("div", { class: "does" }, ...does));
}
const first = s => s && s[0].toUpperCase() + s.slice(1);

function draw() {
  const may = shelf.may_change, now = shelf.now, tapes = shelf.tapes;
  $("new").hidden = !may; $("manage").hidden = !may && !shelf.locked; $("settings").hidden = $("mine").hidden = $("log").hidden = !shelf.may_set && !shelf.locked;
  const free = shelf.free_mb, room = $("room");
  room.textContent = free === null ? "" : `${big(free * 1048576)} free${shelf.keep_free ? `. Recording stops at ${shelf.keep_free} GB` : ""}`;
  const tight = free !== null && free < (shelf.keep_free + 5) * 1024;
  $("trouble").hidden = !tight;
  if (tight) $("trouble").textContent = free <= shelf.keep_free * 1024 ? "There's no room to record. Make some, or choose another folder or a lower limit in Settings." : `There's only room for about ${lasts((free - shelf.keep_free * 1024) / 3000 * 3600000)} of HD. An hour takes around 3 GB.`;

  const going = tapes.filter(t => t.state === "recording");
  $("runningbox").hidden = !going.length;
  $("running").replaceChildren(...going.map(t => row(called(t), more(t), `${t.name} \u00b7 until ${time(t.ends)} \u00b7 ${t.bytes ? `${lasts(t.ms)}, ${big(t.bytes)}` : "waiting for video"}`, first(t.trouble),
    t.ms > 3000 && make("button", { text: "Watch", onclick: () => film.open(t) }),
    may && make("button", { text: "Stop", onclick: async () => { if (await sure(`Stop recording ${called(t)}?`, t.bytes ? "What's recorded so far stays." : "Nothing is recorded yet.", "Stop recording")) change("/api/stop", { id: t.id }, "Stopped"); } }))));

  const q = plain($("search").value.trim());
  const all = tapes.filter(t => t.state !== "recording"), done = all.filter(t => !q || plain([called(t), t.sub, t.name, t.about].join(" ")).includes(q)).sort((a, b) => b.from - a.from);
  $("search").hidden = all.length < 8;
  $("done").replaceChildren(...(everything ? done : done.slice(0, 30)).map(t => {
    const at = kept(t), bad = t.state === "failed" ? `Not recorded: ${t.trouble}` : first(t.trouble);
    const r = row(called(t), more(t), t.state === "failed" ? `${t.name} \u00b7 ${when(t.from)}` : `${t.name} \u00b7 ${when(t.from)} \u00b7 ${lasts(t.ms)}, ${big(t.bytes)}`, bad,
      t.state === "done" && make("button", { class: "main", text: at ? "Go on watching" : "Watch", onclick: () => film.open(t) }),
      t.state === "done" && make("a", { class: "button", href: `/recording/${t.id}.ts?save`, text: "Save", download: "" }),
      may && make("button", { text: t.state === "failed" ? "Clear" : "Delete", onclick: async () => { if (t.state === "failed" || await sure(`Delete ${called(t)}?`, `${more(t) ? more(t) + ". " : ""}The file is deleted for good.`, "Delete")) { film.gone(t); change("/api/delete", { id: t.id }, t.state === "failed" ? "" : "Deleted"); } } }));
    if (t.about) r.firstChild.append(make("details", {}, make("summary", { text: "About" }), make("p", { text: t.about })));
    if (at && t.ms) { const b = make("span", { class: "gone" }, make("i")); b.firstChild.style.width = Math.min(100, at / t.ms * 100000) + "%"; r.firstChild.append(b); }
    return r;
  }));
  if (!done.length) $("done").replaceChildren(make("li", { class: "none", text: all.length ? "No recording matches." : "Nothing is recorded yet." }));
  $("more").hidden = everything || done.length <= 30; $("more").textContent = `Show all ${done.length}`;

  const why = { skipped: "Taken out", had: "Recorded already, or comes earlier", again: "A repeat", same: "On another channel at the same time", shared: "Shared with you, so it can only be watched" };
  const on = new Set(tapes.map(t => t.key)), next = shelf.planned.filter(i => i.ends > now && !on.has(i.key) && !going.some(t => t.rule && t.rule === i.rule && t.channel === i.channel && Math.abs(t.from - i.from) < 1800));
  const left = next.some(i => i.why), list = next.filter(i => !i.why || $("left").checked);
  $("leftbox").hidden = !left;
  $("planned").replaceChildren(...(allPlanned ? list : list.slice(0, 20)).map(i => {
    const r = row(called(i), more(i), `${i.name || "A channel that's gone"} \u00b7 ${when(i.from)} to ${time(i.to)}${i.why ? ` \u00b7 ${why[i.why]}` : ""}`, i.clash && !i.why ? `More at once than your provider allows (${i.allowed}). It starts as soon as a channel is free, so its beginning may be missing.` : "",
      may && i.why !== "shared" && make("button", { text: i.why ? "Record it" : "Don't record", onclick: () => change("/api/skip", { key: i.key, skip: !i.why }, i.why ? "It's planned" : "Taken out") }));
    r.classList.toggle("off", !!i.why);
    return r;
  }));
  if (!list.length) $("planned").replaceChildren(make("li", { class: "none", text: shelf.looking && shelf.rules.length ? "Looking in the guide\u2026" : left ? "Nothing new is coming." : "Nothing is planned." }));
  $("moreplanned").hidden = allPlanned || list.length <= 20; $("moreplanned").textContent = `Show all ${list.length}`;

  $("rulebox").hidden = !shelf.rules.length;
  $("rules").replaceChildren(...shelf.rules.map(r => {
    const c = channels.find(x => x.id === r.channel), where = r.channel ? (c ? c.name : "a hidden channel") : "any channel", n = shelf.planned.filter(i => i.rule === r.id && !i.why).length;
    const days = r.days === 127 ? "every day" : WEEK.filter((d, k) => r.days >> k & 1).map(d => dayName.format(d)).join(", ");
    const clockTime = m => clock.format(new Date(2024, 0, 1, Math.floor(m / 60) % 24, m % 60));
    const about = r.timed ? `${where} \u00b7 ${days} \u00b7 ${clockTime(r.start)} to ${clockTime(r.start + r.length)}` : `On ${where}${r.new_only ? " \u00b7 only new episodes" : ""}`;
    return row(r.title, "", `${about}${r.keep ? ` \u00b7 keeps the newest ${r.keep}` : ""} \u00b7 ${n ? `${n} coming up` : "none in the guide now"}`, "",
      may && make("button", { text: "Edit", onclick: () => ask({ rule: r }) }),
      may && make("button", { text: "End", onclick: async () => { if (await sure(`Stop recording ${r.title} from now on?`, "What's recorded already stays.", "End it")) change("/api/unrule", { id: r.id }, "Ended"); } }));
  }));
  film.renew();
}

async function load() {
  clearTimeout(load.timer);
  try { shelf = await get("/api/recordings"); draw(); }
  catch (e) { $("trouble").hidden = false; $("trouble").textContent = `The recordings can't be loaded: ${e.message}`; }
  const soon = shelf && (shelf.looking || shelf.free_mb === null || shelf.tapes.some(t => t.state === "recording"));
  load.timer = setTimeout(() => document.hidden ? (load.late = true) : load(), soon ? 2000 : 10000);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && load.late) { load.late = false; load(); } });

/* What to record */
const two = n => String(n).padStart(2, "0");
const way = () => document.querySelector("input[name=way]:checked").value;
function choose(c) {
  picked = c;
  $("chosen").textContent = c ? `${c.number}  ${c.name}` : way() === "series" ? "Any channel" : "";
  $("channels").replaceChildren(); $("channel").value = "";
  if (way() === "guide") listing();
}
function seek() {
  const q = plain($("channel").value.trim());
  const some = q || channels.length <= 8 ? channels.filter(c => !q || c.plain.includes(q) || c.number === q).slice(0, 8) : [];
  $("channels").replaceChildren(...some.map(c => make("li", {}, make("button", { type: "button", onclick: () => choose(c) }, make("span", { text: c.name }), make("small", { text: c.number })))), ...(q && !some.length ? [make("li", { text: "No channel matches." })] : []));
}
function kindOfWay() {
  const w = way();
  for (const f of document.querySelectorAll("[data-way]")) f.hidden = f.dataset.way !== w;
  $("ok").hidden = w === "guide"; $("wrong").textContent = "";
  $("channellabel").textContent = w === "series" ? "Only on this channel (or leave it for any)" : "Channel";
  $("keepbox").hidden = !(w === "series" || (w === "time" && $("repeat").checked));
  $("days").hidden = !$("repeat").checked; $("datebox").hidden = $("repeat").checked;
  if (!picked) choose(null); else if (w === "guide") listing();
}
/** Opens the form: for something new, perhaps on a channel, or to change a rule. */
function ask({ channel, rule } = {}) {
  editing = rule || null;
  const d = new Date(), t = m => { const x = new Date(d.getTime() + m * 60000); return `${two(x.getHours())}:${two(x.getMinutes())}`; };
  $("maketitle").textContent = rule ? `Change ${rule.title}` : "Record something"; $("ok").textContent = rule ? "Save" : "Record";
  $("ways").hidden = !!rule;
  for (const r of document.querySelectorAll("input[name=way]")) r.checked = r.value === (rule ? (rule.timed ? "time" : "series") : "time");
  $("title").value = rule && rule.timed ? rule.title : ""; $("series").value = rule && !rule.timed ? rule.title : ""; $("newonly").checked = !!rule && rule.new_only; $("keep").value = rule ? rule.keep : 0;
  $("repeat").checked = !!rule && rule.timed; $("repeat").disabled = !!rule;
  $("date").value = `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
  const at = m => `${two(Math.floor(m / 60) % 24)}:${two(m % 60)}`;
  $("from").value = rule && rule.timed ? at(rule.start) : t(0); $("to").value = rule && rule.timed ? at(rule.start + rule.length) : t(60);
  const days = rule && rule.timed ? rule.days : 1 << (d.getDay() + 6) % 7;
  $("days").replaceChildren(...WEEK.map((x, k) => make("label", {}, make("input", { type: "checkbox", value: 1 << k, checked: days >> k & 1 ? true : null }), make("span", { text: dayName.format(x) }))));
  picked = channels.find(c => c.id === (channel || (rule && rule.channel))) || null;
  kindOfWay(); choose(picked); if (!picked) seek();
  $("make").showModal();
}
/** What the chosen channel shows, day by day. */
async function listing() {
  const c = picked, box = $("shows"), says = $("guidesays");
  listed = c; box.replaceChildren();
  if (!c) { says.textContent = "Choose a channel to see what it shows."; return; }
  says.textContent = "Loading\u2026";
  let all;
  try { all = await get(`/api/shows/${c.id}`); } catch (e) { says.textContent = `The guide can't be loaded: ${e.message}`; return; }
  if (listed !== c || way() !== "guide") return;
  all.sort((a, b) => a[0] - b[0]);
  says.textContent = all.length ? "" : c.guide ? "The guide has nothing for this channel." : shelf.has_guide ? "This channel isn't in your guide. You can record it by time." : "There's no TV guide yet. You can put one in under Settings, or record by time.";
  let day = "";
  for (const [from, to, title, sub, about, episode] of all) {
    const d = dateName.format(new Date(from * 1000));
    if (d !== day) box.append(make("li", { class: "day", text: d }));
    day = d;
    const again = shelf.rules.some(r => !r.timed && plain(r.title) === plain(title));
    box.append(make("li", {}, make("span", {}, make("b", { text: `${time(from)}  ${title}` }), make("small", { text: [more({ sub, episode }), about].filter(Boolean).join(". ") })),
      make("button", { type: "button", text: "Record", "aria-label": `Record ${title} at ${time(from)}`, onclick: e => take("/api/record", { channel: c.id, title, sub, about, episode, from, to }, e.target) }),
      make("button", { type: "button", text: again ? "Series is on" : "Every episode", disabled: again || null, "aria-label": `Record every episode of ${title}`, onclick: e => take("/api/rule", { title, channel: c.id }, e.target) })));
  }
}
async function take(path, what, button) {
  button.disabled = true;
  try { await send(path, what); button.textContent = "Planned"; $("wrong").textContent = ""; load(); } catch (e) { button.disabled = false; $("wrong").textContent = first(e.message) + "."; }
}
async function submit(e) {
  e.preventDefault();
  const w = way(), no = t => { $("wrong").textContent = t; };
  if (w === "guide") return;
  if (!picked && w === "time") { $("channel").focus(); return no("Choose a channel."); }
  const id = editing ? editing.id : 0, keep = $("keep").valueAsNumber;
  if (!$("keepbox").hidden && !$("keep").checkValidity()) return no("How many to keep has to be a number from 0 to 10000.");
  let path = "/api/rule", what;
  if (w === "series") {
    if (!$("series").value.trim()) { $("series").focus(); return no("Put in the name of the series."); }
    what = { id, title: $("series").value.trim(), channel: picked ? picked.id : "", new_only: $("newonly").checked, keep };
  } else {
    const [a, b] = [$("from").value, $("to").value].map(v => v.split(":").map(Number)), title = $("title").value.trim() || picked.name;
    if (a.length < 2 || b.length < 2) return no("Put in when it begins and ends.");
    const start = a[0] * 60 + a[1], end = b[0] * 60 + b[1], length = (end - start + 1440) % 1440;
    if (!length) return no("It has to end at another time than it begins.");
    if ($("repeat").checked) {
      const days = [...$("days").querySelectorAll("input:checked")].reduce((n, x) => n + +x.value, 0);
      if (!days) return no("Choose at least one day.");
      what = { id, title, channel: picked.id, timed: true, days, start, length, keep };
    } else {
      const [y, m, d] = $("date").value.split("-").map(Number);
      if (!d) { $("date").focus(); return no("Put in the date."); }
      // What ends before it begins goes on past midnight.
      const from = new Date(y, m - 1, d, a[0], a[1]).getTime() / 1000, to = new Date(y, m - 1, d + (end < start ? 1 : 0), b[0], b[1]).getTime() / 1000;
      path = "/api/record"; what = { channel: picked.id, title, from, to, exact: true };
    }
  }
  $("ok").disabled = true;
  try { await send(path, what); $("make").close(); toast(editing ? "Saved" : "It's planned"); } catch (x) { no(first(x.message) + "."); }
  $("ok").disabled = false;
  load();
}

/* Playing */
const kept = t => { try { return +localStorage[`at:${t.id}`] || 0; } catch { return 0; } };
/** Plays a recording, also one that's still being made. The program gives it from any moment on. */
class Film {
  constructor(video) {
    this.video = video; this.turn = 0; this.tape = null;
    video.addEventListener("seeking", () => this.sought());
    video.addEventListener("waiting", () => this.hop());
    video.addEventListener("playing", () => this.say(""));
    video.addEventListener("error", () => { if (this.tape && video.getAttribute("src")) this.say("The browser couldn't play it. You can save the file and play it elsewhere."); });
    setInterval(() => { this.hop(); this.keep(); }, 1000);
  }
  say(text) { $("filmsays").textContent = text; }
  length() { return this.tape.ms / 1000; }
  keep() {
    const v = this.video;
    if (!this.tape || !this.ready || v.seeking) return;
    // What's nearly over is seen, and begins anew the next time.
    try { if (v.currentTime > 10 && v.currentTime < this.length() - 20) localStorage[`at:${this.tape.id}`] = Math.floor(v.currentTime); else if (v.currentTime >= this.length() - 20 && this.tape.state !== "recording") delete localStorage[`at:${this.tape.id}`]; } catch {}
  }
  gone(t) { if (this.tape && this.tape.id === t.id) this.close(); try { delete localStorage[`at:${t.id}`]; } catch {} }
  /** There's news about it: it may have grown. */
  renew() {
    const t = this.tape && shelf.tapes.find(x => x.id === this.tape.id);
    if (!t) return;
    this.tape = t;
    const s = this.source;
    if (s && s.readyState === "open" && this.buffer && !this.buffer.updating && this.length() > s.duration) s.duration = this.length();
  }
  close() {
    this.turn++; this.tape = null; this.ready = false;
    if (this.stop) this.stop.abort();
    this.video.removeAttribute("src"); this.video.load(); $("film").hidden = true;
  }
  async open(t, at = kept(t)) {
    if (this.tape) this.close();
    const Source = window.ManagedMediaSource || window.MediaSource, v = this.video;
    $("film").hidden = false; $("filmname").textContent = called(t) + (more(t) ? `: ${more(t)}` : "");
    $("again").hidden = !at; $("film").scrollIntoView({ block: "start" });
    this.tape = t; this.buffer = null; this.kind = ""; this.queue = []; this.wants = at;
    if (!Source) { v.src = v.canPlayType("application/vnd.apple.mpegurl") ? `/recording/${t.id}/index.m3u8` : `/recording/${t.id}.ts`; return; }
    if (window.ManagedMediaSource) v.disableRemotePlayback = true;
    this.say("Starting\u2026");
    const s = this.source = new Source(), address = URL.createObjectURL(s), turn = ++this.turn;
    v.src = address;
    await new Promise(r => s.addEventListener("sourceopen", r, { once: true }));
    URL.revokeObjectURL(address);
    if (turn !== this.turn) return;
    s.duration = Math.max(this.length(), 1);
    if (at) v.currentTime = at;
    this.fetch(at);
    v.play().catch(() => this.say("Press play to start."));
  }
  has(at) { const b = this.video.buffered; for (let i = 0; i < b.length; i++) if (at >= b.start(i) - 0.1 && at < b.end(i)) return true; return false; }
  ahead() { const b = this.video.buffered, at = this.video.currentTime; for (let i = 0; i < b.length; i++) if (at >= b.start(i) - 0.6 && at <= b.end(i)) return b.end(b.length - 1) - at; return 0; }
  sought() {
    const at = this.video.currentTime;
    if (!this.source || !this.tape || this.has(at)) return;
    // What's just about to come needn't be asked for.
    if (this.reach !== undefined && at >= this.from && at < this.reach + 8) return;
    clearTimeout(this.late); this.late = setTimeout(() => { if (this.tape && !this.has(this.video.currentTime)) this.fetch(this.video.currentTime); }, 150);
  }
  /** A short hole is where recording was interrupted. */
  hop() {
    const v = this.video, b = v.buffered;
    if (!this.tape || v.paused || v.seeking || v.readyState > 2) return;
    for (let i = 0; i < b.length; i++) if (b.start(i) > v.currentTime && b.start(i) - v.currentTime < 5) { v.currentTime = b.start(i) + 0.01; return; }
  }
  /** Until the buffer is free. */
  async free() { while (this.buffer && this.buffer.updating) await new Promise(r => this.buffer.addEventListener("updateend", r, { once: true })); }
  async fetch(at) {
    const turn = ++this.turn, v = this.video, mine = () => turn === this.turn;
    if (this.stop) this.stop.abort();
    const stop = this.stop = new AbortController();
    this.from = this.reach = at;
    let last = at;
    for (let tries = 0; mine(); tries++) {
      try {
        const r = await fetch(`/play/${this.tape.id}.mp4?at=${Math.floor(last * 1000)}`, { signal: stop.signal });
        if (!r.ok) throw new Error((await r.text()).trim());
        const base = Number(r.headers.get("X-Base")) / 90000;
        this.from = Math.min(at, Number(r.headers.get("X-Start")) / 1000);
        await this.free();
        if (this.buffer) this.buffer.abort();
        for await (const box of boxes(r.body)) {
          // Enough for a minute is enough. The program waits meanwhile.
          while (mine() && this.ahead() > 60) await new Promise(r => setTimeout(r, 500));
          await this.free();
          if (!mine()) return;
          this.append(box, base);
          await this.free();
          if (!mine()) return;
          this.ready = true; tries = 0;
          const b = v.buffered; for (let i = 0; i < b.length; i++) if (b.end(i) > this.reach && b.start(i) <= this.reach + 5) this.reach = b.end(i);
        }
        if (!mine()) return;
        last = this.reach;
        // It was still being recorded, and went on since.
        if (this.tape.state === "recording" || last < this.length() - 2) { await new Promise(r => setTimeout(r, 1000)); if (tries < 5) continue; }
        await this.free();
        if (mine() && this.source.readyState === "open") this.source.endOfStream();
        return;
      } catch (e) {
        if (!mine()) return;
        if (e.final || tries >= 5) { this.say(first(e.message) + "."); return; }
        await new Promise(r => setTimeout(r, 1000)); last = Math.max(at, this.reach - 1);
      }
    }
  }
  append(box, base) {
    const v = this.video, Source = window.ManagedMediaSource || window.MediaSource;
    if (box.kind && box.kind !== this.kind) {
      if (!Source.isTypeSupported(box.kind)) throw Object.assign(new Error("This browser can't play this kind of video"), { final: true });
      if (!this.buffer) this.buffer = this.source.addSourceBuffer(box.kind); else this.buffer.changeType(box.kind);
      this.kind = box.kind;
    }
    if (this.buffer.timestampOffset !== -base) this.buffer.timestampOffset = -base;
    try { this.buffer.appendBuffer(box.data); }
    catch (e) {
      if (e.name !== "QuotaExceededError") throw e;
      this.buffer.remove(0, Math.max(1, v.currentTime - 10)); this.buffer.addEventListener("updateend", () => { try { this.buffer.appendBuffer(box.data); } catch {} }, { once: true });
      return;
    }
    const b = v.buffered;
    if (b.length && v.currentTime - b.start(0) > 90) this.free().then(() => { if (this.buffer && !this.buffer.updating) this.buffer.remove(0, v.currentTime - 60); });
  }
}
const film = new Film($("video"));
$("close").addEventListener("click", () => { film.close(); draw(); });
$("back").addEventListener("click", () => { $("video").currentTime = Math.max(0, $("video").currentTime - 10); });
$("skip").addEventListener("click", () => { $("video").currentTime = Math.min(film.length() - 1, $("video").currentTime + 30); });
$("again").addEventListener("click", () => { $("again").hidden = true; $("video").currentTime = 0; });

$("new").addEventListener("click", () => ask());
$("cancel").addEventListener("click", () => $("make").close());
$("form").addEventListener("submit", submit);
$("channel").addEventListener("input", seek);
$("channel").addEventListener("focus", seek);
$("repeat").addEventListener("change", kindOfWay);
for (const r of document.querySelectorAll("input[name=way]")) r.addEventListener("change", kindOfWay);
$("search").addEventListener("input", draw); $("left").addEventListener("change", draw);
$("more").addEventListener("click", () => { everything = true; draw(); }); $("moreplanned").addEventListener("click", () => { allPlanned = true; draw(); });

(async () => {
  try { channels = (await get("/api/channels")).channels; for (const c of channels) c.plain = plain(c.name); } catch {}
  await load();
  const [what, id] = location.hash.slice(1).split("=");
  history.replaceState(null, "", location.pathname);
  if (what === "new" && shelf && shelf.may_change) ask({ channel: id });
})();

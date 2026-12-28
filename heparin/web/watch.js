"use strict";
/** With how much waiting, in seconds, it skips ahead. Channels that come in lumps often send half a minute at the start, and
 *  that's what gets them over their longest pauses. */
const far = cushion => cushion + (cushion > 5 ? 30 : 15);
/** With this much waiting while it's paused, it stops fetching, and is live again when it goes on. */
const ENOUGH = 60;

/** What the log is told about playing. If the program can't be reached it's told later. */
const notes = [];
let telling = false;
async function tell() {
  if (telling) return;
  telling = true;
  try {
    while (notes.length) {
      const n = notes[0], late = Math.round((Date.now() - n.at) / 1000);
      await fetch("/api/note", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: n.id, bad: n.bad, what: n.what + (late > 2 ? ` (${late} s ago)` : "") }) });
      notes.shift();
    }
  } catch {}
  telling = false;
}
setInterval(tell, 5000);

/** Plays one channel after the other. It keeps trying until it's told to stop. */
class Player {
  constructor(video, say) {
    this.video = video; this.say = say; this.turn = 0; this.id = null; this.tries = 0; this.halt = 0; this.went = false;
    video.addEventListener("playing", () => { this.tries = 0; this.say(""); this.moves(); });
    video.addEventListener("error", () => { if (this.live) this.live.fail(new Error("the browser couldn't play it")); });
    setInterval(() => this.look(), 500);
    video.addEventListener("waiting", () => { this.hop(); this.halts(); });
  }

  note(bad, what) { if (this.id === null) return; notes.push({ id: this.id, bad, what, at: Date.now() }); if (notes.length > 50) notes.shift(); tell(); }

  /** It stands still, though it should play. */
  halts(since = Date.now()) {
    if (this.halt || !this.wanted || !this.went) return;
    this.halt = since; this.left = this.live && this.live.ahead() > 0.3 ? this.live.ahead() : 0;
  }

  /** It plays, perhaps again. */
  moves() {
    this.went = true;
    const ms = this.halt ? Date.now() - this.halt : 0;
    this.halt = 0;
    if (ms >= 100) { this.stood++; this.note(true, `stood still for ${(ms / 1000).toFixed(1)} s${this.left ? `, though it had ${this.left.toFixed(1)} s of video left` : ", as it had no video left"}`); }
  }

  /** Counts for the log, and says how the last minute went. */
  count() {
    const q = this.video.getVideoPlaybackQuality ? this.video.getVideoPlaybackQuality() : { totalVideoFrames: 0, droppedVideoFrames: 0 }, now = Date.now();
    if (!this.since || q.totalVideoFrames < this.shown) { this.since = now; this.shown = q.totalVideoFrames; this.missed = q.droppedVideoFrames; this.least = Infinity; this.stood = 0; }
    this.least = Math.min(this.least, this.live.ahead());
    if (now - this.since < 60000) return;
    this.note(false, `in the last minute always had ${this.least.toFixed(1)} s or more left, stood still ${this.stood} times, and dropped ${q.droppedVideoFrames - this.missed} of ${q.totalVideoFrames - this.shown} pictures`);
    this.since = 0;
  }

  play(id) { this.stop(); this.id = id; this.tries = 0; this.wanted = true; this.go(this.turn); }

  stop() {
    this.turn++; this.id = null; this.wanted = this.idle = this.went = false; this.halt = this.since = 0;
    if (this.live) this.live.end();
    this.live = null;
  }

  async go(turn) {
    while (turn === this.turn) {
      this.say("Starting\u2026");
      const news = this.listen(turn);
      let why = "";
      try { await this.stream(turn); why = "The channel stopped."; } catch (e) { why = e.message; if (e.final) { clearInterval(news); if (turn === this.turn) { this.note(true, `can't go on: ${why}`); this.say(why); } return; } }
      clearInterval(news);
      if (turn !== this.turn) return;
      if (this.idle) { await new Promise(r => { this.wake = r; }); this.idle = false; continue; }
      this.tries++;
      this.halts(); this.since = 0;
      this.note(true, `broke off: ${why.replace(/\.$/, "")}. It tries again (${this.tries})`);
      this.say(this.tries > 1 ? `${why[0].toUpperCase()}${why.slice(1).replace(/\.$/, "")}. Trying again\u2026` : "Starting again\u2026");
      await new Promise(r => setTimeout(r, Math.min(500 * this.tries, 5000)));
    }
  }

  /** While nothing plays, says how the channel is doing. */
  listen(turn) {
    const id = this.id;
    return setInterval(async () => {
      if (turn !== this.turn || this.video.readyState > 2) return;
      try { const s = await get(`/api/state/${id}`); if (turn === this.turn && this.video.readyState <= 2 && s.trouble) this.say(`The source has trouble: ${s.trouble}. Trying again\u2026`); } catch {}
    }, 1500);
  }

  async stream(turn) {
    const Source = window.ManagedMediaSource || window.MediaSource, video = this.video;
    if (!Source) throw Object.assign(new Error("This browser can't play live TV. A newer one can."), { final: true });
    // Without this, iPhones don't let a page feed the player.
    if (window.ManagedMediaSource) video.disableRemotePlayback = true;
    const source = new Source(), stop = new AbortController(), queue = [];
    let buffer = null, kind = "", wrong = null, wake = null, begun = false;
    const live = this.live = {
      fail: e => { wrong = wrong || e; stop.abort(); if (wake) wake(); },
      end: () => live.fail(new Error("stopped")),
      // What this channel needs to have waiting, as some come in lumps.
      cushion: 4,
      ahead: () => { const b = video.buffered; return b.length ? b.end(b.length - 1) - video.currentTime : 0; },
    };
    const address = URL.createObjectURL(source);
    video.src = address;
    try {
      await new Promise((ok, no) => { source.addEventListener("sourceopen", ok, { once: true }); setTimeout(() => no(new Error("the browser didn't start")), 10000); });
      const r = await fetch(`/watch/${this.id}.mp4`, { signal: stop.signal });
      if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);

      live.cushion = Math.max(4, (Number(r.headers.get("X-Cushion")) || 0) / 1000);

      const pump = () => {
        if (wrong || !queue.length || (buffer && buffer.updating) || source.readyState !== "open") return;
        const next = queue[0];
        try {
          if (next.kind && next.kind !== kind) {
            if (!Source.isTypeSupported(next.kind)) throw Object.assign(new Error(`This browser can't play this kind of video (${next.kind.split('"')[1]}).`), { final: true });
            if (!buffer) { buffer = source.addSourceBuffer(next.kind); buffer.addEventListener("updateend", () => { ready(); pump(); }); buffer.addEventListener("error", () => live.fail(new Error("the browser couldn't read it"))); }
            else buffer.changeType(next.kind);
            kind = next.kind;
          }
          buffer.appendBuffer(next.data);
          queue.shift();
        } catch (e) {
          if (e.name !== "QuotaExceededError") { live.fail(e); return; }
          const old = video.currentTime - 5;
          if (video.buffered.length && old > video.buffered.start(0)) buffer.remove(0, old); else setTimeout(pump, 500);
        }
      };
      const ready = () => {
        const b = video.buffered;
        if (!b.length) return;
        if (!begun) {
          begun = true;
          video.currentTime = b.start(0) + 0.01;
          if (this.wanted) video.play().catch(e => { if (e.name === "NotAllowedError") this.blocked(); });
        }
        // What was seen isn't needed any more.
        if (video.currentTime - b.start(0) > 60 && !buffer.updating) buffer.remove(0, video.currentTime - 20);
      };
      live.pump = pump;

      for await (const box of boxes(r.body)) {
        if (wrong) break;
        queue.push(box);
        pump();
        if (video.paused && begun && live.ahead() > ENOUGH) { this.idle = !this.wanted; if (this.idle) break; }
      }
      if (wrong) throw wrong;
    } catch (e) {
      throw wrong || e;
    } finally {
      stop.abort();
      if (this.live === live && !this.idle) this.live = null;
      if (this.turn === turn && !this.idle) { video.removeAttribute("src"); video.load(); }
      URL.revokeObjectURL(address);
    }
  }

  blocked() { this.note(false, "may not start by itself in this browser, and waits for a click"); this.wanted = false; this.say(""); label(); }

  pause() { this.note(false, "was paused with its button"); this.wanted = false; this.halt = this.since = 0; this.video.pause(); }

  go_on() {
    this.wanted = true; $("start").hidden = true;
    if (this.idle) { this.video.removeAttribute("src"); this.video.load(); if (this.wake) this.wake(); return; }
    this.since = 0;
    if (this.live && this.live.ahead() > far(this.live.cushion)) this.near(true);
    this.video.play().catch(() => {});
  }

  /** Goes closer to live: after a pause, or because it fell behind. */
  near(paused) {
    const v = this.video, b = v.buffered;
    if (!b.length) return;
    const to = Math.max(b.start(b.length - 1), b.end(b.length - 1) - this.live.cushion);
    this.note(!paused, `skipped ${(to - v.currentTime).toFixed(1)} s, ${paused ? "going on after a pause" : "as it was that much too far behind"}`);
    v.currentTime = to;
  }

  /** Jumps a hole as soon as playing gets to it, as around adverts. What comes is in order, so a hole never fills. */
  hop() {
    const v = this.video, b = v.buffered;
    if (!this.live || v.paused || v.seeking) return;
    for (let i = 0; i + 1 < b.length; i++) if (Math.abs(b.end(i) - v.currentTime) < 0.2) { this.note(true, `jumped a hole of ${(b.start(i + 1) - b.end(i)).toFixed(2)} s`); v.currentTime = b.start(i + 1) + 0.01; return; }
  }

  /** Gets over holes that are left, and catches up after a hiccup. */
  look() {
    const v = this.video, b = v.buffered;
    if (this.live && this.live.pump) this.live.pump();
    if (!this.live || v.paused || v.seeking || !b.length) { this.stuck = 0; return; }
    if (v.currentTime === this.was) {
      if (++this.stuck >= 2) this.halts(Date.now() - 1000);
      if (this.stuck >= 2) for (let i = 0; i < b.length; i++) if (b.start(i) > v.currentTime) { v.currentTime = b.start(i) + 0.01; break; }
    } else { this.stuck = 0; if (this.halt && v.readyState > 2) this.moves(); }
    this.count();
    this.was = v.currentTime;
    if (this.live.ahead() > far(this.live.cushion)) this.near(false);
  }
}

let channels = [], soon = {}, shown = [], playing = null;
const video = $("video"), says = $("says");
const player = new Player(video, text => { says.textContent = text; says.hidden = !text; });

const list = new Rows($("list"), 64, c => {
  const on = current(soon[c.guide])[0], now = Date.now() / 1000;
  const bar = on && make("span", { class: "gone" }, make("i"));
  if (bar) bar.firstChild.style.width = Math.max(0, Math.min(100, (now - on[0]) / (on[1] - on[0]) * 100)) + "%";
  return make("button", { class: "channel", "data-part": "row", "aria-current": playing && c.id === playing.id ? "true" : null, onclick: () => watch(c) },
    make("span", { class: "number", text: c.number }), logo(c),
    make("span", { class: "words" }, make("span", { class: "name", text: c.name }), on && make("span", { class: "on", text: on[2] }), bar));
});

function sift() {
  const q = plain($("search").value.trim()), g = $("group").value;
  shown = channels.filter(c => (!g || c.group === g) && (!q || c.plain.includes(q) || c.number === q || current(soon[c.guide]).slice(0, 1).some(s => plain(s[2]).includes(q))));
  list.set(shown);
  $("list").classList.toggle("empty", !shown.length);
  if (!shown.length) list.inner.replaceChildren(channels.length ? make("p", { text: "No channel or show matches." }) : setUp ? make("p", { text: "There are no channels yet." }) : maySet ? make("p", {}, make("a", { href: "/settings", text: "Put in your playlist" }), document.createTextNode(" to get your channels.")) : make("p", { text: "There's no playlist yet. It can be put in on the computer that this program runs on." }));
}

function about() {
  if (!playing) return;
  $("name").textContent = `${playing.number}  ${playing.name}`;
  const next = current(soon[playing.guide]).slice(0, 4);
  $("shows").replaceChildren(...next.map(s => make("li", {}, make("time", { text: s[0] * 1000 <= Date.now() ? `until ${time(s[1])}` : time(s[0]) }), make("span", { text: s[2] }))));
}

function watch(c) {
  playing = c;
  history.replaceState(null, "", "#" + c.id);
  document.title = `${c.name} \u2013 Heparin`;
  $("about").hidden = $("controls").hidden = false; $("start").hidden = true;
  about(); list.again(); list.reveal(shown.indexOf(c)); taping();
  player.play(c.id);
}

/** Says whether this channel is being recorded. */
async function taping() {
  if (!playing) return;
  const c = playing;
  try {
    const all = await get("/api/recordings"), t = all.tapes.find(x => x.channel === c.id && x.state === "recording");
    if (c !== playing) return;
    $("taped").textContent = t ? `Recording until ${time(t.ends)}` : "";
  } catch {}
}
/** Offers what can be recorded of this channel now. */
function offer() {
  const c = playing, now = Math.floor(Date.now() / 1000), next = current(soon[c.guide]).slice(0, 4), box = $("offers");
  const take = (path, what, done) => async () => {
    try { await send(path, what); $("recording").close(); toast(done); setTimeout(taping, 1200); } catch (e) { $("recordwrong").textContent = e.message[0].toUpperCase() + e.message.slice(1) + "."; }
  };
  $("recordname").textContent = `Record ${c.name}`; $("recordwrong").textContent = "";
  $("recordmore").href = "/recordings#new=" + c.id;
  box.replaceChildren(...next.map(s => make("li", {}, make("button", { onclick: take("/api/record", { channel: c.id, title: s[2], from: s[0], to: s[1] }, `${s[2]} is planned`) }, make("span", { text: s[2] }), make("small", { text: s[0] <= now ? `now, until ${time(s[1])}` : `${time(s[0])} to ${time(s[1])}` })))),
    ...[30, 60, 120, 180].map(m => make("li", {}, make("button", { onclick: take("/api/record", { channel: c.id, title: c.name, from: now, to: now + m * 60, exact: true }, `Recording until ${time(now + m * 60)}`) }, make("span", { text: m < 60 ? `The next ${m} minutes` : m === 60 ? "The next hour" : `The next ${m / 60} hours` }), make("small", { text: `until ${time(now + m * 60)}` })))));
  $("recording").showModal();
}

/** One channel up or down in the list. */
function step(by) {
  if (!shown.length) return;
  const at = playing ? shown.findIndex(c => c.id === playing.id) : -1;
  watch(shown[at < 0 ? 0 : (at + by + shown.length) % shown.length]);
}

let setUp = true, maySet = false;
async function load() {
  try {
    const got = await get("/api/channels");
    channels = got.channels; for (const c of channels) c.plain = plain(c.name);
    $("manage").hidden = $("record").hidden = !got.may_change; $("settings").hidden = $("log").hidden = !got.may_set; setUp = got.set_up; maySet = got.may_set;
    groups($("group"), channels);
    if (playing) playing = channels.find(c => c.id === playing.id) || playing;
    if (!channels.length && got.reading) setTimeout(load, 1500);
  } catch (e) { if (!channels.length) { says.hidden = false; says.textContent = `The channels can't be loaded: ${e.message}`; setTimeout(load, 5000); } }
  sift(); about();
}
async function guide() { try { soon = await get("/api/soon"); } catch {} sift(); about(); }

$("record").addEventListener("click", offer);
$("recordcancel").addEventListener("click", () => $("recording").close());
$("search").addEventListener("input", sift);
$("group").addEventListener("change", sift);
$("start").addEventListener("click", () => player.go_on());
$("pause").addEventListener("click", () => player.wanted ? player.pause() : player.go_on());
$("mute").addEventListener("click", () => { video.muted = !video.muted; });
$("volume").addEventListener("input", e => { video.volume = +e.target.value; video.muted = false; });
const full = () => {
  const s = $("screen");
  const own = () => { try { video.webkitEnterFullscreen(); return true; } catch { return false; } };
  if (document.fullscreenElement) document.exitFullscreen();
  // Phones and tablets have a player of their own for it.
  else if (matchMedia("(hover: none)").matches && video.webkitSupportsFullscreen && own()) return;
  else if (s.requestFullscreen) s.requestFullscreen().catch(e => { if (!own()) { $("full").textContent = "No full screen here"; $("full").title = e.message; } });
  else own();
};
$("full").addEventListener("click", full);
video.addEventListener("dblclick", full);
$("small").hidden = !document.pictureInPictureEnabled;
$("small").addEventListener("click", () => (document.pictureInPictureElement ? document.exitPictureInPicture() : video.requestPictureInPicture()).catch(() => {}));
const label = () => { $("pause").textContent = player.wanted ? "Pause" : "Play"; $("start").hidden = player.wanted || player.id === null; $("mute").textContent = video.muted ? "Sound on" : "Mute"; };
for (const e of ["play", "pause", "volumechange", "playing"]) video.addEventListener(e, label);
video.addEventListener("volumechange", () => { try { localStorage.volume = video.volume; } catch {} });
try { if (localStorage.volume !== undefined) $("volume").value = video.volume = +localStorage.volume; } catch {}
let stopped = 0, small = 0;
// iPhones pause around the moment that full screen ends, before or after it. What was playing goes on.
video.addEventListener("webkitendfullscreen", () => { small = Date.now(); if (player.wanted || small - stopped < 1500) setTimeout(() => player.go_on(), 300); });
// The small window and headphones have buttons of their own.
video.addEventListener("pause", () => { if (!video.ended && player.live && video.readyState > 2) { if (player.wanted) stopped = Date.now(); if (player.wanted && Date.now() - small < 2000) setTimeout(() => player.go_on(), 300); else { if (player.wanted) player.note(false, "was paused by the browser, headphones or the keyboard"); player.wanted = false; } } label(); });
video.addEventListener("play", () => { if (!player.wanted) player.go_on(); });
let still = 0;
const stir = () => { $("screen").classList.add("stirred"); clearTimeout(still); still = setTimeout(() => $("screen").classList.remove("stirred"), 2500); };
// Safari on phones drops a tap when the page changes under the finger, so there the controls only come after it.
for (const e of ["pointermove", "pointerdown"]) $("screen").addEventListener(e, x => { if (x.pointerType !== "touch") stir(); });
for (const e of ["click", "focusin"]) $("screen").addEventListener(e, stir);
document.addEventListener("keydown", e => {
  if ($("recording").open || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
  const does = { ArrowDown: () => step(1), ArrowUp: () => step(-1), PageDown: () => step(1), PageUp: () => step(-1), f: full, m: () => { video.muted = !video.muted; } }[e.key];
  if (does) { e.preventDefault(); does(); }
});

(async () => {
  await load(); await guide();
  const c = channels.find(x => x.id === location.hash.slice(1));
  if (c) watch(c);
  setInterval(() => { if (!document.hidden) { if (shown.length) list.again(); about(); taping(); } }, 60000);
  setInterval(() => { load(); guide(); }, 900000);
})();

"use strict";
/** With how much waiting, in seconds, it skips ahead. Channels that come in lumps often send half a minute at the start, and
 *  that's what gets them over their longest pauses. */
const far = cushion => cushion + (cushion > 5 ? 30 : 15);
/** With this much waiting while it's paused, it stops fetching, and is live again when it goes on. */
const ENOUGH = 60;

/** In the past, it fetches this many seconds ahead. */
const AHEAD = 30;
/** This page's mark, with which it keeps a channel going while it's paused or behind. */
const MARK = [...crypto.getRandomValues(new Uint8Array(12))].map(n => (n % 36).toString(36)).join("");

/** What the program keeps of a channel. Every moment in it has the time of day when it was on, in milliseconds. */
class Kept {
  constructor(id) { this.id = id; this.parts = new Map(); this.pieces = []; this.at = 0; }
  /** `hold`: the page is paused or behind, so the channel has to go on. */
  async load(hold) {
    const got = await get(`/live/${this.id}/kept.json${hold ? "?" + MARK : ""}`);
    this.parts = new Map(got.parts.map(p => [p.number, p]));
    this.pieces = got.pieces.map(([number, part, base, lasts, key]) => { const p = this.parts.get(part); return { number, part, key, from: p.wall + (base - p.base) / 90, to: p.wall + (base + lasts - p.base) / 90 }; });
    this.at = Date.now();
  }
  get from() { return this.pieces.length ? this.pieces[0].from : 0; }
  /** The end, as it should be by now. */
  get to() { return this.pieces.length ? this.pieces[this.pieces.length - 1].to + Math.min(Date.now() - this.at, 20000) : 0; }
  /** The moment of a time in the stream that program `run` made. */
  moment(run, seconds) {
    let found = null;
    for (const p of this.parts.values()) if (p.run === run && (!found || seconds * 90000 >= p.base)) found = p;
    return found ? found.wall + (seconds * 90000 - found.base) / 90 : null;
  }
  /** Where to begin, to see `at`. */
  place(at) {
    let i = this.pieces.findIndex(p => p.to > at);
    if (i < 0) i = this.pieces.length - 1;
    while (i > 0 && !this.pieces[i].key) i--;
    return i;
  }
}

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

/** What went wrong when the browser refused a video, with what it says about that itself. */
function refused(video, what = "the browser couldn't play it") {
  const e = video.error, said = e ? String(e.message || "") : "";
  // Firefox puts the whole name of a function in the middle.
  const code = (said.match(/NS_ERROR_\w+/) || [""])[0], last = said.split(/\): |\n/).pop().replace(/\s+/g, " ").trim();
  const detail = [code, last.includes(code) && code ? "" : last].filter(Boolean).join(", ").slice(0, 160);
  return Object.assign(new Error(what), { refused: true, detail: detail || (e ? `error ${e.code}` : "") });
}
/** So many refusals within a minute, and it takes its time with the next try. */
const REFUSALS = 4, REST = 30000;
/** What to do about it. Firefox has no decoder for H.264 of its own on Linux, and what Fedora comes with can't do what many channels send. */
function advice(kind) {
  const who = navigator.userAgent, fox = /Firefox\//.test(who) && /Linux/.test(who) && !/Android/.test(who);
  return fox && /avc1/.test(kind)
    ? "Firefox can\u2019t decode this channel\u2019s H.264 video with the decoder this computer has. On Fedora, install libavcodec-freeworld from RPM Fusion, then start Firefox again."
    : "This browser can\u2019t decode this channel\u2019s video. Another browser may be able to.";
}

/** Plays one channel after the other. It keeps trying until it's told to stop. */
class Player {
  constructor(video, say) {
    this.video = video; this.say = say; this.turn = 0; this.id = null; this.tries = 0; this.halt = 0; this.went = false;
    video.addEventListener("playing", () => { this.tries = 0; this.say(""); this.moves(); });
    video.addEventListener("error", () => { if (this.live) this.live.fail(refused(video)); });
    setInterval(() => this.look(), 500);
    setInterval(() => this.ask(), 1000);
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

  play(id) { this.stop(); this.id = id; this.tries = 0; this.wanted = true; this.at = null; this.run = this.kind = ""; this.refusals = []; this.kept = new Kept(id); this.asked = 0; this.go(this.turn); }

  /** Learns now and then what's kept, and says that it's still needed. */
  async ask() {
    const k = this.kept, hold = !this.wanted || this.at !== null;
    if (this.id === null || !rewind || this.asking || Date.now() < this.asked + (!k.pieces.length ? 2000 : hold ? 8000 : 15000)) return;
    this.asking = true;
    try { await k.load(hold); this.holds = this.holds || hold; } catch {}
    this.asking = false; this.asked = Date.now();
  }
  /** Lets go of what it kept going. */
  leave() { if (this.holds && this.id !== null) fetch(`/live/${this.id}/leave?${MARK}`, { keepalive: true }).catch(() => {}); this.holds = false; }

  /** The moment that's on the screen, or null if that isn't known. */
  moment() {
    if (this.id === null || !this.kept) return null;
    if (this.at !== null) return this.live && this.live.begun ? this.live.origin + this.video.currentTime * 1000 : this.at;
    return this.run && this.video.readyState ? this.kept.moment(this.run, this.video.currentTime) : null;
  }
  /** From when to when it can be seen, and where it is. Nothing if it can't go back. */
  range() {
    const v = this.video;
    if (this.native) { const s = v.seekable; return s.length ? { from: s.start(0) * 1000, to: s.end(s.length - 1) * 1000, at: v.currentTime * 1000 } : null; }
    const at = this.moment();
    return at === null || !this.kept.pieces.length ? null : { from: Math.min(this.kept.from, at), to: Math.max(this.kept.to, at), at };
  }
  /** Whether it's further behind than it has to be. */
  behind() { const r = this.range(); return this.at !== null || !!(r && this.native && r.to - r.at > 20000) || !!(this.live && this.live.ahead() > this.live.least + 8); }

  /** Goes to a moment. */
  seek(to) {
    const r = this.range(), v = this.video;
    if (!r) return;
    this.halt = this.since = 0;
    if (this.native) { v.currentTime = Math.max(r.from, Math.min(to, r.to - 6000)) / 1000; return; }
    if (to >= r.to - 3000 || (this.at === null && to > r.at && to >= r.at + (this.live ? this.live.ahead() : 0) * 1000)) { this.now(); return; }
    // The oldest is about to go.
    to = Math.max(to, r.from + (this.kept.pieces.length > 60 ? 6000 : 0));
    if (this.at === null) {
      const t = v.currentTime + (to - r.at) / 1000, b = v.buffered;
      if (this.live) for (let i = 0; i < b.length; i++) if (t > b.start(i) + 0.1 && t < b.end(i) && b.end(b.length - 1) - t < far(this.live.cushion) - 5) { v.currentTime = t; return; }
      this.past(to);
    } else if (this.live && this.live.jump) this.live.jump(to);
    else this.at = to;
  }
  /** Leaves the live stream, and plays from what's kept. */
  past(at) {
    this.note(false, `goes back to ${Math.round((Date.now() - at) / 1000)} s ago`);
    this.end(); this.at = at; this.tries = 0;
    this.go(this.turn);
  }
  /** Goes to live TV again. */
  now() {
    if (this.id === null) return;
    this.wanted = true;
    if (this.native) { const s = this.video.seekable; if (s.length) this.video.currentTime = s.end(s.length - 1) - 9; this.video.play().catch(() => {}); return; }
    if (this.at === null && this.live && !this.idle) { if (this.live.ahead() > this.live.least + 2) this.near(true); this.video.play().catch(() => {}); return; }
    this.note(false, "goes back to live TV");
    this.end(); this.leave(); this.at = null; this.tries = 0;
    this.go(this.turn);
  }
  /** Ends what plays, but stays with the channel. */
  end() {
    this.turn++; this.idle = this.went = false; this.halt = this.since = 0;
    if (this.live) this.live.end();
    this.live = null;
    if (this.wake) { this.wake(); this.wake = null; }
  }

  stop() {
    this.leave(); this.end(); this.id = null; this.wanted = this.native = false; this.at = null;
  }

  async go(turn) {
    while (turn === this.turn) {
      this.say("Starting\u2026");
      const news = this.listen(turn);
      let why = "", no = null;
      try { await (this.at === null ? this.stream(turn) : this.replay(turn)); why = "The channel stopped."; } catch (e) { why = e.message; no = e.refused ? e : null; if (e.final) { clearInterval(news); if (turn === this.turn) { this.note(true, `can't go on: ${why}`); this.say(why); } return; } }
      clearInterval(news);
      if (turn !== this.turn) return;
      if (this.idle) { await new Promise(r => { this.wake = r; }); this.idle = false; continue; }
      this.tries++;
      this.halts(); this.since = 0;
      const now = Date.now();
      this.refusals = no ? [...this.refusals.filter(t => t > now - 60000 - REST), now] : [];
      const rest = this.refusals.length >= REFUSALS;
      this.note(true, `broke off: ${why.replace(/\.$/, "")}${no && no.detail ? ` (${no.detail})` : ""}${no && this.kind ? `, ${this.kind.split('"')[1] || this.kind}` : ""}. It tries again (${this.tries})${rest ? `, but only in ${REST / 1000} s, as this keeps happening` : ""}`);
      if (rest) {
        this.say(`${advice(this.kind)} It tries again in half a minute.`);
        await new Promise(r => { setTimeout(r, REST); this.wake = r; }); this.wake = null;
        continue;
      }
      this.say(this.tries > 1 ? `${why[0].toUpperCase()}${why.slice(1).replace(/\.$/, "")}. Trying again\u2026` : "Starting again\u2026");
      await new Promise(r => setTimeout(r, Math.min(500 * this.tries, 5000)));
    }
  }

  /** While nothing plays, says how the channel is doing. */
  listen(turn) {
    const id = this.id; let known = false;
    return setInterval(async () => {
      const plays = this.video.readyState > 2;
      if (turn !== this.turn || (plays && known)) return;
      try {
        const s = await get(`/api/state/${id}`); if (turn !== this.turn) return;
        known = plays;
        if (s.stuck) { this.note(true, "can't play here, as it would need to be converted"); this.end(); this.say("Heparin can\u2019t convert this channel for browsers here; the log says why. Other players can play it, with the playlist from the Channels page."); return; }
        if (s.mute && this.mute !== id) { this.mute = id; toast("This channel\u2019s sound can\u2019t be converted for browsers, so it plays without sound. Other players have it."); }
        if (turn === this.turn && this.video.readyState <= 2 && s.trouble) this.say(`The source has trouble: ${s.trouble}. Trying again\u2026`); } catch {}
    }, 1500);
  }

  async stream(turn) {
    const Source = window.ManagedMediaSource || window.MediaSource, video = this.video;
    if (!Source) { await this.plainly(turn); return; }
    // Without this, iPhones don't let a page feed the player.
    if (window.ManagedMediaSource) video.disableRemotePlayback = true;
    const source = new Source(), stop = new AbortController(), queue = [];
    let buffer = null, kind = "", wrong = null, wake = null, begun = false;
    const live = this.live = {
      fail: e => { wrong = wrong || e; stop.abort(); if (wake) wake(); },
      end: () => live.fail(new Error("stopped")),
      // What this channel needs to have waiting, as some come in lumps.
      cushion: 4,
      // How far behind it started.
      least: 4,
      ahead: () => { const b = video.buffered; return b.length ? b.end(b.length - 1) - video.currentTime : 0; },
    };
    const address = URL.createObjectURL(source);
    video.src = address;
    try {
      await new Promise((ok, no) => { source.addEventListener("sourceopen", ok, { once: true }); setTimeout(() => no(new Error("the browser didn't start")), 10000); });
      const r = await fetch(`/watch/${this.id}.mp4`, { signal: stop.signal });
      if (!r.ok) throw new Error((await r.text()).trim() || `the server said ${r.status}`);

      live.cushion = Math.max(4, (Number(r.headers.get("X-Cushion")) || 0) / 1000);
      live.least = Math.min(live.cushion, Math.max(3, (Number(r.headers.get("X-Behind")) || 0) / 1000));
      this.run = r.headers.get("X-Run") || "";

      const pump = () => {
        if (wrong || !queue.length || (buffer && buffer.updating) || source.readyState !== "open") return;
        const next = queue[0];
        try {
          if (next.kind && next.kind !== kind) {
            if (!Source.isTypeSupported(next.kind)) throw Object.assign(new Error(`This browser can't play this kind of video (${next.kind.split('"')[1]}).`), { final: true });
            if (!buffer) { buffer = source.addSourceBuffer(next.kind); buffer.addEventListener("updateend", () => { ready(); pump(); }); buffer.addEventListener("error", () => live.fail(refused(video, "the browser couldn't read it"))); }
            else buffer.changeType(next.kind);
            kind = this.kind = next.kind;
          }
          buffer.appendBuffer(next.data);
          queue.shift();
        } catch (e) {
          if (e.name !== "QuotaExceededError") { live.fail(video.error ? refused(video) : e); return; }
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

  /** For browsers that pages can't feed: they fetch it themselves, as other players do. */
  async plainly(turn) {
    const v = this.video;
    if (!v.canPlayType("application/vnd.apple.mpegurl")) throw Object.assign(new Error("This browser can't play live TV. A newer one can."), { final: true });
    let live;
    try {
      await new Promise((_, no) => {
        live = this.live = { cushion: 9, least: 9, begun: true, fail: no, end: () => no(new Error("stopped")), ahead: () => { const b = v.buffered; return b.length ? b.end(b.length - 1) - v.currentTime : 0; } };
        this.native = true;
        v.src = `/live/${this.id}/index.m3u8`;
        v.play().catch(e => { if (e.name === "NotAllowedError") this.blocked(); });
      });
    } finally { if (this.live === live) this.live = null; if (this.turn === turn) { v.removeAttribute("src"); v.load(); } }
  }

  /** Plays what's kept, from `this.at` on. */
  async replay(turn) {
    const Source = window.ManagedMediaSource || window.MediaSource, video = this.video, kept = this.kept;
    if (window.ManagedMediaSource) video.disableRemotePlayback = true;
    const source = new Source(), stop = new AbortController(), address = URL.createObjectURL(source), wait = ms => new Promise(r => setTimeout(r, ms));
    let buffer = null, kind = "", wrong = null, part = 0, last = 0, target = this.at, fresh = true, piece = null;
    const live = this.live = {
      past: true, begun: false, cushion: 0, origin: 0,
      fail: e => { wrong = wrong || e; stop.abort(); },
      end: () => live.fail(new Error("stopped")),
      ahead: () => { const b = video.buffered, t = video.currentTime; for (let i = 0; i < b.length; i++) if (t >= b.start(i) - 0.2 && t <= b.end(i)) return b.end(b.length - 1) - t; return 0; },
      jump: to => {
        const t = (to - live.origin) / 1000, b = video.buffered;
        this.at = to;
        if (live.begun) for (let i = 0; i < b.length; i++) if (t >= b.start(i) && t < b.end(i) - 0.5) { video.currentTime = t; return; }
        target = to; fresh = true; live.begun = false;
        if (piece) piece.abort();
      },
    };
    const fetched = async name => {
      const one = piece = new AbortController(), quit = () => one.abort();
      stop.signal.addEventListener("abort", quit);
      try { const r = await fetch(`/live/${this.id}/${name}`, { signal: one.signal }); if (r.status === 404) return null; if (!r.ok) throw new Error((await r.text()).trim()); return await r.arrayBuffer(); }
      catch (e) { if (wrong) throw wrong; if (one.signal.aborted) return null; throw e; }
      finally { stop.signal.removeEventListener("abort", quit); piece = null; }
    };
    const settled = () => buffer && buffer.updating ? new Promise(r => buffer.addEventListener("updateend", r, { once: true })) : null;
    const put = async data => {
      for (let i = 0; ; i++) {
        await settled();
        if (wrong) throw wrong;
        try { buffer.appendBuffer(data); await settled(); return; }
        catch (e) { if (e.name !== "QuotaExceededError" || i > 60) throw e; if (video.currentTime > 6) { buffer.remove(0, video.currentTime - 5); await settled(); } await wait(500); }
      }
    };
    video.src = address;
    try {
      await new Promise((ok, no) => { source.addEventListener("sourceopen", ok, { once: true }); setTimeout(() => no(new Error("the browser didn't start")), 10000); });
      await kept.load(true); this.holds = true; this.asked = Date.now();
      if (!kept.pieces.length) throw new Error("nothing is kept of this channel yet");
      live.origin = kept.from - 3600000;
      while (!wrong) {
        if (fresh) {
          fresh = false;
          if (target < kept.from) { if (kept.from - target > 2000) this.note(false, `was behind for longer than is kept, and skips ${((kept.from - target) / 1000).toFixed(0)} s`); target = kept.from; }
          const i = kept.place(target);
          last = kept.pieces[i].number - 1;
          if (buffer) { await settled(); buffer.abort(); if (video.buffered.length) { buffer.remove(0, Infinity); await settled(); } part = 0; }
        }
        if (live.begun && live.ahead() > AHEAD) { await wait(300); continue; }
        const next = kept.pieces.find(p => p.number > last);
        if (!next) { await wait(700); if (Date.now() > kept.at + 1500) { await kept.load(true); this.asked = Date.now(); } continue; }
        if (next.part !== part) {
          const p = kept.parts.get(next.part), head = await fetched(`${p.start}.mp4`);
          if (fresh || wrong) continue;
          if (!head) { await kept.load(true); await wait(300); continue; }
          const k = kindOf(new Uint8Array(head));
          if (k !== kind) {
            if (!Source.isTypeSupported(k)) throw Object.assign(new Error(`This browser can't play this kind of video (${k.split('"')[1]}).`), { final: true });
            if (!buffer) { buffer = source.addSourceBuffer(k); buffer.addEventListener("error", () => live.fail(refused(video, "the browser couldn't read it"))); } else { await settled(); buffer.changeType(k); }
            kind = this.kind = k;
          }
          await settled(); buffer.abort();
          buffer.timestampOffset = (p.wall - live.origin) / 1000 - p.base / 90000;
          await put(head); part = next.part;
        }
        const data = await fetched(`${next.number}.m4s`);
        if (fresh || wrong) continue;
        // It's gone already, so it goes on with the oldest there is.
        if (!data) { await kept.load(true); await wait(300); if (!live.begun) { target = Math.max(target, kept.from); fresh = true; } else if (kept.from > next.from) last = kept.pieces[0].number - 1; continue; }
        await put(data);
        last = next.number;
        if (fresh || wrong) continue;
        const b = video.buffered, t = (target - live.origin) / 1000;
        if (!live.begun && b.length && b.end(b.length - 1) > t) {
          video.currentTime = Math.max(t, b.start(0) + 0.01); live.begun = true;
          if (this.wanted) video.play().catch(e => { if (e.name === "NotAllowedError") this.blocked(); });
          else this.say("");
        }
        if (live.begun && b.length && video.currentTime - b.start(0) > 90) { await settled(); buffer.remove(0, video.currentTime - 45); }
      }
      throw wrong;
    } catch (e) {
      throw wrong || e;
    } finally {
      stop.abort();
      if (this.live === live) { if (live.begun) this.at = live.origin + video.currentTime * 1000; this.live = null; }
      if (this.turn === turn) { video.removeAttribute("src"); video.load(); }
      URL.revokeObjectURL(address);
    }
  }

  blocked() { this.note(false, "may not start by itself in this browser, and waits for a click"); this.wanted = false; this.say(""); label(); }

  pause() { this.note(false, "was paused with its button"); this.wanted = false; this.halt = this.since = 0; this.video.pause(); }

  go_on() {
    this.wanted = true; $("start").hidden = true;
    this.since = 0;
    if (this.at === null && !this.native && (this.idle || (this.live && this.live.ahead() > far(this.live.cushion)))) {
      // It goes on where it was, if that's kept.
      const at = this.moment();
      if (at !== null && this.kept.pieces.length) { this.past(at); return; }
      if (this.idle) { this.video.removeAttribute("src"); this.video.load(); if (this.wake) this.wake(); return; }
      this.near(true);
    }
    this.video.play().catch(() => {});
  }

  /** Goes closer to live: after a pause, or because it fell behind. */
  near(paused) {
    const v = this.video, b = v.buffered;
    if (!b.length) return;
    const to = Math.max(b.start(b.length - 1), b.end(b.length - 1) - (paused ? this.live.least : this.live.cushion));
    this.note(!paused, `skipped ${(to - v.currentTime).toFixed(1)} s, ${paused ? "going back to live TV" : "as it was that much too far behind"}`);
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
    if (!this.live.past && !this.native && this.live.ahead() > far(this.live.cushion)) this.near(false);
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
    make("span", { class: "words" }, make("span", { class: "name", text: c.name }), on && make("span", { class: "on", text: on[3] ? `${on[2]} \u00b7 ${on[3]}` : on[2] }), bar));
});

function sift() {
  const q = plain($("search").value.trim()), g = $("group").value;
  shown = channels.filter(c => (!g || c.group === g) && (!q || c.plain.includes(q) || c.number === q || current(soon[c.guide]).slice(0, 1).some(s => plain(`${s[2]} ${s[3] || ""}`).includes(q))));
  list.set(shown);
  $("list").classList.toggle("empty", !shown.length);
  if (!shown.length) list.inner.replaceChildren(channels.length ? make("p", { text: "No channel or show matches." }) : setUp ? make("p", { text: "There are no channels yet." }) : maySet ? make("p", {}, make("a", { href: "/settings", text: "Put in your playlist or a folder with films" }), document.createTextNode(" to get your channels.")) : make("p", { text: "There's no playlist yet. It can be put in on the computer that this program runs on." }));
}

/** The channel before this one, as a TV's remote knows it. It's kept in this browser, so it's still there when the page is opened again. */
let before = null, was = null;
try { [was, before] = JSON.parse(localStorage.channels); } catch {}
const last = () => channels.find(c => c.id === before && (!playing || c.id !== playing.id));
function remember(id) {
  if (was && was !== id) before = was;
  was = id;
  try { localStorage.channels = JSON.stringify([was, before]); } catch {}
}
function goBack() { const c = last(); if (c) watch(c); }
/** Offers it, if it's still there. */
function offerLast() {
  const c = last();
  $("last").hidden = !c;
  if (c) $("last").title = `Back to ${c.number} ${c.name}`;
}

/** Whether the player's buttons have icons instead of words. */
const icons = document.documentElement.dataset.buttons === "icons";
/** Puts a word on a button, and for its icon whether it's the other one of two. */
function wording(id, word, on = false) {
  const b = $(id), w = b.querySelector("span");
  if (w.textContent !== word) w.textContent = word;
  b.classList.toggle("on", on);
  if (icons && !b.hasAttribute("aria-label") && b.title !== word) b.title = word;
}
if (icons) for (const b of document.querySelectorAll(".screen button")) b.title = b.getAttribute("aria-label") || b.textContent;

function about() {
  if (!playing) return;
  $("name").textContent = `${playing.number}  ${playing.name}`;
  const t = told.shows.length ? told.shows.filter(s => s[1] * 1000 > seen()) : current(soon[playing.guide]), on = airs();
  const next = t.filter(s => !on || s[0] >= on[1]).slice(0, 3);
  const all = on ? details(on) : [], small = badges();
  if (small && all.length) all[all.length - 1].insertBefore(small, all[all.length - 1].querySelector(".plot")); else if (small) all.push(make("div", {}, small));
  const other = replaced();
  if (other && all.length) all[all.length - 1].insertBefore(other, all[all.length - 1].querySelector(".badges, .plot")); else if (other) all.push(make("div", {}, other));
  $("now").replaceChildren(...all);
  $("shows").replaceChildren(...next.map(s => make("li", {}, make("time", { text: time(s[0]) }), make("span", { text: [s[2], told.shows.length ? which(s) : s[3]].filter(Boolean).join(" \u00b7 ") }))));
}

/** The clock beside the picture. */
const dated = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "short", day: "numeric" });
function tick() { const d = new Date(), h = clock.format(d); if ($("hour").textContent !== h) { $("hour").textContent = h; $("today").textContent = dated.format(d); } }
tick(); setInterval(tick, 1000);

/** All that the guide knows about the channel that plays: `[from, to, title, name of the episode, about, episode, again, day, rating, picture, kinds]`. */
let told = { id: null, shows: [], at: 0, known: false }, aired = null, shownKind = "", shownOdd = "", card = 0, fresh = false;
/** The moment that's on the screen, which can be a while ago. */
function seen() {
  let at = player.moment();
  if (player.native && video.getStartDate) at = video.getStartDate().getTime() + video.currentTime * 1000;
  return at > 0 ? at : Date.now();
}
/** What's on the screen now, or nothing if the guide doesn't say. */
function airs() { const t = seen() / 1000; return told.shows.find(s => s[0] <= t && s[1] > t); }
/** What kinds of video and sound the channel that plays has had, `[{from, what, chip}]`, whether it's converted for browsers, and when that was asked. */
let carries = { id: null, all: [], converted: false, hardware: "", swaps: [], at: 0, since: 0 };
/** Those of the moment that's on the screen. */
function carried() {
  const t = seen() / 1000, all = playing && carries.id === playing.id ? carries.all : [];
  return all.filter(k => k.from <= t).pop() || all[0] || { what: [], chip: "" };
}
/** Whose video chip works for it, in that maker's colour, or nothing. */
function chip(says) {
  if (!says) return null;
  const maker = says.split(",")[0], name = carries.hardware || `${maker}\u2019s video chip`;
  return make("span", { class: "chip", "data-chip": maker.toLowerCase(), text: says, title: says === maker ? `${name}: decodes and encodes the video` : `${name}: encodes the video. The processor does the rest` });
}
/** Small signs that say so, or nothing. */
function badges() {
  const now = carried(), all = now.what;
  return all.length ? make("p", { class: "badges" }, ...all.map(k => make("span", { text: k })), ...(carries.converted ? [make("span", { class: "made", text: "converted", title: "Browsers can't play it as it comes, so Heparin converts it for them" })] : []), chip(now.chip)) : null;
}
/** Asks for them often until they're known, and then now and then, as they change with breaks and films. */
async function sniff(c) {
  if (carries.id !== c.id) carries = { id: c.id, all: [], converted: false, hardware: "", swaps: [], at: 0, since: Date.now() };
  if (Date.now() - carries.at < (carries.all.length && Date.now() - carries.since > 15000 ? 10000 : 2000)) return;
  carries.at = Date.now();
  try { const s = await get(`/api/state/${c.id}`); if (carries.id === c.id) { carries.all = s.carries || []; carries.converted = !!s.converted; carries.hardware = s.hardware || ""; carries.swaps = s.replaced || []; } } catch {}
}
/** What's on the screen instead of what was planned, as that couldn't be played. The one that began last counts. */
function swapped() {
  const t = seen() / 1000;
  return playing && carries.id === playing.id ? carries.swaps.filter(s => s.at <= t && s.to > t).sort((a, b) => a.at - b.at).pop() : null;
}
/** Says so, with why, or nothing. */
function replaced() { const s = swapped(); return s && make("p", { class: "replaced", text: replacedSaid(s) }); }
/** How what's on looks over the picture, as it's chosen in the settings: `amiga`, `satellite`, `hotdog`, `web`, `recorder` or `clean`. */
let look = "amiga";
/** The clock on it says when it was on, like the time bar. */
const hours = () => make("span", { class: "clock" });
const looks = {
  clean(c, s, next) {
    const all = s ? details(s) : [make("div", {}, make("h2", { text: c.name }))], words = all[all.length - 1];
    words.prepend(make("p", { class: "channel-name", text: `${c.number}  ${c.name}` }));
    if (s) words.append(make("span", { class: "gone" }, make("i")));
    if (next) words.append(make("p", { class: "info", text: `Next, at ${time(next[0])}: ${next[2]}` }));
    return all;
  },
  // A window as on the guide channel.
  amiga(c, s, next) {
    const all = s ? details(s) : [make("div", {}, make("h2", { text: c.name }))];
    if (s) all[all.length - 1].append(make("span", { class: "gone" }, make("i")));
    const bar = make("div", { class: "title-bar" }, make("i", { class: "close" }), make("span", { class: "station", text: `${c.number} ${c.name}` }), make("i", { class: "stripes" }), hours(), make("i", { class: "order" }), make("i", { class: "order" }));
    return [make("div", { class: "window" }, ...[bar, make("div", { class: "inside" }, ...all), next && make("p", { class: "next", text: `${time(next[0])}  ${next[2]}` })].filter(Boolean))];
  },
  // A window of Windows 3.1, in its loudest colors.
  hotdog(c, s, next) {
    const all = s ? details(s) : [make("div", {}, make("h2", { text: c.name }))];
    if (s) all[all.length - 1].append(make("span", { class: "gone" }, make("i")));
    return [make("div", { class: "hotdog" },
      make("div", { class: "title-bar" }, make("i", { class: "system" }), make("span", { class: "station", text: `${c.number} ${c.name}` }), make("i", { class: "least" }), make("i", { class: "most" })),
      make("div", { class: "inside" }, ...all),
      make("div", { class: "strip" }, make("span", { class: "next", text: next ? `${time(next[0])}  ${next[2]}` : "" }), hours()))];
  },
  // Like the boxes that put the web on TVs around 2000: slate with golden words, and round corners.
  web(c, s, next) {
    const all = s ? details(s) : [make("div", {}, make("h2", { text: c.name }))];
    if (s) all[all.length - 1].append(make("span", { class: "gone" }, make("i")));
    return [make("div", { class: "webbox" },
      make("div", { class: "title-bar" }, make("span", { class: "station", text: `${c.number}  ${c.name}` }), hours()),
      make("div", { class: "inside" }, ...all),
      make("div", { class: "strip" }, make("span", { class: "next", text: next ? `Next, at ${time(next[0])}: ${next[2]}` : "" })))];
  },
  // Like the first recorders with a hard disk: a green bar with a mark at each quarter, between the times when it begins and ends.
  recorder(c, s, next) {
    const all = s ? details(s) : [make("div", {}, make("h2", { text: c.name }))], info = all[all.length - 1].querySelector(".info");
    if (info) info.textContent = facts(s, false);
    return [make("div", { class: "recorder" }, ...[
      make("div", { class: "title-bar" }, make("span", { class: "number", text: c.number }), make("span", { class: "station", text: c.name }), hours()),
      make("div", { class: "inside" }, ...all),
      s && make("div", { class: "track" }, make("span", { text: time(s[0]) }), make("span", { class: "gone" }, make("i")), make("span", { text: time(s[1]) })),
      next && make("p", { class: "next", text: `${time(next[0])}  ${next[2]}` }),
    ].filter(Boolean))];
  },
  satellite(c, s, next) {
    const words = s ? [make("h2", { text: s[2] }), which(s) && make("p", { class: "which", text: which(s) }), facts(s, false) && make("p", { class: "info", text: facts(s, false) }), s[4] && make("p", { class: "plot", text: s[4] })] : [make("h2", { text: c.name })];
    const cell = (x, name) => make("div", { class: name }, make("span", { class: "when", text: `${time(x[0])} - ${time(x[1])}` }), make("span", { class: "what", text: x[2] }));
    return [make("div", { class: "banner" }, ...[
      make("div", { class: "title-bar" }, make("span", { class: "number", text: c.number }), make("span", { class: "station", text: c.name }), hours()),
      make("div", { class: "inside" }, ...[make("div", {}, ...words.filter(Boolean)), s && poster(s)].filter(Boolean)),
      s && make("div", { class: "cells" }, ...[cell(s, "airing"), next && cell(next, "then")].filter(Boolean)),
    ].filter(Boolean))];
  },
};
/** Shows for some seconds what's on, over the picture, and what it's about if there's to be more. That's only seen in full screen, as it's below the picture otherwise. */
function announce(seconds, more = false) {
  const put = (up, more) => { $("card").classList.toggle("up", up); $("card").classList.toggle("more", more); $("info").setAttribute("aria-pressed", String(up && more)); };
  clearTimeout(card);
  put(seconds > 0, more);
  // It keeps its size while it fades away.
  if (seconds > 0) card = setTimeout(() => put(false, more), seconds * 1000);
}
/** Someone asks what's on, or has read it. */
const inform = () => $("info").getAttribute("aria-pressed") === "true" ? announce(0, true) : announce(20, true);

/** Follows what's on: asks for the guide of this channel now and then, and says when something new begins. */
async function follow() {
  const c = playing;
  if (!c) return;
  sniff(c);
  const on = airs(), old = Date.now() - told.at;
  if (told.id !== c.id || old > 180000 || (!on && old > 20000)) {
    if (told.id !== c.id) told = { id: c.id, shows: [], at: 0, known: false };
    told.at = Date.now();
    try { const l = (await get("/api/look")).look; if (looks[l]) look = l; } catch {}
    try { const shows = await get(`/api/shows/${c.id}`); if (c === playing || (playing && playing.id === c.id)) told = { id: c.id, shows: shows.sort((a, b) => a[0] - b[0]), at: Date.now(), known: true }; } catch {}
    if (told.id === c.id) told.known = true;
    if (!playing || playing.id !== c.id) return;
  }
  if (!told.known) return;
  const s = airs(), key = `${c.id} ${JSON.stringify(s || null)}${look}`, other = swapped(), kind = `${carried().what}${carried().chip}${carries.converted}${other ? replacedSaid(other) : ""}`;
  if (key === aired && kind === shownKind) { past(s); return; }
  shownKind = kind;
  // Something else than planned is worth saying as well.
  const odd = other ? `${other.at} ${other.title}` : "", news = odd !== "" && odd !== shownOdd; shownOdd = odd;
  const begins = news || !aired || !aired.startsWith(`${c.id} `) || aired.split(",")[0] !== key.split(",")[0];
  aired = key;
  about();
  const next = s && told.shows.find(x => x[0] >= s[1]);
  $("card").dataset.look = look;
  $("card").replaceChildren(...looks[look](c, s, next));
  const small = badges(), words = $("card").querySelector(".inside > div") || $("card").querySelector(":scope > div");
  // They come before what it's about, which can be long.
  if (small && words) words.insertBefore(small, words.querySelector(".plot, .gone"));
  const line = replaced(); if (line && words) words.insertBefore(line, words.querySelector(".badges, .plot, .gone"));
  past(s);
  if (begins) announce(9);
  if (navigator.mediaSession && window.MediaMetadata) navigator.mediaSession.metadata = new MediaMetadata(s ? { title: s[2], artist: which(s) || c.name, album: c.name, artwork: s[9] ? [{ src: s[9] }] : [] } : { title: c.name, artist: "Heparin" });
}
/** How far along it is, and what time that is. */
function past(s) {
  const t = $("card").querySelector(".clock"), now = seen();
  if (t) t.textContent = (look === "satellite" ? `${weekday.format(now)}  ` : "") + time(now / 1000);
  const i = $("card").querySelector(".gone i"); if (i && s) i.style.width = Math.max(0, Math.min(100, (seen() / 1000 - s[0]) / (s[1] - s[0]) * 100)) + "%";
}

function watch(c) {
  playing = c;
  remember(c.id); offerLast();
  history.replaceState(null, "", "#" + c.id);
  document.title = `${c.name} \u2013 Heparin`;
  if (navigator.mediaSession && window.MediaMetadata) navigator.mediaSession.metadata = new MediaMetadata({ title: c.name, artist: "Heparin" });
  $("about").hidden = $("controls").hidden = false; $("start").hidden = true;
  about(); list.again(); list.reveal(shown.indexOf(c)); taping();
  fresh = true;
  player.play(c.id);
  follow();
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

let setUp = true, maySet = false, rewind = 0;
async function load() {
  try {
    const got = await get("/api/channels");
    channels = got.channels; for (const c of channels) c.plain = plain(c.name);
    $("record").hidden = !got.may_change; $("manage").hidden = !got.may_change && !got.locked; $("settings").hidden = $("mine").hidden = $("log").hidden = !got.may_set && !got.locked; setUp = got.set_up; maySet = got.may_set || got.locked; rewind = got.rewind || 0;
    groups($("group"), channels);
    if (playing) playing = channels.find(c => c.id === playing.id) || playing;
    offerLast();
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
  else if (s.requestFullscreen) s.requestFullscreen().catch(e => { if (!own()) { wording("full", "No full screen here"); $("full").title = e.message; if (icons) toast("There\u2019s no full screen here."); } });
  else own();
};
$("full").addEventListener("click", full);
document.addEventListener("fullscreenchange", () => { const on = !!document.fullscreenElement; $("full").classList.toggle("on", on); if (icons) $("full").title = on ? "Leave full screen" : "Full screen"; });
$("info").addEventListener("click", inform);
$("last").addEventListener("click", goBack);
video.addEventListener("dblclick", full);
$("small").hidden = !document.pictureInPictureEnabled;
$("small").addEventListener("click", () => (document.pictureInPictureElement ? document.exitPictureInPicture() : video.requestPictureInPicture()).catch(() => {}));
/** The bar with the moments that can be seen. */
let dragging = false;
const about_time = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit", second: "2-digit" });
function bar() {
  const r = player.range(), b = $("bar"), can = !!r && r.to - r.from > 15000;
  $("timebar").hidden = $("back").hidden = $("skip").hidden = !can;
  if (!can) return;
  const behind = player.behind();
  wording("live", behind ? "Go to live" : "Live", behind); $("live").setAttribute("aria-pressed", String(!behind));
  if (dragging) return;
  b.min = Math.floor(r.from); b.max = Math.floor(r.to); b.value = behind ? r.at : r.to;
  said(r.at, r.to);
}
function said(at, to) {
  const late = Math.max(0, Math.round((to - at) / 1000)), text = player.native ? (late < 20 ? "Live" : `−${Math.floor(late / 60)}:${String(late % 60).padStart(2, "0")}`) : about_time.format(new Date(at));
  $("moment").textContent = text; $("bar").setAttribute("aria-valuetext", `${text}, ${late < 60 ? `${late} seconds` : `${Math.round(late / 60)} minutes`} behind`);
}
setInterval(bar, 500);
setInterval(follow, 1000);
$("bar").addEventListener("input", () => { dragging = true; said(+$("bar").value, +$("bar").max); });
$("bar").addEventListener("change", () => { dragging = false; player.seek(+$("bar").value); bar(); });
const jump = s => { const r = player.range(); if (r) { player.seek(r.at + s * 1000); bar(); } };
$("back").addEventListener("click", () => jump(-10));
$("skip").addEventListener("click", () => jump(30));
$("live").addEventListener("click", () => { player.now(); label(); });
window.addEventListener("pagehide", () => player.leave());
if (navigator.mediaSession) for (const [what, does] of [["play", () => player.go_on()], ["pause", () => player.pause()], ["seekbackward", () => jump(-10)], ["seekforward", () => jump(30)]]) try { navigator.mediaSession.setActionHandler(what, does); } catch {}

const label = () => { wording("pause", player.wanted ? "Pause" : "Play", !player.wanted); $("start").hidden = player.wanted || player.id === null; wording("mute", video.muted ? "Sound on" : "Mute", video.muted); };
// Starting can take longer than it says what's on.
video.addEventListener("playing", () => { if (fresh) { fresh = false; announce(9); } });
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
// The controls stay for whoever goes through them with the keyboard. After a click they'd stay too, over the whole film.
$("controls").addEventListener("click", e => { if (e.detail && $("controls").contains(document.activeElement)) document.activeElement.blur(); });
document.addEventListener("keydown", e => {
  if ($("recording").open || e.metaKey || e.ctrlKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
  const does = { ArrowDown: () => step(1), ArrowUp: () => step(-1), PageDown: () => step(1), PageUp: () => step(-1), ArrowLeft: () => jump(-10), ArrowRight: () => jump(30), k: () => $("pause").click(), f: full, i: inform, l: goBack, m: () => { video.muted = !video.muted; } }[e.key];
  if (does) { e.preventDefault(); does(); }
});

(async () => {
  await load(); await guide();
  const c = channels.find(x => x.id === location.hash.slice(1));
  if (c) watch(c);
  setInterval(() => { if (!document.hidden) { if (shown.length) list.again(); about(); taping(); } }, 60000);
  setInterval(() => { load(); guide(); }, 900000);
})();

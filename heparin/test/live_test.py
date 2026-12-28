"""Tests pausing and going back in live TV, and the streams for phones and TVs. It needs FFmpeg.
usage: live_test.py [keep | room | tight | taped]; without one, all at the same time. Each takes under a minute."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time
from provider import Provider, Heparin, Viewer
PARTS = ("keep", "room", "tight", "taped")
if len(sys.argv) < 2:
    ps = [subprocess.Popen([sys.executable, __file__, k], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for k in PARTS]
    for q in ps: print(q.communicate()[0], end="")
    print("ALL PASS" if not any(q.returncode for q in ps) else "SOME FAILED"); sys.exit(any(q.returncode for q in ps))
PART = sys.argv[1]; bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + f"[{PART}] {what}" + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
D = tempfile.mkdtemp(prefix="heparin-live-"); s = None
def begin(count, **more):
    global p, s, ids
    more.setdefault("keep_free", 0)
    p = Provider(count, D, limit=more.pop("limit", 0)); s = Heparin(D, playlist=p.url("/get.php"), cushion=1, stay_awake=False, **more); s.ready()
    ids = [v.split("/")[2][:-3] for k, v in sorted(s.ids().items()) if k.startswith("Channel")]; return ids
kept = lambda id, mark="": json.loads(s.get(f"/live/{id}/kept.json" + (f"?{mark}" if mark else ""))[1])
length = lambda k: sum(x[3] for x in k["pieces"]) / 90000
def list_of(id):
    code, b = s.get(f"/live/{id}/index.m3u8"); t = b.decode()
    return code, t, [float(x) for x in re.findall(r"#EXTINF:([\d.]+)", t)], re.findall(r"^(\d+\.m4s)$", t, re.M)
def packets(url, *more):
    out = subprocess.run(["ffprobe", "-v", "error", *more, "-show_entries", "packet=codec_type,dts_time", "-of", "csv=p=0", url], capture_output=True, text=True, timeout=50)
    return out.stderr.strip(), [(a[0], float(a[1])) for a in (l.split(",") for l in out.stdout.splitlines()) if len(a) > 1 and a[1] not in ("", "N/A")]
def until(f, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if f(): return True
        time.sleep(0.2)
    return False
running = lambda: [r["id"] for r in s.status()["running"] if not r["web"]]
try:
    if PART == "keep":
        one, two = begin(2); t = time.time(); code, text, _, _ = list_of(one)
        check(code == 200 and text.startswith("#EXTM3U"), "a phone gets a channel that nobody watches yet", f"{time.time() - t:.1f} s")
        v = Viewer(s, f"/watch/{one}.mp4", 14); v.join()
        code, text, lasts, names = list_of(one); k = kept(one)
        check(8 < sum(lasts) < 25 and max(lasts) <= 3.49, "it's all kept, in short pieces", f"{sum(lasts):.0f} s in {len(lasts)}")
        check(all(a[2] + a[3] == b[2] for a, b in zip(k["pieces"], k["pieces"][1:])) and len(k["parts"]) == 1, "without holes")
        err, got = packets(f"http://127.0.0.1:{s.port}/live/{one}/index.m3u8", "-live_start_index", "0", "-read_intervals", "%+8"); video = [t for a, t in got if a == "video"]
        check(not err and len(video) > 180 and all(0 < b - a < 0.05 for a, b in zip(video, video[1:])), "FFmpeg plays it from the oldest moment on", err or f"{len(video)} pictures")
        check(p.opened.get(1) == 1, "the provider is asked only once for all of that")
        check(s.get(f"/live/{one}/../../tv.json")[0] == 404 and s.get(f"/live/{one}/kept.json.new")[0] == 404 and s.get("/live/nothing/index.m3u8")[0] == 404 and s.get(f"/live/{one}/1.m4s")[0] == 404, "nothing else is given out")
        check(f"/live/{one}/index.m3u8" in s.get("/hls.m3u")[1].decode(), "there's a playlist with these addresses")
        # The source breaks off: it goes on, and says so to players.
        p.down.add(1); time.sleep(3); p.down.discard(1); time.sleep(6)
        check(until(lambda: length(kept(one, "abc")) > sum(lasts) + 3, 15), "after an outage more is kept"); text = list_of(one)[1]
        first = int(names[0][:-4]); check(int(re.search(r"SEQUENCE:(\d+)", text)[1]) == first, "the numbers go on")
        # Ending the program leaves nothing behind.
        s.p.send_signal(signal.SIGKILL); s.p.wait()
        check(until(lambda: not os.listdir(D + "/tv-data/live.noindex"), 8), "what was kept is gone when the program ends, even when it's killed")
    elif PART == "room":
        # The provider allows one stream, and who's paused keeps it.
        one, two = begin(2, streams=1, limit=1)
        v = Viewer(s, f"/watch/{one}.mp4", 3); v.join(); kept(one, "page1")
        check(s.get(f"/watch/{two}.mp4")[0] == 503, "a paused page keeps the only stream")
        time.sleep(17); check(running() == [one] and length(kept(one, "page1")) > 14, "and the channel goes on being kept", f"{length(kept(one)):.0f} s")
        s.get(f"/live/{one}/leave?page1")
        t = time.time(); v = Viewer(s, f"/watch/{two}.mp4", 2); v.join(); check(v.code == 200 and running() == [two], "once it has left, another channel gets the stream", f"{v.first - t:.1f} s")
        # Someone with a phone changes channels, which only shows by its silence.
        list_of(two); t = time.time(); code = list_of(one)[0]; check(code == 200 and running() == [one], "a phone changes to another channel", f"{time.time() - t:.1f} s")
        kept(one, "app1"); s.get(f"/live/{one}/leave?app1"); t = time.time(); code = list_of(two)[0]; check(code == 200 and time.time() - t < 9 and running() == [two], "an app that says goodbye changes at once", f"{time.time() - t:.1f} s")
        # It may ask a few times too early at each change, as the provider has to notice first that the last one is gone.
        check(p.most == 1 and p.refused <= 9, "never more than one stream at once", f"refused {p.refused} times")
        check(until(lambda: len(os.listdir(D + "/tv-data/live.noindex")) <= 1, 5), "only what's needed is on the disk")
        log = open(D + "/tv-data/log.txt").read(); check("a player on this computer (Python" in log and "starts watching" in log, "the log says who watches")
    elif PART == "tight":
        # Never enough room: only a minute stays. And without going back, pages don't keep anything.
        one, two = begin(2, keep_free=90000, rewind=60); v = Viewer(s, f"/watch/{one}.mp4", 27); v.join()
        check(until(lambda: s.status()["kept"][0]["tight"], 3), "it notices that the disk is full"); n = len(kept(one, "x")["pieces"]); time.sleep(4)
        check(len(kept(one, "x")["pieces"]) >= n >= 8, "but still keeps what players need", n)
        check("so less is kept" in open(D + "/tv-data/log.txt").read(), "the log says so")
        s.p.terminate(); s.p.wait(); json.dump({**json.load(open(s.path)), "rewind": 0}, open(s.path, "w")); s.begin(); s.ready()
        v = Viewer(s, f"/watch/{one}.mp4", 3); v.join(); check(v.total > 0 and not s.status()["kept"], "with 0 minutes nothing is kept for pages")
        check(list_of(one)[0] == 200, "phones still get their stream")
    else:
        # A recording as a phone plays it: while it's being made, and afterwards.
        one = begin(1)[0]; now = int(time.time())
        import urllib.request
        def post(path, what): return urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.port}{path}", json.dumps(what).encode(), {"Content-Type": "application/json"}), timeout=10).status
        s.settings = None; check(post("/api/record", {"channel": one, "title": "Test", "from": now, "to": now + 300, "exact": True}) == 200, "a recording is planned")
        until(lambda: any(t["ms"] > 14000 for t in json.loads(s.get("/api/recordings")[1])["tapes"]), 35)
        tape = json.loads(s.get("/api/recordings")[1])["tapes"][0]; at = f"/recording/{tape['id']}/index.m3u8"; text = s.get(at)[1].decode()
        check("EVENT" in text and "ENDLIST" not in text and text.count("#EXTINF") >= 2, "it can be watched while it's still being made", f"{text.count('#EXTINF')} pieces")
        post("/api/stop", {"id": tape["id"]}); time.sleep(1.5); text = s.get(at)[1].decode(); lasts = [float(x) for x in re.findall(r"#EXTINF:([\d.]+)", text)]
        tape = json.loads(s.get("/api/recordings")[1])["tapes"][0]
        check("VOD" in text and "ENDLIST" in text and abs(sum(lasts) - tape["ms"] / 1000) < 0.1, "when it's over it's all there", f"{sum(lasts):.1f} of {tape['ms'] / 1000:.1f} s")
        err, got = packets(f"http://127.0.0.1:{s.port}{at}"); video = [t for a, t in got if a == "video"]
        check(not err and abs(len(video) / 25 - sum(lasts)) < 1.5 and all(0 < b - a < 0.05 for a, b in zip(video, video[1:])), "FFmpeg plays all of it without a hole", err[:200] or f"{len(video)} pictures")
        check(s.get(f"/recording/{tape['id']}/0-99999999999.ts")[0] == 404 and s.get("/recording/99/index.m3u8")[0] == 404, "nothing else is given out")
    check(not re.search(r"hunter2", open(D + "/tv-data/log.txt").read()), "no password in the log")
finally:
    if s and s.p.poll() is None: s.p.terminate(); s.p.wait()
    if bad: print(f"kept for a look: {D}")
    else: shutil.rmtree(D, ignore_errors=True)
sys.exit(1 if bad else 0)

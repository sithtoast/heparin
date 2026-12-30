"""Tests that Heparin knows what kinds of video and sound a channel has, for the badges on the Watch page: with channels of a provider,
and with a channel of films, where they change with each film. It needs FFmpeg."""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, time
from provider import Heparin, Viewer, free_port
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
D = tempfile.mkdtemp(prefix="heparin-kinds-"); os.makedirs(D + "/films"); PORT = free_port()
X264, X265 = ["-c:v", "libx264", "-preset", "ultrafast", "-g", "25"], ["-c:v", "libx265", "-preset", "ultrafast"]
HALVES = ["-flags", "+ilme+ildct"]
HDR = X265 + ["-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc", "-x265-params", "log-level=error:keyint=25:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc"]
def ac(name, n): return ["-c:a", name, "-ac", str(n)]
# What the badges have to say, the size, and how it's made
CHANNELS = [
    (["1080i", "MPEG-2", "AC-3 5.1"], "1920x1080", ["-c:v", "mpeg2video", "-b:v", "12M", "-g", "12"] + HALVES + ac("ac3", 6)),
    (["576i", "MPEG-2", "MP2 stereo"], "720x576", ["-c:v", "mpeg2video", "-b:v", "4M", "-g", "12"] + HALVES + ac("mp2", 2)),
    (["480p", "MPEG-2", "MP3 mono"], "720x480", ["-c:v", "mpeg2video", "-b:v", "4M", "-g", "12"] + ac("libmp3lame", 1)),
    (["720p", "H.264", "AAC stereo"], "1280x720", X264 + ac("aac", 2)),
    (["1080i", "H.264", "E-AC-3 5.1"], "1920x1080", X264 + ["-x264-params", "tff=1"] + ac("eac3", 6)),
    (["1080p", "HEVC", "AAC 5.1"], "1920x1080", X265 + ["-x265-params", "log-level=error:keyint=25"] + ac("aac", 6)),
    (["4K", "HEVC", "HDR", "AC-3 stereo"], "3840x2160", HDR + ac("ac3", 2)),
    # As in Europe, where only a description says what kind of sound it is.
    (["720p", "H.264", "AC-3 5.1"], "1280x720", X264 + ac("ac3", 6) + ["-mpegts_flags", "system_b"]),
    (["576p", "H.264"], "1024x576", X264 + ["-an"]),
]
FILMS = [(["720p", "H.264", "AAC stereo"], "a.mp4", "1280x720", X264 + ac("aac", 2)), (["4K", "HEVC", "HDR", "E-AC-3 5.1"], "b.mkv", "3840x1600", HDR + ac("eac3", 6)), (["576i", "MPEG-2", "MP2 stereo"], "c.mkv", "720x576", ["-c:v", "mpeg2video", "-b:v", "4M"] + HALVES + ac("mp2", 2))]
def make(out, size, how, seconds):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}:r=25", "-f", "lavfi", "-i", "sine=440:r=48000", "-t", str(seconds), *how, out], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
jobs = [threading.Thread(target=make, args=(f"{D}/{i}.ts", size, how, 8)) for i, (_, size, how) in enumerate(CHANNELS)] + [threading.Thread(target=make, args=(f"{D}/films/{name}", size, how, 14)) for _, name, size, how in FILMS]
for i in range(0, len(jobs), 4): [j.start() for j in jobs[i:i + 4]]; [j.join() for j in jobs[i:i + 4]]
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/list":
            b = ("#EXTM3U\n" + "".join(f"#EXTINF:-1,Kind {i}\nhttp://127.0.0.1:{PORT}/{i}.ts\n" for i in range(len(CHANNELS)))).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-stream_loop", "-1", "-i", D + self.path, "-c", "copy", "-mpegts_flags", "system_b" if self.path == "/7.ts" else "0", "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            self.send_response(200); self.end_headers()
            while d := p.stdout.read1(65536): self.wfile.write(d)
        except OSError: pass
        finally: p.kill(); p.wait()
web = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start()
s = None
try:
    s = Heparin(D, playlist=f"http://127.0.0.1:{PORT}/list", streams=0, convert=False, stay_awake=False, recordings=D + "/rec", folders=[{"path": D + "/films", "name": "Films", "number": 901}]); s.ready()
    end = time.time() + 25
    while time.time() < end and len(s.ids()) < len(CHANNELS) + 1: time.sleep(0.5)
    ids = s.ids(); one = {name: at[9:-3] for name, at in ids.items()}
    def state(i): return json.loads(s.get(f"/api/state/{i}")[1])
    check(state(one["Kind 0"])["carries"] == [], "nothing is known before a channel runs")
    for k in range(0, len(CHANNELS), 3):
        some = range(k, min(k + 3, len(CHANNELS))); vs = [Viewer(s, ids[f"Kind {i}"], 9) for i in some]; time.sleep(7.5)
        for i in some:
            st = state(one[f"Kind {i}"]); got = [c["what"] for c in st["carries"]]
            check(got[-1:] == [CHANNELS[i][0]] and len(got) <= 3 and not st["converted"] and not st["hardware"] and not any(c["chip"] for c in st["carries"]), " ".join(CHANNELS[i][0]), got)
        [v.join() for v in vs]
    v = Viewer(s, f"/watch/{one['Kind 0']}.mp4", 9); v.join(); check(state(one["Kind 0"])["converted"], "it says when a channel is converted for browsers"); check(state(one["Kind 0"])["carries"][-1]["what"] == CHANNELS[0][0], "and still what comes from the source"); st = state(one["Kind 0"]); check(st["hardware"] and st["carries"][-1]["chip"] in ("Apple", "Apple, encoding only"), "and whose video chip does it", (st["hardware"], st["carries"][-1]["chip"]))
    # Two films and a bit, which each say for themselves what they are, and from when on.
    films = next(i for i in one.values() if i.startswith("own-")); v = Viewer(s, ids["Films"], 34); v.join(); got = state(films)["carries"]
    check(state(films)["hardware"] and all(c["chip"] in ("Apple", "Apple, encoding only") for c in got) and any(c["chip"] == "Apple" for c in got), "and whether the video chip decodes it, too", [(c["what"][1], c["chip"]) for c in got])
    whole = [f[0] + ["Folder"] for f in FILMS]; places = [whole.index(c["what"]) if c["what"] in whole else -1 for c in got]
    check(len(got) >= 3 and -1 not in places and all((a + 1) % 3 == b for a, b in zip(places, places[1:])), "each film says what it is and where it comes from", [c["what"] for c in got])
    plan = json.load(open(f"{D}/tv-data/{films}.json"))["airings"]
    check(all(min(abs(a["from"] - c["from"]) for a in plan) <= 1 for c in got[1:]), "from the moment when it begins", [c["from"] - got[0]["from"] for c in got])
finally:
    if s and s.p.poll() is None: s.p.terminate(); s.p.wait()
    if bad: print(f"kept for a look: {D}")
    else: shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))

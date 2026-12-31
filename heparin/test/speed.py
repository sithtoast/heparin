"""Measures what the README says about speed, on a computer that does nothing else: starting with many channels, ten channels at once, and flipping.
The provider is made up, and on this computer too. It needs FFmpeg, for a clip."""
import http.server, json, os, shutil, signal, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
from provider import HEPARIN as H
D = tempfile.mkdtemp(prefix="heparin-speed-"); N, MBIT, SECONDS = 10, 8, 20
def port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
SRC = port(); CLIP = D + "/clip.ts"
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30", "-f", "lavfi", "-i", "sine=440:r=48000", "-t", "60", "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "7600k", "-minrate", "7600k", "-maxrate", "7600k", "-bufsize", "4M", "-x264-params", "nal-hrd=cbr:force-cfr=1", "-g", "30", "-c:a", "aac", "-b:a", "192k", "-muxrate", f"{MBIT}M", CLIP], check=True)
data = open(CLIP, "rb").read(); many = [10]; burst = [0]
class P(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/list":
            b = ("#EXTM3U\n" + "".join(f'#EXTINF:-1 tvg-id="c{i}" group-title="Group {i % 40}",Channel {i}\nhttp://127.0.0.1:{SRC}/{i}.ts\n' for i in range(many[0]))).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        self.send_response(200); self.end_headers(); t = time.time() - burst[0]; at = 0; piece = 188 * 100
        try:
            while at < len(data):
                self.wfile.write(data[at:at + piece]); at += piece; time.sleep(max(0, at / (MBIT * 125000) - (time.time() - t)))
        except OSError: pass
http.server.ThreadingHTTPServer.request_queue_size = 64
s = http.server.ThreadingHTTPServer(("127.0.0.1", SRC), P); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
def tree(roots):
    rows = [l.split() for l in subprocess.run(["ps", "-axo", "pid=,ppid=,rss=,cputime="], capture_output=True, text=True).stdout.splitlines()]; ids = set(roots)
    while True:
        more = {int(r[0]) for r in rows if int(r[1]) in ids} | ids
        if more == ids: break
        ids = more
    def sec(t): v = 0.0; [v := v * 60 + float(p) for p in t.replace("-", ":").split(":")]; return v
    mine = [r for r in rows if int(r[0]) in ids]; return sum(int(r[2]) for r in mine) / 1024, sum(sec(r[3]) for r in mine), len(mine)
def up(path, p):
    t = time.time()
    while time.time() - t < 60:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{p}{path}", timeout=5) as u: return u.read()
        except (OSError, urllib.error.HTTPError): time.sleep(0.002)
    raise SystemExit("never answered")
def start(p, **more):
    f = f"{D}/{p}"; os.makedirs(f, exist_ok=True); json.dump({"playlist": f"http://127.0.0.1:{SRC}/list", "port": p, "network": False, "guide_channel": False, "keep_free": 1, "stay_awake": False, "recordings": f + "/rec", **more}, open(f + "/tv.json", "w"))
    return f + "/tv.json"
def run(path): return subprocess.Popen([H, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def readers(urls): return [subprocess.Popen(["curl", "-sN", "-o", "/dev/null", u]) for u in urls]
try:
    # Starting: a first time with 20,000 channels, then again with what it kept.
    many[0] = 20000; p = port(); path = start(p)
    for what in ("first start", "start again"):
        took = []
        for _ in range(1 if what == "first start" else 5):
            t = time.time(); h = run(path)
            while up("/playlist.m3u", p).count(b"#EXTINF") < 20000 and time.time() - t < 60: time.sleep(0.002)
            took.append(time.time() - t); mem = tree([h.pid])[0]; h.terminate(); h.wait()
        print(f"{what}, 20,000 channels in its playlist: {sorted(took)[len(took) // 2] * 1000:.0f} ms (all: {', '.join(f'{x * 1000:.0f}' for x in took)}), {mem:.0f} MB")
    many[0] = N
    for rewind in (60, 0):
        p = port(); path = start(p, rewind=rewind); h = run(path); links = []
        while len(links) < N: links = [l for l in up("/playlist.m3u", p).decode().splitlines() if l.startswith("http")]; time.sleep(0.05)
        idle = tree([h.pid]); r = readers(links); time.sleep(12); a = tree([h.pid]); time.sleep(SECONDS); b = tree([h.pid])
        print(f"heparin, rewind {rewind}: idle {idle[0]:.0f} MB; {N} channels of {MBIT} Mbit/s: {(b[1] - a[1]) / SECONDS * 100:.1f} % of one core, {b[0]:.0f} MB in {b[2]} processes")
        joins = []
        for l in links[:5]:
            t = time.time()
            with urllib.request.urlopen(l, timeout=10) as u: u.read(188 * 50)
            joins.append((time.time() - t) * 1000)
        print(f"   someone else joins a channel: {sorted(joins)[2]:.0f} ms until the first 50 packets")
        [x.kill() for x in r]; h.terminate(); h.wait()
    for burst[0] in (0, 5, 10):
        p = port(); path = start(p, rewind=60); h = run(path); links = []; took = []
        while len(links) < N: links = [l for l in up("/playlist.m3u", p).decode().splitlines() if l.startswith("http")]; time.sleep(0.05)
        for l in links[:6]:
            t = time.time()
            with urllib.request.urlopen(l, timeout=20) as u: u.read(188 * 700)
            took.append((time.time() - t) * 1000)
        print(f"flipping to a channel nobody watches, provider {burst[0]} s ahead: {', '.join(f'{x:.0f}' for x in took)} ms"); h.terminate(); h.wait()
    burst[0] = 0
    print(f"the program: {os.path.getsize(H) / 1e6:.1f} MB")
finally: shutil.rmtree(D, ignore_errors=True)

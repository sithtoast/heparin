"""A made-up TV provider, and helpers to watch what `heparin` makes of it."""
import gzip, http.server, json, os, shutil, socket, subprocess, tempfile, threading, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); HEPARIN = os.environ.get("HEPARIN") or os.path.join(HERE, "..", "build", "heparin")
SECRET = "hunter2"

def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

def at_home(port):
    """An address of this computer under which others at home reach `port`, or None. A firewall or something like Little Snitch can hold
    such connections back, until someone allows them. That says nothing about the program, so the tests then skip what needs them."""
    out = subprocess.run(["ifconfig"], capture_output=True, text=True).stdout
    for a in [l.split()[1] for l in out.splitlines() if l.strip().startswith("inet ") and not l.split()[1].startswith("127.")]:
        try:
            with urllib.request.urlopen(f"http://{a}:{port}/", timeout=2): return a
        except urllib.error.HTTPError: return a
        except OSError: pass
    print("SKIPPED what needs another device: this computer doesn't let others reach the program. Is a firewall asking about it?", flush=True)

class Provider:
    """Channels 1 to `count` play a clip whose width tells which one it is."""
    def __init__(self, count, tmp, limit=0):
        self.count, self.port, self.limit = count, free_port(), limit
        self.open, self.most, self.opened, self.down, self.off, self.refused = {}, 0, {}, set(), False, 0
        self.lock = threading.Lock(); self.clips = {}
        def make(n):
            clip = self.clips[n] = os.path.join(tmp, f"{n}.ts")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={320 + 16 * n}x240:rate=25", "-f", "lavfi", "-i", "sine=440", "-t", "90",
                "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "1M", "-g", "25", "-c:a", "aac", clip], check=True)
        ts = [threading.Thread(target=make, args=(n,)) for n in range(1, count + 1)]; [t.start() for t in ts]; [t.join() for t in ts]
        me = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): me.answer(self)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), H); self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
    def url(self, path): return f"http://127.0.0.1:{self.port}{path}"
    def playlist(self):
        b = f'#EXTM3U url-tvg="{self.url("/guide.xml.gz")}?password={SECRET}"\n'
        for n in range(1, self.count + 1):
            tag = f'tvg-id="ch{n}.tv"' if n % 2 else 'tvg-id=""'
            b += f'#EXTINF:-1 {tag} tvg-logo="http://logo/{n}.png" group-title="Group {n % 3}",Channel {n}, HD\n{self.url(f"/live/user/{SECRET}/{n}.ts")}\n'
        b += f'#EXTINF:-1 group-title="Bad",Dead\n{self.url(f"/live/user/{SECRET}/dead.ts")}\n#EXTINF:-1 group-title="Bad",List\n{self.url(f"/live/user/{SECRET}/list.m3u8")}\n'
        for n in range(300): b += f'#EXTINF:-1 group-title="Films",Film {n}\n{self.url(f"/movie/user/{SECRET}/{n}.mkv")}\n'
        return b.encode()
    def guide(self):
        b = ['<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE tv SYSTEM "xmltv.dtd">\n<tv>\n']
        for n in range(1, 400): b.append(f'<channel id="ch{n}.tv"><display-name>Channel {n}, HD</display-name><display-name>Channel {n} &amp; more</display-name></channel>\n')
        for n in range(1, 400):
            for i in range(50): b.append(f'<programme start="202612{i % 28 + 1:02}{i % 24:02}0000 +0000" stop="202612{i % 28 + 1:02}{i % 24:02}5900 +0000" channel="ch{n}.tv"><title lang="en">Show {i} &lt;{n}&gt; é</title><desc>{"What happens. " * 20}</desc></programme>\n')
        return gzip.compress("".join(b + ["</tv>\n"]).encode(), 3)
    def answer(self, h):
        path = h.path.split("?")[0]
        if self.off: h.send_error(500); return
        if path in ("/get.php", "/guide.xml.gz"):
            d = self.playlist() if path == "/get.php" else self.guide()
            h.send_response(200); h.send_header("Content-Length", str(len(d))); h.end_headers(); h.wfile.write(d); return
        if path.endswith("list.m3u8"): h.send_response(200); h.end_headers(); h.wfile.write(b"#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\n1.ts\n"); return
        if path.endswith("dead.ts"): h.send_error(404); return
        n = int(path.split("/")[-1][:-3])
        with self.lock:
            busy = sum(self.open.values())
            if n in self.down or (self.limit and busy >= self.limit): self.refused += 1; go = False
            else: go = True; self.open[n] = self.open.get(n, 0) + 1; self.opened[n] = self.opened.get(n, 0) + 1; self.most = max(self.most, busy + 1)
        if not go: h.send_error(403); return
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-i", self.clips[n], "-c", "copy", "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            h.send_response(200); h.end_headers()
            while (d := ff.stdout.read1(65536)) and n not in self.down: h.wfile.write(d)
        except OSError: pass
        finally:
            ff.kill(); ff.wait()
            with self.lock: self.open[n] -= 1

class Heparin:
    def __init__(self, tmp, **settings):
        self.port = settings.setdefault("port", free_port()); settings.setdefault("network", False); settings.setdefault("guide_channel", False); settings.setdefault("keep_free", 1)  # Whatever there is on the disk here.
        self.path = os.path.join(tmp, "tv.json"); json.dump(settings, open(self.path, "w")); self.log = []; self.begin()
    def begin(self):
        self.p = subprocess.Popen([HEPARIN, self.path], stderr=subprocess.PIPE, text=True)
        def read(p):
            for l in p.stderr: self.log.append((time.time(), l.strip()))
        threading.Thread(target=read, args=(self.p,), daemon=True).start()
    def get(self, path, host="127.0.0.1", timeout=40):
        try:
            with urllib.request.urlopen(f"http://{host}:{self.port}{path}", timeout=timeout) as r: return r.status, r.read()
        except urllib.error.HTTPError as e: return e.code, e.read()
    def status(self): return json.loads(self.get("/status")[1])
    def ready(self, seconds=30):
        end = time.time() + seconds
        while time.time() < end:
            try:
                s = self.status()
                if s["channels"] and not s["refreshing"] and s["refresh"]["channels"]: return s
            except OSError: pass
            time.sleep(0.1)
        raise SystemExit(f"FAIL: not ready: {self.log}")
    def children(self):
        out = subprocess.run(["ps", "-axo", "pid=,ppid=,args="], capture_output=True, text=True).stdout
        # What announces it at home stays as long as the program does.
        return [(int(l.split()[0]), l) for l in out.splitlines() if len(l.split()) > 2 and l.split()[1] == str(self.p.pid) and "dns-sd" not in l]
    def ids(self):
        """Channel name -> path."""
        t = self.get("/playlist.m3u")[1].decode().splitlines(); return {a.rsplit('",', 1)[1]: b.split(str(self.port), 1)[1] for a, b in zip(t[1::2], t[2::2])}

class Viewer(threading.Thread):
    """Watches for `seconds` after the first byte, and keeps what arrived when."""
    def __init__(self, station, path, seconds, file=None):
        super().__init__(daemon=True); self.s, self.path, self.seconds, self.file = station, path, seconds, file
        self.asked = time.time(); self.first = 0; self.arrivals = []; self.total = 0; self.code = 0; self.ended = False; self.start()
    def run(self):
        try:
            r = urllib.request.urlopen(f"http://127.0.0.1:{self.s.port}{self.path}", timeout=40); self.code = r.status
            f = open(self.file, "wb") if self.file else None
            while not self.first or time.time() < self.first + self.seconds:
                d = r.read1(65536); now = time.time()
                if not d: self.ended = True; break
                self.first = self.first or now; self.total += len(d); self.arrivals.append((now, self.total))
                if f: f.write(d)
            r.close(); f and f.close()
        except urllib.error.HTTPError as e: self.code = e.code; self.why = e.read().decode().strip()
        except OSError as e: self.ended = True; self.why = str(e)
    def gap(self): return max((b[0] - a[0] for a, b in zip(self.arrivals, self.arrivals[1:])), default=99)

def look(path):
    """Width of the picture, steps back in time, gaps over half a second, and complaints of the decoder."""
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width:packet=stream_index,dts_time,pos,codec_type", "-of", "json", path], capture_output=True, text=True).stdout)
    last, back, gaps = {}, 0, []
    for k in p["packets"]:
        if "dts_time" not in k: continue
        t, s = float(k["dts_time"]), k["stream_index"]
        if s in last: back += t <= last[s]; gaps += [round(t - last[s], 2)] if t - last[s] > 0.5 else []
        last[s] = t
    err = subprocess.run(["ffmpeg", "-v", "warning", "-i", path, "-f", "null", "-"], capture_output=True, text=True).stderr.splitlines()
    return [s["width"] for s in p["streams"] if "width" in s], back, gaps, err, p["packets"]

def frozen(packets, arrivals):
    """Seconds that a player with half a second of its own buffer would stand still."""
    v = [(int(k["pos"]), float(k["dts_time"])) for k in packets if k["codec_type"] == "video" and "dts_time" in k and "pos" in k]
    clock = arrivals[0][0] + 0.5 - v[0][1]; i = 0; still = 0.0
    for pos, t in v:
        while i + 1 < len(arrivals) and arrivals[i][1] <= pos: i += 1
        late = arrivals[i][0] - (clock + t)
        if late > 0: still += late; clock += late
    return round(still, 2)

class Checks:
    def __init__(self): self.bad = 0
    def __call__(self, what, ok, more=""): self.bad += not ok; print("ok  " if ok else "FAIL", what, more, flush=True)
    def end(self, tmp):
        """What was recorded is kept only if something went wrong."""
        if self.bad: print("files:", tmp)
        else: shutil.rmtree(tmp, ignore_errors=True)
        print("FAIL" if self.bad else "PASS"); raise SystemExit(bool(self.bad))

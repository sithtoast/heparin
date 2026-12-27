#!/usr/bin/env python3
"""Cuts and stalls live sources behind the relay, and checks what a viewer receives.

Source 1 drops the connection mid-packet after 12 s, once. Source 2 goes silent (but stays
connected) after 8 s. Every connection starts its timestamps again from its own origin.
"""
import http.server, json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RELAY = os.path.join(HERE, "..", "relay-bin")
WATCH = 32
# With --convert, the relay converts the video too.
MORE = sys.argv[1:2]

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]

class Source(http.server.BaseHTTPRequestHandler):
    conns = {1: 0, 2: 0}
    raw = bytearray()          # what a relay without repair would have passed on
    def log_message(self, *a): pass
    def do_GET(self):
        n = int(self.path[1]); Source.conns[n] += 1; c = Source.conns[n]
        self.send_response(200); self.send_header("Content-Type", "video/mp2t"); self.end_headers()
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-stream_loop", "-1", "-i", clip, "-c", "copy",
            "-output_ts_offset", str(5000 if n == 2 else 0), "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        t0 = time.time()
        try:
            while True:
                d = ff.stdout.read1(65536)
                if not d: break
                if n == 1 and c == 1 and time.time() - t0 > 12:
                    d = d[:len(d) - 100]; self.wfile.write(d); Source.raw += d; events.append(("cut", time.time())); break
                if n == 2 and time.time() - t0 > 8:
                    events.append(("silent", time.time())); time.sleep(30); break
                self.wfile.write(d); Source.raw += d
        except OSError: pass
        finally: ff.kill(); ff.wait()

def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=stream_index,dts_time,pos,codec_type", "-of", "json", path],
                         capture_output=True, text=True).stdout
    return json.loads(out)["packets"]

def check(path):
    """Backward steps and gaps over 0.5 s per stream, and decoder complaints."""
    last, back, gaps = {}, 0, []
    for p in probe(path):
        if "dts_time" not in p: continue
        t, s = float(p["dts_time"]), p["stream_index"]
        if s in last:
            if t <= last[s]: back += 1
            elif t - last[s] > 0.5: gaps.append(round(t - last[s], 2))
        last[s] = t
    err = subprocess.run(["ffmpeg", "-v", "warning", "-i", path, "-f", "null", "-"], capture_output=True, text=True).stderr
    return back, gaps, [l for l in err.splitlines() if l.strip()]

def underruns(path, arrivals, start_buffer):
    """Seconds a player that starts after `start_buffer` seconds of waiting would sit frozen."""
    vids = [(int(p["pos"]), float(p["dts_time"])) for p in probe(path) if p["codec_type"] == "video" and "dts_time" in p and "pos" in p]
    clock = arrivals[0][0] + start_buffer - vids[0][1]; i = 0; frozen = 0.0
    for pos, dts in vids:
        while i + 1 < len(arrivals) and arrivals[i][1] <= pos: i += 1
        late = arrivals[i][0] - (clock + dts)
        if late > 0: frozen += late; clock += late
    return round(frozen, 2)

tmp = tempfile.mkdtemp(prefix="relay-test-")
clip, seen, bare = (os.path.join(tmp, f) for f in ("clip.ts", "viewer.ts", "unrepaired.ts"))
events = []
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30", "-f", "lavfi", "-i", "sine=440",
    "-t", "60", "-c:v", "libx264", "-preset", "veryfast", "-b:v", "4M", "-g", "30", "-bf", "2", "-c:a", "aac", clip], check=True)
src, port = free_port(), free_port()
srv = http.server.ThreadingHTTPServer(("127.0.0.1", src), Source); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
relay = subprocess.Popen([RELAY, *MORE, str(port), f"http://127.0.0.1:{src}/1", f"http://127.0.0.1:{src}/2"], stderr=subprocess.PIPE, text=True)
log = []
def reader():
    for l in relay.stderr: log.append((time.time(), l.strip()))
threading.Thread(target=reader, daemon=True).start()
try:
    time.sleep(7)
    r = urllib.request.urlopen(f"http://127.0.0.1:{port}/stream.ts", timeout=10)
    arrivals, total, t0 = [], 0, time.time()
    with open(seen, "wb") as f:
        while time.time() - t0 < WATCH:
            d = r.read1(65536)
            if not d: break
            f.write(d); total += len(d); arrivals.append((time.time(), total))
    status = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/status", timeout=5))
    rss = subprocess.run(["ps", "-o", "rss=,time=", "-p", str(relay.pid)], capture_output=True, text=True).stdout.split()
finally:
    relay.terminate()
open(bare, "wb").write(bytes(Source.raw))

print("events:"); [print(f"  {t - t0:6.2f}s  {w}") for t, w in sorted([(t, "SOURCE " + e) for e, t in events] + log)]
print("status:", status); print("relay memory MB, cpu time:", int(rss[0]) // 1024, rss[1])
gap = max(b[0] - a[0] for a, b in zip(arrivals, arrivals[1:])); print(f"longest time viewer got no data: {gap:.2f}s")
for name, path in (("unrepaired", bare), ("through relay", seen)):
    back, gaps, errs = check(path)
    print(f"{name}: backward steps={back} gaps={gaps} decoder warnings={len(errs)}"); [print("   ", e[:160]) for e in errs[:6]]
    result = (back, gaps)
frozen = underruns(seen, arrivals, 0.5); print("player frozen for:", frozen, "s")
ok = result == (0, []) and frozen == 0 and status["outages"] >= 2
print("files:", tmp); print("PASS" if ok else "FAIL"); sys.exit(not ok)

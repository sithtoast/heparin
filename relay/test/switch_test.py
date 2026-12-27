#!/usr/bin/env python3
"""Converts a channel with bad reception that then breaks off, with a backup of another size, scan and format.
Usage: switch_test.py FIRST.ts BACKUP.ts [PACKETS_FOR_EACH_BROKEN_ONE]"""
import http.server, json, os, random, re, socket, subprocess, sys, tempfile, threading, time, urllib.request
RELAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "relay-bin"); FILES = sys.argv[1:3]; RATE = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
hits = 0
def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
class Source(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        global hits
        n = int(self.path[1]); self.send_response(200); self.end_headers(); r = random.Random(4); t0 = time.time(); rest = b""
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-i", FILES[n], "-c", "copy", "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while d := ff.stdout.read1(65536):
                if n == 0:
                    if time.time() - t0 > 8: break
                    rest += d; out = b""
                    while len(rest) >= 188:
                        p = bytearray(rest[:188]); rest = rest[188:]; x = r.random() if time.time() - t0 > 2 else 1
                        if x < 1 / RATE: hits += 1
                        if x < 0.5 / RATE: continue
                        if x < 1 / RATE: p[r.randrange(20, 188)] ^= r.randrange(1, 256)
                        out += p
                    d = out
                self.wfile.write(d)
        except OSError: pass
        finally: ff.kill(); ff.wait()
src, port = free_port(), free_port(); srv = http.server.ThreadingHTTPServer(("127.0.0.1", src), Source); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = tempfile.mkdtemp(prefix="relay-switch-"); out = tmp + "/out.ts"
relay = subprocess.Popen([RELAY, "--convert", str(port), f"http://127.0.0.1:{src}/0", f"http://127.0.0.1:{src}/1"], stderr=open(tmp + "/log", "w"))
try:
    time.sleep(1); s = urllib.request.urlopen(f"http://127.0.0.1:{port}/stream.ts", timeout=10); t0 = time.time()
    with open(out, "wb") as f:
        while time.time() - t0 < 14: f.write(s.read1(65536))
    st = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/status", timeout=5))
finally: relay.terminate(); relay.wait()
print(open(tmp + "/log").read().strip()); print("broken packets:", hits, "|", {k: st[k] for k in ("outages", "splices", "converted", "damaged", "to_convert")})
back, holes, sizes = 0, {}, []
for kind in "va":
    last = None
    for l in subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "packet=pts_time", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.split():
        t = float(l.strip(","))
        if last is not None: back += t <= last; holes[kind] = max(holes.get(kind, 0), round(t - last, 2))
        last = t
for l in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=width,height", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.split():
    if not sizes or sizes[-1] != l: sizes.append(l)
errs = [l for l in subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-map", "0:v", "-f", "null", "-"], capture_output=True, text=True).stderr.splitlines() if "decod" in l or "corrupt" in l]
print(f"steps back: {back} | longest hole: picture {holes['v']} s, sound {holes['a']} s | sizes: {sizes} | decoder: {len(errs)} {errs[:2]}")
ok = back == 0 and st["outages"] >= 1 and len(sizes) >= 1 and holes["v"] < 1.5 and holes["a"] < 0.5 and len(errs) <= 2
print("PASS" if ok else "FAIL"); sys.exit(not ok)

#!/usr/bin/env python3
"""How much faster than live each kind of channel is converted, one at a time. Usage: speed_test.py FOLDER, which convert_test.py leaves."""
import glob, http.server, json, os, re, socket, subprocess, sys, threading, time, urllib.request
RELAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "relay-bin")
sent = set()
def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
class Source(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers()
        # When it's all sent the relay tries again, and must not get it twice.
        if self.path in sent: time.sleep(30); return
        sent.add(self.path)
        try: self.wfile.write(open(self.path, "rb").read()); time.sleep(30)
        except OSError: pass
port = free_port(); srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Source); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
def service():
    """Processor time so far of macOS's own decoders, which run outside of the relay."""
    t = 0
    for l in subprocess.run(["ps", "-axo", "time=,comm="], capture_output=True, text=True).stdout.splitlines():
        if "VTDecoder" in l or "VTEncoder" in l: m, s = l.split()[0].rsplit(":", 1); t += int(m.split(":")[-1]) * 60 + float(s)
    return t
for f in sorted(x for x in glob.glob(sys.argv[1] + "/*.ts") if ".out." not in x):
    long = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)
    mine = free_port(); before = service(); t = time.time(); r = subprocess.Popen([RELAY, "--convert", str(mine), f"http://127.0.0.1:{port}{f}"], stderr=subprocess.DEVNULL)
    was, now, end = -1, 0, t
    while time.time() - t < 20:
        time.sleep(0.05)
        try: st = json.load(urllib.request.urlopen(f"http://127.0.0.1:{mine}/status", timeout=5))
        except OSError: continue
        if st["converted"] != now: now = st["converted"]; end = time.time()
        elif now and st["to_convert"] < 188 and time.time() - end > 0.4: break
    used = subprocess.run(["ps", "-o", "time=", "-p", str(r.pid)], capture_output=True, text=True).stdout.strip().split(":"); spent = service() - before; r.kill(); r.wait()
    took = end - t; own = int(used[0]) * 60 + float(used[1])
    print(f"{os.path.basename(f)[:-3]}: {long:.0f} s in {took:.1f} s, {long / took:.1f} times live; live it takes {own / long * 100:.0f}% of a core, and macOS's decoders {spent / long * 100:.0f}%")

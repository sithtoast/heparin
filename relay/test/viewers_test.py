#!/usr/bin/env python3
"""Six viewers on one source, one of which never reads: the rest must not notice."""
import http.server, json, os, socket, subprocess, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RELAY = os.path.join(HERE, "..", "relay-bin"); conns = 0
def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
class Source(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        global conns; conns += 1
        self.send_response(200); self.end_headers()
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30", "-c:v", "libx264", "-preset", "ultrafast",
            "-b:v", "8M", "-minrate", "8M", "-maxrate", "8M", "-bufsize", "8M", "-g", "30", "-f", "mpegts", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while d := ff.stdout.read1(65536): self.wfile.write(d)
        except OSError: pass
        finally: ff.kill(); ff.wait()
src, port = free_port(), free_port()
srv = http.server.ThreadingHTTPServer(("127.0.0.1", src), Source); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
relay = subprocess.Popen([RELAY, *sys.argv[1:2], str(port), f"http://127.0.0.1:{src}/"], stderr=subprocess.DEVNULL)
got = {}
def view(i):
    r = urllib.request.urlopen(f"http://127.0.0.1:{port}/stream.ts", timeout=10); end = time.time() + 15; last = time.time(); gap = total = 0
    while time.time() < end:
        d = r.read1(65536); now = time.time(); gap = max(gap, now - last); last = now; total += len(d)
        if not d: break
    got[i] = (total, round(gap, 3))
try:
    time.sleep(5)
    dead = socket.create_connection(("127.0.0.1", port)); dead.sendall(b"GET /stream.ts HTTP/1.1\r\n\r\n")
    ts = [threading.Thread(target=view, args=(i,)) for i in range(5)]; [t.start() for t in ts]; time.sleep(10)
    status = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/status", timeout=5)); [t.join() for t in ts]
    rss = int(subprocess.run(["ps", "-o", "rss=", "-p", str(relay.pid)], capture_output=True, text=True).stdout) // 1024
finally: relay.terminate()
print("source connections:", conns, "| viewers (bytes, longest gap s):", got); print("status:", status, "| memory MB:", rss)
ok = conns == 1 and len(got) == 5 and status["viewers"] == 6 and all(b > 5e6 and g < 0.5 for b, g in got.values())
print("PASS" if ok else "FAIL"); sys.exit(not ok)

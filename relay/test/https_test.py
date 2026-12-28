#!/usr/bin/env python3
"""Sources over https and in chunks, certificates that can't be trusted, and sources that always end early."""
import http.server, json, os, socket, ssl, subprocess, sys, tempfile, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RELAY = os.path.join(HERE, "..", "relay-bin"); SECRET = "hunter2secret"
tmp = tempfile.mkdtemp(prefix="relay-https-"); clip, cert, key = (os.path.join(tmp, f) for f in ("clip.ts", "cert.pem", "key.pem"))
hits, lock, procs = {}, threading.Lock(), []

class Source(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        kind = self.path.split("?")[0].strip("/")
        with lock: hits[kind] = n = hits.get(kind, 0) + 1
        self.close_connection = True
        if kind == "redirect":
            self.send_response(302); self.send_header("Location", f"https://localhost:{tls}/redirected"); self.send_header("Content-Length", "0"); self.end_headers(); return
        chunked = kind == "chunked"
        self.send_response(200); self.send_header("Connection", "close")
        if chunked: self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        limit = 9 if kind == "good" and n == 1 else 0.7 if kind == "short" else 99
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-stream_loop", "-1", "-i", clip, "-c", "copy", "-f", "mpegts", "-flush_packets", "1", "-"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); t0 = time.time()
        try:
            while time.time() - t0 < limit and (d := ff.stdout.read1(65536)):
                self.wfile.write(b"%x\r\n%s\r\n" % (len(d), d) if chunked else d)
        except OSError: pass
        finally: ff.kill(); ff.wait()

def serve(secure):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Source); s.daemon_threads = True; s.handle_error = lambda *a: None
    if secure:
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(cert, key); s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s.server_address[1]

def start(url, trusted=True):
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    env = dict(os.environ); env.pop("CURL_CA_BUNDLE", None)
    if trusted: env["CURL_CA_BUNDLE"] = cert
    p = subprocess.Popen([RELAY, str(port), url], stderr=subprocess.PIPE, text=True, env=env); procs.append(p); log = []
    threading.Thread(target=lambda: [log.append(l.strip()) for l in p.stderr], daemon=True).start()
    for _ in range(100):
        if log: break
        time.sleep(0.1)
    return port, p, log

def record(port, secs, name):
    path = os.path.join(tmp, name + ".ts"); r = urllib.request.urlopen(f"http://127.0.0.1:{port}/stream.ts", timeout=12); end = time.time() + secs
    with open(path, "wb") as f:
        while time.time() < end and (d := r.read1(65536)): f.write(d)
    pk = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=stream_index,dts_time", "-of", "json", path], capture_output=True, text=True).stdout)["packets"]
    last, bad = {}, 0
    for p in pk:
        t, s = float(p["dts_time"]), p["stream_index"]; bad += s in last and not 0 < t - last[s] < 0.5; last[s] = t
    return len(pk), bad

results = {}
def case(f):
    def run():
        try: results[f.__name__] = f()
        except Exception as e: results[f.__name__] = (False, repr(e))
    t = threading.Thread(target=run); t.start(); return t

def secure_and_cut():
    port, p, log = start(f"https://localhost:{tls}/good?password={SECRET}"); time.sleep(5)
    seen = subprocess.run(["ps", "-axww", "-o", "ppid=,command="], capture_output=True, text=True).stdout.splitlines()
    curl = [l for l in seen if l.split()[0] == str(p.pid)]; leaked = any(SECRET in l for l in curl)
    n, bad = record(port, 12, "good"); p.terminate(); p.wait()
    return hits["good"] == 2 and n > 500 and bad == 0 and len(curl) == 1 and not leaked, dict(connections=hits["good"], packets=n, bad_steps=bad, curls=len(curl), password_visible=leaked, log=log)
def untrusted():
    port, p, log = start(f"https://localhost:{tls}/untrusted", trusted=False); time.sleep(6)
    return hits.get("untrusted", 0) == 0 and any("can't be trusted" in l for l in log) and len(log) < 12, dict(requests=hits.get("untrusted", 0), log=log[:4], tries=len(log) - 1)
def redirect():
    n, bad = record(start(f"http://127.0.0.1:{plain}/redirect")[0], 7, "redirect"); return n > 200 and bad == 0 and hits["redirected"] == 1, dict(packets=n, bad_steps=bad)
def chunked():
    n, bad = record(start(f"http://127.0.0.1:{plain}/chunked")[0], 7, "chunked"); return n > 200 and bad == 0, dict(packets=n, bad_steps=bad)
def ends_early():
    start(f"http://127.0.0.1:{plain}/short"); time.sleep(12); return 2 < hits["short"] < 11, dict(connections_in_12s=hits["short"])

subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost", "-keyout", key, "-out", cert], check=True, capture_output=True)
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30", "-f", "lavfi", "-i", "sine=440", "-t", "30", "-c:v", "libx264", "-preset", "veryfast", "-b:v", "4M", "-g", "30", "-c:a", "aac", clip], check=True)
tls, plain = serve(True), serve(False)
try: [t.join() for t in [case(f) for f in (secure_and_cut, untrusted, redirect, chunked, ends_early)]]
finally: [p.kill() for p in procs]
for k, (ok, info) in results.items(): print("PASS" if ok else "FAIL", k, info)
sys.exit(not all(ok for ok, _ in results.values()))

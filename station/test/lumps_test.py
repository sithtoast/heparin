"""Channels that come in lumps: several seconds at once, and then only signs of life for as long. Players have to get them evenly, nothing
may run dry or come twice, and the program mustn't connect again. usage: lumps_test.py [SECONDS]. It needs FFmpeg."""
import concurrent.futures, http.server, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request
from provider import Station
SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 45; D = tempfile.mkdtemp(); LONG = SECONDS + 60; bad = []; asked = {}
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=25:d={LONG}", "-f", "lavfi", "-i", f"sine=440:d={LONG}", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-g", "50", "-b:v", "1500k", "-c:a", "aac", "-muxrate", "2M", "-f", "mpegts", D + "/c.ts"], check=True)
clip = open(D + "/c.ts", "rb").read(); RATE = len(clip) / LONG; TABLES = clip[:188 * 40]; TABLES = b"".join(TABLES[i:i + 188] for i in range(0, len(TABLES), 188) if ((TABLES[i + 1] & 31) << 8 | TABLES[i + 2]) in (0, 17, 4096))
# How much comes at the beginning, then lumps and pauses in turn, and whether there are signs of life in between.
KINDS = {"ahead": (20, [(6, 8.7), (5, 2), (6, 7.3)], True), "rare": (20, [(6, 6), (8, 8), (6, 15.7), (15.7, 6)], True), "tight": (6, [(6, 6)], True), "mute": (14, [(6, 7), (6, 5)], False), "even": (3, [(0.04, 0.04)], False)}
class Source(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        name = self.path[1:]
        if name == "list": self.send_response(200); self.end_headers(); self.wfile.write(b"#EXTM3U\n" + b"".join(f"#EXTINF:-1,{k}\nhttp://127.0.0.1:{port}/{k}\n".encode() for k in KINDS)); return
        asked[name] = asked.get(name, 0) + 1; first, lumps, alive = KINDS[name]; self.send_response(200); self.end_headers(); begun = time.time(); have = 0.0; k = 0
        def send(s):
            nonlocal have
            a, b = (int(x * RATE) // 188 * 188 for x in (have, have + s)); self.wfile.write(clip[a:b]); have += s
        try:
            send(first)
            due = begun + (0 if name == "even" else lumps[-1][1])
            while have < LONG - 20:
                while time.time() < due:
                    if alive: self.wfile.write(TABLES[:376])
                    time.sleep(min(1.5, max(0, due - time.time())))
                s, pause = lumps[k % len(lumps)]; send(s); due += pause; k += 1
        except OSError: pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Source); port = srv.server_port; threading.Thread(target=srv.serve_forever, daemon=True).start()
def stamps(d):
    """When each picture is due, and where it is in the stream."""
    out = []
    for i in range(0, len(d) - 187, 188):
        a = d[i + 3] >> 4 & 3; o = i + 4 + (1 + d[i + 4] if a & 2 else 0)
        if d[i + 1] & 64 and d[o:o + 3] == b"\0\0\1" and d[o + 3] >= 0xE0:
            b = d[o + 14:o + 19] if d[o + 7] >> 6 == 3 else d[o + 9:o + 14]; out.append((i, ((b[0] >> 1 & 7) << 30 | b[1] << 22 | b[2] >> 1 << 15 | b[3] << 7 | b[4] >> 1) / 90000))
    return out
def play(name, url, web):
    """Watches, and says how it went: seconds until the start, the longest silence, how long a player that starts after a second would stand still, and jumps."""
    t0 = time.time(); got = bytearray(); ev = []
    with urllib.request.urlopen(url, timeout=25) as u:
        while time.time() - t0 < SECONDS and (b := u.read1(65536)): ev.append((len(got), time.time() - t0)); got += b
    if web:
        open(f"{D}/{name}.mp4", "wb").write(got)
        at = 0
        while at + 8 <= len(got) and at + (n := int.from_bytes(got[at:at + 4], "big")) <= len(got) and n >= 8: at += n
        open(f"{D}/{name}.mp4", "wb").write(got[:at])
        p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=dts_time,pos", "-of", "json", f"{D}/{name}.mp4"], capture_output=True).stdout)["packets"]; s = [(int(x["pos"]), float(x["dts_time"])) for x in p]
    else: s = stamps(got)
    k = 0; arrived = []
    for pos, t in s:
        while k + 1 < len(ev) and ev[k + 1][0] <= pos: k += 1
        arrived.append((ev[k][1], t))
    start = arrived[0][0] + 1; base = arrived[0][1]; still = 0.0
    for w, t in arrived: still = max(still, w - (start + t - base))
    steps = [b - a for (_, a), (_, b) in zip(s, s[1:])]
    return arrived[0][0], max(b[1] - a[1] for a, b in zip(ev, ev[1:])), still, [round(x, 2) for x in steps if not 0 < x < 0.2]
s = Station(D, playlist=f"http://127.0.0.1:{port}/list", cushion=4)
try:
    s.ready(); ids = s.ids(); names = list(KINDS)
    def one(name):
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            a = pool.submit(play, name, f"http://127.0.0.1:{s.port}{ids[name]}", False); b = pool.submit(play, name, f"http://127.0.0.1:{s.port}{ids[name].replace('/channel/', '/watch/').replace('.ts', '.mp4')}", True); return a.result(), b.result()
    with concurrent.futures.ThreadPoolExecutor(len(KINDS)) as pool: got = dict(zip(names, pool.map(one, names)))
    for name in names:
        for what, (first, quiet, still, jumps) in zip(("player", "browser"), got[name]):
            says = f"starts after {first:.1f} s, longest silence {quiet:.1f} s, stands still {still:.1f} s, jumps {jumps}"
            check(still < (2.5 if name == "tight" else 0.1) and not jumps and first < 7.5 and (what == "browser" or name == "tight" or quiet < 1), f"{name}, {what}", says)
        check(asked[name] == 1, f"{name}: one connection", asked[name])
    s.p.terminate(); s.p.wait(); s.begin(); s.ready()
    def begins(name):
        t = time.time(); u = urllib.request.urlopen(f"http://127.0.0.1:{s.port}{ids[name].replace('/channel/', '/watch/').replace('.ts', '.mp4')}", timeout=25); n = 0
        while n < 200000: n += len(u.read1(65536))
        u.close(); return time.time() - t
    with concurrent.futures.ThreadPoolExecutor(3) as pool: quick = dict(zip(("ahead", "rare", "mute"), pool.map(begins, ("ahead", "rare", "mute"))))
    check(max(quick.values()) < 3, "known channels start quickly", {k: round(v, 1) for k, v in quick.items()})
    log = open(D + "/tv-data/log.txt").read(); check("no reply" not in log, "nothing took too long to answer"); check("then the source went on. Viewers had" in log and "broke off after" not in log, "the log has the long pause, and no breaks"); print("    ", next((l for l in log.splitlines() if "then the source went on" in l), "no such line"), flush=True)
    print("     learned:", open(D + "/tv-data/pace.json").read() if os.path.exists(D + "/tv-data/pace.json") else "nothing", flush=True)
finally: s.p.terminate(); s.p.wait(); srv.shutdown(); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))

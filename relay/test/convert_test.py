#!/usr/bin/env python3
"""Converts five kinds of channel at once, and checks picture, sound, times and the programme clock.

Each has a white flash and a beep at the start of every second, so that sound and picture can be compared.
Usage: convert_test.py [SECONDS]
"""
import http.server, json, os, re, socket, subprocess, sys, tempfile, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); RELAY = os.path.join(HERE, "..", "relay-bin")
WATCH = int(sys.argv[1]) if len(sys.argv) > 1 else 12
FIELDS = ["-flags", "+ilme+ildct"]
# name: size, pictures a second, interlaced, dot shape, codec, sound; then what has to come out
KINDS = {
    "mpeg2-1080i": ("1920x1080", 25, True, "1/1", ["-c:v", "mpeg2video", "-b:v", "15M", "-bf", "2", "-g", "12"], ["-c:a", "ac3"]),
    "mpeg2-576i":  ("720x576", 25, True, "64/45", ["-c:v", "mpeg2video", "-b:v", "5M", "-bf", "2", "-g", "12"], ["-c:a", "mp2"]),
    "h264-1080i":  ("1920x1080", 30, True, "1/1", ["-c:v", "libx264", "-preset", "veryfast", "-b:v", "8M", "-g", "30", "-bf", "2"], ["-c:a", "aac"]),
    "h264-720p":   ("1280x720", 60, False, "1/1", ["-c:v", "libx264", "-preset", "veryfast", "-b:v", "6M", "-g", "60", "-bf", "3"], ["-c:a", "ac3"]),
    "hevc-1080p":  ("1920x1080", 25, False, "1/1", ["-c:v", "libx265", "-preset", "ultrafast", "-b:v", "5M", "-x265-params", "log-level=error:keyint=25:bframes=3"], ["-c:a", "aac"]),
}

def free_port():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
def run(*a): return subprocess.run(a, capture_output=True, text=True)

def make(name, path):
    size, rate, fields, dot, video, sound = KINDS[name]
    # A bar moves across, so that rows of two moments would show.
    pic = f"testsrc2=size={size}:rate={rate * (2 if fields else 1)},drawbox=w=iw:h=ih/4:color=white:t=fill:enable='lt(mod(t,1),0.1)'"
    if fields: pic += ",interlace=scan=tff:lowpass=off"
    pic += f",setsar={dot}"
    beep = "aevalsrc='if(lt(mod(t,1),0.1),0.8*sin(2*PI*1000*t),0)':s=48000:c=stereo"
    p = run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", pic, "-f", "lavfi", "-i", beep, "-t", str(WATCH + 8), "-pix_fmt", "yuv420p",
            *video, *(FIELDS if fields else []), *sound, "-b:a", "192k", path)
    if p.returncode: sys.exit(p.stderr)

class Source(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "video/mp2t"); self.end_headers()
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-i", clips[self.path[1:]], "-c", "copy", "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while d := ff.stdout.read1(65536): self.wfile.write(d)
            time.sleep(5)
        except OSError: pass
        finally: ff.kill(); ff.wait()

def packets(path, kind):
    out = run("ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "packet=pts_time,dts_time,size,data_hash", "-show_data_hash", "crc32", "-of", "json", path).stdout
    return json.loads(out)["packets"]

def clock_margin(path):
    """The least time from the programme clock to the picture or sound that comes after it."""
    d = open(path, "rb").read(); least, pcr = 9e9, None; pmt = video = None; cc = {}; breaks = 0
    # The first two packets are the tables that each new viewer gets, out of turn.
    for i in range(2 * 188, len(d) - 187, 188):
        p = d[i:i + 188]; assert p[0] == 0x47, "lost the packets"
        pid = (p[1] & 31) << 8 | p[2]; f = 4 + (1 + p[4] if p[3] & 32 else 0)
        if p[3] & 16:
            if pid in cc and (cc[pid] + 1) & 15 != p[3] & 15: breaks += 1
            cc[pid] = p[3] & 15
        elif pid in cc and cc[pid] != p[3] & 15: breaks += 1
        if p[3] & 32 and p[4] >= 7 and p[5] & 16: pcr = (int.from_bytes(p[6:11], "big") >> 7) / 90000
        if p[1] & 64 and p[3] & 16 and p[f:f + 3] == b"\0\0\1" and p[f + 7] & 128 and pcr is not None:
            s = p[f + 14:f + 19] if p[f + 7] & 64 else p[f + 9:f + 14]
            t = ((s[0] >> 1 & 7) << 30 | s[1] << 22 | s[2] >> 1 << 15 | s[3] << 7 | s[4] >> 1) / 90000
            least = min(least, t - pcr)
    return least, breaks

def drop_last(path):
    """The viewer left in the middle of a picture, so leave that one out."""
    d = open(path, "rb").read(); video = None
    for i in range(len(d) // 188 * 188 - 188, 0, -188):
        if d[i + 1] & 64 and d[i + 3] & 16:
            f = i + 4 + (1 + d[i + 4] if d[i + 3] & 32 else 0)
            if d[f:f + 4] == b"\0\0\1\xe0": break
    pid = d[i + 1] & 31, d[i + 2]
    open(path, "wb").write(d[:i] + b"".join(d[j:j + 188] for j in range(i, len(d) - 187, 188) if (d[j + 1] & 31, d[j + 2]) != pid))

def flashes(path):
    out = run("ffmpeg", "-v", "info", "-copyts", "-i", path, "-map", "0:v", "-vf", "crop=iw:ih/8:0:ih/16,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-fps_mode", "passthrough", "-f", "null", "-").stderr
    seen, t, was = [], None, True
    for l in out.splitlines():
        if m := re.search(r"pts_time:([\d.]+)", l): t = float(m[1])
        if m := re.search(r"YAVG=([\d.]+)", l):
            now = float(m[1]) > 225
            if now and not was: seen.append(t)
            was = now
    return seen
def beeps(path):
    out = run("ffmpeg", "-v", "info", "-copyts", "-i", path, "-map", "0:a", "-af", "silencedetect=n=-30dB:d=0.3", "-f", "null", "-").stderr
    return [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
def apart(path):
    """How much later the flash is than the beep, in milliseconds, for each second."""
    b = beeps(path); return [round(min((f - x for x in b), key=abs) * 1000) for f in flashes(path) if b]

def check(name):
    size, rate, fields, dot, _, _ = KINDS[name]; src, out = clips[name], outs[name]; bad = []; drop_last(out)
    v = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_name,width,height,sample_aspect_ratio,field_order", "-of", "json", out).stdout)["streams"][0]
    want = dot.replace("/", ":")
    if (v["codec_name"], f'{v["width"]}x{v["height"]}') != ("h264", size): bad.append(f"wrong video: {v}")
    if v.get("sample_aspect_ratio", "1:1") != want: bad.append(f'dots are {v.get("sample_aspect_ratio")}, not {want}')
    if v.get("field_order", "progressive") not in ("progressive", "unknown"): bad.append("still interlaced")
    p = packets(out, "v"); t = [float(x["pts_time"]) for x in p]; step = 1 / (rate * (2 if fields else 1))
    odd = [round(b - a, 4) for a, b in zip(t, t[1:]) if abs(b - a - step) > 0.002]
    if odd: bad.append(f"uneven times: {odd[:5]} ({len(odd)} of {len(t)})")
    # The sound has to be the very same, without anything missing.
    a = [x["data_hash"] for x in packets(src, "a")]; b = [x["data_hash"] for x in packets(out, "a")]
    # A viewer who joins or leaves midway can get half a piece at both ends.
    mid = b[2:-2]; at = next((i for i in range(len(a)) if a[i:i + 40] == mid[:40]), None)
    if at is None or a[at:at + len(mid)] != mid: bad.append("the sound isn't the same")
    margin, breaks = clock_margin(out); was, _ = clock_margin(src)
    if margin < 0.05: bad.append(f"the clock is too late: {margin:.3f} s")
    if breaks > 0: bad.append(f"{breaks} packets out of order")
    before, after = apart(src), apart(out)
    if not after or abs(sorted(after)[len(after) // 2] - sorted(before)[len(before) // 2]) > 1000 * step * 2 + 1: bad.append("sound and picture drifted")
    errs = [l for l in run("ffmpeg", "-v", "warning", "-i", out, "-f", "null", "-").stderr.splitlines() if l.strip()]
    if errs: bad.append(f"decoder: {errs[0][:120]} ({len(errs)})")
    mbit = sum(int(x["size"]) for x in p) * 8 / (t[-1] - t[0]) / 1e6
    print(f"{name}: {len(p)} pictures, {len(b)} pieces of sound, {mbit:.1f} Mbit/s, dots {want}, flash after beep {before[:3]} -> {after[:3]} ms, clock margin {was:.2f} -> {margin:.2f} s, processor {cpu[name]}")
    for x in bad: print("   BAD", x)
    return not bad

tmp = tempfile.mkdtemp(prefix="relay-convert-"); clips = {n: f"{tmp}/{n}.ts" for n in KINDS}; outs = {n: f"{tmp}/{n}.out.ts" for n in KINDS}; cpu = {}
def all_at_once(f):
    res = {}; ts = [threading.Thread(target=lambda n=n: res.__setitem__(n, f(n))) for n in KINDS]
    [t.start() for t in ts]; [t.join() for t in ts]; return res
all_at_once(lambda n: make(n, clips[n]))
port = free_port(); srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Source); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
def watch(n):
    mine = free_port(); r = subprocess.Popen([RELAY, "--convert", str(mine), f"http://127.0.0.1:{port}/{n}"], stderr=open(f"{tmp}/{n}.log", "w"))
    try:
        time.sleep(1); s = urllib.request.urlopen(f"http://127.0.0.1:{mine}/stream.ts", timeout=10); t0 = time.time()
        with open(outs[n], "wb") as f:
            while time.time() - t0 < WATCH: f.write(s.read1(65536))
        used = run("ps", "-o", "time=,rss=", "-p", str(r.pid)).stdout.split(); m, sec = used[0].split(":")
        cpu[n] = f"{(int(m) * 60 + float(sec)) / (WATCH + 1) * 100:.0f}%, {int(used[1]) // 1024} MB"
        status[n] = json.load(urllib.request.urlopen(f"http://127.0.0.1:{mine}/status", timeout=5))
    finally: r.terminate(); r.wait()
status = {}; all_at_once(watch)
for n in KINDS: print(open(f"{tmp}/{n}.log").read().strip().splitlines()[-1], "|", {k: status.get(n, {}).get(k) for k in ("converted", "damaged", "to_convert")})
ok = all(all_at_once(lambda n: check(n)).values()); print("files:", tmp); print("PASS" if ok else "FAIL"); sys.exit(not ok)

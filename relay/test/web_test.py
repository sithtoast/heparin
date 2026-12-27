"""Plays made-up channels of many kinds through `relay --web`, and checks the MP4 that comes out: no errors, H.264 with whole
pictures, AAC, and flashes that come together with their beeps. usage: web_test.py RELAY"""
import array, concurrent.futures, http.server, json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request
RELAY = sys.argv[1]; D = tempfile.mkdtemp(); SECONDS = 16; TAKE = 9
def run(*a): return subprocess.run([str(x) for x in a], capture_output=True)
def ff(*a):
    r = run("ffmpeg", "-v", "error", "-y", *a)
    if r.returncode: raise SystemExit(r.stderr.decode()[-800:])
    return r.stdout
H264 = ["-c:v", "libx264", "-preset", "veryfast", "-g", "50", "-b:v", "3M"]
INTER = ["-vf", "tinterlace=interleave_top,fieldorder=tff"]
# name: size, rate, video, sound, channels, whether it has to be converted
KINDS = {
    "h264-aac": ("1280x720", 50, H264, ["-c:a", "aac"], "stereo", False),
    "h264-aac51": ("1280x720", 25, H264, ["-c:a", "aac", "-b:a", "320k"], "5.1", False),
    # HE-AAC whose headers call it Main, as some channels have it.
    "h264-aac-main": ("1280x720", 25, H264, ["-c:a", "aac"], "stereo", False),
    "h264i-ac3": ("1280x720", 50, INTER + H264 + ["-flags", "+ildct+ilme"], ["-c:a", "ac3", "-b:a", "384k"], "5.1", True),
    "mpeg2i-mp2": ("720x576", 50, INTER + ["-c:v", "mpeg2video", "-b:v", "5M", "-g", "12", "-bf", "2", "-flags", "+ildct+ilme", "-aspect", "16:9"], ["-c:a", "mp2", "-b:a", "192k"], "stereo", True),
    "hevc-eac3": ("1280x720", 25, ["-c:v", "libx265", "-preset", "ultrafast", "-g", "50", "-x265-params", "log-level=none"], ["-c:a", "eac3", "-b:a", "192k"], "stereo", True),
    "h264-10bit": ("640x360", 25, H264 + ["-pix_fmt", "yuv420p10le"], ["-c:a", "aac"], "mono", False),
    "h264-silent": ("640x360", 25, H264, None, None, False),
}
def make(name):
    size, rate, video, sound, layout, _ = KINDS[name]
    a = ["-f", "lavfi", "-i", f"color=black:s={size}:r={rate}:d={SECONDS},drawbox=c=white:t=fill:enable='lt(mod(t,1),0.1)'"]
    if sound: a += ["-f", "lavfi", "-i", f"sine=1000:r=48000:d={SECONDS},volume='if(lt(mod(t,1),0.1),6,0)':eval=frame:enable=1,aformat=channel_layouts=mono", "-af", f"asetnsamples=48,pan={layout}|" + "|".join(f"c{i}=c0" for i in range({"mono": 1, "stereo": 2, "5.1": 6}[layout]))]
    pix = [] if "-pix_fmt" in video else ["-pix_fmt", "yuv420p"]
    ff(*a, *pix, *video, *(sound or []), "-f", "mpegts", f"{D}/{name}.ts")
    if name.endswith("-main"):
        # macOS's HE-AAC begins 0.13 s late.
        ff("-ss", 0.13, "-i", f"{D}/{name}.ts", "-vn", f"{D}/{name}.wav")
        r = run("afconvert", "-f", "adts", "-d", "aach", "-b", 64000, f"{D}/{name}.wav", f"{D}/{name}.aac")
        if r.returncode: raise SystemExit(r.stderr.decode())
        b = bytearray(open(f"{D}/{name}.aac", "rb").read()); i = 0
        while i + 7 <= len(b): b[i + 2] &= 63; i += (b[i + 3] & 3) << 11 | b[i + 4] << 3 | b[i + 5] >> 5
        open(f"{D}/{name}.aac", "wb").write(b); os.rename(f"{D}/{name}.ts", f"{D}/{name}-0.ts")
        ff("-i", f"{D}/{name}-0.ts", "-i", f"{D}/{name}.aac", "-map", "0:v", "-map", "1:a", "-c", "copy", f"{D}/{name}.ts")
    return name
class Source(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        data = open(f"{D}/{self.path[1:]}.ts", "rb").read(); self.send_response(200); self.end_headers()
        # Three seconds at once, then as it would come from a broadcaster.
        rate = len(data) / SECONDS; begun = time.time() - 3; at = 0
        try:
            while at < len(data):
                n = min(len(data), int((time.time() - begun) * rate)) // 188 * 188
                self.wfile.write(data[at:n]); at = n
                if n + 188 > len(data): break
                time.sleep(0.02)
            time.sleep(5)
        except OSError: pass
def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
def edges(v, on, off):
    """Where `v` goes up, as places in it."""
    out = []; high = True
    for i, x in enumerate(v):
        if not high and x > on: high = True; out.append(i)
        elif high and x < off: high = False
    return out
def play(name):
    p = port(); r = subprocess.Popen([RELAY, "--web", str(p), f"http://127.0.0.1:{src}/{name}"], stderr=subprocess.PIPE)
    try:
        time.sleep(0.5); begun = time.time(); first = None; data = b""
        with urllib.request.urlopen(f"http://127.0.0.1:{p}/stream.mp4", timeout=10) as u:
            kind = u.headers["Content-Type"]
            while time.time() - begun < TAKE:
                b = u.read1(65536)
                if not b: break
                first = first or time.time() - begun; data += b
        status = json.load(urllib.request.urlopen(f"http://127.0.0.1:{p}/status", timeout=5))
        cpu = run("ps", "-o", "time=", "-p", r.pid).stdout.decode().strip()
    finally: r.kill(); said = r.stderr.read().decode()
    # Only whole boxes: it was cut off somewhere.
    at = 0; boxes = []
    while at + 8 <= len(data):
        n = int.from_bytes(data[at:at + 4], "big")
        if n < 8 or at + n > len(data): break
        boxes.append(data[at + 4:at + 8].decode("latin1")); at += n
    f = f"{D}/{name}.mp4"; open(f, "wb").write(data[:at])
    info = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json", f).stdout or b"{}").get("streams", [])
    bad = run("ffmpeg", "-v", "warning", "-xerror", "-i", f, "-f", "null", "-").stderr.decode()
    v = next((s for s in info if s["codec_type"] == "video"), {}); a = next((s for s in info if s["codec_type"] == "audio"), {})
    problems = []
    def need(ok, what):
        if not ok: problems.append(what)
    size, rate, _, sound, layout, conv = KINDS[name]
    need(kind == "video/mp4", f"type {kind}"); need(v.get("codec_name") == "h264", f"video {v.get('codec_name')}")
    need(f"{v.get('width')}x{v.get('height')}" == size, f"size {v.get('width')}x{v.get('height')}")
    need(v.get("display_aspect_ratio") == "16:9", f"shape {v.get('display_aspect_ratio')}")
    need(v.get("field_order", "progressive") in ("progressive", "unknown") and v.get("pix_fmt") in (("yuv420p10le",) if name == "h264-10bit" else ("yuv420p", "yuvj420p")), f"{v.get('field_order')} {v.get('pix_fmt')}")
    need((a.get("codec_name") == "aac") == bool(sound), f"sound {a.get('codec_name')}")
    if sound: at = data.find(b"esds") + 30; need(data[at] >> 3 == 2, f"kind of sound {data[at] >> 3}, not plain AAC")
    need((status.get("converted", 0) > 0) == conv, f"converted {status.get('converted')} pictures"); need(not bad, "FFmpeg says: " + bad[:300])
    # When each picture is shown, and how bright it is.
    t = [float(x.split(",")[0]) for x in run("ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=pts_time", "-of", "csv=p=0", f).stdout.decode().split()]
    # Where it was cut off, pictures are missing that would have been shown before the last one.
    end = max(t, default=0) - 0.3
    y = run("ffmpeg", "-v", "error", "-copyts", "-i", f, "-vf", "scale=1:1:flags=area,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-").stdout
    gaps = max((b - a for a, b in zip(t, t[1:]) if b < end), default=9); need(gaps < 0.07, f"a gap of {gaps:.3f} s between pictures")
    need(len(t) == len(y), f"{len(t)} times, {len(y)} pictures")
    flashes = [t[i] for i in edges(y, 128, 100)]; need(len(flashes) > 6, f"{len(flashes)} flashes")
    off = None
    if sound:
        start = float(run("ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "packet=pts_time", "-of", "csv=p=0", "-read_intervals", "%+#1", f).stdout.decode().split()[0].strip(","))
        raw = array.array("f"); b = run("ffmpeg", "-v", "error", "-flags2", "+skip_manual", "-i", f, "-map", "0:a", "-ac", "1", "-f", "f32le", "-").stdout; raw.frombytes(b[:len(b) // 4 * 4])
        loud = [max(map(abs, raw[i:i + 48])) for i in range(0, len(raw), 48)]; top = max(loud, default=0)
        # Of what is converted, macOS's encoder says itself how much its sound is late. AAC's decoders add nothing to that.
        beeps = [start + i / 1000 for i in edges(loud, top * 0.5, top * 0.2)]
        need(len(beeps) > 6, f"{len(beeps)} beeps"); need(top > 0.1, f"loudness {top:.2f}")
        d = [min((b - f for f in flashes), key=abs) for b in beeps[1:-1]] if flashes else [9]
        off = max(d, key=abs); need(abs(off) < 0.045, f"sound {off * 1000:.0f} ms off")
    else: need(not a, "sound out of nothing")
    need(first and first < 6, f"first picture after {first} s")
    return name, problems, f"first data {first:.1f} s, {len(t)} pictures, {len(flashes)} flashes" + (f", sound {off * 1000:+.0f} ms, up to {top:.2f}, {a.get('channels')} channels" if off is not None else "") + f", processor {cpu}" + (f", said {said.strip()[:200]}" if said.strip() and problems else "")
src = port(); srv = http.server.ThreadingHTTPServer(("127.0.0.1", src), Source); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
names = [n for n in KINDS if len(sys.argv) < 3 or n in sys.argv[2:]]; bad = 0
with concurrent.futures.ThreadPoolExecutor(3) as pool: list(pool.map(make, names))
with concurrent.futures.ThreadPoolExecutor(7) as pool:
    for name, problems, says in pool.map(play, names):
        bad += bool(problems); print(("BAD " if problems else "ok  ") + f"{name:12} {says}"); [print("     -", p) for p in problems]
print("PASS" if not bad else "FAIL", D if bad else ""); sys.exit(bool(bad))

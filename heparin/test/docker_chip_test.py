"""Tests the container with a video chip, which is a made-up one: `angiogram/test/nvidia` has the driver, and DRIVER names the folder with
it. It converts for browsers and players, makes the guide channel, and plays films from a folder. It says nothing about real chips or speed.

It needs Docker, FFmpeg, and the image that IMAGE names, for the processor in PLATFORM: `heparin:latest` and `amd64` if they're not there."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from provider import Provider, free_port
IMAGE, ARCH, DRIVER = os.environ.get("IMAGE", "heparin:latest"), os.environ.get("PLATFORM", "amd64"), os.path.abspath(os.environ["DRIVER"])
NAME = f"heparin-chip-{os.getpid()}"; WORD = "container pass"; port = free_port(); bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def docker(*a, ok=True):
    r = subprocess.run(["docker", *a], capture_output=True, text=True)
    if ok and r.returncode: raise SystemExit(f"FAIL: docker {a[0]}: {r.stderr}")
    return (r.stdout + r.stderr).strip()
def ask(path, what=None, key="", timeout=20):
    h = {**({"Content-Type": "application/json"} if what is not None else {}), **({"Cookie": f"heparin_key={key}"} if key else {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", None if what is None else json.dumps(what).encode(), h), timeout=timeout) as u: return u.status, u.read().decode(), u.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
    except OSError as e: return 0, str(e), {}
def wait(f, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if f(): return True
        except (OSError, ValueError, KeyError): pass
        time.sleep(0.2)
    return False
def watch(path, seconds):
    b, end, f = 0, time.time() + seconds, D + "/" + re.sub(r"\W", "_", path)
    with open(f, "wb") as o:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=seconds) as u:
                while time.time() < end and (d := u.read1(1 << 20)): b += len(d); o.write(d)
        except OSError: pass
    return f
def about(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate", "-of", "csv=p=0", f], capture_output=True, text=True).stdout
    return sorted({x.strip(",") for x in out.replace("\r", "").split("\n") if x.strip()})
def pictures(f, w, h, n=20):
    """The brightness of some pictures, from half a second on."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ss", "0.5", "-map", "0:v:0", "-frames:v", str(n), "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], capture_output=True).stdout; size = w * h * 3 // 2
    return [raw[i * size:i * size + w * h] for i in range(len(raw) // size)]
def gaps(f):
    """The times between pictures, in 1/90000 seconds, and how often each is there."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts", "-of", "csv=p=0", f], capture_output=True, text=True).stdout
    t = [int(x.strip(",")) for x in out.split() if x.strip(",").isdigit()]; d = [b - a for a, b in zip(t, t[1:])]
    return {x: d.count(x) for x in sorted(set(d))}
def painted(p, w, h):
    """Whether it's a picture that the made-up decoder paints: brighter by one with each dot, and by two with each row."""
    n = p[0] - 16
    return all(p[y * w + x] == 16 + (x + 2 * y + n) % 200 for y in range(0, h, 7) for x in range(0, w, 5))

class Far(Provider):
    """The second channel is MPEG-2 with MP2, and the third interlaced MPEG-2 with AC-3."""
    def __init__(self, tmp):
        super().__init__(3, tmp)
        for n, extra, a in ((2, [], "mp2"), (3, ["-vf", "interlace", "-flags", "+ilme+ildct"], "ac3")):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={320 + 16 * n}x240:rate={50 if extra else 25}", "-f", "lavfi", "-i", "sine=440", "-t", "90", *extra, "-c:v", "mpeg2video", "-g", "25", "-bf", "2", "-b:v", "1M", "-c:a", a, self.clips[n]], check=True)
    def url(self, path): return f"http://host.docker.internal:{self.port}{path}"
D = tempfile.mkdtemp(prefix="heparin-chip-"); p = Far(D); os.makedirs(D + "/films/Films")
for name, how in (("One.mkv", ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac"]), ("Two.mkv", ["-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=0", "-pix_fmt", "yuv420p", "-c:a", "ac3"]), ("Three.mkv", ["-c:v", "mpeg2video", "-b:v", "3M", "-c:a", "mp3"])):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:size=640x360:rate=25", "-f", "lavfi", "-i", "sine=440", "-t", "8", *how, f"{D}/films/Films/{name}"], check=True)
os.makedirs(D + "/films/More")
for name, how in (("A.mkv", ["-c:v", "mpeg4", "-bf", "2"]), ("B.webm", ["-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus"]), ("C.webm", ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus"]), ("D.mkv", ["-c:v", "libsvtav1", "-preset", "11", "-pix_fmt", "yuv420p"])):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:size=640x360:rate=25", "-f", "lavfi", "-i", "sine=440", "-t", "6", *how, f"{D}/films/More/{name}"], check=True, stderr=subprocess.DEVNULL)
def begin(say):
    docker("run", "-d", "--platform", "linux/" + ARCH, "--name", NAME, "-p", f"127.0.0.1:{port}:8090", "-v", f"{NAME}-c:/config", "-v", f"{D}/films:/media:ro", "-v", f"{DRIVER}:/driver:ro",
        "-e", "LD_LIBRARY_PATH=/driver", "-e", "NVFAKE=" + say, "-e", "NVFAKE_LOG=/config/driver.log", "-e", f"HEPARIN_PASSWORD={WORD}", "-e", "TZ=America/New_York", IMAGE)
    check(wait(lambda: ask("/")[0] == 200), "it starts"); return (ask("/api/enter", {"password": WORD})[2].get("Set-Cookie") or "").split(";")[0].partition("=")[2]
def driver(): return docker("exec", NAME, "cat", "/config/driver.log", ok=False)
try:
    key = begin(""); g = json.loads(ask("/api/settings", key=key)[1])
    check(g["converts"] and g["chip"] == "Quadro Made-Up" and "video is converted by the Quadro Made-Up" in ask("/api/log", key=key)[1], "it finds the chip, and says so", g["chip"])
    check(g["video"]["what"] == "Quadro Made-Up" and g["video"]["encodes"] == ["H.264", "HEVC"] and sorted(g["video"]["decodes"]) == ["AV1", "H.264", "HEVC", "MPEG-2", "MPEG-4", "VC-1", "VP8", "VP9"], "and what it can do", g["video"])
    got = ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "playlist": p.url("/get.php?password=hunter2"), "keep_free": 1, "cushion": 1, "streams": 4, "folders": [{"path": "/media/Films", "name": "Films", "number": 901}, {"path": "/media/More", "name": "More", "number": 902}]}}, key)
    check(got[0] == 200 and wait(lambda: json.loads(ask("/status")[1])["channels"] == 8 and not json.loads(ask("/status")[1])["refreshing"], 60), "channels, the guide channel and two of films", got[1].strip())
    ids = {c["name"]: c["id"] for c in json.loads(ask("/api/channels")[1])["channels"]}; two, three, films, more, guide = ids["Channel 2, HD"], ids["Channel 3, HD"], ids["Films"], ids["More"], next(i for i in ids.values() if "guide" in i)
    seen = {}
    def look(name, path, s): seen[name] = watch(path, s)
    def all_at_once(*a): jobs = [threading.Thread(target=look, args=x) for x in a]; [j.start() for j in jobs]; [j.join() for j in jobs]
    all_at_once(("two", f"/watch/{two}.mp4", 10), ("three", f"/watch/{three}.mp4", 10))
    a, b = about(seen["two"]), about(seen["three"]); q = pictures(seen["two"], 352, 240)
    check("h264,352,240,25/1" in a and any(x.startswith("aac") for x in a), "a browser gets MPEG-2 as H.264", a)
    check(len(q) == 20 and all(painted(x, 352, 240) for x in q) and len(set(q)) == 20, "with exactly the pictures that the chip decoded", f"{len(q)}, {sum(painted(x, 352, 240) for x in q)} right")
    check("h264,368,240,50/1" in b, "and both moments of interlaced ones", b)
    check(not any(json.loads(ask(f"/api/state/{i}")[1])["stuck"] for i in (two, three)), "nothing is stuck")
    all_at_once(("guide", f"/channel/{guide}.ts", 8)); a = about(seen["guide"]); q = pictures(seen["guide"], 1280, 720, 3)
    check(any(x.startswith("h264,1280,720") for x in a) and any(x.startswith("aac") for x in a) and len(q) == 3 and len(set(q[0])) > 5, "the guide channel plays", a)
    all_at_once(("films", f"/channel/{films}.ts", 14), ("more", f"/channel/{more}.ts", 26)); a = about(seen["films"]); q = pictures(seen["films"], 1920, 1080, 3)
    check(any(x.startswith("h264,1920,1080") for x in a) and any(x.startswith("aac") for x in a) and len(q) == 3 and len(set(q[1])) > 100, "and the channel of films, with what the chip decoded", a)
    # These are black, so any other picture comes from the chip.
    q = pictures(seen["more"], 1920, 1080, 500); lit = sum(len(set(x)) > 100 for x in q)
    check(len(q) > 300 and lit > 0.8 * len(q), "films in MPEG-4, VP8, VP9 and AV1 too", f"{lit} of {len(q)}")
    g, f = gaps(seen["guide"]), gaps(seen["films"]); check(set(g) == {3000} and max(f) <= 22500 and f[3600] > 0.9 * sum(f.values()), "their pictures come evenly, but for the still ones between two films", (g, f))
    g = json.loads(ask("/api/settings", key=key)[1]); ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "convert": True}}, key); time.sleep(1)
    all_at_once(("player", f"/channel/{two}.ts", 8)); a = about(seen["player"]); check(any(x.startswith("h264,352,240") for x in a), "other players get it converted if that's set", a)
    log = ask("/api/log", key=key)[1]; print("     the log:", *[l for l in log.splitlines() if "onvert" in l][:6], sep="\n       ")
    said = driver(); check("MISUSE" not in said and said.count("encoder: H.264") >= 5 and "header: kind 8" in said and "header: kind 1" in said and "header: kind 4" in said and all(f"header: kind {k}," in said for k in (2, 9, 10, 11)), "the driver has nothing to complain about", [l for l in said.splitlines() if "MISUSE" in l][:5] or f"{said.count('encoder: H.264')} encoders")
    # The settings stay, and only what's possible is there.
    docker("rm", "-f", NAME); key = begin("noencoder"); g = json.loads(ask("/api/settings", key=key)[1])
    check(not g["converts"] and "it has no encoder" in g["chip"] and wait(lambda: json.loads(ask("/status")[1])["channels"] == 5, 40), "without an encoder there are no such channels, and it says why", g["chip"])
    check(len(g["settings"]["folders"]) == 2, "but the settings keep them")
finally:
    if bad: print(docker("logs", NAME, ok=False)[-2500:])
    if "KEEP" in os.environ: print(D, NAME)
    else: docker("rm", "-f", NAME, ok=False); docker("volume", "rm", "-f", f"{NAME}-c", ok=False); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))

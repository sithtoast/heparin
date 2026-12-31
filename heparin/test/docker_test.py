"""Tests the container: first start, who it runs as, the password, watching, going back, recording, and a new start. It needs Docker, the
image `heparin:latest` (or the one that IMAGE names) from `docker/build`, and FFmpeg. On a Mac with an Apple chip it runs emulated, so
it says nothing about speed."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from provider import SECRET, Provider, free_port
IMAGE = os.environ.get("IMAGE", "heparin:latest"); NAME = f"heparin-test-{os.getpid()}"; WORD = "container pass"; port = free_port(); bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def docker(*a, ok=True):
    r = subprocess.run(["docker", *a], capture_output=True, text=True)
    if ok and r.returncode: raise SystemExit(f"FAIL: docker {a[0]}: {r.stderr}")
    return (r.stdout + r.stderr).strip()
def inside(*a): return docker("exec", NAME, *a, ok=False)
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
    """What comes in that time, and the kinds of picture and sound in it."""
    b, says, end = b"", "", time.time() + seconds
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=seconds) as u:
            while time.time() < end and (d := u.read1(65536)): b += d
    except urllib.error.HTTPError as e: says = e.read().decode().strip()
    except OSError as e: says = str(e)
    f = tempfile.NamedTemporaryFile(dir=D); f.write(b); f.flush()
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width", "-of", "csv=p=0", f.name], capture_output=True, text=True).stdout.replace(",\n", "\n").split()
    return len(b), sorted(set(out)), says
def signed(): return (ask("/api/enter", {"password": WORD})[2].get("Set-Cookie") or "").split(";")[0].partition("=")[2]

class Far(Provider):
    """The same channels, as the container reaches them. The second is MPEG-2 with MP2, the third H.264 with AC-3."""
    def __init__(self, tmp):
        super().__init__(3, tmp)
        for n, v, a in ((2, "mpeg2video", "mp2"), (3, "libx264", "ac3")):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={320 + 16 * n}x240:rate=25", "-f", "lavfi", "-i", "sine=440", "-t", "90", "-c:v", v, "-g", "25", "-bf", "0", "-b:v", "1M", "-c:a", a, self.clips[n]], check=True)
    def url(self, path): return f"http://host.docker.internal:{self.port}{path}"
D = tempfile.mkdtemp(); p = Far(D)
def begin(*more): docker("run", "-d", "--platform", "linux/amd64", "--name", NAME, "-p", f"127.0.0.1:{port}:8090", "-v", f"{NAME}-c:/config", "-v", f"{NAME}-r:/recordings", "-e", "TZ=America/New_York", *more, IMAGE)
try:
    t = docker("run", "--rm", "--platform", "linux/amd64", "--entrypoint", "cat", IMAGE, "/my-heparin.xml"); check(t.strip() == open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docker", "my-heparin.xml")).read().strip(), "Unraid's template is in it")
    begin(); check(wait(lambda: ask("/")[0] == 200), "it starts with empty folders")
    check(json.loads(ask("/api/door")[1]) == {"locked": False, "open": False, "near": False, "contained": True} and "HEPARIN_PASSWORD" in docker("logs", NAME), "without a password it's closed, and says what's missing")
    docker("rm", "-f", NAME); begin("-e", f"HEPARIN_PASSWORD={WORD}"); wait(lambda: ask("/")[0] == 200)
    who = inside("sh", "-c", "for p in /proc/[0-9]*; do [ \"$(cat $p/comm 2>/dev/null)\" = heparin ] && awk '/^Uid|^Gid/ {print $2}' $p/status; done; stat -c '%u %g %a' /config/tv.json /config/tv-data").split()
    run, files = who[:-6], who[-6:]  # Right after the start, a helper can be there as well.
    check(len(run) >= 2 and run == ["99", "100"] * (len(run) // 2) and files == ["99", "100", "600", "99", "100", "700"], "it runs as Unraid's nobody, and only that may read the settings", who)
    check(ask("/api/settings")[0] == 403 and ask("/api/enter", {"password": "wrong"})[0] == 403, "the settings are closed")
    key = signed(); got = ask("/api/settings", key=key); check(got[0] == 200, "the password opens them")
    g = json.loads(got[1]); check(g["made"]["blood"] and not g["video"]["encodes"] and "libcuda" in g["video"]["what"], "and say why there's no chip", g["video"])
    check(g["contained"] and not g["converts"] and not g["on_mac"] and g["vault"] == "/recordings" and g["addresses"] == [f"http://127.0.0.1:{port}"], "they fit the container", g["addresses"])
    got = ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "playlist": p.url(f"/get.php?password={SECRET}"), "keep_free": 1, "cushion": 1}}, key)
    check(got[0] == 200 and wait(lambda: json.loads(ask("/status")[1])["channels"] == 5 and not json.loads(ask("/status")[1])["refreshing"], 60), "a playlist and a packed guide are read", got[1].strip())
    g = json.loads(ask("/api/settings", key=key)[1]); got = ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "port": 9000, "network": False}}, key); time.sleep(1)
    check(got[0] == 200 and ask("/")[0] == 200, "it keeps its port and stays open, whatever the settings say", got[1].strip())
    check(ask("/api/enter", {}, key)[0] == 200 and ask("/api/settings", key=key)[0] == 403, "after signing out the settings are closed"); key = signed()
    tries = [ask("/api/enter", {"password": "guess"})[0] for _ in range(5)]; check(tries == [403] * 5 and ask("/api/enter", {"password": WORD})[0] == 429 and ask("/api/settings", key=key)[0] == 200, "after five wrong ones it takes none for a while, but who is signed in stays so", tries)
    r = json.loads(ask("/status")[1]); check(r["refresh"]["with_guide"] >= 2 and not r["refresh"]["notes"], "with their guide", r["refresh"]["notes"])
    lines = ask("/playlist.m3u")[1]; ids = {c["name"]: c["id"] for c in json.loads(ask("/api/channels")[1])["channels"]}; one, two, three = [ids[f"Channel {n}, HD"] for n in (1, 2, 3)]
    check(f"http://127.0.0.1:{port}/channel/{one}.ts" in lines and "guide" not in "".join(ids).lower(), "the playlist for players has the outside address, and no guide channel")

    check(ask("/discover.json")[0] == 404, "the tuner for Plex is off")
    g = json.loads(ask("/api/settings", key=key)[1]); ask("/api/settings", {"mark": g["mark"], "settings": {**g["settings"], "tuner": True, "streams": 4}}, key); ask("/api/edit", {"ids": [one, three], "plex": True}, key); d = json.loads(ask("/discover.json")[1])
    check(d["TunerCount"] == 4 and d["BaseURL"] == f"http://127.0.0.1:{port}" and [c["GuideName"] for c in json.loads(ask("/lineup.json")[1])] == ["Channel 1, HD", "Channel 3, HD"] and wait(lambda: ask("/tuner.xml")[1].count("<channel ") == 2), "switched on, Plex gets there without the password", d)
    tuned = watch(f"/tuner/{one}.ts", 8); check(tuned[1] == ["aac", "h264,336"], "and gets a channel", tuned)

    import threading; seen = {}
    def look(name, path, s): seen[name] = watch(path, s)
    jobs = [threading.Thread(target=look, args=a) for a in (("ts", f"/channel/{one}.ts", 12), ("mp4", f"/watch/{one}.mp4", 12), ("mpeg2", f"/channel/{two}.ts", 12), ("ac3", f"/channel/{three}.ts", 12))]
    jobs += [threading.Thread(target=look, args=a) for a in (("wmpeg2", f"/watch/{two}.mp4", 12), ("wac3", f"/watch/{three}.mp4", 12))]
    [j.start() for j in jobs]; time.sleep(8); states = [json.loads(ask(f"/api/state/{i}")[1]) for i in (two, three, one)]; [j.join() for j in jobs]
    check(seen["ts"][0] > 5e5 and seen["ts"][1] == ["aac", "h264,336"], "a channel plays in a player", seen["ts"])
    check(seen["mp4"][0] > 5e5 and seen["mp4"][1] == ["aac", "h264,336"], "and in a browser", seen["mp4"])
    check("mpeg2video,352" in seen["mpeg2"][1] and "h264,368" in seen["ac3"][1] and "ac3" in seen["ac3"][1], "players get other kinds as they are", (seen["mpeg2"], seen["ac3"]))
    log = ask("/api/log", key=key)[1]
    print("     in a browser, MPEG-2:", seen["wmpeg2"], "\n     and H.264 with AC-3:", seen["wac3"]); check(seen["wac3"][0] > 1e5 and seen["wac3"][1] == ["aac", "h264,368"], "H.264 with AC-3 plays in a browser, with its sound as AAC")
    check(states[0]["stuck"] and not states[1]["stuck"] and not states[1]["mute"] and not states[2]["stuck"] and not states[2]["mute"], "and the page is told what can't be converted", states)
    print("     the log:", *[l for l in log.splitlines() if "convert" in l or "sound" in l or "macOS" in l][:6], sep="\n       ")

    now = int(time.time()); got = ask("/api/record", {"channel": one, "from": now, "to": now + 600, "title": "A test", "exact": True}, key)
    check(got[0] == 200 and wait(lambda: any(t["bytes"] > 0 for t in json.loads(ask("/api/recordings", key=key)[1])["tapes"])), "it records", got[1].strip() or json.loads(ask("/api/recordings", key=key)[1])["tapes"])
    check(wait(lambda: ".ts" in inside("find", "/recordings", "-name", "*.ts", "-size", "+100k")), "into the folder for that", inside("find", "/recordings", "-type", "f", "-printf", "%P %u:%g %s\n"))
    early = lambda: time.mktime(time.strptime(log[:19], "%Y-%m-%d %H:%M:%S")); told = time.mktime(time.strptime(inside("date", "+%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M:%S"))
    check(inside("date", "+%Z") in ("EST", "EDT") and 0 <= told - early() < 300, "times are those of the zone that was chosen", (log[:19], inside("date")))
    check(wait(lambda: docker("inspect", "-f", "{{.State.Health.Status}}", NAME) == "healthy", 40), "Docker sees that it's well")
    t = time.time(); docker("stop", "-t", "10", NAME); took = time.time() - t; code = docker("inspect", "-f", "{{.State.ExitCode}}", NAME); check(took < 6 and code != "137", "it stops when it's asked to", f"{took:.1f} s, code {code}")
    docker("start", NAME); wait(lambda: ask("/")[0] == 200)
    check(ask("/api/settings", key=key)[0] == 403 and len(signed()) == 64, "after a new start the password is needed again")
    check(json.loads(ask("/discover.json")[1])["DeviceID"] == d["DeviceID"], "the tuner is still the same")
    check(wait(lambda: json.loads(ask("/status")[1])["channels"] == 5) and len(json.loads(ask("/api/recordings", key=signed())[1])["tapes"]) >= 1, "channels and recordings are still there")
finally:
    if bad: print(docker("logs", NAME, ok=False)[-2500:])
    docker("rm", "-f", NAME, ok=False); docker("volume", "rm", "-f", f"{NAME}-c", f"{NAME}-r", ok=False); shutil.rmtree(D, ignore_errors=True)
print("PASS" if not bad else f"FAIL: {bad}"); sys.exit(bool(bad))

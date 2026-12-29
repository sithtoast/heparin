"""Tests what's said when a channel can't show what was planned: in the log once, to the Watch page for as long as it's so, and on the
My channels page, also after a restart. It needs FFmpeg. What others share is in `plex_test.py`."""
import json, os, subprocess, sys, tempfile, threading, time
from provider import Heparin, Viewer
bad = []
def check(ok, what, says=""):
    print(("ok   " if ok else "BAD  ") + what + (f": {says}" if says != "" else ""), flush=True)
    if not ok: bad.append(what)
def wait(what, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if what(): return True
        time.sleep(0.2)
    return False
D = tempfile.mkdtemp(prefix="heparin-replaced-"); os.makedirs(D + "/films/Show")
NAMES = ["Show/Show.S01E01.One.mp4", "Show/Show.S01E02.Two.mp4", "Show/Show.S01E03.Three.mp4"]
def film(name):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25", "-f", "lavfi", "-i", "sine=440:r=48000", "-t", "14", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", f"{D}/films/{name}"], capture_output=True, text=True); assert r.returncode == 0, r.stderr
jobs = [threading.Thread(target=film, args=(n,)) for n in NAMES]; [j.start() for j in jobs]; [j.join() for j in jobs]
def begin():
    s = Heparin(D, playlist="", streams=1, stay_awake=False, recordings=D + "/rec", guide_channel=False, folders=[{"path": D + "/films", "name": "Shows", "number": 901}]); s.ready(); wait(lambda: not s.status()["refreshing"]); return s
def stop(): s.p.terminate(); s.p.wait(20)
s = begin()
try:
    at = s.ids()["Shows"]; one = at[9:-3]
    state = lambda: json.loads(s.get(f"/api/state/{one}")[1])["replaced"]
    all_ = lambda: json.loads(s.get("/api/replaced")[1])["all"]
    log = lambda: [l for l in open(D + "/tv-data/log.txt").read().splitlines() if "instead of" in l]
    check(state() == [] and all_() == [], "nothing was replaced at first")
    # One episode turns into rubbish after it was looked at, and another is gone.
    n = os.path.getsize(f"{D}/films/{NAMES[1]}"); open(f"{D}/films/{NAMES[1]}", "wb").write(os.urandom(n)); os.remove(f"{D}/films/{NAMES[2]}")
    v = Viewer(s, at, 46); w = Viewer(s, at, 46); wait(lambda: len(all_()) >= 2, 44); v.join(); w.join(); got = all_(); print(json.dumps(got, indent=1))
    names = [x["episode"] for x in got]
    check(sorted(names) == ["S01E02 Two", "S01E03 Three"], "each is noted once, however many watch", names)
    check(all(x["title"] == "Show" and x["name"] == "Shows" and x["id"] == one and x["instead"] == "" and x["why"] and not x["early"] for x in got), "with what it was and why", [x["why"] for x in got])
    check([x["why"] for x in got] == ["its file is damaged, or no film at all", "its file isn't there, or its disk isn't connected"], "which tells a damaged file from a missing one")
    plan = json.load(open(f"{D}/tv-data/{one}.json"))["airings"]
    check(all(any(a["from"] == x["from"] and a["from"] <= x["at"] + 1 and x["to"] <= a["to"] + 1 for a in plan) for x in got), "and the time when it was so")
    check(state() == got, "the Watch page is told")
    said = log(); check(len(said) == 2 and all(D not in l and "! Shows: shows a card instead of " in l for l in said), "the log says it once", said)
    stop(); s = begin(); check(all_() == got, "it's still known after a restart")
    page = s.get("/")[1].decode(); check("data-buttons" not in page.split("<head>")[0], "the player's buttons have words at first")
    import urllib.request
    g = json.loads(s.get("/api/settings")[1]); r = urllib.request.Request(f"http://127.0.0.1:{s.port}/api/settings", json.dumps({"mark": g["mark"], "settings": {**g["settings"], "player_icons": True}}).encode(), {"Content-Type": "application/json"}); urllib.request.urlopen(r, timeout=20).read()
    page = s.get("/")[1].decode(); check('data-buttons="icons"' in page.split("<head>")[0], "and icons once that's chosen")
finally: stop()
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))

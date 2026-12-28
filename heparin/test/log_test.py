"""What the log says about a channel that breaks off, one that doesn't exist any more, and what pages report. usage: log_test.py. It needs FFmpeg."""
import json, os, re, sys, tempfile, time, urllib.error, urllib.request
from provider import SECRET, Checks, Provider, Heparin, Viewer, at_home
tmp = tempfile.mkdtemp(prefix="heparin-log-"); check = Checks(); tv = Provider(2, tmp); s = Heparin(tmp, playlist=tv.url(f"/get.php?password={SECRET}"), cushion=4, network=True)
def text(): return open(tmp + "/tv-data/log.txt", encoding="utf-8").read()
def waits(what, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if re.search(what, text()): return True
        time.sleep(0.2)
    return False
def post(body, host="127.0.0.1", origin=None):
    q = urllib.request.Request(f"http://{host}:{s.port}/api/note", json.dumps(body).encode(), {"Content-Type": "application/json", "Origin": origin or f"http://{host}:{s.port}"})
    try:
        with urllib.request.urlopen(q, timeout=5) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
def ask(path):
    with urllib.request.urlopen(f"http://127.0.0.1:{s.port}{path}", timeout=5) as r: return r.headers, r.read()
try:
    s.ready(); ids = s.ids(); one = ids["Channel 1, HD"]; key = one.split("/")[-1][:-3]; tmp_log = tmp + "/tv-data/log.txt"
    v = Viewer(s, one, 14); time.sleep(5); tv.down.add(1); time.sleep(1.5); tv.down.discard(1); v.join(20)
    check("a start, with who watches", waits(r"Channel 1, HD: a player on this computer starts watching: Python-urllib") and waits("Channel 1, HD: started, with nothing known") and waits(r"a player starts \d+\.\d s behind the newest video"))
    check("a break and its reason", waits(r"! Channel 1, HD: source 1 broke off after \d+\.\d s: connection closed\. The last video came \d+\.\d s ago.*viewers had \d+\.\d s left"), next((l for l in text().splitlines() if "broke off" in l), ""))
    check("video again after it", waits(r"! Channel 1, HD: video again, \d+\.\d s after the break"))
    check("an end, with how long it was", waits(r"a player on this computer stops after 1\d s and \d+ MB"))
    # Its reserve is still being gathered when a second start asks for it, and that mustn't look like trouble.
    check("nothing else went wrong", not [l for l in text().splitlines() if " ! " in l and not re.search("broke off|video again|replied 403", l)], [l for l in text().splitlines() if " ! " in l and not re.search("broke off|video again|replied 403", l)][:3])
    dead = Viewer(s, ids["Dead"], 1); check("a channel that's gone", waits(r"! Dead: source 1: replied 404\. Next try", 12))
    check("a page's note", post({"id": key, "bad": True, "what": "stood still\nfor 1.0 s é" + "x" * 900}) == 200 and waits(r"! Channel 1, HD: the Watch page on this computer stood still for 1\.0 s éx+\n") and max(map(len, text().splitlines())) < 700)
    check("notes from elsewhere aren't taken", post({"id": key, "bad": True, "what": "x"}, origin="http://evil.example") == 403 and post({"id": "nope", "bad": True, "what": "x"}) == 400)
    codes = [post({"id": key, "bad": False, "what": f"note {i}"}) for i in range(150)]; check("a flood of notes stops", codes.count(200) in range(100, 121) and codes[-1] == 400, codes.count(200))
    time.sleep(1.2); head, body = ask("/api/log?from=0"); size = len(body); check("the page gets it all", int(head["X-From"]) == 0 and body.decode().count("\n") == text()[:len(body.decode())].count("\n"))
    head, rest = ask(f"/api/log?from={size}"); check("then only what's new", int(head["X-From"]) == size and len(rest) < 2000, len(rest))
    head, _ = ask("/api/log?from=99999999"); check("and it all again if the log began anew", int(head["X-From"]) == 0)
    mine = at_home(s.port)
    if mine:
        try: urllib.request.urlopen(f"http://{mine}:{s.port}/api/log", timeout=5); code = 200
        except urllib.error.HTTPError as e: code = e.code
        check("other devices don't see it, but may report", code == 403 and post({"id": key, "bad": False, "what": "x"}, mine) in (200, 400))
    check("no passwords, no addresses", SECRET not in text() and "http://" not in text() and str(tv.port) not in text())
    check("every line has a time and a mark", all(re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [!-] \S", l) for l in text().splitlines()), f"{text().count(chr(10))} lines")
    s.p.terminate(); s.p.wait(); open(tmp_log, "a").write(("2026-01-01 00:00:00 - old\n") * 170000); s.begin(); s.ready(); time.sleep(2.5); post({"id": key, "bad": False, "what": "after"}); time.sleep(1.5)
    head, body = ask("/api/log?from=0"); check("it doesn't grow without end", os.path.exists(tmp + "/tv-data/log-old.txt") and len(text()) < 100000 and len(body) < 400001, len(text()))
finally: s.p.terminate(); s.p.wait()
# No guide is no trouble, but one that can't be read is.
for name, guides, wait in (("no guide", [], "6 h"), ("a guide that isn't there", ["/no/such.xml"], "15 min")):
    d = tempfile.mkdtemp(prefix="heparin-log-"); open(d + "/l.m3u", "w").write("#EXTM3U\n#EXTINF:-1,One\nhttp://127.0.0.1:9/live/1.ts\n"); t = Heparin(d, playlist=d + "/l.m3u", guides=guides)
    try:
        f = lambda: open(d + "/tv-data/log.txt").read() if os.path.exists(d + "/tv-data/log.txt") else ""; end = time.time() + 8
        while time.time() < end and "again in" not in f(): time.sleep(0.1)
        check(f"with {name}, it reads the playlist again in {wait}", f"read the playlist: 1 channels" in f() and f"read again in {wait}\n" in f(), f()[-200:])
    finally: t.p.terminate(); t.p.wait()
check.end(tmp)

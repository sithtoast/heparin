#!/usr/bin/env python3
"""A provider with 20,000 channels and 100,000 films, and a guide of about 250 MB: how long reading them takes, and whether anyone who's watching notices."""
import gzip, os, tempfile, time
from provider import *
tmp = tempfile.mkdtemp(prefix="heparin-size-"); check = Checks(); tv = Provider(1, tmp)
N, wide = 20000, 5000
m = f'#EXTM3U\n#EXTINF:-1 tvg-id="ch1.tv" group-title="Live",Channel 1, HD\n{tv.url("/live/u/p/1.ts")}\n' + "".join(f'#EXTINF:-1 tvg-id="c{n}.tv" tvg-logo="http://logo.example/pictures/{n}.png" group-title="Group {n % 90}",Station {n} HD\nhttp://tv.example/live/user/pass/{n}.ts\n' for n in range(2, N + 1))
m += "".join(f'#EXTINF:-1 group-title="Films",Film {n}\nhttp://tv.example/movie/user/pass/{n}.mkv\n' for n in range(100000)); open(os.path.join(tmp, "list.m3u"), "w").write(m)
size = 0
with gzip.open(os.path.join(tmp, "guide.xml.gz"), "wb", 1) as f:
    def put(s): global size; b = s.encode(); size += len(b); f.write(b)
    put('<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n' + "".join(f'<channel id="c{n}.tv"><display-name>Station {n}</display-name></channel>\n' for n in range(1, wide * 2)))
    for n in range(1, wide * 2):
        put("".join(f'<programme start="202612{i % 28 + 1:02}{i % 24:02}0000 +0000" stop="202612{i % 28 + 1:02}{i % 24:02}5900 +0000" channel="c{n}.tv"><title lang="en">Show {i * n}</title><desc>{"What happens then. " * 14}</desc></programme>\n' for i in range(60)))
    put("</tv>\n")
os.makedirs(os.path.join(tmp, "tv-data"), exist_ok=True)
s = Heparin(tmp, playlist=os.path.join(tmp, "list.m3u"), guides=[os.path.join(tmp, "guide.xml.gz")])
try:
    t = time.time(); peak = 0
    while True:
        try: st = s.status()
        except OSError: time.sleep(0.1); continue
        for l in subprocess.run(["ps", "-axo", "ppid=,rss="], capture_output=True, text=True).stdout.splitlines():
            a = l.split(); peak = max(peak, int(a[1])) if a[0] == str(s.p.pid) else peak
        if st["channels"] and not st["refreshing"]: break
        if time.time() - t > 100: raise SystemExit(f"FAIL: too slow {s.log}")
        time.sleep(0.1)
    took = time.time() - t; check("it's all read", st["channels"] == N and st["refresh"]["films"] == 100000 and st["refresh"]["with_guide"] == wide * 2 - 2 and st["refresh"]["programmes"] == 60 * (wide * 2 - 2), f"{took:.1f} s for {size / 1e6:.0f} MB, at most {peak // 1024} MB of memory, {st['refresh']}")
    v = Viewer(s, s.ids()["Channel 1, HD"], 14); time.sleep(6)
    worst = 0
    t = time.time(); code, text = s.get("/playlist.m3u"); a = time.time() - t; t = time.time(); code, xml = s.get("/guide.xml"); b = time.time() - t
    v.join(); check("handing them out doesn't disturb who's watching", v.gap() < 0.5, f"playlist {len(text) / 1e6:.1f} MB in {a:.2f} s, guide {len(xml) / 1e6:.0f} MB in {b:.2f} s, longest wait for the viewer {v.gap():.2f} s")
    s.p.kill(); s.p.wait(); t = time.time(); s.begin()
    while True:
        try: s.status(); break
        except OSError: time.sleep(0.02)
    print(f"     starting again takes {time.time() - t:.2f} s, memory {int(subprocess.run(['ps', '-o', 'rss=', '-p', str(s.p.pid)], capture_output=True, text=True).stdout) // 1024} MB")
finally: s.p.terminate()
check.end(tmp)

#!/usr/bin/env python3
"""Six channels at once with two viewers each, while one source breaks off and another channel's program is killed."""
import os, re, signal, sys, tempfile, time, xml.etree.ElementTree as ET
from provider import *
tmp = tempfile.mkdtemp(prefix="heparin-many-"); check = Checks(); tv = Provider(6, tmp)
s = Heparin(tmp, playlist=tv.url(f"/get.php?password={SECRET}"), **(dict(convert=True) if "--convert" in sys.argv else {}))
try:
    r = s.ready()["refresh"]; code, text = s.get("/playlist.m3u"); ids = s.ids()
    check("playlist", code == 200 and len(ids) == 8 and r["films"] == 300, r)
    code, xml = s.get("/guide.xml"); g = ET.fromstring(xml)
    check("guide has our channels only", {c.get("id") for c in g.iter("channel")} == {f"ch{n}.tv" for n in range(1, 7)} and len(list(g.iter("programme"))) == 300, f"{len(xml)} bytes")
    told = {m[0]: m[1] for m in re.findall(r'tvg-id="(.*?)".*,(Channel \d)', text.decode())}
    check("channels found in the guide by id or name", told == {f"ch{n}.tv": f"Channel {n}" for n in range(1, 7)})
    vs = {n: [Viewer(s, ids[f"Channel {n}, HD"], 24, os.path.join(tmp, f"seen{n}{i}.ts")) for i in "ab"] for n in range(1, 7)}
    time.sleep(12); up = s.status()["running"]
    check("each source is opened once", len(up) == 6 and tv.opened == {n: 1 for n in range(1, 7)} and all(c["viewers"] == 2 for c in up))
    seen = " ".join(l for _, l in s.children()) + text.decode() + xml.decode() + json.dumps(s.status()) + " ".join(l for _, l in s.log)
    check("the password is nowhere to be seen", SECRET not in seen, f"{len(s.children())} programs")
    busy = subprocess.run(["ps", "-o", "rss=,%cpu=", "-p", ",".join(str(p) for p in [s.p.pid] + [p for p, _ in s.children()])], capture_output=True, text=True).stdout.split()
    print("     memory", sum(map(int, busy[::2])) // 1024, "MB, processor", round(sum(map(float, busy[1::2])), 1), "% of a core")
    tv.down.add(3); time.sleep(2); tv.down.discard(3)      # source 3 is gone for two seconds
    victim = {}
    for pid, _ in s.children():
        out = subprocess.run(["lsof", "-nP", "-a", "-p", str(pid), "-iTCP"], capture_output=True, text=True).stdout; victim[pid] = out
    v5 = vs[5]; first = {p for p, _ in s.children()}
    # Which program is channel 5's? The one that a viewer of 5 loses when it's stopped: ask the status for its bytes, and match by order of start.
    order = [c["name"] for c in s.status()["running"]]; pid5 = [p for p, _ in s.children()][order.index("Channel 5, HD")]
    os.kill(pid5, signal.SIGKILL); killed = time.time(); time.sleep(1)
    again = Viewer(s, ids["Channel 5, HD"], 4, os.path.join(tmp, "again.ts")); again.join()
    [v.join() for w in vs.values() for v in w]
    check("a killed channel ends for its viewers, and starts again", all(v.ended for v in vs[5]) and again.total > 0, f"back after {again.first - killed:.1f} s")
    width = {n: 320 + 16 * n for n in range(1, 7)}
    for n in (1, 2, 3, 4, 6):
        for i, v in enumerate(vs[n]):
            w, back, gaps, err, packets = look(v.file); still = frozen(packets, v.arrivals)
            check(f"channel {n}, viewer {i + 1}", w == [width[n]] and not back and not gaps and still == 0 and (n == 3 or not err),
                f"began after {v.first - v.asked:.1f} s, longest wait for data {v.gap():.2f} s, frozen {still} s, steps back {back}, gaps {gaps}, complaints {len(err)}")
finally: s.p.terminate(); print("log:", *[f"{l}" for _, l in s.log], sep="\n     ")
check.end(tmp)

"""Runs `heparin` with made-up channels, to try the pages. usage: demo.py [PORT] [HOW_MANY_MORE_CHANNELS]
With HOME_TOO=1, other devices at home can reach it. REWIND is how many minutes of live TV are kept, and MUSIC a folder for the guide channel.
It prints one line when it's ready, and stops with Ctrl+C."""
import datetime, http.server, json, os, shutil, signal, subprocess, sys, tempfile, threading, time
from provider import HEPARIN, free_port
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8099; MORE = int(sys.argv[2]) if len(sys.argv) > 2 else 300
D = tempfile.mkdtemp(prefix="heparin-demo-"); SRC = free_port(); LENGTH = 24
AAC, AC3, MP2 = ["-c:a", "aac"], ["-c:a", "ac3", "-b:a", "192k"], ["-c:a", "mp2", "-b:a", "192k"]
X264 = ["-c:v", "libx264", "-preset", "ultrafast", "-b:v", "2M", "-g", "50", "-pix_fmt", "yuv420p"]; HALVES = ["-vf", "tinterlace=interleave_top,fieldorder=tff"]
# Name, group, picture, how it's made, tone
CLIPS = [
    ("North One HD", "General", "testsrc2=s=1280x720:r=25", X264 + AAC, 330), ("North One", "General", "testsrc2=s=720x576:r=50", HALVES + ["-c:v", "mpeg2video", "-b:v", "4M", "-g", "12", "-flags", "+ildct+ilme", "-aspect", "16:9"] + MP2, 330),
    ("Harbour News", "News", "smptehdbars=s=1280x720:r=25", X264 + AC3, 440), ("Kestrel Sport", "Sport", "testsrc=s=1280x720:r=50", HALVES + X264 + ["-flags", "+ildct+ilme"] + AC3, 550),
    ("Film Room", "Films", "life=s=640x360:r=25:mold=10:ratio=0.1:death_color=#802020:life_color=#ffd080", X264 + AAC, 220),
]
def make(i):
    name, _, picture, how, tone = CLIPS[i]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", picture, "-f", "lavfi", "-i", f"sine={tone}:beep_factor=2:r=48000,volume=0.2", "-t", str(LENGTH), "-ac", "2", *how, "-f", "mpegts", f"{D}/{i}.ts"], check=True)
ABOUT = ["A keeper's daughter finds a letter in a bottle, and with it the reason why the light went out.", "Six teams, one bell.", "What happened today, and what may come of it."]
broken = {"/live/6.ts"}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, kind, b): self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        me = f"http://127.0.0.1:{SRC}"
        if self.path == "/list":
            rows = [(n, g, f"/live/{i}.ts") for i, (n, g, *_) in enumerate(CLIPS)] + [("Harbour News FHD", "News", "/live/6.ts")] + [(f"Region {i + 1}", f"Region {i % 12 + 1}", f"/live/{i % 5}.ts") for i in range(MORE)]
            return self.send("text/plain", ("#EXTM3U url-tvg=\"%s/guide\"\n" % me + "".join(f'#EXTINF:-1 tvg-logo="{me}/logo/{i}.svg" group-title="{g}",{n}\n{me}{p}\n' if i < 6 else f'#EXTINF:-1 group-title="{g}",{n}\n{me}{p}\n' for i, (n, g, p) in enumerate(rows))).encode())
        if self.path == "/guide":
            now = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0); f = lambda t: t.strftime("%Y%m%d%H%M%S +0000"); b = ["<tv>"]
            shows = {"north": ("North One", ["Morning Boats", "The Long Ferry", "Quiz at Noon", "Ask the Gardener"]), "harbour": ("Harbour News", ["Headlines & Weather", "World Tonight", "The Interview"]), "kestrel": ("Kestrel Sport", ["Cup Final <Live>", "Cycling: Stage 4", "Highlights"]), "film": ("Film Room", ["The Lighthouse Keeper's Daughter", "Night Train"]), "other": ("Something Else", ["Nothing much"])}
            for i, (n, _) in shows.items(): b.append(f'<channel id="{i}.tv"><display-name>{n}</display-name></channel>')
            for i, (_, titles) in shows.items():
                for k in range(-2, 14): t = titles[k % len(titles)].replace("&", "&amp;").replace("<", "&lt;"); b.append(f'<programme channel="{i}.tv" start="{f(now + datetime.timedelta(minutes=50 * k))}" stop="{f(now + datetime.timedelta(minutes=50 * k + 50))}"><title>{t}</title><desc>{ABOUT[k % 3]}</desc></programme>')
            return self.send("application/xml", "\n".join(b + ["</tv>\n"]).encode())
        if self.path.startswith("/logo/"):
            i = int(self.path[6:-4]); return self.send("image/svg+xml", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 36"><circle cx="24" cy="18" r="15" fill="hsl({i * 67},60%,50%)"/><path d="M12 22q6-9 12 0t12 0" stroke="#fff" stroke-width="3" fill="none"/></svg>'.encode())
        if self.path in broken or not os.path.exists(D + "/" + self.path.split("/")[-1]): return self.send_error(404)
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-stream_loop", "-1", "-i", D + "/" + self.path.split("/")[-1], "-c", "copy", "-f", "mpegts", "-flush_packets", "1", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            self.send_response(200); self.end_headers()
            while d := p.stdout.read1(65536): self.wfile.write(d)
        except OSError: pass
        finally: p.kill(); p.wait()
s = http.server.ThreadingHTTPServer(("127.0.0.1", SRC), H); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
ts = [threading.Thread(target=make, args=(i,)) for i in range(len(CLIPS))]; [t.start() for t in ts]; [t.join() for t in ts]
json.dump({"playlist": f"http://127.0.0.1:{SRC}/list", "port": PORT, "network": "HOME_TOO" in os.environ, "recordings": D + "/recordings", "stay_awake": False, "guide_music": os.environ.get("MUSIC", ""), "rewind": int(os.environ.get("REWIND", 60))}, open(f"{D}/tv.json", "w"))
p = subprocess.Popen([HEPARIN, f"{D}/tv.json"])
print(f"ready: http://127.0.0.1:{PORT}/  (files in {D})", flush=True)
signal.signal(signal.SIGTERM, lambda *_: sys.exit())
try: p.wait()
except KeyboardInterrupt: pass
finally: p.terminate(); p.wait(); shutil.rmtree(D, ignore_errors=True)

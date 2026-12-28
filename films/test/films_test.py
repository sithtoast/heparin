"""Compares pictures and sound from the middle of films of all kinds with what FFmpeg makes of them. Needs FFmpeg, and `blood build films.main -o films/build/films`."""
import array, math, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
FILMS = os.environ.get("FILMS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../build/films")); D = tempfile.mkdtemp(prefix="films-")
X, V, A = "-c:v libx264 -preset ultrafast -bf 2", "-c:v libvpx-vp9 -deadline realtime -cpu-used 8", "-strict -2 -c:a "
BT = "-color_primaries bt709 -color_trc bt709 -colorspace bt709"
HD = "scale=out_color_matrix=bt709,format=yuv420p"; SD = "scale=out_color_matrix=bt601,format=yuv420p"
ALL = {  # Name: size, rate, filter, codecs, channels
    "h264-aac.mp4": ("1920x1080", "24000/1001", HD, f"{X} {BT} -c:a aac", 2), "h264-dts.mkv": ("1280x720", "25", HD, f"{X} {BT} {A}dca", 6), "h264-truehd.mkv": ("1280x720", "50", HD, f"{X} {BT} {A}truehd", 6),
    "old-mp3.mov": ("640x480", "15", SD, f"{X} -colorspace smpte170m -c:a mp3", 1), "sideways.mp4": ("1280x720", "30", HD, f"{X} {BT} -c:a aac", 1), "h265-ac3.mkv": ("1920x800", "24", HD, f"-c:v libx265 -preset ultrafast -x265-params log-level=0:colormatrix=bt709 {BT} -c:a ac3", 6),
    "h265-ten-eac3.mkv": ("1920x1080", "24", "scale=out_color_matrix=bt709,format=yuv420p10le", f"-c:v libx265 -preset ultrafast -x265-params log-level=0:colormatrix=bt709 {BT} -c:a eac3", 6), "vp9-opus.webm": ("1280x720", "30", HD, f"{V} {BT} -c:a libopus", 2),
    "vp8-vorbis.webm": ("720x576", "25", SD, f"-c:v libvpx -deadline realtime -cpu-used 8 -b:v 6M {A}vorbis", 2), "av1-flac.mkv": ("1280x720", "30", HD, f"-c:v libsvtav1 -preset 11 -crf 25 {BT} -c:a flac", 6), "mpeg2-ac3.mkv": ("720x480", "30000/1001", SD, "-c:v mpeg2video -b:v 8M -colorspace smpte170m -c:a ac3", 2),
    "h264-mp2.mkv": ("1280x720", "25", HD, f"{X} {BT} -c:a mp2", 2), "h264-mp2.mp4": ("1280x720", "25", HD, f"{X} {BT} -c:a mp2", 1), "h265-mp2.mkv": ("1280x720", "25", HD, f"-c:v libx265 -preset ultrafast -x265-params log-level=0:colormatrix=bt709 {BT} -c:a mp2", 2),
    "mpeg4-aac.mp4": ("720x480", "24000/1001", SD, "-c:v mpeg4 -bf 2 -flags +mv4+qpel -q:v 2 -colorspace smpte170m -c:a aac", 2), "mpeg4-mp3.mkv": ("640x352", "25", SD, "-c:v mpeg4 -bf 2 -q:v 2 -colorspace smpte170m -c:a mp3", 2),
    "silent.mkv": ("640x360", "30", HD, f"{X} {BT}", 0), "hdr.mkv": ("1920x1080", "24", "scale=out_color_matrix=bt2020,format=yuv420p10le", "-c:v libx265 -preset ultrafast -x265-params log-level=0:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc -c:a aac", 2)}
def run(*a): return subprocess.run(a, capture_output=True)
def one(item):
    name, (size, rate, how, codecs, channels) = item; f = f"{D}/{name}"; at = 4.0
    sound = ["-f", "lavfi", "-i", "sine=1000:r=44100:b=0,volume=3"] if channels else []
    r = run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size={size}:rate={rate},hue=s=0.6", *sound, "-t", "8", "-vf", how, *codecs.split(), *(["-ac", str(channels)] if channels else []), f)
    if name == "sideways.mp4": os.rename(f, f + ".mp4"); run("ffmpeg", "-v", "error", "-display_rotation", "90", "-i", f + ".mp4", "-c", "copy", f)
    if not os.path.exists(f): return name, False, "FFmpeg can't make it: " + r.stderr.decode()[-200:]
    r = run(FILMS, f, str(int(at * 1000 + 5)), f + ".out")
    if r.returncode: return name, False, r.stderr.decode().strip()
    got = open(f + ".out", "rb").read(); n = 1920 * 1080; w, h = map(int, size.split("x")); pcm = array.array("f", got[n * 3 // 2:])
    if name == "hdr.mkv":  # There's no single right way to bring it down, so it only has to look like a picture.
        y = got[:n:97]; ok, says = max(y) - min(y) > 120 and 60 < sum(y) / len(y) < 190, f"from {min(y)} to {max(y)}"
    else:
        fit = "scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=bicubic:in_color_matrix=auto:out_color_matrix=bt709:out_range=tv,pad=1920:1080:trunc((ow-iw)/4)*2:trunc((oh-ih)/4)*2,format=nv12"
        want = run("ffmpeg", "-v", "error", "-ss", str(at), "-i", f, "-frames:v", "1", "-vf", fit, "-f", "rawvideo", "-").stdout; ps = []
        for a, b, s in ((0, n, 37), (n, n * 3 // 2, 37)):
            e = [(p - q) ** 2 for p, q in zip(got[a:b:s], want[a:b:s])]; ps.append(99 if not sum(e) else 10 * math.log10(65025 * len(e) / sum(e)))
        ok, says = len(want) == n * 3 // 2 and min(ps) > 30, f"{ps[0]:.0f} and {ps[1]:.0f} dB from FFmpeg's"
    left = pcm[::2]; ups = sum(1 for a, b in zip(left, left[1:]) if a < 0 <= b); top = max(map(abs, pcm))
    ok = ok and len(pcm) == 96000 and ((abs(ups - 1000) < 4 and 0.05 < top < 1 and max(abs(a - b) for a, b in zip(pcm[::2], pcm[1::2])) < 0.02) if channels else top == 0)
    return name, ok, f"{says}; {ups} Hz, {top:.2f} loud"
with ThreadPoolExecutor(4) as pool: done = list(pool.map(one, ALL.items()))
for name, ok, says in done: print("ok  " if ok else "BAD ", name, says)
if "--keep" in sys.argv: print(D)
else: shutil.rmtree(D)
bad = [n for n, ok, _ in done if not ok]; print(f"FAIL: {bad}" if bad else "PASS"); sys.exit(bool(bad))

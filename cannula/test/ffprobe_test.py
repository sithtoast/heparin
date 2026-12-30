"""Compares every packet that `cannula.examples.list` takes out of films with what FFmpeg takes out: its time, its size and its contents.
It makes the films itself. It needs Python, FFmpeg, and `blood build cannula.examples.list.main -o cannula/build/list`, or that program in LIST."""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
LIST = os.environ.get("LIST") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "list")
D = tempfile.mkdtemp()
X = "-c:v libx264 -preset ultrafast -bf 2 -g 25"; AAC = "-c:a aac"
# Name: what FFmpeg makes it with.
ALL = {
    "h264-aac.mp4": f"{X} {AAC}", "h264-aac.mov": f"{X} {AAC}", "h264-ac3.mkv": f"{X} -c:a ac3", "h264-eac3.mp4": f"{X} -c:a eac3", "h265-flac.mkv": "-c:v libx265 -preset ultrafast -x265-params log-level=0 -c:a flac",
    "h265-flac.mp4": "-c:v libx265 -preset ultrafast -x265-params log-level=0 -tag:v hvc1 -c:a flac -strict -2", "vp9-opus.webm": "-c:v libvpx-vp9 -deadline realtime -cpu-used 8 -c:a libopus", "vp8-vorbis.webm": "-c:v libvpx -deadline realtime -cpu-used 8 -c:a vorbis -strict -2",
    "vp9-opus.mp4": "-c:v libvpx-vp9 -deadline realtime -cpu-used 8 -c:a libopus", "av1-opus.mkv": "-c:v libsvtav1 -preset 12 -svtav1-params lp=1 -c:a libopus", "av1-aac.mp4": f"-c:v libsvtav1 -preset 12 {AAC}",
    "mpeg4-mp3.mkv": "-c:v mpeg4 -bf 2 -c:a libmp3lame", "mpeg4-mp3.mp4": "-c:v mpeg4 -bf 2 -c:a libmp3lame", "xvid-mp3.mkv": "-c:v mpeg4 -vtag XVID -allow_raw_vfw 1 -c:a libmp3lame", "mpeg2-mp2.mkv": "-c:v mpeg2video -bf 2 -c:a mp2",
    "h264-alac.mov": f"{X} -c:a alac", "h264-alac.mp4": f"{X} -c:a alac", "dts.mkv": f"{X} -c:a dca -strict -2", "index-first.mp4": f"{X} {AAC} -movflags faststart", "pieces.mp4": f"{X} {AAC} -movflags frag_keyframe+empty_moov+default_base_moof",
    "live.mkv": f"{X} {AAC} -live 1", "small-clusters.mkv": f"{X} {AAC} -cluster_time_limit 300", "sound.m4a": f"-vn {AAC}", "sound.mka": "-vn -c:a libopus", "silent.mp4": f"{X} -an",
}
def run(*a): return subprocess.run([str(x) for x in a], capture_output=True, text=True)
def theirs(f):
    """Track number to its packets, and to what the stream is."""
    r = json.loads(run("ffprobe", "-v", "error", "-show_packets", "-show_streams", "-show_data_hash", "crc32", "-of", "json", f).stdout); out = {}
    for p in r["packets"]: out.setdefault(p["stream_index"], []).append((float(p.get("pts_time", "nan")), int(p["size"]), int(p["data_hash"].split(":")[1], 16)))
    return r["streams"], out
def one(item):
    name, how = item; f = f"{D}/{name}"
    r = run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25", "-f", "lavfi", "-i", "sine=1000:r=48000", "-t", "6", "-pix_fmt", "yuv420p", "-ac", "2", *how.split(), f)
    if r.returncode: return name, False, "FFmpeg can't make it: " + r.stderr[-200:]
    r = run(LIST, f)
    if r.returncode: return name, False, r.stderr.strip()
    ours = {}; lines = r.stdout.splitlines()
    for l in lines:
        if l[0].isdigit(): n, at, size, crc = map(int, l.split()); ours.setdefault(n, []).append((at / 1e9, size, crc))
    streams, want = theirs(f); numbers = sorted(ours); n = 0
    if len(numbers) != len(streams): return name, False, f"{len(numbers)} tracks instead of {len(streams)}: {lines[:4]}"
    for k, s in zip(numbers, streams):
        a, b = ours[k], want[s["index"]]; n += len(a)
        if [x[1:] for x in a] != [x[1:] for x in b]:
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x[1:] != y[1:]), min(len(a), len(b)))
            return name, False, f"{s['codec_name']}: packet {i} of {len(b)} isn't the same, {a[i:i + 1]} and {b[i:i + 1]}"
        off = max(abs(x[0] - y[0]) for x, y in zip(a, b))
        if not off < 0.0011: return name, False, f"{s['codec_name']}: times are up to {off:.4f} s off, first {a[0][0]} and {b[0][0]}"
    says = f"{n} packets"
    if name == "pieces.mp4":
        got = [tuple(map(int, l.split()[1:])) for l in run(LIST, "--flow", f).stdout.splitlines() if l.startswith("packet")]
        sound = next(s["index"] for s in streams if s["codec_type"] == "audio")
        if got != [x[1:] for x in want[sound]]: return name, False, f"bit by bit it has {len(got)} packets of sound instead of {len(want[sound])}"
        says += ", and the same sound bit by bit"
    return name, True, says
with ThreadPoolExecutor(4) as pool: done = list(pool.map(one, ALL.items()))
for name, ok, says in done: print("ok  " if ok else "BAD ", name + ":", says)
shutil.rmtree(D); bad = [n for n, ok, _ in done if not ok]; print(f"FAIL: {bad}" if bad else "PASS"); sys.exit(bool(bad))

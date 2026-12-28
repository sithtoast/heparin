"""Says what the sound of some 150 small files is, with a checksum of each: AAC, AC-3, E-AC-3, DTS, TrueHD, MLP, FLAC, MP3, Opus and Vorbis with
different channels and rates, bare files, and the same films with damage in them. Two versions that write the same decode the same.

    python3 sums.py FILMS DECODE OUT [FOLDER]

FILMS is a build of `films.main` and DECODE one of `korotkoff.examples.decode.main`, or Bloodamp. The files are made with FFmpeg and go into
FOLDER, which keeps them for the next version. It has to be the same files both times. They take 135 MB."""
import hashlib, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
FILMS, DECODE, OUT = sys.argv[1:4]; kept = len(sys.argv) > 4; D = sys.argv[4] if kept else tempfile.mkdtemp(prefix="sums-"); J = []; os.makedirs(D, exist_ok=True)
def add(name,codec,ch,rate,*more): J.append((name,codec,ch,rate,more))
for ch in (1,2,6): 
    for r in (44100,48000): add(f"aac-{ch}-{r}.mp4","aac",ch,r,"-b:a",f"{64*ch}k")
add("aac-8.mkv","aac",8,48000); add("aac-32.mkv","aac",2,32000); add("aac-low.mkv","aac",2,22050,"-b:a","24k")
for c in ("ac3","eac3"):
    for ch in (1,2,3,4,5,6): add(f"{c}-{ch}.mkv",c,ch,48000)
    add(f"{c}-low.mkv",c,2,44100,"-b:a","64k"); add(f"{c}-32.mkv",c,6,32000)
for ch in (1,2,4,5,6): add(f"dts-{ch}.mkv","dca",ch,48000)
add("dts-44.mkv","dca",2,44100)
for c in ("truehd","mlp"):
    for ch in (2,5,6): add(f"{c}-{ch}.mkv",c,ch,48000)
    add(f"{c}-96.mkv",c,2,96000); add(f"{c}-44.mkv",c,2,44100)
for ch in (1,2,6,8): add(f"flac-{ch}.mkv","flac",ch,48000,"-sample_fmt","s16")
add("flac-24.mkv","flac",2,96000,"-sample_fmt","s32","-bits_per_raw_sample","24"); add("flac-hard.mkv","flac",2,44100,"-sample_fmt","s16","-compression_level","12")
for r in (8000,22050,32000,44100,48000): add(f"mp3-{r}.mkv","libmp3lame",2,r)
add("mp3-1.mkv","libmp3lame",1,44100); add("mp3-vbr.mkv","libmp3lame",2,44100,"-q:a","2"); add("mp3-loud.mkv","libmp3lame",2,48000,"-b:a","320k","-joint_stereo","0")
for app,b in (("voip","12k"),("voip","24k"),("audio","32k"),("audio","128k"),("lowdelay","64k")): add(f"opus-{app}-{b}.webm","libopus",2,48000,"-application",app,"-b:a",b)
add("opus-1.webm","libopus",1,48000,"-application","voip","-b:a","9k"); add("opus-6.webm","libopus",6,48000); add("opus-60.webm","libopus",2,48000,"-frame_duration","60","-b:a","20k"); add("opus-2ms.webm","libopus",2,48000,"-frame_duration","2.5")
VB=("vorbis","-strict","-2") 
for r in (44100,48000): add(f"vorbis-{r}.webm","vorbis",2,r)
add("vorbis-low.mkv","vorbis",2,22050,"-b:a","48k"); add("vorbis-high.mkv","vorbis",2,48000,"-b:a","400k")
# Bare files, for the openers.
for n,c,ch,r,*m in (("a.mp3","libmp3lame",2,44100),("b.mp3","libmp3lame",1,24000,"-q:a","5"),("a.flac","flac",2,44100,"-sample_fmt","s16"),("b.flac","flac",6,48000,"-sample_fmt","s16"),("c.flac","flac",2,96000,"-sample_fmt","s32","-bits_per_raw_sample","24"),("a.ogg","vorbis",2,44100),("b.ogg","vorbis",2,32000),("a.opus","libopus",2,48000),("b.opus","libopus",6,48000),("a.oga","flac",2,44100,"-sample_fmt","s16"),("8.wav","pcm_u8",2,22050),("16.wav","pcm_s16le",2,44100),("24.wav","pcm_s24le",6,48000),("32.wav","pcm_s32le",2,48000),("f.wav","pcm_f32le",2,48000),("d.wav","pcm_f64le",1,48000)): add("bare-"+n,c,ch,r,"-metadata","title=A täst","-metadata","artist=Someone",*m)
def make(j):
    name,codec,ch,rate,more=j; f=f"{D}/{name}"
    # Tones, a sweep, noise and sharp clicks, different on each side, so that every kind of coding gets used.
    ex="|".join(f"0.25*sin(2*PI*(200+{170*(c+1)}*t)*t)+0.2*sin(2*PI*{311*(c+1)}*t)+0.08*(random({c})*2-1)*lt(mod(t+{c}/9,2),1)+0.6*lt(mod(t,0.7),0.002)" for c in range(ch))
    lay={1:"mono",2:"stereo",3:"3.0",4:"quad",5:"5.0(side)" if codec!="truehd" and codec!="mlp" else "5.0(side)",6:"5.1(side)" if codec in("ac3","eac3","dca","truehd","mlp") else "5.1",8:"7.1"}[ch]
    # FFmpeg's encoder for DTS can fail for no clear reason, and works the next time.
    for _ in range(4):
        r=subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f"aevalsrc=exprs='{ex}':s={rate}:c={lay}","-t","6","-strict","-2","-c:a",codec,*more,f],capture_output=True,text=True)
        if not r.returncode: return
    if os.path.exists(f): os.remove(f)
    return f"{name}: {r.returncode} {r.stderr.strip()[-90:]}"
bad = []
if not os.listdir(D):
    with ThreadPoolExecutor(6) as p: bad = [x for x in p.map(make, J) if x]
    random.seed(7)
    # The same films with damage: bytes changed after the headers.
    for n in sorted(os.listdir(D)):
        if n.startswith(("hurt-","bare-")): continue
        d=bytearray(open(f"{D}/{n}","rb").read()); lo=len(d)//5; hi=len(d)-len(d)//5
        for _ in range(60): d[random.randrange(lo,hi)]=random.randrange(256)
        open(f"{D}/hurt-{n}","wb").write(d)
if bad: print("FFmpeg can't make", bad)
def look(n):
    f = f"{D}/{n}"
    if not n.startswith("bare-"): r = subprocess.run([FILMS, "--sum", f], capture_output=True, text=True, timeout=100); return n, (r.stdout + r.stderr).strip()
    w = f"{D}/{n}.out"; r = subprocess.run([DECODE, "--wav", w, f] if "bloodamp" in os.path.basename(DECODE) else [DECODE, f, w], capture_output=True, text=True)
    if r.returncode: return n, "failed: " + r.stderr.strip()
    d = open(w, "rb").read(); os.remove(w); return n, f"{len(d)} {hashlib.sha256(d).hexdigest()[:24]}"
with ThreadPoolExecutor(6) as p: got = dict(p.map(look, sorted(os.listdir(D))))
with open(OUT, "w") as o: o.write("".join(f"{k}: {v}\n" for k, v in got.items()))
if not kept:
    for n in os.listdir(D): os.remove(f"{D}/{n}")
    os.rmdir(D)
print(len(got), "files"); sys.exit(bool(bad))

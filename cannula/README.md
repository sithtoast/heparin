# Cannula

Opens film files in [Blood](https://blood-lang.org) alone, and takes the packets of their pictures, sound and words out. There's no C and no FFmpeg in it, and it only needs permission to read files. It's named after the thin tube that goes into a vein to draw blood.

| Files | |
|---|---|
| MKV, WebM, MKA | also cut short, still being written, or without an index |
| MP4, MOV, M4A | also in pieces, as streams have them, and with the index at the end |

It doesn't decode anything. [`angiogram`](https://github.com/sithtoast/angiogram) does that for pictures and [`korotkoff`](https://github.com/sithtoast/korotkoff) for sound, and both take packets as they come from here.

It needs Blood 0.0.22.

## Use

In `package.blood`, with `.Fs` as the permission to read files:

```blood
Dep { name: "cannula", source: .Git { url: "https://github.com/sithtoast/cannula", tag: "v0.1.0" }, caps: [.Fs] }
```

`blood pkg lock` fetches it, and has to run once before the first build. Then:

```blood
let f = cannula.open("film.mkv")?
for t in f.tracks { std.sys.Stdio.write_out("${t.number}: ${t.codec}\n")? }

let packet: Vec<u8> = []
// `at` is in billionths of a second.
while f.next(f.tracks[0].number, mut packet) is .Some(at) { std.sys.Stdio.write_out("$at: ${packet.len()} bytes\n")? }
```

- `open` goes by what's in the file, not by its name. The film says how long it is (`length`), what it's called (`title`, `artist`), and what `tracks` it has.
- Films are too big to hold in memory, so it's read bit by bit. Pictures and sound lie mixed in the file. To follow both, open it twice: each reader only takes out what it's asked for.
- `seek` goes to a place that's no later than the time given, from where pictures can be decoded. Times can be before 0, for sound that's only there to get the decoder going.
- `place` and `go_back` are for having a look at some packets first.
- `needs` says which parts of the file come next, for files on a slow disk or on another computer.
- Whatever fails says why, as a sentence: `cannula.Error`.

## Tracks

| | |
|---|---|
| `kind` | 1 for pictures, 2 for sound, `cannula.WORDS` for words to read |
| `codec` | as [Matroska](https://www.matroska.org/technical/codec_specs.html) names it, also for MP4: `V_MPEG4/ISO/AVC`, `A_AAC`, and so on |
| `setup` | what the decoder needs before the first packet |
| `packed` | locked, or packed in a way that isn't supported |
| `w`, `h`, `cut`, `show_w`, `show_h`, `turned` | the size of the pictures, what to cut off, the shape to show them in, and quarter turns to the right |
| `matrix`, `curve`, `full` | how colours are stored, with the numbers of H.273 |
| `rate`, `channels` | the sound, as far as the file knows. Decoders know better |
| `tongue`, `name`, `marked`, `forced` | the language, what the track is called, whether to take it when nobody chooses, and whether it's only for what's foreign |

- In MP4, what's locked is `V_LOCKED` or `A_LOCKED`, and what has a number that isn't known is `V_UNKNOWN` or `A_UNKNOWN`. Other things without a name in Matroska keep their four letters.
- MPEG-4 from old Windows files comes under many names (XVID, DIVX, DX50 …). Here it's always `V_MPEG4/ISO/ASP`.

## Words

Words come along with whatever else is read, so they're collected on the way: `keep` says for which tracks, and `take_asides` gives what has come by since the last time. After a jump, `look_back` gets those that began before it.

## MP4 that comes bit by bit

`cannula.mp4.flow()` is for streams that may never end, such as radio stations. `feed` takes the bytes as they come, and gives the packets of the first sound that's in them.

## An example

`blood build cannula.examples.list.main -o build/list` makes a program that lists what's in a film, and each packet with its time, size and checksum: `build/list film.mkv`.

## Tests

`blood test cannula` runs the built-in tests. One of them damages two small films in every seventh byte, to see that nothing ends the program. `test/ffprobe_test.py` makes 25 kinds of films with FFmpeg, and compares every packet with what FFmpeg takes out.

## License

[MIT](LICENSE)

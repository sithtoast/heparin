# Relay

Keeps one TV channel (MPEG-TS over http or https) running for any number of viewers, in Blood. It repairs the stream, hides outages behind a cushion of 4 seconds, and switches to a backup when a source fails.

Some channels send several seconds at once, and then nothing for as long. The relay learns how long those pauses usually are. It then starts viewers further back, up to 20 seconds, and doesn't take such a pause for a failure: while the source shows signs of life, it's only given up when viewers are about to run out.

```sh
blood build relay.main -o relay-bin
./relay-bin 8090 http://tv.example/channel.ts http://backup.example/channel.ts
```

Watch at `http://127.0.0.1:8090/stream.ts`. `http://127.0.0.1:8090/status` says how it's going, and in `carries` what kind of video and sound the source has. Only this computer can reach it. [`heparin`](../heparin/README.md) runs many of these for a whole playlist.

## Converting

```sh
./relay-bin --convert 8090 http://tv.example/channel.ts
```

This turns MPEG-2, H.264 and HEVC into H.264 with whole pictures, using the [`angiogram`](../angiogram/README.md) package next to this one. FFmpeg isn't needed.

- Interlaced video becomes smooth: 25 pictures with two moments each become 50.
- Sound, subtitles and the rest go through untouched, with the times they had.
- A backup can have another format or size. Its sound should have the same format.
- `--convert=12` sets 12 megabits a second. Without a number it's 3 for SD, 8 for HD and 20 for 4K.
- What can't be converted goes through as it is.

It can't do HDR properly: that comes out with 8 bits and the wrong colours.

## For browsers

```sh
./relay-bin --web 8090 http://tv.example/channel.ts
```

This gives `/stream.mp4`, for a page that uses MediaSource. Only what browsers can't play is converted: video that isn't H.264 or is interlaced, and sound that isn't AAC. [Korotkoff](../korotkoff) decodes MP2, MP3, AC-3 and E-AC-3; macOS makes the AAC, or Korotkoff where there's no macOS. AAC whose headers call it Main or LTP is passed on as plain AAC, which it nearly always is. If it does use prediction, the channel plays without sound and says so.

## Tests

`blood test`, and in `test` (these need Python and FFmpeg):

| | |
|---|---|
| `cut_test.py [--convert]` | Sources that break off or go silent |
| `viewers_test.py [--convert]` | Several viewers, one of whom never reads |
| `https_test.py` | https, redirects and certificates |
| `convert_test.py` | Five kinds of channel: picture, sound and times |
| `web_test.py RELAY` | Eight kinds of channel, made ready for browsers |
| `sound_test.py LISTEN` | The sound decoders next to FFmpeg's. `blood build relay.listen -o LISTEN` makes the program |
| `switch_test.py FIRST BACKUP` | Bad reception, and a backup in another format |
| `speed_test.py FOLDER` | How much faster than live it converts |

## License

Copyright (C) 2026 William Holt

The relay is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. [LICENSE](../LICENSE) has the full text.

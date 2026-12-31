<p align="center">
  <img src="docs/readme/heparin.svg" alt="Heparin: a stupidly fast replacement for ErsatzTV, Threadfin and Channels DVR. One program, made so that TV doesn't freeze. Written in Blood, no FFmpeg needed. Live TV, a DVR, and channels of your own." width="880">
</p>

<p align="center">
  <a href="#get-started">get started</a> ·
  <a href="heparin/README.md">manual</a> ·
  <a href="heparin/CHANGELOG.md">changelog</a> ·
  <a href="#not-yet">not yet</a>
</p>

Heparin takes your provider's playlist and TV guide, and gives every screen at home its channels. It records them, lets you go back in them, and makes channels of your own films next to them. Heparin is the medicine that keeps blood from clotting. This keeps TV from freezing.

> [!NOTE]
> **It's young.** So far it runs in one home, on a Mac and on an Unraid server with a Quadro P2000. If something goes wrong in yours, [say so](https://github.com/sithtoast/heparin/issues): the log usually knows why.

## one program instead of three

| instead of | Heparin has |
|---|---|
| **Threadfin** | Several playlists and guides in one. Hide, rename, sort and number channels, many at once, or [by your provider's own list](heparin/README.md#numbers-from-a-list), even from a PDF. Backups that take over when a channel fails. A [TV tuner for Plex](heparin/README.md#live-tv-in-plex), which is new and [hasn't been tried with a real Plex yet](#not-yet) |
| **Channels DVR** | Live TV in the browser and in any player that takes an M3U list. Pause, go back up to 12 hours, and [record](heparin/README.md#recording) a show or all its episodes from the guide. It needs no Plex, no Plex Pass, no account and no subscription. An app for iPhone, iPad and Apple TV, to build yourself. It hasn't been tried on a real Apple TV yet |
| **ErsatzTV** | [Channels of your own films](heparin/README.md#channels-from-folders), from folders or Plex: around the clock, with set times, marathons, blocks, logos, and old ads in between |

Look at [what it can't do yet](#not-yet) before you throw anything out.

## made not to freeze

- **A cushion.** Players stay 4 seconds behind the provider, so a short outage passes without anyone noticing.
- **One connection for each channel**, however many people watch it.
- **Each channel is a program of its own.** If one gets into trouble, the others don't notice.
- **It says what happened.** The log has each break with its reason: your provider, your network, or Heparin.

## really fast

<p align="center"><img src="docs/readme/numbers.svg" alt="12 ms to flip to a channel, if your provider sends it that fast. 0.2 s to start with a list of 20,000 channels. 10 % of one core for ten HD channels at once, passed on and kept. 7 MB is all of it, and it needs 11 MB of memory until someone watches." width="880"></p>

Measured on a Mac with an M5 Pro, with made-up channels of 8 Mbit/s from the same computer, so your network and your player come on top. [`speed.py`](heparin/test/speed.py) measures it on yours. The other three programs weren't measured.

Flipping depends on your provider. If the first seconds come at once, so does the picture. If they come no faster than live, a channel that nobody else is watching takes 4 seconds, until the cushion is full.

## it looks like 1987

<p align="center"><img src="docs/readme/guide-channel.png" alt="The guide channel: a clock, a spinning drop with a red and white chequered pattern, what's on now, and the channels going by" width="720"></p>

Channel 0 shows what's on, with a chequered drop that spins and bounces next to the clock. It's a channel like the others, so you can put it on any TV in the house. The pages are an Amiga's desktop. If that's too much, there are [five other themes](heparin/README.md#the-pages), and one of them is plain.

<p align="center"><img src="docs/readme/guide-page.png" alt="The Guide page, in a window on an Amiga desktop: channels by time, with shows to record" width="720"></p>

## get started

**On Unraid**, in its terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/sithtoast/heparin/main/heparin/docker/my-heparin.xml -o /boot/config/plugins/dockerMan/templates-user/my-heparin.xml
```

Then **Docker > Add Container**, and choose `heparin` as the template. [More about it](heparin/README.md#in-a-container-on-linux), and about NVIDIA chips.

**On any other Linux with Docker** (x86-64):

```sh
docker run -d --name heparin --restart unless-stopped -p 8090:8090 -e TZ=America/New_York -e HEPARIN_PASSWORD='...' \
  -v /path/to/data:/config -v /path/to/recordings:/recordings ghcr.io/sithtoast/heparin:latest
```

**On a Mac**, with [Blood](https://blood-lang.org) 0.0.22:

```sh
git clone https://github.com/sithtoast/heparin.git
cd heparin
git clone https://github.com/sithtoast/angiogram.git
blood build heparin.main -o heparin/build/heparin
heparin/build/heparin heparin/tv.json
```

Then open port 8090 in a browser, such as <http://127.0.0.1:8090/settings>, and put in your playlist. It has no channels of its own: you need a provider, or films.

## Blood, all the way down

No FFmpeg and no web framework. What Heparin needed and Blood didn't have yet became packages that you can use, too:

| | |
|---|---|
| [`angiogram`](https://github.com/sithtoast/angiogram) | Video: decodes H.264, HEVC, AV1, VP9, VP8, MPEG-4 and VC-1 by itself, and lets the video chip decode and encode |
| [`korotkoff`](https://github.com/sithtoast/korotkoff) | Sound: decodes AAC, AC-3, E-AC-3, FLAC, MP3, MP2, Opus, Vorbis and ALAC, encodes AAC and FLAC, reads and writes tags |
| [`korotkoff_lgpl`](https://github.com/sithtoast/korotkoff-lgpl) | DTS and TrueHD, under another license |
| [`cannula`](https://github.com/sithtoast/cannula) | Opens MKV, WebM, MP4 and MOV |

In this repository are also [`heparin`](heparin/README.md), the program with its pages and the app, [`relay`](relay/README.md), which keeps one channel going, and [`films`](films/README.md), which gives the pictures and sound of films.

## not yet

- **Promise that Plex likes its tuner.** Plex only takes live TV from something that acts like an HDHomeRun. [Heparin can do that](heparin/README.md#live-tv-in-plex) since 0.38.0, but so far only a made-up Plex has tried it. Plex doesn't find it by itself either: you type in the address. You don't need Plex to watch or record, though: Heparin does both by itself.
- **Convert video on Linux without an NVIDIA chip.** There, channels are passed on as they are, and there are no channels of your own films.
- **Take channels that come as HLS** (`.m3u8`).
- **Be watched away from home**, or skip ads.

[The whole list](heparin/README.md#what-it-cant-do-yet)

## license

Copyright (C) 2026 William Holt

Heparin, with `relay` and `films`, is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. [LICENSE](LICENSE) has the full text.

These have licenses of their own, and notices from others that have to stay with them, also when you hand out a built program:

- `cannula`: [MIT](cannula/LICENSE)
- `korotkoff`: [MIT](korotkoff/LICENSE), with [notices](korotkoff/THIRD-PARTY.md)
- `korotkoff_lgpl`: [LGPL, version 2.1 or later](korotkoff-lgpl/LICENSE), with [notices](korotkoff-lgpl/THIRD-PARTY.md), as parts of it come from FFmpeg
- `angiogram`: [MIT](https://github.com/sithtoast/angiogram/blob/main/LICENSE), with [notices](https://github.com/sithtoast/angiogram/blob/main/THIRD-PARTY.md) and the [patent license for AV1](https://github.com/sithtoast/angiogram/blob/main/PATENTS-AV1.txt)

ErsatzTV, Threadfin, Channels DVR, Plex and HDHomeRun belong to others, who have nothing to do with Heparin.

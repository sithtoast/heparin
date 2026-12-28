# Heparin

Takes your provider's playlist (M3U) and TV guide (XMLTV), and gives any player at home its channels, in Blood. Heparin is the medicine that keeps blood from clotting; this keeps TV from freezing.

Each channel that someone watches is kept going by [`relay`](../relay/README.md), in a program of its own, so trouble with one doesn't touch the others. Any number of players can share a channel, and the provider sees one connection.

## Try it

It needs Blood 0.0.22 and macOS.

```sh
blood build heparin.main -o heparin/build/heparin   # in the folder above this one
heparin/build/heparin heparin/tv.json
```

Then open <http://127.0.0.1:8090/settings> and put in your playlist. After that, <http://127.0.0.1:8090> is for watching in the browser, and <http://127.0.0.1:8090/channels> for choosing channels. It also shows the address of the playlist for other players, and the one for other devices at home. The guide is at `/guide.xml` there, and `/status` says how it's going.

To try the pages without a provider, `python3 heparin/test/demo.py` makes up some channels at <http://127.0.0.1:8099> (it needs FFmpeg).

## The pages

**Watch** plays any channel in the browser, with what's on now and next. Video that browsers can't play (MPEG-2, HEVC, interlaced) is converted, and so is sound other than AAC; the rest stays as it is. It reconnects by itself.

**Recordings** has what's recorded, what's being recorded and what's coming up. See [below](#recording). The Watch page has a Record button too.

**Channels** is for this computer only, unless `manage_from_network` is on. There you can:

- show and hide channels, or whole groups
- change names, groups, pictures and numbers, drag channels to another place, or number many at once
- choose what a channel gets from the guide
- give a channel up to 5 backups, which take over when it fails

**Settings** changes everything in the table below, and says what came of reading the playlist. It only works on this computer, also with `manage_from_network`, as the provider's address often has your password in it. Changes count at once, also another port. Only a channel that's already playing keeps its old `cushion`, `convert` and `mbit` until it's next started.

**Log** says what happened and when: each break with its reason, long pauses of the provider, who starts and stops watching, and when the Watch page stood still or skipped something. Once a minute it says how it's going, too. Other players can't report that themselves, so for those it notes when they must have run out of video. The lines are in `log.txt` in the folder next to the settings, and with 4 MB it begins anew and keeps one older file, `log-old.txt`. The provider's addresses and passwords never go in. Only this computer can see the page.

Players get changes of channels when they next load the playlist. These are kept in `edits.json` in the folder next to the settings, and stay when the provider's list changes.

## Settings

They're in [`tv.json`](tv.json). The Settings page changes them, or you can do it by hand and start the program again. The page doesn't overwrite what was changed by hand while it was open. Only `playlist` is needed.

| | |
|---|---|
| `playlist` | An address, or a file |
| `guides` | A list of addresses or files, also packed with gzip. Without any, those that the playlist names |
| `groups` | Only these groups of the playlist. Without any, all of them |
| `streams` | How many channels your provider allows at once. 0 means no limit |
| `cushion` | Seconds of stream that hide an outage. Normally 4. Players are that far behind live, and a channel that nobody else watches takes that long to begin, unless the provider sends its first seconds faster. Channels that come in lumps get more by themselves, up to 20 |
| `convert`, `mbit` | `true` turns the video into H.264 with whole pictures, at that many megabits a second |
| `port` | Normally 8090 |
| `network` | `false` lets only this computer in |
| `manage_from_network` | `true` lets everyone at home change channels and recordings, not only this computer |
| `refresh_hours` | How often to read the playlist and guides again. Normally 6 |
| `recordings` | The folder for recordings. Normally `~/Movies/TV recordings` |
| `before`, `after` | Minutes to record before and after a show from the guide. Normally 1 and 3 |
| `keep_free` | Recording stops when fewer gigabytes than this are free. Normally 10 |
| `stay_awake` | `true` keeps the Mac from falling asleep while it records, and when something is planned within 24 hours |

What it read is kept in a folder next to the settings, so it starts without the provider too. That folder and the settings can hold your password, so only you can open the folder, and the settings once the page has saved them. Players never get to see the provider's addresses.

There's no password for players: with `network`, everyone at home can watch.

## Recording

- **By time**: once, or every week on some days. This works without a guide.
- **From the guide**: one show, or every episode. An episode that's been recorded isn't recorded again, also when you've deleted it. That needs a guide which gives episode numbers or names; otherwise each showing counts as a new one.
- A series can skip repeats, and keep only the newest few.

The video is stored as it comes, without converting it, as `.ts`. An hour of HD takes around 3 GB. Names follow what Plex and others expect, such as `Show/Season 02/Show - S02E05 - Name.ts`, so you can add the folder to Plex as a TV library.

A recording counts as one of the `streams`. It shares the connection with people who watch the same channel. When all streams are in use, it waits for one to be free, and says so. The plan marks where that may happen.

After an outage, a crash or a new start it goes on in the same file, and says how much is missing. The program has to be running, and the Mac awake: `stay_awake` doesn't help when a laptop's lid is closed, and nothing wakes a Mac that's asleep already.

You can watch a recording in the browser from any moment, also while it's still being made. The plan and the list are in `recordings.json`, next to `edits.json`.

## What it does with the lists

- Films and episodes are left out.
- Channels are found in the guide by their id, else by their name, with or without `HD` and the like.
- Channels keep their number and address, also when the provider moves them.
- When something can't be read, or isn't complete, the last good one is used.

## Channels that come in lumps

Some channels send several seconds at once, and then nothing for as long. The program sends them on evenly, stays further behind live for them, and keeps in `pace.json`, next to `edits.json`, how much each one needs. Only the first time that a channel is played may it stand still for a moment, until its way of sending is known.

## What it can't do yet

- Play HLS (`.m3u8`). Such channels are in the playlist, but answer with an error.
- Pause live TV, or go back in it. A channel that's being recorded can be watched from its beginning on the Recordings page.
- Skip ads.
- Wake a Mac that's asleep.

## Tests

`blood test`, and in `test` (these need Python and FFmpeg, and `heparin/build/heparin`, or another program that `HEPARIN` names):

| | |
|---|---|
| `many_test.py [--convert]` | Six channels with two viewers each, an outage, and a channel whose program is killed |
| `trouble_test.py` | Limits, channels that don't work, a provider that's gone, and a crash |
| `log_test.py` | What the log says about breaks, and what must not be in it |
| `lumps_test.py` | Channels that send several seconds at once and then pause |
| `pages_test.py` | Changes and who may make them, streams for browsers, backups, and 20,000 channels |
| `record_test.py [once, breaks, series or limits]` | Recording by time and by the guide, outages, crashes, a full disk, too few streams, and playing it back |
| `settings_test.py` | A start without a playlist, saving settings, what takes effect, and who may |
| `size_test.py` | 20,000 channels and a guide of 250 MB |

Some tests reach the program at this computer's address at home. When a firewall or Little Snitch holds that back, they say that they skipped it.

## Changing the pages

They're in `web`. `python3 heparin/web/pack.py` puts them into `src/web.blood`, and then it needs building again.

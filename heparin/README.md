# Heparin

Takes your provider's playlist (M3U) and TV guide (XMLTV), and gives any player at home its channels, in Blood. It also makes channels of folders with your own films. Heparin is the medicine that keeps blood from clotting; this keeps TV from freezing.

Each channel that someone watches is kept going by [`relay`](../relay/README.md), in a program of its own, so trouble with one doesn't touch the others. Any number of players can share a channel, and the provider sees one connection.

## Try it

It needs Blood 0.0.22 and macOS. For a server with Linux, such as Unraid, there's [a container](#in-a-container-on-linux). With an NVIDIA chip it can do nearly all that the Mac version does.

```sh
blood build heparin.main -o heparin/build/heparin   # in the folder above this one
heparin/build/heparin heparin/tv.json
```

Then open <http://127.0.0.1:8090/settings> and put in your playlist. After that, <http://127.0.0.1:8090> is for watching in the browser, and <http://127.0.0.1:8090/channels> for choosing channels. It also shows the address of the playlist for other players, and the one for other devices at home. The guide is at `/guide.xml` there, and `/status` says how it's going.

To try the pages without a provider, `python3 heparin/test/demo.py` makes up some channels at <http://127.0.0.1:8099> (it needs FFmpeg).

## The pages

They look like an Amiga's desktop, with everything in windows and long texts in a plainer font. **Settings > These pages** has other themes (`theme`): Hot Dog Stand, Satellite box, Web on TV, Early recorder, and Clean, which is plain and goes by the device's light or dark mode. The theme is for all pages on every device. [What's on over the picture](#what-it-says-about-shows) and the [guide channel](#the-guide-channel) have looks of their own.

**Watch** plays any channel in the browser, with what's on now and next. Video that browsers can't play (MPEG-2, HEVC, interlaced) is converted, and so is sound other than AAC; the rest stays as it is. Firefox on Linux uses the system's decoders. The one that comes with Fedora can't play H.264 from many TV channels, and `libavcodec-freeworld` from RPM Fusion helps. It reconnects by itself. You can pause live TV and [go back in it](#pausing-and-going-back).

The buttons are below the picture, or over it in full screen and on a phone. Below that it says [which episode is on](#what-it-says-about-shows), and small badges say what kind of video and sound it has, such as `1080i`, `MPEG-2` and `AC-3 5.1`. They're about what the channel sends or what your file is; `converted` means that Heparin converts the video for the browser. On channels of your own films, one more says where the file is read from: `Folder` for a folder on this computer, `Plex` for your own server, or `Shared by` with the name of whoever shares it. A film that Plex has, too, says `Folder` when Heparin finds it at the same place here. A colored one says whose video chip works for the channel: `NVIDIA` in green, `AMD` in red, `Intel` in blue, or `Apple` in light gray. `encoding only` after it means that the processor decodes the film, as with HDR and with MPEG-2 on a Mac. Point at it for the chip's full name. It's missing when no chip is used, as on channels that are passed on as they come. So far Heparin uses NVIDIA's and Apple's chips, not AMD's and Intel's. A broadcast doesn't always say that it's in HDR, so that badge can be missing. In full screen a small panel says it over the picture for some seconds when something begins. **Info** or the `i` key brings it up at any time, with the badges and what it's about, and puts it away again.

**Last channel** or the `l` key goes back to the channel you watched before, and forth again. If you'd rather have icons than words on the player's buttons, that's under **Settings > Watching**.

**Guide** has all channels by time, up to two weeks ahead as far as your guide goes. Choose a show to read what it's about, and to record it or every episode. What's planned has a ring, and what's being recorded a dot. The arrow keys go from show to show, and the search finds what's on in the next hours.

**Recordings** has what's recorded, what's being recorded and what's coming up. See [below](#recording). The Watch page has a Record button too.

**Channels** is for this computer only, unless `manage_from_network` is on. There you can:

- show and hide channels, or whole groups
- change names, groups, pictures and numbers, drag channels to another place, or number many at once
- give channels the numbers of a provider's list, from a PDF or pasted text, see [below](#numbers-from-a-list)
- change a phrase in many names at once, see [below](#many-names-at-once)
- choose what a channel gets from the guide
- choose the channels for [Plex](#live-tv-in-plex), if its tuner is on
- give a channel up to 5 backups, which take over when it fails

**Settings** changes everything in the table below, and says what came of reading the playlist. It only works on this computer, also with `manage_from_network`, as the provider's address often has your password in it. For the same reason, the page covers the addresses of playlists and guides until you press **Show**. In `tv.json` they're written out, and only your user on this computer can read that file. Changes count at once, also another port. Only a channel that's already playing keeps its old `cushion`, `convert` and `mbit` until it's next started.

**Log** says what happened and when: each break with its reason, long pauses of the provider, who starts and stops watching, and when the Watch page stood still or skipped something. Once a minute it says how it's going, too. Other players can't report that themselves, so for those it notes when they must have run out of video. The lines are in `log.txt` in the folder next to the settings, and with 4 MB it begins anew and keeps one older file, `log-old.txt`. The provider's addresses and passwords never go in. Only this computer can see the page.

Players get changes of channels when they next load the playlist. These are kept in `edits.json` in the folder next to the settings, and stay when the provider's list changes.

### Numbers from a list

**Channels > Numbers from a list** takes a provider's list of channels, such as the PDF from its site, a text or CSV file, or anything that you paste. It finds your channels in it by their names, also when they aren't quite the same: `US: ESPN HD` is `ESPN` in the list, `A&E` is `A and E`, and what the guide calls a channel counts, too.

- Nothing changes until you press the button at the end. Until then you see each channel with its old number, its new one, and what the list calls it. You can change a number, or leave a channel out.
- When a name is only like the one in the list, it's marked with **Check**, and isn't ticked, unless the channel has that number already.
- When the list has several numbers for a channel, such as one for SD and one for HD, you choose which one counts.
- With several playlists, you can choose the one that the list is for.
- Hidden channels are left out. When another channel has one of the new numbers, it gets one that's free.
- To clean up afterwards, choose **Without a number from the list** above the channels, where it otherwise says **Shown and hidden**. It has the channels that the list doesn't have, those that you left out, and further copies of a channel, as each number is only given once. **Select all** and **Hide** hide them together, or give one a number by hand. Either way it's no longer listed there. The same is there before any number is set, with **Show the channels without a number from the list**. This browser remembers which ones they are.
- **Go back to the numbers before** brings back the numbers from before the last list. They're kept in `numbers-before.json` in the folder next to the settings.

The program reads PDFs itself, and nothing is sent anywhere. The file is deleted once it's read. It can't read scans, which are only pictures, or protected files: open those in a viewer, copy the text, and paste it. In some old PDFs, letters that are joined into one, like the "fi" in "Sci-Fi", come out wrong. Correct them in the box, and it looks again.

### Many names at once

**Channels > Change names** takes a phrase out of the names, or puts another in its place. With `US` at the beginning, `US Some Channel` and `US: Some Channel` become `Some Channel`.

- Only whole words count, so `USA Network` stays as it is. Capital letters don't matter.
- You see each name before and after, and can leave channels out.
- It looks at the channels that are selected, or else at those that the page lists at the moment.
- The guide and lists of numbers go by the provider's names as well, so they still find the channels.
- **Go back to the names before** undoes the last change. The names from before it are kept in `names-before.json` in the folder next to the settings.
- Channels that the provider adds later come with the provider's name. Do it again for those.

## Settings

They're in `tv.json`, or whichever file you start Heparin with. If it isn't there, Heparin makes it. The Settings page changes them, or you can do it by hand and start the program again. The page doesn't overwrite what was changed by hand while it was open. Only `playlist`, `more_playlists` or `folders` is needed.

| | |
|---|---|
| `playlist` | An address, or a file |
| `guides` | A list of addresses or files, also packed with gzip (`.xml.gz`). Without any, those that the playlist names |
| `groups` | Only these groups of the playlist. Without any, all of them |
| `streams` | How many channels your provider allows at once. 0 means no limit |
| `more_playlists` | [More playlists](#several-playlists), each with `name` and `playlist`, and `guides`, `groups` and `streams` of its own. `tag` tells its channels from those of the others: the page fills it in, and it should stay |
| `cushion` | Seconds of stream that hide an outage. Normally 4. Players are that far behind live, and a channel that nobody else watches takes that long to begin, unless the provider sends its first seconds faster. Channels that come in lumps get more by themselves, up to 20 |
| `convert`, `mbit` | `true` turns the video into H.264 with whole pictures, at that many megabits a second |
| `port` | Normally 8090 |
| `network` | `false` lets only this computer in |
| `manage_from_network` | `true` lets everyone at home change channels and recordings, not only this computer |
| `tuner` | `true` lets Heparin act as a TV tuner for [Plex](#live-tv-in-plex). Normally off |
| `refresh_hours` | How often to read the playlist and guides again. Normally 6 |
| `rewind` | Minutes to go back in live TV. Normally 60, at most 720. 0 turns it off |
| `recordings` | The folder for recordings. Normally `~/Movies/TV recordings` |
| `before`, `after` | Minutes to record before and after a show from the guide. Normally 1 and 3 |
| `keep_free` | Recording stops when fewer gigabytes than this are free, and less is kept to go back. Normally 10 |
| `guide_channel` | `false` leaves out the guide channel |
| `guide_look` | How the guide channel looks: `amiga`, `satellite`, `hotdog`, `web` or `recorder` |
| `guide_music` | A folder with MP3 files to play on it. Without one it's silent |
| `guide_picture` | `false` leaves out the live picture on it |
| `look` | How [what's on](#what-it-says-about-shows) is shown over the picture: `amiga`, `satellite`, `hotdog`, `web`, `recorder` or `clean` |
| `player_icons` | `true` puts icons instead of words on the buttons of the player on the Watch page |
| `theme` | How these pages look: `amiga`, `satellite`, `hotdog`, `web`, `recorder` or `clean` |
| `folders` | Folders with films that are [channels](#channels-from-folders), each with `path`, `name`, `number`, `shuffle` for no particular order, and `turns` for shows that take turns, with `run` episodes of each in a row. With both, the turns come in another order each round. Also `more` folders, `slots` with [blocks](#channels-from-folders) (`show`, or `name` and `shows` with their own `order` and `run`; `days`, `start` and `length` in minutes, `only`), `every` for round starting times, `trailers` for the folder with ads, `breaks` and `break_length` in minutes, `logo`, `corner` to show that in the picture, and `kinds` for only [some kinds of files](#channels-from-folders), such as `["VC-1", "MKV"]` |
| `library` | Folders with your films and shows, to look for [suggestions](#suggestions) |
| `plex`, `plex_token` | The address of your Plex server, and what it lets Heparin in with. [Signing in](#plex) fills them in |
| `shared` | The servers of others and which of their [libraries](#shared-libraries) are used. **My channels** fills it in |
| `tags` | Your own tags: for each `path` those to `add`, and those from elsewhere that do `not` fit |
| `stay_awake` | `true` keeps the Mac from falling asleep while it records, and when something is planned within 24 hours |

What it read is kept in a folder next to the settings, so it starts without the provider too. That folder and the settings can hold your password, so only you can open the folder, and the settings once the page has saved them. Players never get to see the provider's addresses.

There's no password for players: with `network`, everyone at home can watch. That goes for the [tuner for Plex](#live-tv-in-plex), too, if it's on.

What the one who starts it says goes in variables, and not in that file:

| | |
|---|---|
| `HEPARIN_PASSWORD` | Opens Settings, My channels, the log and changes on other computers, too. A browser stays signed in for 30 days, or until Heparin is started again. After five wrong ones it takes none for half a minute. Without it, only this computer gets there. It goes over your network as it is, as these pages don't use HTTPS, so choose one that you use nowhere else |
| `HEPARIN_PORT` | The port, whatever `port` says. `network` is always on then. For containers, where the port is chosen outside |
| `HEPARIN_RECORDINGS` | Where recordings go if `recordings` is empty |

## In a container on Linux

This is for Linux on x86-64, such as Unraid. It relays, records, keeps the last hour and has all the pages. **To convert video it needs an NVIDIA chip**, such as a Quadro P2000, with a driver of version 471 or newer. With one, there's also the guide channel, channels of your own films, and MPEG-2 and HEVC in browsers. A Quadro P2000 with driver 580 on Unraid 7.4 is known to work.

The chip also decodes your own films, as far as it can: **Settings > About** says which kinds. Heparin decodes the others itself, and goes on by itself if the chip stops. With a Quadro P2000, films in HEVC, VC-1, VP9 and MPEG-4 (Xvid) play. VP8 and AV1 were only tested with a made-up driver so far.

The log in Docker can begin with `ERROR: driverInitFileInfo 599 result=11` and two more like it. They don't come from Heparin but from NVIDIA's part of Docker, when a list of files is missing from [Unraid's package of the driver](https://github.com/unraid/unraid-nvidia-driver/issues/21), and do no harm.

Without one:

- Players such as VLC or an app for M3U lists get every channel as it is.
- In a browser and in Heparin's own app, channels in H.264 play, with any sound that TV has: what isn't AAC is converted to it. Channels in MPEG-2 or HEVC don't play there, and the page says so.
- There's no guide channel, and there are no channels from folders. What the settings say about them is kept.

Heparin looks for the chip when it starts. The log and **Settings > About** say which one it found, what it can do and which driver it has, or why it can't be used, such as when `--runtime=nvidia` is missing. With or without one, the app doesn't find a container by itself, and needs its address, such as `192.168.1.20:8090`.

On Unraid:

1. In Unraid's terminal, fetch the template ([`docker/my-heparin.xml`](docker/my-heparin.xml)):

   ```sh
   curl -fsSL https://raw.githubusercontent.com/sithtoast/heparin/main/heparin/docker/my-heparin.xml -o /boot/config/plugins/dockerMan/templates-user/my-heparin.xml
   ```

2. **Docker > Add Container**, choose `heparin` as the template, and put in a password and the folders.
3. For an NVIDIA chip, install the plugin **NVIDIA Driver** if it isn't there yet. Switch on **Advanced View** and add `--runtime=nvidia` to **Extra Parameters**, after what's there. The container asks for the rest itself. For channels of your own films, also choose their folder at **Your own films**: Heparin sees it as `/media` and only reads there.
4. Apply. Open `http://` and the server's address with `:8090/settings`, and put in your playlist.

For a new version, press **Check for Updates** on the Docker page, and then **apply update** next to Heparin. Settings, channels and recordings stay.

A container that was made from a file, before 0.37.3, has to be told once where new versions are: open its settings with **Edit**, put `ghcr.io/sithtoast/heparin:latest` in **Repository**, and press **Apply**. For the chip in a container that's there already, do step 3 at the same time. A container from before 0.26 has no field for films: **Add another Path** makes one, with `/media` as the container path and read-only access.

Instead of `latest`, a version such as `0.37.3` keeps to that one. Elsewhere, the same without a template:

```sh
docker run -d --name heparin --restart unless-stopped -p 8090:8090 -e TZ=America/New_York -e HEPARIN_PASSWORD='...' \
  -v /path/to/data:/config -v /path/to/recordings:/recordings ghcr.io/sithtoast/heparin:latest
```

With an NVIDIA chip and its container toolkit, add `--runtime=nvidia`, and `-v /path/to/films:/media:ro` for channels of your own films.

`/config` has the settings and what goes with them, and also the last hour of live TV, around 3 GB for each channel that's watched. It runs as the user and group in `PUID` and `PGID`, normally Unraid's `nobody` (99) and `users` (100). `docker logs heparin` has what the terminal would show.

The licenses of all that's in the image are in it, too, in `/usr/share/doc`.

To build the image yourself, on a Mac with Docker Desktop and `brew install lld`:

```sh
heparin/docker/build   # makes heparin/build/heparin-VERSION-docker.tar.gz
```

Nothing is uploaded: the image is in that file, for `docker load -i`, and is called `heparin:latest`. With that name in **Repository**, Unraid takes it, but can't look for updates. The image works on any processor with 64 bits. If the server's is from 2013 or later, `BLOOD_CPU=haswell` before the command makes converting take less of it.

`heparin/docker/publish` uploads what was built to GitHub's registry, as its version and as `latest`. It only does so if the source of just that version is on GitHub.

## The guide channel

Channel 0, "Guide", shows what's on: the time, something that's on now, and all channels going by with the next hour and a half, as on old cable TV, whose guides often came from an Amiga. So it looks like one from 1987, with a chequered drop that spins and bounces next to the clock. It's a channel like the others, so it's in every player, and can be paused and recorded.

- This computer makes it, and only while someone watches. It doesn't count towards `streams`.
- Every other thing on top has a live picture, if there can be one without another stream from the provider: of channels made of folders, and of those that someone is watching anyway. `src/peek.blood` makes it. It can be turned off (`guide_picture`).
- Channels without listings are left out, unless none has any. Those that are hidden on the Channels page are, too.
- Its name and number can be changed on the Channels page, and it can be turned off on the Settings page.
- It can look like something other than an Amiga (`guide_look`): a satellite box, Windows 3.1 in its Hot Dog Stand colors, a box for the web on TV, or an early recorder. That changes at once, also while someone watches.
- Its clock can be some seconds off, as players hold back every channel a little.
- It knows the letters of Western and Central Europe. Others show as boxes.

The picture is drawn by `src/board.blood` with the letters in `src/letters.blood`, the windows in `src/canvas.blood` and the drop in `src/drop.blood`, and `src/cast.blood` makes the stream.

## Channels from folders

A folder with films or episodes becomes a channel that shows them one after the other, round the clock. Make one on the page [My channels](http://127.0.0.1:8090/mine), which also shows what's coming up on all of them and the set times of the week. It's in every player and in the guide, and can be paused and recorded like the others.

- **What it reads**: MKV, WebM, MP4 and MOV, with nearly all pictures and sound that are found in them, HDR and surround sound included. Not yet AVI, TS and older kinds, which means that Heparin's own recordings can't be used either. Files that can't be shown are left out, and the Settings page says why. Subtitles aren't shown.
- **The order** is by name, folder by folder, with 2 before 10. With "In no particular order" it's shuffled, and still each one comes once before any comes again. With "Shows take turns" there's one episode of each show, then the next one of each, and so on. A short show begins again while longer ones go on. The turns can also come in another order each round, and with several episodes of each show in a row.
- **Titles** come from the names of files and folders, such as `Show/Season 1/Show.S01E02.Name.mkv` or `Film (1999).mkv`.
- **The plan** covers three days, or one when the films are very short, and it's kept. So the channel is always where the guide says, and starting the program again doesn't change it. New files are looked for every three hours, and when you press Read again on the Channels page. What's planned for the next three hours stays as it is.
- **The video** is always the same: 1080p in H.264 at about 9 megabits a second, with stereo sound. Smaller and older films are made bigger, 4K smaller. Everything is converted for that, also files that players could show as they are, as many players stop or start over when the kind of video changes between two films. Each film keeps its own number of pictures a second.
- This computer makes it, and only while someone watches. It doesn't count towards `streams`.
- When a film can't be opened, as when its disk is away, the channel says so and tries again each minute, or every few seconds if it's on Plex.
- **When something can't be shown as planned**, the Watch page and the panel over the picture say what's on instead, and why. **My channels > Replaced** lists that for the last 30 days, and it's in the log.

Under **More folders** a channel gets others besides its first, so with a folder for each show you choose what's on it. A line there can also be a single film, and one that begins with `plex:` is a show or film on your Plex server. The parts of a schedule:

- **Programming blocks**: one show or several, on certain days at a certain time. Add shows one by one, or all with a tag. The shows of a block take turns or come in another order that you choose, with as many episodes of each in a row as you like, and go on the next time where they were. Without an end it's one film or episode, and the next one the next time. With an end it's as many as fit. "Only at its times" keeps it out of the rest of the day. When what's on before takes longer, the show begins right after it, up to three hours late; films that are too long for the time that's left are put off.
- **Round starting times**: films begin on the hour, the half hour, or every 5, 10 or 15 minutes.
- **Ads and trailers** come from a folder of their own and fill the time until the next film. What's left over has a card that says what's next. The guide doesn't list ads.
- **Breaks inside films**, about every so many minutes and up to so long. Near each one, up to 45 seconds away, it looks for the quietest moment, and for one that's dark, too, as films made for TV have them where their ads were. With round starting times, breaks are made a little shorter when a film is over in time that way.
- **A logo**: `logo.png` in the first folder, or another PNG file. Players show it with the channel, and it can also be in the corner of the picture, though not on ads.
- **Kinds of files**: only films and episodes in MPEG-2, MPEG-4, VC-1, H.264, H.265, VP8, VP9 or AV1, with some kinds of sound, or as MKV, MP4, MOV or WebM. Of video, sound and files each, one of those that are ticked is enough. So a channel can have only what's in VC-1 out of a whole folder or show, to try out a video chip, for example. Heparin looks into each file for that, and what's on Plex it knows from there at once.

**Save channel** saves that channel alone. A changed schedule begins after what's on now. The log says what came of it, such as how many breaks and how much time without anything.

### Suggestions

**My channels** also suggests channels: your shows and films by genre, by network, by decade, by both genre and decade, and by the collections you made in Plex. **Make channel** puts one on at once. **Open** shows a category on a page of its own, with the pictures from Plex:

- **Tags narrow it down.** In Children, press Animation, and only what has both is left. You can also search, and see only shows, films, or what's yours.
- **Kinds of files.** Lists for video, sound and file show only what's in VC-1, say, and how much of it there is. A channel made of that shows only those kinds, so of a show only the episodes that fit, and of a film with several files the one that fits. What's only in folders here, and shows that others share, are counted below, as Plex doesn't say of what kind they are.
- **Make a channel** or **Add to a channel** takes all that's there, or only what you tick.
- **Tags** adds tags of your own to some titles, or takes away what doesn't fit. A press on a picture does that for one title. **Add something to** puts a title, or a folder on this computer, into the category. A tag on a folder counts for all that's in it. Your tags stay in Heparin's settings, so nothing changes in Plex.

Pictures are made small by Plex, fetched when they're first seen, and kept in `art` next to the other data. They come by way of Heparin, so a browser never gets the token.

It needs to know where to look, and starts as soon as you say so:

- **Folders with your films and shows.** Genres come from `.nfo` files next to them, as Kodi and others write them, and decades from years in the names.
- **Your Plex server**, if you have one. Heparin reads the genres, collections, networks and years of your titles there and matches them to your folders by name, as Plex may see other paths. What isn't in your folders is played from Plex.

- **Libraries that others share with you** on Plex, if you [choose some](#shared-libraries).

It looks again once a day when the page is opened. A bar there shows how far it is. `src/library.blood` does this.

### Plex

Under **Where to look**, press **Sign in with Plex** and say yes on Plex's own page. Heparin never sees your password. It finds your servers by itself, and lets you choose if there are several.

- **What's contacted**: plex.tv, only while you sign in. After that Heparin talks to your server, and to those of others only if you use them. It reaches yours at its address at home if that works. Away from home that needs Plex's remote access, and if there's no direct way, Plex passes the films on.
- **What's kept**: the server's address and a token for it, in the settings file. The token goes to no other address, and never into the log. **Disconnect** forgets both here. To take it back at Plex, too, remove Heparin from the authorized devices of your account.
- **Without signing in**: give the address and a token yourself, under **Connect without signing in**. Then plex.tv isn't asked at all.
- **Playing from Plex** works for titles that no folder on this computer has. They can be MKV, WebM, MP4 or MOV, as for folders. Heparin gets the files as they are and converts them itself, so Plex has little to do. Nothing is copied to this computer, and nothing in Plex is changed, so what a channel shows isn't marked as watched.
- **Looking into the files** goes on while the channel is on already, as Plex says how long each one is. What turns out not to work is left out then. **My channels** says why, and how many. When Plex is slow or away, that's never held against a file.
- **When Plex is away** for a few seconds, nobody notices, as the next part of a film is fetched ahead. After that the channel says so, and the film comes back where it would be by then.

**Plex connections**, on the same page, lists your own server and those of others that you use: whether each answers, and what's playing from it on which channel. They're asked when the page opens and with **Check again**, and not in between. It's only about what Heparin plays, not about others who watch from those servers.

`src/plex.blood` signs in and reads the files.

#### Shared libraries

After signing in, **Shared with you** lists the Plex servers of others that you may use. Press **Choose libraries** and tick the ones you want. Until then nothing is asked of that server. What it adds is marked with who shares it, and what you have yourself is always taken from you.

It's someone else's server and connection, so Heparin holds back:

- **One at a time.** Only one channel at a time plays something shared, and only while someone watches. If a second channel comes to a shared title meanwhile, it shows something of yours instead, or a card if it has nothing else.
- **No recordings.** Shared titles can't be recorded, and a recording next to one ends or begins where the shared one does. Going back in live TV works, as that hour is deleted again. Heparin can't tell when another program records from its playlist.
- **No looking into the files.** Lengths come from what Plex says about them. So ads inside shared films come at regular times instead of at cuts, and the guide channel shows no live picture of them.
- **Of several versions** the best one up to 12 Mbit/s is taken.

A shared title is got ready a minute ahead. If you switch to a channel in the middle of one, a card may show for some seconds, or for up to 36 with a big film. A film can only be shown if the connection to its server is faster than what the film needs, which is often 20 to 35 Mbit/s for a copy of a Blu-ray. If it isn't, it says so with both speeds. If the server is away or too slow, the channel goes on with something of yours until that title is over, and the log says why. If the server is there but can't send that one file, the guide says what's on instead, and the file is left out for a day. A channel with nothing of yours to show instead says so on a card for some seconds, and then goes on with its next title.

Films come straight from the other server, never by way of Plex, as that's too slow for this. A server that can only be reached that way can't be used. If a server gets a new address, sign in again and Heparin finds it. **Stop using** forgets a server and its token.

`src/folders.blood` finds the files, `src/schedule.blood` plans, `src/breaks.blood` looks for places for breaks, and `src/own.blood` plays them, with [`films`](../films/README.md).

## Recording

- **By time**: once, or every week on some days. This works without a guide.
- **From the guide**: one show, or every episode. An episode that's been recorded isn't recorded again, also when you've deleted it. That needs a guide which gives episode numbers or names; otherwise each showing counts as a new one.
- A series can skip repeats, and keep only the newest few.

The video is stored as it comes, without converting it, as `.ts`. An hour of HD takes around 3 GB. Names follow what Plex and others expect, such as `Show/Season 02/Show - S02E05 - Name.ts`, so you can add the folder to Plex as a TV library.

A recording counts as one of the `streams`. It shares the connection with people who watch the same channel. When all streams are in use, it waits for one to be free, and says so. The plan marks where that may happen.

After an outage, a crash or a new start it goes on in the same file, and says how much is missing. The program has to be running, and the Mac awake: `stay_awake` doesn't help when a laptop's lid is closed, and nothing wakes a Mac that's asleep already.

You can watch a recording in the browser from any moment, also while it's still being made. The plan and the list are in `recordings.json`, next to `edits.json`.

## Pausing and going back

While someone watches a channel on the Watch page, a phone or a TV, its last hour is kept on this computer's disk (`rewind`, about 3 GB for an hour of HD). It begins when the first one starts to watch, and is deleted soon after the last one stops, and when the program ends. It's also kept away from Time Machine. A pause can be as long as that hour. After a longer one it goes on at the oldest moment that's left.

A channel that's paused still counts as one of the `streams`. When all are in use, a phone that has gone silent gives way to someone who starts to watch, and a page that's paused doesn't.

When there's less than `keep_free` on the disk, only the last minute or so is kept.

## Phones, tablets and TVs

`network` has to be on, and they have to be at home, on the same network.

- **In the browser**: open the address that the Settings page shows. On an iPhone or iPad, Share > Add to Home Screen gives it an icon. This has all the pages that others may use.
- **The app** for iPhone, iPad and Apple TV is in [`apple`](apple). It plays with the system's own player, with its time bar, AirPlay and, where the device has it, the small window. It finds this computer by itself and plays channels and recordings. Its guide shows all channels by time, and can record if `manage_from_network` is on. Everything else is changed in a browser.
- **Other players** that take a playlist: `/playlist.m3u` for VLC, Jellyfin, Channels and the like, or `/hls.m3u` for those that play HLS, which is also the one to go back with.

To put the app on your device, open `apple/Heparin.xcodeproj` in Xcode, choose your team under Signing & Capabilities, connect the device and press Run. With a free Apple account that has to be done again each week.

On Apple TV, what's on is shown over the picture for some seconds when it begins. **What's on** in the player's bar brings it up again, with what it's about and the badges for video, sound and the video chip, as soon as the bar goes away. The player has it under Info too. On the others the player says the title and the episode, and it goes along when you send the picture to a TV.

On Apple TV, going past the edge of the guide with the remote leads to earlier or later. The Apple TV version has only been compiled, not run yet. Recordings in MPEG-2 don't play in the app, as Apple's player doesn't know it. The Watch page's player converts them, and `convert` avoids it for new ones.

## Live TV in Plex

Plex takes live TV only from a TV tuner on the network. Heparin can act like one, an HDHomeRun, so that Plex shows your channels and records them. It's new, and was first tried with a real Plex on 2026-12-31: Plex found the channels, read the guide and played them.

You don't need this for anything else. Heparin plays and [records](#recording) by itself, without Plex, and live TV in Plex needs a Plex Pass.

1. Switch on **Settings > Live TV in Plex > Act as a TV tuner for Plex**, and save. The page then shows two addresses: the tuner's, such as `192.168.1.20:8090`, and its guide's, such as `http://192.168.1.20:8090/tuner.xml`.
2. On the **Channels** page, press **Plex** next to each channel that Plex should get. For many at once, choose a group or search, then **Select all** and **For Plex**. On a phone there's only room for the second way. Your own channels and the guide channel can be chosen, too. Hidden channels can't.
3. In Plex, open **Settings > Live TV & DVR** and set up a tuner. It won't find Heparin by itself, so choose to enter the address by hand, and put in the tuner's. If Plex only says that you can add it later, leave the setup and start it again: Heparin is then in the list.
4. When Plex asks for your country and postal code, choose to use an XMLTV guide instead, and put in the guide's address. The words may be a little different in your version of Plex.
5. Wait until Plex has read the guide. Before that, channels may only show a gray screen.

Good to know:

- **How many at once**: as many as `streams` allows, for all playlists together. Without a limit, Heparin says 10. A channel that's on in Plex counts like any other, so when Plex has all streams, the Watch page and recordings have to wait, and the other way round. Plex then says that no tuner is free. For Plex, your own channels take a tuner as well, though your provider doesn't notice them.
- **How many channels**: Plex is said to manage about 480 from one tuner. With more there's a warning, but they're all handed out.
- **The guide for Plex** has just these channels, under their numbers. Times without listings are filled with the channel's name, as Plex may leave out a channel that has none.
- **After you choose other channels or change numbers**, Plex has to look for the channels again, in its settings for the tuner. It fetches the guide by itself now and then, or when you tell it to.
- **HD or SD**: Plex is told that a channel is HD if it had at least 720 lines when it was last on. One that was never on counts as HD, unless its name says SD. It's kept in `sizes.json`, next to `edits.json`. Plex shows it with each show, but only once it has read the guide again. You can tell it to do that in its settings.
- **When you leave a channel**, Plex may hold on to it for about 3 more minutes, and with it one of your streams.
- **If a channel takes too long to begin** for Plex, a smaller `cushion` helps.
- **The guide channel** has the number 0. If Plex doesn't take that, give it another one on the Channels page.
- **Films that others share with you** aren't recorded by Heparin. It can't tell when Plex records them from one of your channels, so please mind that yourself.
- **In containers**, use the server's address for both, not a container's name. On Unraid, a Plex container with an address of its own (`br0`) only gets there when **Host access to custom networks** is on in the Docker settings.

**What switching it on opens**: `/discover.json`, `/device.xml`, `/lineup.json`, `/lineup_status.json`, `/lineup.post`, `/tuner.xml`, and the channels you chose at `/tuner/`. Plex can't put in a password, so there's none, also when `HEPARIN_PASSWORD` is set. Everyone who can already watch gets there: the whole network at home with `network`, or else only this computer. They see the names, numbers and shows of those channels, and how many can be on at once, which is no more than `/playlist.m3u` and `/guide.xml` tell them anyway. Settings, the log and your provider's addresses stay closed. But who may watch these channels in Plex is up to Plex, also away from home. Switched off, none of it answers.

The log says who asked for the tuner, what they started, and why something was refused. The tuner's id is in `tuner.json` in the folder next to the settings. It stays the same, as Plex would otherwise take it for another tuner. `src/tuner.blood` and `src/antenna.blood` do all this.

## What it does with the lists

- Films and episodes in the playlist are left out.
- Channels are found in the guide by their id, else by their name, with or without `HD` and the like.
- Channels keep their number and address, also when the provider moves them.
- When something can't be read, or isn't complete, the last good one is used.

## Several playlists

**Settings > Channels > Add another playlist** adds one, from the same provider or another.

- Each has its own limit of channels at the same time, for watching and recording.
- A channel is looked for in the guide of its own playlist first, and then in the others. If two guides have the same id for different channels, the later one's gets its playlist's tag added, as in `5~2`.
- The same channel in two playlists is two channels. One can be the backup of the other: **Channels > Edit**. While a backup is used, it still counts for the playlist of the channel it stands in for.
- New channels never take a number that another playlist's channel has. Groups with the same name are one group.
- If one can't be read, the others go on, and it keeps the channels that it had.

## Channels that come in lumps

Some channels send several seconds at once, and then nothing for as long. The program sends them on evenly, stays further behind live for them, and keeps in `pace.json`, next to `edits.json`, how much each one needs. Only the first time that a channel is played may it stand still for a moment, until its way of sending is known.

## What it can't do yet

- Convert video on Linux without an NVIDIA chip, as [in a container](#in-a-container-on-linux).
- Take channels that come as HLS (`.m3u8`). Such channels are in the playlist, but answer with an error.
- Be found by Plex by itself. The address of the [tuner](#live-tv-in-plex) has to be typed in.
- Be watched away from home by itself.
- Skip ads.
- Show pictures of DivX 3 or WMV3 from files. Such files are left out of channels.
- Wake a Mac that's asleep.

## What it says about shows

The name of the episode, its number, what it's about, when it was first shown, for whom it is, the genres and a picture, as far as they're known:

- **Your provider's channels**: from the guide, in `sub-title`, `episode-num`, `desc`, `date`, `rating`, `category` and `icon`. There's more about the next days than about those after them, and less with very many channels, so that the lists stay small.
- **Films and shows on Plex**: from Plex, also for those that others share. An episode has the picture of its show, as its own could give something away.
- **Files in folders**: from the `.nfo` file with the same name next to each, or `movie.nfo`, as Kodi and others write them. What's missing comes from what Plex knows about the show, if it's there too.

Over the picture it has one of six looks, chosen on the Settings page (`look`), for full screen in the browser and for Apple TV:

- **Amiga**: a window like those on the guide channel, with the same letters
- **Satellite box**: a blue bar across the bottom, as on boxes of around 2000, with what's on now and next in a row
- **Hot Dog Stand**: a window in the red, yellow and black of the Windows 3.1 color scheme with that name
- **Web on TV**: slate with golden words, as on the boxes that put the web on TVs around 2000
- **Early recorder**: violet and blue, with a green bar that's marked at each quarter, as on the first recorders with a hard disk
- **Clean**: plain text over a darker picture

The guide channel can have each of them but Clean (`guide_look`).

Apple's own time bar and Info stay as they are, and other players don't show it.

Without a story of its own, an episode gets that of its show. Other players get all but the pictures in `/guide.xml`. `src/told.blood` finds it for channels from folders, and keeps what Plex said in `told-….json`, apart from the plan, so that a new story never changes what's on when.

## Tests

`blood test`, and in `test` (these need Python and FFmpeg, and `heparin/build/heparin`, or another program that `HEPARIN` names):

| | |
|---|---|
| `many_test.py [--convert]` | Six channels with two viewers each, an outage, and a channel whose program is killed |
| `replaced_test.py` | What it says when a film can't be shown: on the pages, in the log, and after a restart. Also the player's icons |
| `kinds_test.py` | What it says about the kinds of video and sound: nine kinds of channel, and films one after the other |
| `only_test.py [stay]` | Channels that only show some kinds of files, from a folder and from a made-up Plex server |
| `docker_test.py` | The container: first start, who it runs as, the password, watching, recording, stopping and starting again. It needs Docker and the image |
| `docker_chip_test.py` | The container with a made-up video chip: converting for browsers and players, the guide channel, films, and a chip that can't encode. It also needs the driver from `angiogram/test/nvidia`, whose folder `DRIVER` names |
| `door_test.py` | The password for settings from other computers, and a port and folder chosen from outside |
| `guide_test.py` | The guide channel: start, picture, sound, settings, recording it, and a crash |
| `numbers_test.py` | Numbers from a list: PDFs of different makes and damaged ones, tables with several numbers, setting the numbers, and going back. Many names at once |
| `own_test.py [play or change]` | Channels from folders: films of all kinds one after the other, sound and picture together, new and missing files, and a crash |
| `schedule_test.py [plan, play or guide]` | Times for shows, blocks, marathons, ads between and inside films, logos, and the live picture in the guide |
| `library_test.py` | Suggestions from folders, `.nfo` files and a made-up Plex server, pictures, tags of your own, shows that take turns, and channels of single films |
| `plex_test.py [play, drop, share, away, slow, refused, tight or narrow]` | Signing in with a made-up plex.tv, films from a made-up server, where the token must not be, and a server that drops out. Then what someone else shares: only what's chosen, one at a time, never recorded, and what happens when it's slow, away, somewhere else, or can't send a file. Also that a slow server is never blamed on a film, and big films over a connection that's just fast enough or too slow |
| `about_test.py` | What's told about shows, by a guide, `.nfo` files and a made-up Plex server, that it gets to the pages, other players and nobody else, the setting for its look, and the pages' themes |
| `tuner_test.py` | The tuner for Plex, with a made-up Plex: off at first, an id that stays, a lineup and a guide that belong together, playing, all streams in use, the password, and 600 channels |
| `trouble_test.py` | Limits, channels that don't work, a provider that's gone, and a crash |
| `live_test.py [keep, room, tight or taped]` | Going back in live TV, streams for phones, a full disk, making room for other channels, and recordings for phones |
| `lists_test.py` | Several playlists: numbers, guides with the same ids, packed guides, a limit for each provider, and one that's away |
| `speed.py` | Not a test: it measures what the README says about speed |
| `log_test.py` | What the log says about breaks, and what must not be in it |
| `lumps_test.py` | Channels that send several seconds at once and then pause |
| `pages_test.py` | Changes and who may make them, streams for browsers, backups, and 20,000 channels |
| `record_test.py [once, breaks, series or limits]` | Recording by time and by the guide, outages, crashes, a full disk, too few streams, and playing it back |
| `settings_test.py` | A start without a playlist, saving settings, what takes effect, and who may |
| `size_test.py` | 20,000 channels and a guide of 250 MB |

Some tests reach the program at this computer's address at home. When a firewall or Little Snitch holds that back, they say that they skipped it.

## Versions

`heparin/build/heparin --version` says which version it is and when it was built. The Settings page and the first line of each start in the log say so too. The version is in `package.blood`, in `src/main.blood` and in the app's project, and has to be the same in all three. Each finished change gets a new one, a tag in Git, and its place at the top of [the changelog](CHANGELOG.md).

## Changing the pages

They're in `web`. `python3 heparin/web/pack.py` puts them into `src/web.blood`, and then it needs building again. It also writes `src/made.blood`, with the versions of Blood and of the packages for **Settings > About**, so run it after changing one of those, too. It also makes `letters.ttf` for the pages and the app from the guide channel's letters in `src/letters.blood`, by way of `web/letters.py`. The themes are at the top of `web/style.css`, each a list of colors, fonts and widths. `apple/icon.swift` draws the icon.

## License

Copyright (C) 2026 William Holt

Heparin is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. [LICENSE](../LICENSE) has the full text.

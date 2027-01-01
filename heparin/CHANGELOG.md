# Changes

What's new in each version of Heparin and its app, newest first. Both have the same number.

## 0.38.2 (2026-12-31)

- Only the manual is new: Plex does show the tuner's shows as HD, but not before it has read its guide again.

## 0.38.1 (2026-12-31)

- Plex showed all channels from the tuner as SD, as it was never told otherwise. Heparin now says which ones are HD, in the list of channels and for each show in the guide. It goes by the picture a channel had when it was last on. One that was never on counts as HD, unless its name says SD. Have Plex look for the channels again and refresh its guide after the update.
- The tuner works with a real Plex: it found the channels, read the guide and played them. Until Plex has read the guide, it may only show a gray screen. The manual says so now, and what to do if the new tuner isn't in the list at first.

## 0.38.0 (2026-12-31)

- New: Heparin can act as a TV tuner, so that Plex can show and record your channels. It's off until you switch it on under **Settings > Live TV in Plex**, which also says what that opens to others at home. [The manual](README.md#live-tv-in-plex) says how to add it in Plex. **It hasn't been tried with a real Plex yet.**
- New on the Channels page, once that's on: a **Plex** button for each channel, and **For Plex** for many at once. Your own channels and the guide channel can be chosen, too.
- Plex gets a guide of its own with just those channels. Times without listings are filled, as Plex may leave out a channel that has none.
- Nothing changes without Plex: Heparin watches and records by itself, as before.

## 0.37.3 (2026-12-31)

- New: the container is on GitHub's registry, as `ghcr.io/sithtoast/heparin`, so Unraid can look for new versions and install them. If you made yours from a file, put that name with `:latest` in **Repository** once.
- The licenses of all that's in the container are in it, too, and notes about the computer that built it no longer are.
- The README is new, with pictures and measured speed. The manual no longer says that Plex takes playlists, as it doesn't.

## 0.37.2 (2026-12-30)

- Korotkoff can check a FLAC file's sound against the sum in it. Heparin doesn't use that yet, so nothing changes for you.

## 0.37.1 (2026-12-30)

- Films of yours with FLAC sound of 32 bits play. Until now that was refused.
- Sound is decoded by Korotkoff 0.5.0. Everything else sounds as before.

## 0.37.0 (2026-12-30)

- What opens film files is now a package of its own, Cannula, which Bloodamp can use as well. About lists it.
- MPEG-4 films in MKV that are of the simplest kind (Simple Profile) can be shown, too.

## 0.36.2 (2026-12-30)

- New: Heparin is on [GitHub](https://github.com/sithtoast/heparin), under the GNU General Public License, version 3 or later.
- Fixed: at the very first start, it no longer needs a settings file. If there's none with that name, Heparin makes it.

## 0.36.1 (2026-12-30)

- Fixed: when a browser can't decode a channel, the Watch page no longer starts it over and over. After four refusals within about a minute it says so, and only tries again every half minute.
- New: Firefox on Linux then also says what helps. It has no H.264 decoder of its own there, and the one that comes with Fedora can't play many TV channels. `libavcodec-freeworld` from RPM Fusion can.
- New: the log has the browser's own reason, and which kind of video it was.

## 0.36.0 (2026-12-29)

- New: a colored badge in the player says whose video chip works for what you watch: green for NVIDIA, red for AMD, blue for Intel and light gray for Apple. With `encoding only`, the processor decodes the film and the chip does the rest. There's none when no chip is used, as on channels that are passed on as they come. It's on the Watch page, in the full-screen panel and in the Apple TV app. AMD's and Intel's colors are ready, but Heparin doesn't use their chips yet.

## 0.35.1 (2026-12-29)

- Fixed: big films from a friend's Plex server, such as copies of Blu-rays in VC-1, often didn't begin when you came to the channel in the middle of them. It said “it takes too long” or “the server doesn't answer”, though the film was on its way. Heparin now first fetches what it needs to begin, and waits up to 36 seconds as long as the connection is fast enough for the film.
- New: if the connection is too slow for a film, it says so after 12 seconds, with both speeds: “the server sends only about 13 Mbit/s, and this film needs 29”.
- Fixed: while the next film was got ready, the one that was on could run out if a friend's connection was only just fast enough. What's on now comes first. Some parts of a film were also fetched twice.

## 0.35.0 (2026-12-29)

- New: **My channels** has a list, **Plex connections**. For your own Plex server and each one that's shared with you and in use, it says whether it answers, and what's playing from it on which channel. The servers are only asked when you open the page or press **Check again**.
- Fixed: MKV files made from old Xvid and DivX films can be shown. Before, it said “its pictures are XVID of a kind that can't be shown yet”. Such files have an old name for MPEG-4, and their times in another order. Files that were left out for it are looked at again.
- Fixed: while a channel waits for a film from a friend's server and shows “In a moment”, it sent its picture a little too slowly. Players could stop for a moment, or the channel began anew.

## 0.34.0 (2026-12-29)

- New: on your own channels, a badge says where the film or episode comes from: `Folder`, `Plex`, or `Shared by` and who that is. It's next to the badges for video and sound, on the Watch page, in the panel that **Info** or the `i` key brings up in full screen, and on Apple TV. The app doesn't have to be updated for it.
- Fixed: when a friend's Plex server answers that it can't send a film (error 500, for example), and the channel has nothing of yours to show instead, it goes on with the next film after some seconds. Until now it said so on a card for as long as the film would have taken, and asked that server again every 30 seconds. As before, the film is left out for a day and then gets another chance.

## 0.33.1 (2026-12-29)

- Fixed: a film that's there more than once, in two Plex libraries or in several versions, was listed with the kinds of all its files, but the channel got only the first of them. A channel for VC-1 could so say that nothing in it is of the right kind. Now it gets the file that fits. Channels that say so have to be made again once.
- New: a channel says what kinds of files it leaves out.

## 0.33.0 (2026-12-29)

- New: a channel can show only some kinds of files, such as those in VC-1, with DTS sound, or in MKV. That's handy for trying out what your video chip can do. The page with all films and shows has lists for the kinds of video, sound and file, and a channel that you make there keeps to what you chose, also within a show. For channels that you have already it's under **My channels > Edit > Kinds of files**. With Plex, the lists appear after Heparin has looked through your films again, which it does once by itself when you open My channels.

## 0.32.0 (2026-12-29)

- New: when a film or an episode on one of your own channels can't be played, Heparin says what's on instead, and why. The Watch page and the panel over the picture have it for as long as it's so. **My channels > Replaced** lists what happened in the last 30 days, and the log has each one once. Until now, the log only had it for films that others share, and for your own files the reason was lost.
- New: the player on the Watch page can have icons instead of words on its buttons: **Settings > Watching**.
- New: **Last channel** in the player goes back to the channel you watched before, and pressing it again goes forth. The `l` key does the same. On Apple TV, the player's bar has a button for it.
- Changed: a file that's missing or damaged is called that. Until now, a damaged MP4 was called an MKV.

## 0.31.0 (2026-12-29)

- New: in the container, an NVIDIA chip also decodes your films in MPEG-4 (DivX and Xvid), VC-1 and VP9, if it can. That leaves the processor more time. Newer chips do VP8 and AV1, too. If the chip can't do a film, or stops on the way, Heparin goes on without it, and nothing should be missing. So far this was only tested with a made-up driver, and not with a real chip. If a film looks wrong now, please say which.
- **Settings > About** has the added kinds after "It decodes".
- On a Mac, films are decoded as before, and look the same to the last bit.
- Angiogram is 0.6.0, which can also encode AV1 with an RTX 40 or newer. Heparin doesn't use that.

## 0.30.1 (2026-12-29)

- Changed: Angiogram is 0.5.1, which reaches NVIDIA's driver in another way, so that other projects can build it for Linux, too. Nothing should look different.

## 0.30.0 (2026-12-29)

- New: small badges say what kind of video and sound is playing, such as `1080i`, `MPEG-2` and `AC-3 5.1`, with `4K` and `HDR` where that's so. They're below the title on the Watch page, and in the panel that **Info** or the `i` key brings up in full screen. On Apple TV, **What's on** in the player's bar shows them. They're about what the channel sends or what your file is, and change with each film. `converted` after them means that Heparin converts the video, as browsers can't play it as it comes.
- The NVIDIA chip is confirmed now: with a Quadro P2000 on Unraid, the guide channel and a channel of films play smoothly.

## 0.29.0 (2026-12-29)

- Changed: the decoders for AV1, VP9, VP8 and H.265 without a video chip are part of Angiogram now, which is 0.5.0, and no longer of films. Your films look the same, to the last bit.

## 0.28.0 (2026-12-29)

- Changed: films with AAC+ sound (HE-AAC) have their high tones now, and those with version 2 of it are in stereo. Until now they sounded dull.
- Changed: Dolby, MP2 and MP3 sound of channels is decoded by Korotkoff, as that of films already was. Until now, a second copy of the same decoders did it. It sounds the same, to the last bit.
- Korotkoff is 0.4.0 now, which has both what the published 0.3.0 can do and the AAC encoder that was only in Heparin.

## 0.27.0 (2026-12-29)

- New: **Settings > About** says which video chip is used, what it decodes and encodes, and in the container which driver it has. It also has the version of Blood that Heparin is made with, and those of the Blood packages in it. The log has the same when Heparin starts.
- New: when a server has NVIDIA's driver but the container can't reach it, About and the log say that `--runtime=nvidia` is missing.

## 0.26.0 (2026-12-29)

- New: in a container on Linux, Heparin can convert video with an NVIDIA chip. With one, there's also the guide channel, channels of your own films, and channels in MPEG-2 or HEVC in browsers and in the app. On Unraid, it only takes `--runtime=nvidia` in the container's Extra Parameters; the README has the steps. So far this was tested with a made-up driver, and not with a real chip.
- New: in the container, the log and the bottom of the Settings page say which chip converts video, or why none can. Without one, everything else goes on as before.
- New: Unraid's template has a field for the folder with your own films.
- Changed: when a channel can't be converted for a browser, the Watch page says so on every kind of computer, and points to the log. Until now, a Mac could show a player error instead.
- On a Mac, video is converted as before.

## 0.25.1 (2026-12-29)

- Fixed: Unraid could look for the container's image on Docker Hub, where it isn't, although it had been loaded from the file. The image had two names, and Unraid only looks at the first.
- New: the image has Unraid's template in it, so there's only one file to copy. The README has the command.

## 0.25.0 (2026-12-29)

- New: in a container on Linux, channels with Dolby (AC-3 and E-AC-3), MP2 or MP3 sound have sound in browsers and in the app, too. Until now they were silent there. The AAC that this takes comes from an encoder of its own, all in Blood. On a Mac, macOS goes on doing that.

## 0.24.0 (2026-12-29)

- New: Heparin runs in a container on Linux with an Intel or AMD processor, such as on Unraid. The README says how to build it and set it up. It has everything that needs no converting: playlists, guides, watching, going back, recording, and the pages. It can't convert yet, so there's no guide channel and there are no channels of your own films there, browsers can't show channels in MPEG-2 or HEVC, and they play channels with Dolby or MP2 sound without sound. The page says so when that happens. Other players get all channels as they are. The Mac version still has all of it.
- New: Settings, My channels and the log can be opened from other computers with a password, if the program is started with one in `HEPARIN_PASSWORD`. Without one, they stay on this computer as before.
- Fixed: a browser that joined just as a channel changed its kind of sound or picture could get a stream that it couldn't play, and had to start again.

## 0.23.0 (2026-12-29)

- New: **Channels > Change names** takes a phrase out of many names at once, or puts another in its place, such as `US Some Channel` to `Some Channel`. Only whole words count, you see all names before anything changes, and **Go back to the names before** undoes it.

## 0.22.0 (2026-12-29)

- New: the Channels page can show only the channels that got no number from a provider's list, to hide them together. After **Numbers from a list**, choose **Without a number from the list** above the channels, or press the button for it in the list's window before any number is set.

## 0.21.0 (2026-12-29)

- New: the addresses of playlists and guides are covered on the Settings page, as they often have a password. **Show** next to each one uncovers it, until you save or load the page again. Files on this computer can still be read.

## 0.20.0 (2026-12-29)

- New: **Channels > Numbers from a list** gives your channels the numbers of a provider's list. Choose the provider's PDF or a text file, or paste the list. The program finds your channels in it by name, and shows each one with its old and new number before anything changes. Matches that it isn't sure of are marked and not ticked.
- New: **Go back to the numbers before** in the same place undoes that.

## 0.19.0 (2026-12-29)

- New: several playlists at once, also from different providers. **Settings > Channels > Add another playlist** gives each one a name, its own guide, its own groups, and how many channels its provider allows at the same time. Channels and numbers of the first one stay as they are.
- New: with several playlists, the Channels page can show the channels of one of them, and says which one a channel is from. The same channel of another playlist can be a backup, under **Edit**.
- When a playlist can't be read, the others go on, and it keeps the channels that it had.
- Guides packed as `.xml.gz` worked before, but Settings didn't say so. Now it does.

## 0.18.0 (2026-12-29)

- New: the pages look like an Amiga's desktop. Everything is in windows, and the Watch page has one with a clock. Long texts, such as what a show is about and the help in Settings, are in a plainer font.
- New: themes for the pages, under **Settings > These pages**: **Amiga**, **Hot Dog Stand**, **Satellite box**, **Web on TV**, **Early recorder**, and **Clean**, which is close to how they looked before. You see one as soon as you choose it, and it stays for every device once you save.
- Changed: on a computer, the buttons for the picture are below it and always there, instead of over it. In full screen and on a phone they still come up over it.
- Changed: with a wide window, Settings, Recordings, Channels and My channels use the width, with windows side by side.

## 0.17.0 (2026-12-28)

- New: a **Guide** page with all channels by time, up to two weeks ahead. Choose a show to read what it's about, and record it or every episode of it. What's planned is marked, and can be taken out there too.
- New: the same guide in the app for iPhone, iPad and Apple TV, with recording. For that, **Let them change channels and recordings** has to be on in the settings.
- New: the guide channel can have another look, chosen on the Settings page: **Hot Dog Stand**, **Satellite box** or one of the two new ones. It changes while someone watches.
- New: two looks, also for what's on over the picture: **Web on TV**, like the boxes that put the web on TVs around 2000, and **Early recorder**, like the first recorders with a hard disk.
- Fixed: on Apple TV, what a show is about could end after one line.

## 0.16.0 (2026-12-28)

- New: **Hot Dog Stand**, a fourth look for what's on over the picture, in the red, yellow and black of Windows 3.1. It's in the browser and the Apple TV app, and is chosen on the Settings page.

## 0.15.2 (2026-12-28)

- Changed: the Amiga window with what's on is centered.

## 0.15.1 (2026-12-28)

- New: **Info**, or the `i` key, brings up what's on in full screen, with what it's about, and puts it away again. On Apple TV, **What's on** in the player's bar does it.
- Changed: what's on takes less room. By itself it leaves out what it's about, and it waits while the controls are there.
- Changed: the controls take one row in full screen, where they fit.
- Fixed: the controls stayed over the picture after a click on one of them.

## 0.15.0 (2026-12-28)

- New: three looks for what's on over the picture, chosen on the Settings page: **Amiga**, like the guide channel, **Satellite box** and **Clean**.

## 0.14.0 (2026-12-28)

- New: the name and number of the episode, what it's about, its date, rating, genres and a picture, from Plex, `.nfo` files and your provider's guide. They're on the Watch page, in the app and in the guide for other players.
- New: in full screen and on Apple TV, they're shown over the picture when something begins.

## 0.13.0 (2026-12-28)

- New: channels from files show VC-1. Files that were left out for it are looked at again.
- Fixed: damaged MPEG-4 could crash the program that reads it.

## 0.12.0 (2026-12-28)

- New: channels from files show MPEG-4 (DivX and Xvid). Files that were left out for it are looked at again.

## 0.11.2 (2026-12-28)

- New: channels from files play MP2 sound. Files that were left out for it are looked at again.
- Fixed: MP2 sound with a low bit rate was decoded wrongly.

## 0.11.1 (2026-12-28)

- Changed: the sound decoders are packages of their own, `korotkoff` and `korotkoff_lgpl`. Nothing sounds different.

## 0.11.0 (2026-12-28)

- New: a page for each category, with Plex's posters, filters by tag, tags of your own, and folders that you add by hand.
- New: programming blocks of several shows in an order of their own, with several episodes in a row.
- Changed: scans start where you ask for them, and each channel is saved by itself.
- Changed: the page says why files are left out, and a slow Plex server no longer counts against a file.
- Fixed: when someone else's server couldn't send a file, the guide named a show that wasn't the one playing.

## 0.10.0 (2026-12-28)

- New: libraries that others share with you on Plex, once you pick them. What's shared is never recorded, and plays on one channel at a time.
- New: bars that show how far looking for titles is, and looking at the files of each channel.

## 0.9.0 (2026-12-28)

- New: sign in with Plex, on Plex's own page. Your servers are found by themselves.
- New: what isn't on this computer plays straight from your Plex server.

## 0.8.0 (2026-12-28)

- New: the page **My channels**, with what's coming up on all of them and the set times of the week.
- New: suggestions for channels by genre, network, decade and collection.
- New: channels of single films, and shows that take turns.

## 0.7.0 (2026-12-28)

- New: channels from folders can have several folders, set times, marathons and round starting times.
- New: ads and trailers between films and during them, and a logo in the corner.
- New: the guide channel has a live picture.
- Fixed: the guide channel left out the channels from folders.

## 0.6.0 (2026-12-28)

- New: a folder with films or episodes is a channel that shows them round the clock.

## 0.5.1 (2026-12-27)

- Changed: the guide channel looks like an Amiga from 1987.

## 0.5.0 (2026-12-27)

- New: a guide channel that shows what's on, as on old cable TV. It can play your own music.

## 0.4.0 (2026-12-27)

The first version with a number.

- New: pause and go back in live TV.
- New: an app for iPhone, iPad and Apple TV.

## Before that (2026-12-26 to 2026-12-27)

- The program was called `station`, and then got the name Heparin.
- Recording by time and from the guide.
- Pages to watch, choose channels, change settings and read the log.
- Your provider's playlist and guide, with every channel kept going through outages.

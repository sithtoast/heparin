# Heparin

Live TV and recordings from your provider's playlist, and channels made of your own films, for every screen at home, in Blood.

- [`heparin`](heparin/README.md): the program, its pages, and the app for iPhone, iPad and Apple TV
- [`relay`](relay/README.md): keeps one channel running through outages
- [`films`](films/README.md): gives the pictures and sound of films, whatever they're stored as
- [`cannula`](cannula/README.md): opens film files, and takes the packets of pictures and sound out
- [`korotkoff`](korotkoff/README.md): decodes sound, encodes AAC and FLAC, and reads and writes tags. [`korotkoff_lgpl`](korotkoff-lgpl/README.md) does so for DTS and TrueHD, under another license
- `angiogram`: decodes and encodes video. It's [a repository of its own](https://github.com/sithtoast/angiogram), and has to be in this folder, too

It needs [Blood](https://blood-lang.org) 0.0.22 and a Mac:

```sh
git clone https://github.com/sithtoast/heparin.git
cd heparin
git clone https://github.com/sithtoast/angiogram.git
blood build heparin.main -o heparin/build/heparin
heparin/build/heparin heparin/tv.json
```

For a server with Linux, such as Unraid, there's [a container](heparin/README.md#in-a-container-on-linux). It's built on a Mac, too.

What to do then is in [Heparin's own README](heparin/README.md#try-it). What's new in each version is in the [changelog](heparin/CHANGELOG.md).

## License

Copyright (C) 2026 William Holt

Heparin, with `relay` and `films`, is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. [LICENSE](LICENSE) has the full text.

These have licenses of their own, and notices from others that have to stay with them, also when you hand out a built program:

- `cannula`: [MIT](cannula/LICENSE)
- `korotkoff`: [MIT](korotkoff/LICENSE), with [notices](korotkoff/THIRD-PARTY.md)
- `korotkoff_lgpl`: [LGPL, version 2.1 or later](korotkoff-lgpl/LICENSE), with [notices](korotkoff-lgpl/THIRD-PARTY.md), as parts of it come from FFmpeg
- `angiogram`: [MIT](https://github.com/sithtoast/angiogram/blob/main/LICENSE), with [notices](https://github.com/sithtoast/angiogram/blob/main/THIRD-PARTY.md) and the [patent license for AV1](https://github.com/sithtoast/angiogram/blob/main/PATENTS-AV1.txt)

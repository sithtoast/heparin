# Heparin

Live TV and recordings from your provider's playlist, and channels made of your own films, for every screen at home, in Blood.

- [`heparin`](heparin/README.md): the program, its pages, and the app for iPhone, iPad and Apple TV
- [`relay`](relay/README.md): keeps one channel running through outages
- [`films`](films/README.md): reads films and decodes what's in them
- [`korotkoff`](korotkoff/README.md): decodes sound. [`korotkoff_lgpl`](korotkoff-lgpl/README.md) does so for DTS and TrueHD, under another licence
- `angiogram`: decodes and encodes video. It's [a repository of its own](https://github.com/sithtoast/angiogram), and has to be in this folder too:

```sh
git clone https://github.com/sithtoast/angiogram.git
blood build heparin.main -o heparin/build/heparin
```

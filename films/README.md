# films

Reads films and gives their pictures and sound, whatever they're stored as, in Blood. Heparin makes [channels of folders](../heparin/README.md#channels-from-folders) with it.

| | |
|---|---|
| Files | MKV, WebM, MP4, MOV |
| Pictures | H.264, H.265, MPEG-2, MPEG-4 (DivX and Xvid), VC-1, VP8, VP9 and AV1 by [`angiogram`](https://github.com/sithtoast/angiogram): on the video chip where it can do them, and else without it. HDR in H.265 is always decoded without it |
| Sound | AAC (also HE-AAC), AC-3, E-AC-3, FLAC, MP2, MP3, Opus and Vorbis by [`korotkoff`](../korotkoff/README.md), DTS and TrueHD by [`korotkoff_lgpl`](../korotkoff-lgpl/README.md) |

- `films.pictures` gives the pictures in the order they're shown, from any moment on. Interlaced ones are made whole.
- `films.fit` brings them to one size, with the colours of HD video.
- `films.voice` gives the sound in stereo at 48 kHz.

The readers are copies of those in Bloodamp 0.2.0 (`d16edd1`), without what only a music player needs. A mistake that's found in one should be put right in both.

`blood test films` tests the parts that are new here. `test/films_test.py` compares films of all these kinds with what FFmpeg makes of them; it needs Python, FFmpeg and `blood build films.main -o films/build/films`. `test/vc1_test.py` and `test/xvid_test.py` do that for what old Windows files left in MKV. `test/sums.py` says whether two versions decode sound to the very same bits, and `films --pictures FILE` gives the sum of a film's pictures to do the same with those.

## License

Copyright (C) 2026 William Holt

`films` is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. [LICENSE](../LICENSE) has the full text.

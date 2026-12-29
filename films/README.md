# films

Reads films and gives their pictures and sound, whatever they're stored as, in Blood. Heparin makes [channels of folders](../heparin/README.md#channels-from-folders) with it.

| | |
|---|---|
| Files | MKV, WebM, MP4, MOV |
| Pictures | H.264, H.265 and MPEG-2 on the video chip, and MPEG-4 (DivX and Xvid) and VC-1 without it, VP8, VP9, AV1 and HDR in H.265 also without it, all by [`angiogram`](https://github.com/sithtoast/angiogram) |
| Sound | AAC (also HE-AAC), AC-3, E-AC-3, FLAC, MP2, MP3, Opus and Vorbis by [`korotkoff`](../korotkoff/README.md), DTS and TrueHD by [`korotkoff_lgpl`](../korotkoff-lgpl/README.md) |

- `films.pictures` gives the pictures in the order they're shown, from any moment on. Interlaced ones are made whole.
- `films.fit` brings them to one size, with the colours of HD video.
- `films.voice` gives the sound in stereo at 48 kHz.

The readers are copies of those in Bloodamp 0.2.0 (`d16edd1`, GPLv3), without what only a music player needs. A mistake that's found in one should be put right in both. That goes for the decoders of VP8, VP9, AV1 and H.265 in `angiogram` too, until Bloodamp uses them.

`blood test films` tests the parts that are new here. `test/films_test.py` compares films of all these kinds with what FFmpeg makes of them; it needs Python, FFmpeg and `blood build films.main -o films/build/films`. `test/sums.py` says whether two versions decode sound to the very same bits, and `films --pictures FILE` gives the sum of a film's pictures to do the same with those.

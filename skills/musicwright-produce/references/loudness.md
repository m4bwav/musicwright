# Loudness targets (checked 2026-10-17)

Integrated loudness per ITU-R BS.1770 (LUFS = LKFS), true peak in dBTP. The presets live in the
hub's references/loudness.json; change a number there only with a source.

| Destination | Integrated | True peak | Source |
|---|---|---|---|
| Spotify | normalises to -14 (Loud -11, Quiet -19) | below -1; below -2 if louder than -14 | https://support.spotify.com/us/artists/article/loudness-normalization/ |
| Apple Music | Sound Check at about -16 (secondary sources) | 1 dB headroom, send 24-bit | Apple Digital Masters brief |
| YouTube | turns loud tracks down to about -14, never up (not officially documented) | -1 (practice) | |
| AES TD1008 | music streams -16 | | |
| EBU R128 v5.0 (Nov 2023) | -23 ±0.5 LU (±1 live) | -1 | https://tech.ebu.ch/publications/r128 |
| ATSC A/85 (US broadcast) | -24 ±2 | -2 | |
| Netflix | -27 ±2 dialogue-gated | -2 | https://backlothelp.netflix.com/hc/en-us/articles/360001794307 |
| Console games (Sony ASWG, IESD) | -24 ±2 over a long capture | -1 | IESD Mix Reference Levels |
| Handheld and mobile games | -18 ±2 (PlayStation portable) or -16 (IESD) | -1 | sources conflict |
| Xbox, Steam/PC | no published target found | | |
| Cinema | calibrated playback, not a LUFS target | | |

Game and film targets describe the whole mix. A single music asset for a game is mastered
consistently (the `game-music` preset, -18 LUFS) and balanced in the engine. For one track to
listen to or upload, -14 LUFS and -1 dBTP is the safe single target.

Spotify's Loud mode raises a -14 master by 3 dB into a limiter set at -1 dB (sample values; 5 ms attack, 100 ms decay; page checked 2026-11-06). So a -14, -1 dBTP master with a PLR over 10 dB gets limited there, and that mode is not a clean check. Its web player and third-party devices do not normalise at all.

## loudnorm details (verified 2026-10-17 and 2026-12-23)

- Defaults are I=-24, LRA=7, TP=-2: always set them.
- It resamples to 192 kHz internally: always add `-ar 48000` (or the source rate) on output.
- Two passes with the measured values and `linear=true` apply one static gain, but only when the
  peaks leave room for it, the source's range is not over the `LRA` you set, and that range is not 0
  (steady tones). Otherwise it goes dynamic without a word and re-levels the piece: check
  `normalization_type` in the second pass.
- Its first pass counts the last 3 s twice. On a 24 s cue whose last 6 s are 6 dB louder it read
  0.5 LU too much, so the result came out 0.5 LU under the target.
- `mw.py master` therefore measures with `ebur128` and applies the gain itself wherever the peaks
  allow it. That needs a PLR (true peak minus LUFS) of at most true-peak target minus LUFS target:
  13 dB for `streaming`, 14.5 `web-video`, 15 `apple`, 17 `game-music` (arithmetic from the presets, on
  the method in Katz ch. 17). Unused headroom is no fault. When they do not, loudnorm runs and the
  reply says `dynamic`, with the number of dB to take off the target for an untouched arc.
- pyloudnorm agrees with ffmpeg's `ebur128` within 0.1 LU.

## One level or one gain across cues

Setting every cue to the same LUFS flattens the contrast between them (Katz, Braddock). `mw.py master a b c --shared-gain --preset game-music --out dir` gives all of them one gain and no limiter, so the loudest lands on the target and the rest stay where they were against it; if a peak would pass the ceiling the gain stops there and the reply says so. Evidence: one blind pair, one listener, 2026-11-06, three cues differing by 7 LU, slightly favoured the kept differences (R-20261106-8). Nobody tested it in a game, so neither way is the rule yet. A cue far quieter than the rest may drop under the sound effects; check it in the engine.

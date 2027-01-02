# Research: musicwright-produce

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The first research pass is in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Finishing music: loudness targets, mastering, formats, QC checks, mixing rules, stem separation. Tier `moderate`. Last refresh 2026-10-17; next due per `evergreen.json`.

## Current understanding

- Targets: Spotify -14 LUFS / -1 dBTP (-2 when louder); EBU R128 v5.0 -23 LUFS; console game mixes -24 ±2, handheld -18 or -16 (sources conflict); Netflix -27 dialogue-gated. Game targets are for the whole mix (R-213).
- loudnorm: set I, TP, LRA explicitly; add -ar 48000; it goes dynamic when the peaks leave no room, the range is over the LRA target or the range is 0, and its first pass counts the last 3 s twice, so mw.py measures with ebur128 and applies the gain itself (R-227, R-20261223-1).
- MP3 padding breaks loops when the gapless tag is ignored: +1,728 samples measured (R-215).
- AI output is usually dense: master with a limiter and normalisation, no added compression (R-212).
- Stems: Demucs lives on in the adefossez fork with little maintenance; RoFormer models lead vocal separation (R-030, R-031, R-232).

## Open questions

- Apple Music and YouTube targets have no primary source.
- Any Xbox or Steam loudness guidance.
- Whether to add a true-peak limiter step to mw.py master for loud sources. For it: dynamic mode raised one step of a four-step cue by 5 dB (musicwright-score:R-20261223-2), which one gain into a limiter would not.

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last refresh.

Subject:

- support.spotify.com loudness normalization; tech.ebu.ch/publications/r128; Apple Digital Masters brief
- Sony ASWG / IESD game loudness; audiokinetic blog (loudness)
- ffmpeg changelog (loudnorm, ebur128)

Tooling:

- `path:SKILL.md "music mastering loudness"` on GitHub code search, sorted by recently updated; `npx skills find "music mastering loudness"` and skills.sh weekly installs
- `https://registry.modelcontextprotocol.io/v0/servers?search=music mastering loudness`; fallback `"music mastering loudness" mcp server site:glama.ai OR site:pulsemcp.com`
- `"music mastering loudness" skill OR plugin OR "mcp server" 2026 site:github.com`; supersession sweep `"music mastering loudness" skill deprecated OR archived 2026`

Practice:

- `"claude code" OR codex OR cursor "music mastering loudness" "my workflow" 2026`; hn.algolia.com `search_by_date?query=music mastering loudness`
- Reddit r/aimusic, r/WeAreTheMusicMakers, r/gamedev RSS (reading through RSS only)

Testing:

- `audio QC loudness true peak check script` 2026
- pyloudnorm and ffmpeg ebur128 agreement

Best sources: standards bodies, platform help pages, ffmpeg docs; practitioner books for mixing. Noisy: SEO 'best AI music generator' listicles and scraped directories.

## Findings log

### R-20270102-2 · 2027-01-02 · ffmpeg's afftdn does nothing to noise louder than its floor, and tn=1 does not find the floor
- Measured with ffmpeg 9.0.1. White noise at -35 dB: `nr=7:nf=-30` takes 7.0 dB off, the same with `tn=1` 0.3 dB. Hiss over 5 kHz mixed under the last 12 s of our own renders at -50, -42 or -34 dB, read in the quietest second, three runs of 12 mixes from 24 tracks: the old recipe (`nf=-50:tn=1`) 2.2, 1.5 and 2.5 dB less (0.1 at -34), the floor at the measured level plus 5 dB 6.9 dB less in every mix. Match of the band over 5 kHz to the clean track (12 mixes): 3.3 dB with hiss, 5.0 old, 7.1 new, better in all 12.
- With noise of one colour `nf` at the noise's own level gives about four fifths of `nr`, 5 dB above it all of it.
- Checked on 24 other tracks with white, pink, high-passed and narrow (7 to 9 kHz) hiss: 7.0, 6.8, 7.0 and 3.1 dB less, and every mix closer to the clean track. With the level + 12 the narrow hiss went down 6.6 dB; broad hiss gained nothing more and came out 1 dB or so less close.
- The filter answers 25 ms late at every sample rate and drops as much at the end.
- Track: testing
- Sources: local runs on 2027-01-02; the question came from Jay Rose, *Audio Postproduction for Film and Video* (two gentle passes instead of one; tested on speech in voicewright)
- Magnitude: 0.3

### R-20270102-1 · 2027-01-02 · AI renders lean to one side, released music does not (Izhaki)
- Book: Roey Izhaki, *Mixing Audio*, 4th ed. (2024), ch. 7: the two sides should match in level and in tone; three uneven spreads (nearly mono; only the edges; edges and middle with nothing between). mixcheck had no measure of left against right.
- Measured with the released form of `mixcheck`: right minus left over the active seconds. 338 renders and layered mixes of ACE-Step 1.5 and MiniMax Music 3 against 350 released stereo tracks (two draws of 150 and 200; the limits were set on the first): over 2 dB in 50 against 2, and otherwise over 5 dB in one band in 34 against 4. Some renders are in the set twice, in two formats.
- The cure depends on the cause. Turning the louder side down brought ten real cases to 0.0 dB, but where one part leaned the other bands went over to the other side (one file from -9.5 and +4.3 dB to -2.4 and +11.4). So `edit --lean auto` warns there and the flag says re-roll; 18 of the 50 were whole mixes that lean.
- Not built: a flag for the spread. The share of energy at the middle, between and at the edges was the same in renders and in released music (edges 7% in the median of both; a prototype on the first 320 files).
- Second check, by a separate program (FFT per second) on 80 other released tracks and 24 film scores: never more than 0.1 dB apart for the whole. It found two faults, mended with a test: a side that rests for a while was averaged over its playing seconds only (1.8 where 4.8 dB was right), and `edit --lean auto --start` measured the whole file instead of the part that is kept.
- Track: testing
- Sources: the book, by chapter; local runs on 2027-01-02
- Magnitude: 0.3
- Applied: C-20270102-1

### R-20261223-3 · 2026-12-23 · Two ways ffmpeg loses the edge of a file: sidechaincompress and -ss before an M4A
- Finding: `sidechaincompress` passes on the end of either input at once and drops what it still holds of the other (the same code in 9.0.1, 9.1 and the development version). The recipe that stood in ffmpeg.md ended an 8 s piece with its 6.25 s voice. With the key padded, 6.25 s of music (300,017 samples) under an 8 s key lost its end in 11 of 12 runs from a FLAC, 1,009 to 54,257 samples of it, and in 4 of 12 from a WAV, up to 5,105; from an M4A or an OGG in none. Padding both sides and ending on a muted copy of the music (`amix` with `duration=first`) gave every sample in 108 runs, at the same speed and memory with an hour against ten seconds.
- `-ss` before an M4A starts at the next AAC frame: at 0, 0.5, 1 and 2.3 s the first sample out was 1,024, 478 to 576, 128 to 956 and 192 to 970 samples late (9.0.1, two rates). After `-i`, or before a WAV, it is exact.
- Track: testing
- Sources: https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavfilter/af_sidechaincompress.c, https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavfilter/af_amix.c, local runs on 2026-12-23
- Magnitude: 0.2
- Applied: C-20261223-1, musicwright:C-20261223-1

### R-20261223-2 · 2026-12-23 · OGG files from ffmpeg: 9.1 copies them longer, its own encoder pads and can abort, short ones are misread
- Finding: ffmpeg 9.1 writes the last packet of a Vorbis copy whole. Files of four lengths came out of `-c copy` 0, 42, 73 and 80 samples too long when libvorbis had made them (Linux, Windows), and 42, 512, 720 and 841 when ffmpeg's own encoder had (macOS too); 9.0.1 left their length alone. The demuxer no longer shortens the last packet but marks its surplus, and the Ogg muxer does not read the mark. `-bsf:a setts=duration=min(DURATION\,N-PTS)` (ffmpeg 5.1 or later) states the true length N in both. Opus files kept theirs.
- ffmpeg's own Vorbis encoder pads its last frame to 64 samples before 9.1 and states the padded length: a loop of 475,052 samples came out at 475,072, and its seam ratio rose from 0.36 (libvorbis) to 7.82. With the filter 42 loops at three rates decoded to the sample; 9.1 states the right length by itself. Homebrew's `ffmpeg` 9.1 is built without libvorbis, its `ffmpeg-full` with it. On one 4 s synthetic loop the signal stood 12 dB over the own encoder's error at 101 kb/s, 18 dB with `-q:a 20` at 176 kb/s, and 33 dB for libvorbis q6 at 143 kb/s; not compared by ear.
- The own encoder aborts on some sounds (`Assertion failed: l != csub` in `floor_encode`; the same line in 9.0.1, 9.1 and the development version). It did so only when it encoded an OGG of its own again: 2 of 10 chip jingles and 1 of 16 generated songs cut to 20 s, and none of the same 26 from WAV, MP3, AAC, Opus or a libvorbis OGG. Bands of exact silence are the likely cause: with 16-bit dither in between it took all of them.
- ffmpeg 9.0.1 and 9.1 decode an OGG that fits into one page (they write 1 s per page) to a wrong length, from 128 samples too few to 841 too many. Some copies of such files made with 9.0.1 state a length 2^32 samples too long. Pages of 0.2 s (`-page_duration 200000`) avoid both from about 0.3 s up.
- Track: testing
- Sources: https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavformat/oggparsevorbis.c, https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavformat/oggenc.c, https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/vorbisenc.c, https://github.com/FFmpeg/FFmpeg/blob/n5.1/libavcodec/setts_bsf.c, https://github.com/Homebrew/homebrew-core/blob/HEAD/Formula/f/ffmpeg.rb, https://github.com/Homebrew/homebrew-core/blob/HEAD/Formula/f/ffmpeg-full.rb, runs with 9.0.1 and 9.1 on 2026-12-23
- Magnitude: 0.3
- Applied: C-20261223-1, musicwright:C-20261223-1

### R-20261223-1 · 2026-12-23 · When loudnorm leaves linear mode, and what its first pass measures
- Finding: read in FFmpeg's source and run with ffmpeg 9.0.1. Linear mode needs three things: `measured_tp` plus the gain at or under the true-peak target, `measured_lra` at or under the LRA target, and `measured_lra` not 0. A pink-noise piece with a range of 18.2 LU went dynamic at LRA=11 with 5.7 dB of headroom to spare (its range came out at 21.1) and stayed linear at LRA=50; a steady tone went dynamic. The first pass feeds its last 3 s to the meter twice: a 24 s cue with the last 6 s 6 dB louder read -31.7 against -32.2 from `ebur128`, and the result landed at -23.5 for a target of -23; with the last 6 s quieter it landed at -22.6. `ebur128` agreed with an own BS.1770-4 calculation within 0.05 LU on five signals.
- ffmpeg also copies LOOPSTART and LOOPLENGTH unchanged through a cut or a new rate, does not take an OGG's tags to a FLAC, and ignores `-metadata KEY=` for a tag an OGG already has.
- Track: testing
- Sources: https://github.com/FFmpeg/FFmpeg/blob/master/libavfilter/af_loudnorm.c, local runs on 2026-12-23
- Magnitude: 0.3
- Applied: C-20261223-1, musicwright:C-20261223-1

### R-20261120-1 · 2026-11-20 · Quiet check

- Summary: Spotify loudness page unchanged (-14 LUFS ITU 1770, Loud -11 / Quiet -19, playback-only, true-peak-limited lift). Tooling: nothing new. Testing: nothing new.
- Track: subject, tooling, testing
- Sources: support.spotify.com/artists/article/loudness-normalization/
- Magnitude: 0
- applied: none

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20261106-8 · 2026-11-06 · Blind pair: one level or one gain across three cues

One listener, blind, levels matched overall (LRA 2.5 equal, 8.6 kept), calm, combat and town renders 20 s each with raw levels -18.7, -11.6, -13.6 LUFS. Slightly preferred the side keeping those differences, with no note. Slight, one pair, one cue order, not played in a game. The tested side used one gain plus a light limiter at 0.89; `master --shared-gain` uses gain only.

### R-20261106-7 · 2026-11-06 · Braddock, Waddell and Lerch read; Spotify page rechecked
- Summary: Normalisation is not universal, so a louder master is not always merely turned down (Braddock ch. 14). The mix beating the master at matched level points at the last dynamic or low-end change (ch. 14). Fades after dynamics (Braddock ch. 4, Waddell ch. 10); lossy from the highest-resolution file (Braddock ch. 16, Waddell ch. 2, 12); rate conversion can create intersample peaks and asymmetry is not DC (Waddell ch. 7). Structure scores about 50-70% pairwise F (Lerch 9.7.3.3); the 85% here is recall on splices. Spotify's page confirms Loud -11, a limiter at -1 dB sample values, 5 ms attack, 100 ms decay, and no normalisation on the web player and third-party devices; a -14 master with PLR over 10 dB therefore reaches it (arithmetic). Open disagreements are in ai-docs/HANDOFF.md.
- Track: subject
- Sources: Braddock, *Audio Mastering*; Waddell, *Complete Audio Mastering* (2013); Lerch, *An Introduction to Audio Content Analysis*, 2nd ed. (2023); https://support.spotify.com/us/artists/article/loudness-normalization/
- Magnitude: minor
- Applied: C-20261106-4

### R-20261106-3 · 2026-11-06 · Katz and Senior read
- Summary: Katz, *Mastering Audio* 3rd ed.: lowering level does not remove clipping in the file, and a limiter can sound worse (ch. 16); filters and lossy coding can raise peaks (ch. 16, 18); section moves go before the loud entry, never during a build (ch. 5); tails and heads (ch. 3); judge at the loudest passage (ch. 4). Senior, *Mixing Secrets*: several lossless, lightly limited references (ch. 4); side effects of loudness processing, buildups beyond level and a consumer play-through (ch. 19); crossovers can colour. Practitioner opinion, nothing tested on AI renders. The PLR limits for `linear` (13 dB for `streaming` and so on) are not in Katz: they are arithmetic from loudness.json on his target-plus-PLR method (p. 255 read on the page image). On synthetic files `master --preset streaming` went dynamic at PLR 14.9 and linear at 7.5. Preset numbers unchanged. The premixed-render, referencing and three-points lines came in with 0.1.14 and are not repeated.
- Track: practice
- Sources: the two books, by chapter
- Magnitude: 2 (corrects the source-clipping fix and the monobass claim)
- Applied: SKILL.md Steps 1, 1b, 3, 4; references/mixing.md; references/loudness.md

### R-20261103-3 · 2026-11-03 · Dean (ed.), Oxford Handbook of Computer Music; Zölzer, Digital Audio Signal Processing (sources pass 14)
- Summary: no copy of either book on disk; read from publisher and library listings. Dean (OUP 2011): histories, composition and improvisation, sounding out, performance modes, cognition and computation (Wiggins, Pearce, Müllensiefen: statistical expectation models such as IDyOM), cultural issues; a survey with nothing an agent can run, IDyOM-style melodic surprise a candidate only for melody checks. Zölzer (Wiley, 3rd ed. 2022): quantization and dither, AD/DA, audio processing systems, filters, room simulation, dynamics, sample rate conversion, audio coding, machine learning for audio. Dither and resampling are already in mw.py and produce references (ffmpeg.md, loudness.md); no gap. No skill change.
- Track: subject
- Sources: https://www.schweitzer-online.de/en/buch/Dean/Oxford-Handbook-Computer-Music/9780199792030/A1073080/, https://oreilly.com/library/view/digital-audio-signal/9781119832676, https://katalog.ub.uni-heidelberg.de/titel/69056401 (read 2026-11-03)
- Magnitude: 0 (candidates only)
- Applied: none

### R-20261106-1 · 2026-11-06 · Müller's book read; supersedes R-20261103-1 on what to build
- Summary: the owner's copy of *Fundamentals of Music Processing* 2nd ed. was read for one question, with a local test on real renders. Chord labels as a check: no (best F about 0.74 on one catalogue, a one-triad answer scores 0.551). Harmonic change rate: yes, reported, not flagged, since it needs no correct label. DTW cost as a follows-the-source score: no (no threshold in the book; a shuffled self at 0.083 overlapped unrelated pairs at 0.079). HPSS: no. Local alignment for cover against source stays a spike until a real cover set exists. R-20261103-1 said no copy was on disk and called chords the one to build; both are now out of date.
- Track: practice
- Sources: Müller 2nd ed., reading notes kept outside this repository
- Magnitude: 1 (new report field)
- Applied: C-20261106-1

### R-20261103-1 · 2026-11-03 · Müller, Fundamentals of Music Processing, through the FMP notebooks (sources pass 12)
- Summary: no copy of the book on disk, so the free FMP notebooks (the book's companion, text CC BY-NC-SA 4.0, libfmp code MIT) stood in. mw.py already covers C4 structure (Foote checkerboard novelty in `analyze --sections`), C5's key half (chroma template correlation) and C6 onsets and tempo (`pulse`, adaptive threshold since 0.1.6). Not covered: C5 chord recognition (chroma templates plus HMM smoothing; would let a check say whether a take follows the asked progression), C3 DTW alignment (take against a rendered MIDI sketch), C8 harmonic/percussive separation. None is a wrong statement in the skills, so no skill change; chord recognition is the one worth building if a cue ever needs its progression checked (librosa has the pieces, libfmp is MIT).
- Track: practice
- Sources: https://www.audiolabs-erlangen.de/resources/MIR/FMP/C0/C0.html (read 2026-11-03)
- Magnitude: 0 (candidates only)
- Applied: none

### R-20261102-6 · 2026-11-02 · r/SunoAI and r/udiomusic, top of the month (sources pass 6)
- Summary: forum anecdotes, low confidence. Suno v6 users report a muffled or "radio static" high band and mix drift in long rock tracks; one popular thread hands ChatGPT a spectral-subtraction recipe (quietest 12% of frames as the noise profile, about 7 dB at most, bass below 350 Hz left alone). ffmpeg afftdn does the same locally: tested on a synthetic tone plus 5 kHz+ pink noise (band -55.9 to -60.9 dB, tone unchanged), row added to mixing.md. Uploads of own recordings and public-domain carols flagged as copyrighted by Suno: noted in hosted.md. Udio: walled garden, downloads blocked, nothing for the skills.
- Track: practice
- Sources: https://www.reddit.com/r/SunoAI/top/.rss?t=month, https://www.reddit.com/r/udiomusic/top/.rss?t=month (read 2026-11-02), local ffmpeg run
- Magnitude: 0.1 (one new fix row)
- Applied: produce references/mixing.md, generate references/hosted.md

### R-20261102-1 · 2026-11-02 · Demucs, torchaudio and librosa today (sources pass 1)
- Summary: torchaudio is in maintenance since 2.9: load and save are TorchCodec wrappers. Demucs 4.1.0 on PyPI no longer imports torchaudio, so that change does not touch it, but the package leaves out numpy: a bare `uvx demucs` fails, `uvx --with numpy demucs` separates a 10 s clip in 3 s on CPU (torch 2.15, Python 3.14). librosa is still 0.11.0 (March 2025), nothing that touches mw.py. stems.md commands fixed.
- Track: tooling
- Sources: https://docs.pytorch.org/audio/stable/torchaudio.html, https://pypi.org/project/demucs-torchcodec, https://pypi.org/project/demucs-infer/, https://librosa.org/doc/latest/changelog.html, local run 2026-11-02
- Magnitude: 0.1 (one broken command)
- Applied: stems.md, generate models.md

### R-20261023-1 · 2026-10-23 · Mixing With Impact: matched loudness, relative balance, mono lows, dynamics survive normalisation
- Summary: Oltheten, *Mixing With Impact* (Routledge, 2018), read for the plugin: compare only at matched loudness (5.3); balance is relative and analysers hide timing (3.3, 4.4); masking rules (4.2); a low-mid excess and over-bright sources as the usual faults (4.4, 11.2); lows centred, correlation as the translation check (11.4); normalisation rewards dynamics and the loudness range should suit the destination (14.5); a hand-off to mastering with peaks well below 0 and no limiter (14.3). Turned into `mw.py mixcheck`, `compare`, `preview`, `monobass`, `master --peak` and the presets' `lra_hint`, with thresholds set on 78 real renders.
- Track: practice
- Sources: the book (2018 English edition), sections as cited; reading notes kept by the owner
- Magnitude: 0.3 (the produce skill now runs checks and fixes it used to describe)
- Applied: C-20261023-1

### R-20261017-2 · 2026-10-17 · mw.py master on a real take
- Summary: A -15.7 LUFS flute take mastered to -14 / -1 came out at -14.1 / -1.0, with loudnorm in dynamic mode (the take had 2.5 dB of true-peak headroom). mw.py reports the mode so the change is never silent.
- Track: testing
- Sources: local run 2026-10-17
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261017-1 · 2026-10-17 · Loudness and finishing, first pass
- Summary: Targets, formats, MP3 padding, mixing rules and scripted checks with tested ffmpeg recipes: ai-docs/research/03-music-fundamentals.md R-211 to R-215, R-225 to R-232.
- Track: subject
- Sources: https://support.spotify.com/us/artists/article/loudness-normalization/, https://tech.ebu.ch/publications/r128, https://backlothelp.netflix.com/hc/en-us/articles/360001794307
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261105-4 · 2026-11-05 · Round two, group 10: mastering

sageaudio.com/articles/how-to-limit-your-master and masteringthemix.com/blogs/learn/advanced-limiting-techniques disagree on true-peak detection and show no tests; no tested limiter comparison found. No change.

### R-20261107-1 · 2026-11-07 · Blind pairs: fade curve, roll-off before MP3, drop chorus
Owner's blind answers, set blind-pairs-nov7, sides from SystemRandom, keys checked against the audio. Fade-outs at 3 s and 15 s on two pieces: qsin 4 of 4 (chance about 1 in 81) against hsin plus a constant-dB fade at 3 s and a slow shoulder then log at 15 s. This settles the long-fade disagreement with Katz (S-shape) and Braddock (log then cosine) for this listener only, and those two shapes were approximated, not taken from the books. 128 kbps MP3 with two cascaded 14 kHz lowpass stages: rolled favoured slightly and clearly, both on side B; 2 of 2 is weak. Drop chorus by muting drums and bass stems for one chorus: the full mix hit slightly harder on both songs, so no advice was added; the mute was mild (about 1 dB overall, 2-3 dB under 200 Hz), so this is no general ruling on drops. Across both pages 8 of the 9 two-way picks other than 'no difference' went to side B, which a listener with no lean does about 4% of the time, so any result that sat on side B counts for less.

### R-20261114-1 · 2026-11-14 · Loy, Musimathics vols. 1-2
Psychoacoustics: partials inside one critical band read as roughness; equal-loudness contours explain thin quiet playback. Phase-vocoder stretches smear dense material, so stems stretch better than a full mix. Book rules, no check on our renders.

### R-20261215-7 · 2026-12-15 · Lead vocal apart from backing vocals, by subtraction
OpenSing (github.com/a-streetcoder/OpenSing, MIT, helper/make.py at commit 9ce1762), a karaoke maker: two RoFormer models through python-audio-separator, one taking out every voice (BS-RoFormer, SDR 12.98 per its file name) and one taking out only the lead and leaving backing vocals with the music (Mel-Band RoFormer karaoke, SDR 10.20 per its file name). Four tracks are derived by subtraction: backing = mix minus all voices, backing vocals = all voices minus lead, lead as separated, so they sum to the mix by construction. The separator's output normalisation is switched off (threshold 1.0) because a rescaled stem cannot be subtracted. One shared gain on all tracks avoids clipping and keeps the balance. Overlap 2 instead of the karaoke model's own 4, which the source says takes about twice as long. A duet check: each singer's lines must be at least 6 dB louder in the lead than in the backing vocals, else the karaoke model moved that singer out of the lead. Code read only, nothing run here, and the source publishes no quality numbers. `mw.py stemcheck` reads zero residual on such a set by construction; the separation error moves into the derived tracks instead (the lead model's misses into backing vocals, the all-voices model's misses into the backing), so judge those by ear or by bleed. Paragraph added to references/stems.md.

### R-20261222-1 · 2026-12-22 · UVR 6 has a command line, and most RoFormer weights declare no licence
Ultimate Vocal Remover 6.0.3 (github.com/Anjok07/ultimatevocalremovergui at d086c9d, 2026-12-18; code MIT, 6.0.0 on 2026-12-11), found through an awesome list of music generators (github.com/ishandutta2007/Awesome-AI-Music-Generators). Read: docs/COMMAND_LINE.md, and `uvr6/cli.py` for the options, the exit codes and `--defaults`; both agree. Not installed and not run, so no speed, quality or stemcheck number. Its Audio Tools (Matchering, Apollo, Audio to MIDI) are in the window only.
Licences: counted over `model_info` in `uvr6/data/download_checks_uvr6.json` (51 models): none declared 23, MIT 16, CC BY 4.0 4, CC BY-NC-SA 4.0 4, GPL-3.0 2, CC BY-NC 4.0 1, Apache 2.0 1. Checked against `cardData.license` at huggingface.co/api/models/<repo> for 11 of the source repositories: all agree. The 171 older models in UVR's catalogue carry no licence field, so the table does not cover them.
Applied: references/stems.md (one row, two sections).

# Research: musicwright-game

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The first research pass is in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Game music: seamless loops, intro plus loop, layers, Unity import and scheduling, FMOD and Wwise, disclosure. Tier `moderate`. Last refresh 2026-12-23; next due per `evergreen.json`.

## Current understanding

- A loop is whole bars (samples = bars x beats x 60 / bpm x rate), flows musically, has no fades or silence, and crossfades its tail into its head; the seam check scored a hard cut 80 and a crossfaded loop 0.9 (R-216, R-229).
- Unity: Streaming + Vorbis for music; no loop import setting; OGG loop tags ignored, a WAV's `smpl` loop used when Loop is on, so an intro and its loop fit in one file (R-20261223-1). Two clips and PlayScheduled time a join from a script (R-216 to R-218).
- Godot 4 and FMOD Studio read a WAV's loop points too, RPG Maker the OGG tags; WebAudio takes them as numbers (R-20261223-2, R-20261223-3).
- Adaptive music: horizontal re-sequencing, vertical layering, stingers, one intensity parameter (R-219); FMOD's Indie licence is free for small developers (R-20261223-3).
- Long-session games fight fatigue: 2-4 min loops with variation, room for SFX, silence between fights (R-220).
- Steam's Content Survey covers AI-made sound that ships with a game (R-094); check what others deliver (R-20261223-4).
- A tune the player performs keeps to a few notes; the answer and the song that follow do not (R-20270101-1).
- Music for a real chip is written as notes, not generated as sound (R-20261223-5).

## Open questions

- One file with an intro and loop points, played in a real build: Unity with each Load Type, Godot 4, FMOD Studio. So far read in manuals and source only.
- Wwise's own pages (403 to a fetch): licence, and whether a Music Segment reads a file's loop points.

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last refresh.

Subject:

- docs.unity.com (add `.md` to a page's address for its text) AudioClip, Web audio and PlayScheduled; issuetracker.unity.com audio loop
- FMOD's manual at https://d1s9dnlmdewoh1.cloudfront.net/2.04/studio/ (what fmod.com/docs loads), audiokinetic.com courses and blog; forum: discussions.unity.com (Audio)
- partner.steamgames.com content survey

Tooling:

- `path:SKILL.md "game music loops"` on GitHub code search, sorted by recently updated; `npx skills find "game music loops"` and skills.sh weekly installs
- `https://registry.modelcontextprotocol.io/v0/servers?search=game music loops`; fallback `"game music loops" mcp server site:glama.ai OR site:pulsemcp.com`
- `"game music loops" skill OR plugin OR "mcp server" 2026 site:github.com`; supersession sweep `"game music loops" skill deprecated OR archived 2026`

Practice:

- `"claude code" OR codex OR cursor "game music loops" "my workflow" 2026`; hn.algolia.com `search_by_date?query=game music loops`
- Reddit r/aimusic, r/WeAreTheMusicMakers, r/gamedev RSS (reading through RSS only)

Testing:

- `seamless loop detection OR loop point finder` (crosslooper, PyMusicLooper)
- mw.py seam on known-good and known-bad loops

Best sources: Unity manual and issue tracker, middleware docs and courses, Steam partner docs. Noisy: SEO 'best AI music generator' listicles and scraped directories.

## Findings log

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20270101-1 · 2027-01-01 · Practice: player-performed tunes that set off an effect and become a song
- Finding: in the best-known example the player has five notes (a minor sixth chord and its octave). Tunes are 5 to 8 notes long; six of the twelve are a three-note cell played twice. The five-note limit holds only for the part the player performs. The game then answers with a free phrase, and the song is either orchestrated at once or heard elsewhere as background music. Rising openings get falling answers and the reverse. Pieces that loop end on an open chord; pieces that mark an event stop on a major chord. One of them brings the tune back at half speed in the strings. Two song guides agree note for note on the twelve tunes, and one reports that a player's own tune is refused when it holds one of them, which is the clash sfxwright's `melody --check` looks for.
- Sources: https://danbruno.net/writing/ocarina/ ; https://zeldauniverse.net/features/the-brilliance-of-koji-kondos-sound-design-in-ocarina-of-time/ ; https://playocarina.com/songs/ocarina-of-time/ ; https://gamertagmythras.com/blog/zelda-ocarina-of-time/ocarina-of-time-songs-guide
- Not found: how the original times the hand-over from tune to orchestra, or how its effects are tuned. The timing in `carry` is ours.

### R-20261223-7 · 2026-12-23 · Tooling: nothing to adopt
- Finding: the MCP registry (music, soundtrack), new game-audio skills on GitHub and Hacker News since 2026-11-20: nothing that does more than this unit. Unity 6.6 and 6.7 add an AudioClip that a script can generate, seekable generators and scriptable effects; none concerns loop points. The models this search turned up are in musicwright-generate's pages already. Reddit's feeds answered 404, so forum practice there was not read.
- Track: tooling
- Sources: https://registry.modelcontextprotocol.io, GitHub search, hn.algolia.com
- Magnitude: 0
- Applied: none

### R-20261223-6 · 2026-12-23 · Testing: this skill's commands against known answers
- Finding: `loop`, `seam`, `master` and `edit` were run on tones and noise with known levels, lengths and seams. Wrong before, right now: `seam` read the left channel only and called a gap at the join clean; `--ogg` was encoded from the dithered 16-bit file; `loop --bars` with `--end` ignored the end; `master` could re-level a loop that needed only a gain; `master` and `edit` kept an OGG's loop tags although the rate or the length had changed (a 44.1 kHz loop came out at 48 kHz with its old LOOPSTART and LOOPLENGTH); without libvorbis `--ogg` came out up to 63 samples too long, with ffmpeg 9.1 a tagged OGG up to 841, and `seam` misread an OGG under a second (musicwright-produce:R-20261223-2); `loop` without `--bars` or `--end` refused 6 of 12 takes of odd lengths, and any window 6 of 8 M4A takes (musicwright-produce:R-20261223-3). New `loop --intro-from`: 240 cuts at 60 tempos, every loop exact to the sample, and the first pass equal to the take up to the crossfade.
- Tools for a finished track: PyMusicLooper 3.7.0 and 3.8.0 (2026-11, MIT) write the `smpl` chunk and ship as standalone builds. Not tried.
- Track: testing
- Sources: local runs on 2026-12-23; https://github.com/arkrow/PyMusicLooper
- Magnitude: 0.3
- Applied: C-20261223-1, musicwright:C-20261223-1

### R-20261223-5 · 2026-12-23 · Chiptune: notes beat generated sound; a route to a C64 file; piropipo 0.6.0
- Finding: a study of NES music trained one audio model and two that write notes (MIDI and the chip's code). The note models won, and both codecs it tried (EnCodec, DAC) reproduced NES music worse than other music. One maker's route from a MIDI file to a real `.sid` goes through ChiptuneSAK (MIT) and GoatTracker 2.77. piropipo 0.6.0 (2026-12-23, Apache-2.0) adds an SNES card, `piro sketch` and ready-made binaries. Read, not tried.
- Track: practice, tooling
- Sources: https://arxiv.org/abs/2611.38394, https://retrogamecoders.com/making-sid-music/, https://github.com/miyo-hime/piropipo
- Magnitude: 0.15
- Applied: C-20261223-2

### R-20261223-4 · 2026-12-23 · Practice: undisclosed generated music found by its metadata; commissioning notes
- Finding: an update of *The Binding of Isaac: Repentance+* (November 2026) shipped 14 music files; players found a music generator's metadata in some, and no AI disclosure. The game's creator wrote that they had not known; a day later the publisher said the files had been removed. Rule taken: check delivered music and ask its maker. Steam's content survey, read the same day, still asks what the unit says it asks.
- Also read: a developer's account of commissioning a score: a rough sketch tried in the game first, three to four variants of one piece, a short list of references with what they liked in each. Agrees with "Implementation check"; nothing to add.
- Track: practice
- Sources: https://80.lv/articles/nicalis-removed-ai-music-from-the-binding-of-isaac-repentance-after-users-noticed-it, https://partner.steamgames.com/doc/gettingstarted/contentsurvey, https://landenlove.com/how-i-commissioned-music-for-my-indie-game/
- Magnitude: 0.15
- Applied: C-20261223-2

### R-20261223-3 · 2026-12-23 · FMOD Studio's manual, read at last; Wwise not
- Finding: fmod.com builds its pages in the browser, but the manual's pages load from a plain address, which a fetch can read. The terms in adaptive.md hold. New: only transition and magnet regions can be quantised, 120 bpm in 4/4 without a tempo marker; the offset modes None, Relative and Inverted are measured in bars; a single instrument set to loop uses the loop points embedded in its asset. FMOD Studio 2.04.00 came on 2026-09-30, 2.04.01 on 2026-12-10. The licence page's own data: a free Indie licence for a developer with under USD 200,000 revenue a year and a development budget under USD 600,000, otherwise USD 2,000 a game on Indie, 6,000 on Basic (up to USD 1.8 million) and 18,000 on Premium; the FMOD logo is required.
- Not read: Wwise. Every audiokinetic.com page answered 403.
- Track: subject
- Sources: https://d1s9dnlmdewoh1.cloudfront.net/2.04/studio/authoring-events.html, .../managing-assets.html, .../instrument-reference.html, .../glossary.html, .../welcome-to-fmod-studio-revision-history.html (the address fmod.com's own script loads), https://www.fmod.com/licensing
- Magnitude: 0.15
- Applied: C-20261223-2

### R-20261223-2 · 2026-12-23 · Godot 4 and loop points, from its source
- Finding: the WAV importer's Loop Mode is "Detect From WAV" by default and reads the `smpl` chunk (4.3 and 4.8). It takes the chunk's end, the last sample played, for one past it, so a pass is one sample short, which nobody hears. `AudioStreamOggVorbis` has `loop` and `loop_offset` (a start in seconds) and no end of its own; with `bpm` and `beat_count` set it goes back after that many beats (4.3 to 4.6 and master). Since 4.5 it keeps an OGG's tags in `tags` and uses none of them for looping. Answers the open question.
- Track: subject
- Sources: github.com/godotengine/godot, editor/import/resource_importer_wav.cpp and scene/resources/audio_stream_wav.cpp (4.3-stable), scene/resources/audio/audio_stream_wav.cpp (4.8-stable), modules/vorbis/audio_stream_ogg_vorbis.cpp (4.3 to 4.6 and master)
- Magnitude: 0.3
- Applied: C-20261223-1

### R-20261223-1 · 2026-12-23 · Unity does read a WAV's loop points
- Finding: this unit said that Unity cannot play an intro once and then loop from file metadata. It can: with Loop on it uses the first loop in a WAV's `smpl` chunk. Unity's Web audio page tells the reader to edit that chunk "so the loop starts after the added silence" (same text for 6000.0, 6000.7 and 7000.0). Issue UUM-82723 reports as a bug that a Web build went back to the beginning "instead of the defined loop point", unlike the Editor (seen on 2021.3.44f1, not on 2022.3.48f1 or 6000.0.21f1). UUM-12530: "Loop information embedded in the smpl chunk of WAVE files is now properly handled in WebGL player builds" (2021.3.32f1, 2022.3.14f1, 2023.1.17f1). Two MIT editor tools exist only to write these points; the README of one calls "music with an intro that should be skipped after a loop" its common use. The old claim misread that README: "audio will still be played back from the start" describes the first pass.
- Web builds: the building machine's AAC encoder may change the first 1,024 samples; UUM-130883 was closed by documenting the workaround (2022.3.73f1, 6000.0.69f1, 6000.3.11f1). In the forum thread padding plus `smpl` worked for one user (2026-01-18), one still heard a gap with an ordinary looped WAV and OGG on 6.2 (2025-11-09), and on 6000.3.9 the points worked with `Decompress On Load` but not with `Compressed In Memory` (2026-03-15).
- Also new in the 6.7 pages: Preload Audio Data has no effect with Streaming, and a Web build can change a mixer group's volume and nothing else of the mixer. The AudioClip page still says nothing about loop points.
- Not done: playing such a file in Unity.
- Track: subject
- Sources: https://docs.unity.com/en-us/engine/6000.7/manual/platform-specific/webgl/develop/audio, https://docs.unity.com/en-us/engine/6000.7/manual/audio/reference/class-audio-clip, https://issuetracker.unity.com/issues/17915/audio-track-with-a-loop-point-defined-plays-from-the-start-when-looping, https://issuetracker.unity.com/issues/1279/a-looping-audio-sounds-different-on-webgl-than-in-the-editornative-desktop-player, https://issuetracker.unity3d.com/issues/audio-loop-stutters-when-played-in-webgl-player, https://discussions.unity.com/t/seamless-audio-looping-in-webgl/1497212, https://github.com/SkaillZ/tidalwav, https://github.com/kraihd/UniWaveLoop
- Magnitude: 0.6 (a core claim was wrong)
- Applied: C-20261223-1, L-002

### R-20261120-1 · 2026-11-20 · Quiet check

- Summary: Unity PlayScheduled docs (6000.x and 7000.0) unchanged: schedule 100-200 ms ahead, two alternating AudioSources, SetScheduledEndTime for joins. Forum still reports MP3 padding and occasional OGG hiccups, matching current understanding. Tooling: nothing new. Testing: nothing new.
- Track: subject, tooling, testing
- Sources: docs.unity.com/en-us/engine/7000.0/script-reference/unityengine/audiosource/playscheduled; discussions.unity.com/t/need-help-getting-audio-to-loop-seamlessly-a-certain-amount-of-times/1719532
- Magnitude: 0.05
- applied: none

### R-20261118-1 · 2026-11-18 · Practice: live code sequencer driven by game state
- Finding: a small web game plays its whole score from code: melody and chords as scale degrees mapped through the current scale, a look-ahead scheduler, tempo as base plus a share of progress, layers entering at progress thresholds, a minor-to-parallel-major switch gated to bar lines with a harp run, and pickup chimes drawn from a pentatonic of the current mode. Read from source; the repository has no licence, so ideas only, no code copied.
- Track: practice
- Sources: robinduckett/boo-mas (src/audio.js), read 2026-11-18
- Magnitude: 1
- Applied: C-20261118-1

### R-20261113-1 · 2026-11-13 · Game audio strategy: layers, transitions
- Finding: vertical layers change density only; tempo, key or urgency changes call for horizontal switching. Stems are ordered sparse to dense with an all-on clarity check. Intro stingers stay open, outros resolve, switches land on the next bar. Also noted, not built: playtests often find too much music, so plan silence in the cue list; balance a mix before any bus compression. A stem RMS-order check in mw.py was left out (would not fit cleanly). Book rules, unverified by our tools.
- Track: practice
- Sources: Zdanowicz and Bambrick, *The Game Audio Strategy Guide* (2020), ch. 8-9
- Magnitude: 1
- Applied: C-20261113-1

### R-20261106-3 · 2026-11-06 · Stinger timing: at once by default
- Finding: stingers usually play at once because waiting can make the signal late; unsynchronized ones stay neutral (pentatonic or unpitched) since the chord underneath is unknown. Synchronized ones mostly belong to music games and need an engine that knows the beat. One book's view, not a test.
- Track: practice
- Sources: Sweet, *Writing Interactive Music for Video Games* (2014), pp. 240-242
- Magnitude: 2 (reverses a default)
- Applied: C-20261106-2

### R-20261106-1 · 2026-11-06 · Phillips and Sweet
- Summary: *A Composer's Guide to Game Music* and *Writing Interactive Music for Video Games*, both 2014, read for the game skill; numbers are one author's. New: technique chooser, transitions, stinger kinds, layer design and fades, loop types, genre conventions, an implementation check. Local test of the intro join on two real takes at two starts: cutting at S jumped 0.17-0.58 against a typical sample step near 0.01 and missed the take by about 2 dB of error over the first 50 ms; cutting at S+L jumped 0.006-0.024 with error about -29 dB. Listening not done.
- Track: practice
- Sources: Phillips, *A Composer's Guide to Game Music* (2014); Sweet, *Writing Interactive Music for Video Games* (2014)
- Magnitude: 2 (bug fix and a new reference)
- Applied: C-20261106-1

### R-20261105-4 · 2026-11-05 · Round two, group 10: adaptive music

abratabia.com/web-game-audio/dynamic-game-music.php, opinion only: state-change delay into adaptive.md. ModDB and Construct tutorials returned 403, not read. Music Theory 21c game chapter: covered.

### R-20261029-1 · 2026-10-29 · Practice: code-synthesised loop, gapless AAC on the web
- Track: practice
- A web puzzle dev had Claude Code synthesise a 21 s loop in Node (four chords at 92 BPM, each instrument a function of time), mixing into a circular buffer so tails wrap to the start (no click), rendering three candidates in about 1.5 s, checking clipping and equal loudness by numbers, and checking that Chrome decodes the AAC to exactly the rendered sample count, which kept the WebAudio loop gapless. A person chose the winner by ear. Single maker report, not tested here.
- Sources: https://www.reddit.com/r/aigamedev/comments/1xic6d6/i_had_claude_code_synthesise_my_web_games_music/
- Applied: references/loops.md (Web paragraph)

### R-20261017-2 · 2026-10-17 · mw.py loop on a real take
- Summary: An 8-bar loop at 66 bpm cut from a flute take came out at exactly 29.0909 s with seam ratio 0.04 and level jump -1.7 dB (clean); OGG carried LOOPSTART=0, LOOPLENGTH=1396364.
- Track: testing
- Sources: local run 2026-10-17
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261017-1 · 2026-10-17 · Game music, first pass
- Summary: Loops, Unity import, adaptive techniques, conventions and lengths: ai-docs/research/03-music-fundamentals.md R-216 to R-220; Steam disclosure from research 01 R-094.
- Track: subject
- Sources: https://docs.unity3d.com/Manual/class-AudioClip.html, https://docs.unity3d.com/ScriptReference/AudioSource.PlayScheduled.html, https://partner.steamgames.com/doc/gettingstarted/contentsurvey
- Magnitude: n/a (initial)
- Applied: C-20261017-1

# Research: musicwright-score

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The first research pass is in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Scoring to picture: spotting, hit maths, movements, ducking, temp tracks. Tier `moderate`. Last refresh 2026-12-23; next due per `evergreen.json`.

## Current understanding

- Spot first: cue list with starts, ends, hits and what music must not do (R-221).
- Hits land when bpm = 60 x beats / seconds; aim within 2 frames on sharp events, miss late (R-20261106-4, replacing one frame, R-222).
- One caption holds one colour: render movements, 12 to 15 s longer than their slots, and join on hit points; per-shot music re-attacks at cuts, so a sequence stays continuous, with deliberate gaps from the cue list (R-20261106-4, L-score-tail-pad).
- Ducking has no standard: 6-12 dB, attack 30-80 ms, release 250-700 ms as a start (R-223).
- Temp tracks are analysed into descriptors, never uploaded as references unless owned (R-224).
- Services that score a video give a first draft; none takes hit times (R-20261223-1).

## Open questions

- Answered 2026-11-03: the loudness-curve fit is `mw.py curve` (C-20261103-1). Not yet judged on real cues: whether 2 LU and 4 LU are the right lines.
- Is a draft from a video-to-music service good enough to cut against? None was tried (R-20261223-1).

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last refresh.

Subject:

- `film scoring AI music workflow 2026`; ComfyUI video-to-music nodes
- Netflix (studiopartner.netflix.net, builds its pages in the browser) and broadcast delivery specs for music and dialogue

Tooling:

- `path:SKILL.md "film scoring AI"` on GitHub code search, sorted by recently updated; `npx skills find "film scoring AI"` and skills.sh weekly installs
- `https://registry.modelcontextprotocol.io/v0/servers?search=film scoring AI`; fallback `"film scoring AI" mcp server site:glama.ai OR site:pulsemcp.com`
- `"film scoring AI" skill OR plugin OR "mcp server" 2026 site:github.com`; supersession sweep `"film scoring AI" skill deprecated OR archived 2026`

Practice:

- `"claude code" OR codex OR cursor "film scoring AI" "my workflow" 2026`; hn.algolia.com `search_by_date?query=film scoring AI`
- Reddit r/aimusic, r/WeAreTheMusicMakers, r/gamedev RSS (reading through RSS only)

Testing:

- `music to picture sync evaluation` 2026
- mw.py join and duck tests

Best sources: practitioner scoring texts, delivery specs, tool docs. Noisy: SEO 'best AI music generator' listicles and scraped directories.

## Findings log

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20270102-1 · 2027-01-02 · Dipping the music's speech band: worth 2 to 4 dB, if the dip is wide enough
- Finding: two books say to dip the music (1.5 to 2 kHz, or 1.7 to 3 kHz) before touching the voice. Tried on 160 lines of read speech (LibriSpeech, 25 readers) over 153 generated and released tracks, the music 9 dB louder than the voice, each version brought back to the same music loudness (BS.1770 weighting). Words missed by Whisper small.en: untouched 33.9 %; music down 2, 4, 6 dB: 24.6, 18.7, 13.1 %; a 9 dB dip 1.5 octaves wide at 500 Hz 30.8 %, 1 kHz 27.5 %, 1.7 kHz 24.1 %, 2.4 kHz 23.2 %, 3.5 kHz 25.4 %; at 1.7 kHz 6 dB deep 27.6 %, 15 dB deep 19.1 %; half an octave wide 28.8 %, three octaves wide 21.9 %. The dip alone makes the music about 1 dB quieter at 9 dB and 2 dB at 15 dB.
- The command itself, on 120 new pairs, the music 14 dB over the voice before the duck: words missed 20.2 % with the default duck, 13.0 % with `--carve 9` and 9.4 % with `--carve 15`, while the music lost 0.6 and 0.9 dB. Turning the ducked music down 2 and 4 dB gave 14.2 and 11.6 %; `--ratio 8` 17.1 % for 0.8 dB.
- Checked on other speech and another listener (120 lines of FLEURS read by many people, over released tracks 14 dB louder than the voice, Whisper base): words missed 53.5 % after the plain duck, 40.9 % with `--carve 9`, 34.9 % with `--carve 15`, 43.4 and 36.9 % with the music 2 and 4 dB down; 10.2 % without music. With generated music only 6 dB louder, 120 lines: 23.9, 19.0, 17.4, 19.6 and 18.0 %, 10.5 % without. Over a spoken line the dip reaches about 6 of 9 dB. Steady noise in the key keeps part of it in the pauses: 1 dB at -50 dBFS, 3 at -45, 5 at -40 (synthetic pink noise).
- Limits: a recogniser, not people; read English, one voice at a time; nobody has listened to how the dipped music sounds.
- Track: subject, testing
- Sources: Jay Rose, *Producing Great Sound for Film and Video*, 4th ed. (2014), ch. 16 and 17; Zdanowicz and Bambrick, *The Game Audio Strategy Guide* (2020), ch. 8; https://www.openslr.org/31/
- Magnitude: 1
- Applied: C-20270102-1

### R-20261223-3 · 2026-12-23 · Practice and delivery: nothing new
- Finding: the MCP registry (score, soundtrack), new skills on GitHub and Hacker News since 2026-11-20: nothing beyond this unit. Netflix has moved its sound specification to a site that builds its pages in the browser and could not be read, so no delivery number was checked again. Reddit's feeds answered 404.
- Track: practice, tooling
- Sources: https://registry.modelcontextprotocol.io, GitHub search, hn.algolia.com
- Magnitude: 0
- Applied: none

### R-20261223-2 · 2026-12-23 · Testing: join, duck, master and curve against known answers
- Finding: run on tones with known levels and lengths. Wrong before, right now: `join` accepted a part shorter than its slot plus the crossfade, so every later hit came early; `--xfade 0` was replaced by ffmpeg's 0.9 s; the reply called the start of a crossfade its centre. `duck` wrote a .webm or .m4v without its picture and did not say so, and lost up to 1.1 s of the music's end under a longer voice (musicwright-produce:R-20261223-3). `master` used loudnorm's first pass, which counts the last 3 s twice and lands about 0.6 LU off on a short cue that ends loud, and it squeezed a cue with a wide range when a plain gain would have done. `curve` moved shape points that lie past the end of the take. Measured at a hit: with `--xfade 2` the new part is 7 dB under the old one after 0.5 s, level after 1 s and alone after 2; with 0.05 it is alone after 0.05 s.
- Dynamic mode measured on a cue in four steps (-40, -33, -26, -19 LUFS): it came out at -41.1, -30.2, -21.0 and -19.3.
- Track: testing
- Sources: local runs on 2026-12-23; FFmpeg's af_loudnorm.c
- Magnitude: 0.4
- Applied: C-20261223-1, C-20261223-2, musicwright:C-20261223-1

### R-20261223-1 · 2026-12-23 · Video-to-music: usable for a first draft, not for hits
- Finding: hosted, two routes: Sonilo's node in ComfyUI (video up to 6 minutes, prompt optional and better left empty, seed ignored, USD 0.01287 a second in the node's price badge) and ElevenLabs' `POST /v1/music/video-to-music` (10 videos, 600 s and 200 MB together, description up to 4,100 characters, 10 tags, music and effects as separate tracks if asked, the video's own sound as a reference if asked). scorecut (MIT, 2026-12-16) calls the second one per chapter and ducks the result. Open: VIBE (2026-08-31, Apache-2.0, 3.51 GB; 8 frames from the first 10 s) and Meric (ECCV 2026; about 30 GB, parts CC BY-NC 4.0 and Stability's community licence). No route takes a cue list or a hit time. Answers the open question; nothing was tried, since a service costs money and a model needs the graphics card.
- Papers since the last check: dialogue-aware scoring with a public-domain film set (2608.11576); game video (2609.31810: soundtracks loop per level rather than follow events); training methods for the same task (2610.15575, 2612.16135). None ships something the skill could use.
- Track: subject, tooling
- Sources: https://docs.comfy.org/built-in-nodes/SoniloVideoToMusic.md, github.com/Comfy-Org/ComfyUI comfy_api_nodes/nodes_sonilo.py, https://elevenlabs.io/docs/api-reference/music/video-to-music, https://github.com/KacperC948/scorecut, https://huggingface.co/aryanvibhosale/vibe, https://huggingface.co/Audiofool/meric, arXiv by number
- Magnitude: 0.2
- Applied: C-20261223-1

### R-20261215-8 · 2026-12-15 · Timed lyrics by forced alignment of the known words (not built)
OpenSing (github.com/a-streetcoder/OpenSing, MIT, helper/make.py at commit 9ce1762) times every sung word without ASR: CTC forced alignment of the lyric letters with torchaudio's MMS_FA pipeline on the separated lead (20 ms frames, 20 s pieces with 2 s of context each side). A wildcard token before, between and after lines soaks up intros, solos and ad-libs. Line times from LRCLIB (a public lyrics API, no key; an entry counts as the same recording when its length is within 2 s) guide it: the offset is the median of the largest group of line-start differences that agree within 1 s, and the share of agreeing lines decides trust (0.6 or more: re-align each line inside its LRCLIB window; under 0.9 on the lead, retry on the full mix for lines the group sings). Word ends run on through held notes while the lead stays above 12 % of its 95th-percentile frame loudness; word starts stay at least 80 ms apart; bracketed words are backing vocals, timed apart so they can overlap the lead; a mean alignment score under 0.5 marks the song for a human check. MMS_FA weights are CC-BY-NC 4.0 (torchaudio docs, read 2026-12-15): fine for a personal lyric video, not for a commercial one without another aligner. Code read only, no accuracy numbers in the source. Against R-20261110-1 (whisper on the mix, lines about 0.9 s early): forced alignment needs the lyrics, which a generated take always has, and cannot mishear words. When a project asks for timed lyrics, measure both on the same songs as per-line start error against hand-marked onsets before building either.

### R-20261204-1 · 2026-12-04 · Whole-frame beat grid for frame-placed cues
- Finding: a stretch of about 1% that makes a beat a whole number of frames puts every cue exactly on a frame; measured at 130 bpm and 60 fps, nearest-frame rounding over 38 bars jitters at most 0.462 frames (mean 0.248), no drift when cues come from the bar index.
- Track: practice
- Sources: technique harvest of Leonxlnx/tastecode-v0.5-launch-film (MIT, method only, its timeline runs 128.57 bpm at 60 fps, 28 frames a beat)
- Magnitude: 1
- Applied: C-20261204-1

### R-20261120-1 · 2026-11-20 · Refresh: video-to-music research, nothing usable locally

- Summary: subject: NarraScore (Feb 2026, global mood anchor + local emotion tracking) and JenBridge (Jun 2026, per-segment scoring joined across scene transitions) are papers, not local tools; JenBridge's segment-then-join design matches the skill's render-movements-and-join advice. Tooling, practice, testing: nothing new.
- Track: subject
- Sources: arxiv.org/html/2602.09070; arxiv.org/html/2606.01703
- Magnitude: 0.1
- applied: none

### R-20261113-1 · 2026-11-13 · Ducking: critical vs background dialogue
- Finding: duck music only under lines the player must hear; a narrow music cut around 1.7-3 kHz can clear speech. Book rule, unverified by our tools.
- Track: practice
- Sources: Zdanowicz and Bambrick, *The Game Audio Strategy Guide* (2020), ch. 8
- Magnitude: 1
- Applied: C-20261113-1

### R-20261110-1 · 2026-11-10 · Lyric timing measured: words from the mix, starts from the stem
Install test on one 90 s ACE-Step 1.5 song (16 lines): faster-whisper large-v3 (int8_float16, word timestamps, via uvx) timed all 16 lines on the full mix with a lower word error than on the Demucs htdemucs vocal stem (11.2% vs 13.5%; 86/89 words matched on both; line starts agree to 0.03 s). On both, line starts run about 0.9 s early (whisper places them in the gap before the line). Recipe: words and alignment from the full mix; the Demucs vocal stem only to snap each line start forward to the next vocal onset, since the stem goes silent between lines and the mix does not. One song, error read from a spectrogram sheet and an onset check, not hand-marked; a dense mix may still need the stem for words.

### R-20261109-2 · 2026-11-09 · Timed lyrics from a vocal stem (not built)
Plenio Music Production System (github.com/jplenio/Plenio-Music-Production-System, Apache-2.0), export node: lyric subtitles timed by ASR on a separated vocal stem (full mix as fallback, weak segments dropped), aligned to the known lyrics. For lyric videos and karaoke (LRC or SRT): Demucs two-stem vocals, then faster-whisper with word timestamps, aligned to the lyrics the take was made from. Code read only, not measured; build when a project asks, after a test of per-line start error on stem versus mix. Adapt with credit, do not vendor.

### R-20261109-1 · 2026-11-09 · Hill, Scoring the Screen; Bordwell, Film Art (rhythm)
Andy Hill, *Scoring the Screen* (Hal Leonard, 2017), ch. 3, 11, 13, 14: a cue should say what picture and dialogue do not (p. 303, 311); scoring depends on what the audience knows (p. 47); throughline as tension over time (p. 316-317); one palette for the film, taken from its sound world (p. 312); integrated hits over added stingers (p. 376, 343); temp knock-offs (p. 304-305). Bordwell and Thompson, *Film Art*, p. 282: cuts can land on phrases, picture and music tempos need not match. A critic's and a textbook's positions, no measurements; the reader's numeric thresholds were not adopted.

### R-20261107-1 · 2026-11-07 · Blind test: texture words for music under speech
One listener, blind, seeds 6301 and 6302, beds levelled to -24 LUFS under the same voice. Plain caption clearly less in the way on 6301, words slightly on 6302. Not reliable, so removed. Across both pages 8 of the 9 two-way picks other than 'no difference' went to side B, which a listener with no lean does about 4% of the time, so any result that sat on side B counts for less.

### R-20261106-4 · 2026-11-06 · Karlin and Wright read
- Summary: Karlin and Wright, *On the Track* 2nd ed.: experts see a two-frame error, one frame is very hard to see, errors show only on sharp events, and late beats early (ch. 8); start at a shift of emphasis and exit at the next, with tail or hard out (ch. 4); gaps are structure (ch. 4, 10); play through, phrase or hit (ch. 10); texture under speech, voice-over strictest (ch. 10); too low is also a failure (ch. 19); what the director likes in a temp (ch. 3). The authors' general rule, no study cited, 20 years old, orchestral sessions; untested on AI output. Replaces the one-frame tolerance and the sound-or-cut entry rule.
- Track: practice
- Sources: the book, by chapter
- Magnitude: 2 (changes what the skill decides)
- Applied: SKILL.md Steps 1, 2, 4; references/spotting.md

### R-20261105-4 · 2026-11-05 · Round two, group 10: spotting

artofcomposing.com/how-to-spot-a-film and web.pdx.edu/~jnewton/assignments/60nt_no_one_trains/index.html, through a fetch tool's extraction: tempo search for hits, into spotting.md. Music Theory 21c film chapter: covered.

### R-20261017-1 · 2026-10-17 · Scoring, first pass
- Summary: Spotting, hit maths, ducking rules of thumb, temp tracks: ai-docs/research/03-music-fundamentals.md R-221 to R-224. Lessons from earlier film work: a continuous score beats per-section music; movements with their own captions carry a mood arc that one caption cannot.
- Track: subject
- Sources: https://tryuncle.com/learn/davinci-resolve/how-to-duck-background-music-under-dialogue-in-davinci-resolve, https://backlothelp.netflix.com/hc/en-us/articles/360001794307
- Magnitude: n/a (initial)
- Applied: C-20261017-1

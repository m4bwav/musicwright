# Research: musicwright-compose

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The first research pass is in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Music theory for prompting and judging, caption vocabulary, notes-first routes (MIDI, ABC, MusicXML, code music, DAW MCP servers). Tier `moderate`. Last refresh 2026-12-21; next due per `evergreen.json`.

## Current understanding

- Theory used for prompting and judging is stable: modes and moods, pentatonic and world scales, progressions by mood, tempo ranges, forms, motif development and ranges (R-201 to R-208, research 03).
- Models respond better to mood words plus a mode name than to the mode alone; tempo and key belong in fields, not captions (ACE-Step tutorial).
- No living artists in prompts: Suno strips names, Spotify removes voice imitation, ACE-Step warns about stylistic similarity (R-210).
- Notes-first routes need no model: write MIDI or ABC, then render and look. DAW MCP servers (Producer Pal, TwelveTake REAPER, mcp-score) handle session chores well and taste badly; always read back after a write (R-139 to R-144).
- Motif continuity across separate AI renders is weak; cover or repaint from one render is the workaround (R-207).

## Open questions

- Whether any model reliably follows a written melody (YuE2's ABC layer is the best candidate).
- How MuScriptor compares with `mw.py transcribe` on the same recording (its weights are non-commercial).

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last refresh.

Subject:

- ACE-Step Tutorial (caption dimensions, tags); Open Music Theory; Hooktheory TheoryTab
- FluidSynth (security fixes first), MuseScore, LilyPond, music21, librosa, basic-pitch, mido release notes

Tooling:

- `https://registry.modelcontextprotocol.io/v0/servers?search=` with one word at a time (midi, musicxml, abc, ableton, reaper, musescore, strudel): the registry matches names, so a phrase returns nothing
- skills.sh search for midi, sheet music, music theory, ableton
- `gh api repos/OWNER/REPO` for each server in symbolic.md: licence, last push, archived (licences change)

Practice:

- hn.algolia.com `search_by_date?query=` for midi agent, sheet music llm, strudel
- Forums: musescore.org/en/forum, github.com/FluidSynth/fluidsynth/discussions, github.com/CoderLine/alphaTab/discussions
- Reddit r/aimusic, r/WeAreTheMusicMakers, r/gamedev RSS (reading through RSS only)

Testing:

- `ABC OR MusicXML OR MIDI validation parse render agent` 2026
- oaustegard listening-to-music skill updates

Best sources: theory texts and pedagogy sites, library docs, the MCP server repos. Noisy: SEO 'best AI music generator' listicles and scraped directories.

## Findings log

### R-20261221-1 · 2026-12-21 · FluidSynth 2.6.3 and 2.6.4 fix memory bugs in crafted MIDI and SoundFont files
- Summary: 2.6.3 (2026-11-22) fixes CVE-2026-111123 and a heap overflow while rendering crafted MIDI files. 2.6.4 (2026-12-13) fixes over-reads in SF2, SF3 and DLS loading and a denial of service in the MIDI parser. notation.md named 2.6.1, so its sentence now gives 2.6.4 as the floor for files from elsewhere. Render flags unchanged in both release notes.
- Track: subject
- Sources: https://github.com/FluidSynth/fluidsynth/releases/tag/v2.6.3, https://github.com/FluidSynth/fluidsynth/releases/tag/v2.6.4
- Magnitude: 0.35
- Applied: C-20261221-1

### R-20261221-2 · 2026-12-21 · Producer Pal is MIT now; MuScriptor's licence is stated and non-commercial
- Summary: Producer Pal changed from GPL-3.0 to MIT on 2026-10-05 (commit 8c4fa810; the name stays a trademark); v2.6.1 is of 2026-12-05. MuScriptor (Kyutai and Mirelo, arXiv 2607.08168) turns a full mix into multi-instrument MIDI: code MIT, weights CC BY-NC 4.0 behind a Hugging Face licence click, `uvx muscriptor transcribe`. Its README calls it the most accurate open-source transcription model; not tried here. symbolic.md had its weights licence as unstated.
- Track: tooling
- Sources: https://github.com/adamjmurray/producer-pal/blob/main/LICENSE, https://github.com/muscriptor/muscriptor, https://huggingface.co/MuScriptor/muscriptor-large
- Magnitude: 0.35
- Applied: C-20261221-1

### R-20261221-3 · 2026-12-21 · Strudel's stance on AI, read at the source
- Summary: the Codeberg repository's POLICY.md declines contributions with LLM-generated content, deletes LLM-written issue and forum text, and treats personal use of an LLM as the user's own business if the output stays out of contributions. Answers the open question; generating a pattern for the user is unaffected.
- Track: practice
- Sources: https://codeberg.org/uzu/strudel/src/branch/main/POLICY.md
- Magnitude: 0.2
- Applied: C-20261221-1

### R-20261221-4 · 2026-12-21 · Quiet: libraries, note-writing models, validation
- Summary: librosa 1.1.0 (2026-12-14) needs Python 3.13; the documented `uv run --python 3.12 --with librosa` line can still resolve to 1.0.1 (Python 3.12), and `mw.py` does not pass the `win_length` argument that 1.0 removed from `pyin`. MuseScore 4.7.8, music21 10.5.2, miditok 3.1.1 and alphaTab 1.9.0 change nothing here; basic-pitch is still 0.4.0. No model that follows a written melody was found, no new paper on agents writing symbolic music, and Hacker News had no thread on it. New MIDI and Ableton servers in the MCP registry are unproven and not listed.
- Track: testing
- Sources: https://librosa.org/doc/latest/changelog.html, https://pypi.org/project/librosa/1.0.1/, https://github.com/musescore/MuseScore/releases/tag/v4.7.8, https://pypi.org/project/basic-pitch/, https://registry.modelcontextprotocol.io/v0/servers?search=midi
- Magnitude: 0
- Applied: none

### R-20261120-2 · 2026-11-20 · Refresh: Strudel as a notes-first route

- Summary: tooling: DJ Claude (Claude Code plugin + MCP server) exposes Strudel language resources so an agent composes as live code; another notes-first route beside MIDI/ABC, same read-back rule applies. MuseScore and Melrose MCP servers still listed on directories, unverified. Subject, practice, testing: nothing new.
- Track: tooling
- Sources: mcpmarket.com/tools/skills/dj-claude-music-context; glama.ai/mcp/servers/@ghchen99/mcp-musescore
- Magnitude: 0.15
- applied: none (note only)

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20261106-8 · 2026-11-06 · Lerch on polyphonic transcription
- Summary: One evaluation scored 0.5-0.7 on one dataset and 0.2-0.5 on another; he judges it not reliable enough for general transcription (7.3.5.3).
- Track: subject
- Sources: Lerch, *An Introduction to Audio Content Analysis*, 2nd ed. (2023)
- Magnitude: minor
- Applied: C-20261106-4

### R-20261106-5 · 2026-11-06 · Pattison read; Senior on focal elements
- Summary: Pattison, *Writing Better Lyrics* 2nd ed.: stresses, not syllables, set a line's bars (ch. 14, 16, 18); five levers of stable and unstable sections (ch. 18-21); the rhyme scale, perfect, family, additive and subtractive, assonance, consonance, checked on the book's own figure (ch. 4, 18); verse, chorus and bridge jobs (ch. 6, 7, 9, 20, 22, 23). One teacher's analysis, nothing measured, nothing on AI vocals. Whether models follow lyric form is owed a test. Senior ch. 7 says about three points of interest against the plugin's unsourced 3-5; both unmeasured, so the number stands and the disagreement is noted.
- Track: subject
- Sources: the two books, by chapter
- Magnitude: 1
- Applied: references/vocabulary.md, references/theory.md, SKILL.md step 4

### R-20261103-6 · 2026-11-03 · Coursera music-production syllabi; Kaggle Learn (sources pass 17)
- Summary: Berklee's Music Production Capstone (mixing philosophies, techniques, mixing and mastering checklists) and Malachi's Mixing and Completing Your Music Production (critical listening, loudness standards, metadata) are covered by produce mixing.md, mastering presets and ffmpeg.md tagging. Kaggle Learn has no audio course; the Hugging Face Audio Course is speech and classification, outside scope. No skill change; group 6 done.
- Track: subject
- Sources: https://www.coursera.org/learn/music-production-capstone, https://www.coursera.org/learn/mixing-and-completing-your-music-production, https://huggingface.co/learn/audio-course (searched 2026-11-03)
- Magnitude: 0
- Applied: none

### R-20261103-5 · 2026-11-03 · Ableton Learning Music; Soundfly (sources pass 16)
- Summary: Ableton Learning Music chapters (beats and tempo by genre, backbeats, pitch, keys and scales, triads and progressions, basslines, melodies, song structure; advanced: modes, pentatonic, whole tone, octatonic, pelog, 19-tone, inversions, voicings, sevenths) are all in theory.md or below what the agent needs; pelog and 19-tone are not, but models do not take microtonal captions reliably, so not a gap. Soundfly's course list returned 403; skipped. No skill change.
- Track: subject
- Sources: https://learningmusic.ableton.com/ (read 2026-11-03), https://soundfly.com/courses (403)
- Magnitude: 0
- Applied: none

### R-20261103-4 · 2026-11-03 · Dodge and Jerse, Computer Music; Foster, Generative Deep Learning (sources pass 15)
- Summary: no copy of either on disk; read from contents lists. Dodge and Jerse (2nd ed. 1997): synthesis (oscillators, FM, subtractive, granular, physical modelling), reverberation and localisation, composition with computers (conditional probabilities, random walks, fractional 1/f noise, motivic and canonic transforms), real-time performance. Synthesis is the AI models' job and mw.py's sketch synth is enough for previews; ch. 11 adds 1/f melodies to the Nierhaus candidate (R-20261103-2), still not a gap. Foster (2nd ed. 2023) ch. 11: symbolic Transformers, polyphonic tokenisation, MuseGAN on Bach chorales; superseded for this plugin by audio models, and MidiTok is already noted (musicwright-generate:R-20261102-2). No skill change; group 5 done.
- Track: subject
- Sources: https://lib.ecu.edu/catalog-preview/catalog/648316, https://www.oreilly.com/library/view/generative-deep-learning/9781098134174/part03.html, https://obalkyknih.cz/file/toc/844250/pdf (read 2026-11-03)
- Magnitude: 0 (candidates only)
- Applied: none

### R-20261103-2 · 2026-11-03 · Farnell, Designing Sound; Nierhaus, Algorithmic Composition (sources pass 13)
- Summary: no copy of either book on disk; read from library tables of contents. Farnell (MIT Press 2010; parts Theory, Tools, Technique, Practicals, all in Pure Data) is procedural sound effects, not music: out of scope here, at most a pointer for a future game SFX plugin. Nierhaus (Springer 2009) surveys Markov models, generative grammars, transition networks, chaos and self-similarity, genetic algorithms, cellular automata, neural networks and rule-based AI. The compose skill names none of these, but the agent writes notes directly and AI models make the audio, so a Markov or grammar generator is not a gap; a candidate only if a user wants endless seeded variations of a motif without a model (a small Markov over intervals in mw.py would do). No skill change.
- Track: subject
- Sources: https://vufind.daystar.ac.ke/Record/138154/TOC, https://ocw.mit.edu/courses/21m-380-music-and-technology-sound-design-spring-2016/pages/readings-and-assignments, https://find.library.upatras.gr/Record/978-3-211-75540-2/TOC?lng=en (read 2026-11-03)
- Magnitude: 0 (candidates only)
- Applied: none

### R-20261023-1 · 2026-10-23 · Making Music: melody, arrangement by subtraction, endings, the reference catalogue
- Summary: DeSantis, *Making Music: 74 Creative Strategies for Electronic Music Producers* (Ableton, 2015), read for the plugin: describe a reference in five fields (ch. 5), an avoidance list of one's habits (6), foreground, middle and background (31), blurred section edges (32), loops of unequal length (37), kick and bass as one line (44), tuned drums (46), melody contour and motifs (49-51), lyric stress (54), harmonic rhythm (59), arrangement by subtraction and the arc (63, 66-72), endings (73, 75), unique events (74), a stop rule (76, 78), feedback at matched loudness (77). The contour rules were tested as checks before use (L-002).
- Track: practice
- Sources: the book, chapters as cited; reading notes kept by the owner
- Magnitude: 0.3 (new sections in theory.md and vocabulary.md, melody hints in render --check)
- Applied: C-20261023-1

### R-20261018-1 · 2026-10-18 · Notation to audio and back: tools, licences, what works
- Summary: FluidSynth 2.6.1 (2026-09-19, LGPL-2.1; Windows zip 2.7 MB, Scoop current, Chocolatey stale at 2.4.7, brew `fluid-synth`), render with `fluidsynth -ni -q -g G -r 48000 -F out.wav sf2 in.mid` (default gain 0.2 is quiet). GeneralUser GS 2.0.3 (32 MB) allows private or commercial use in your own music; MuseScore_General is MIT. music21 10.5.0 (BSD-3, Python 3.11+); abcMIDI GPL-2.0; MuseScore Studio 4.7.5 exports PDF and audio from the command line. PyGuitarPro reads GP3-5 only; alphaTab reads GP6/7. No maintained Python ASCII-tab parser exists, so mw.py has its own. ACE-Step 1.5 takes no MIDI; `cover` with `audio_cover_strength` (1.0 strong, 0.5 balanced, 0.1 loose) on a synth render is the route to a performed sound, tried upstream (PR #795) and reverted the same day (#798), with no published results. basic-pitch 0.4.0 (Apache-2.0) supports Python 3.8-3.11 only; tested here 2026-10-18 on Windows: it runs through uv on Python 3.11 only with numpy<2 and setuptools<81. Demucs moved to adefossez/demucs (4.1.0, MIT). ADTOF drum transcription is CC BY-NC-SA. ABC-Eval (2025) finds models write valid ABC syntax but reason poorly about structure, so generated ABC must be parsed and checked. Local test on a 41 s free-time solo flute: pyin and basic-pitch agreed on pitch in 72% of frames where both heard a note (81% on pitch class); both read hiss in the silent tail as notes until a level gate was added, and pyin jumped octaves until the range was narrowed.
- Track: tooling
- Sources: https://github.com/FluidSynth/fluidsynth/releases, https://github.com/FluidSynth/fluidsynth/blob/master/doc/wiki/UserManual.md, https://github.com/mrbumpy409/GeneralUser-GS/blob/main/documentation/LICENSE.txt, https://pypi.org/project/music21/, https://github.com/sshlien/abcmidi, https://github.com/musescore/MuseScore/releases, https://pypi.org/project/PyGuitarPro/, https://github.com/CoderLine/alphaTab, https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/INFERENCE.md, https://github.com/ace-step/ACE-Step-1.5/pull/795, https://pypi.org/project/basic-pitch/, https://github.com/spotify/basic-pitch/issues/201, https://github.com/adefossez/demucs, https://github.com/MZehren/ADTOF, https://arxiv.org/abs/2509.23350
- Magnitude: 0.4 (a new capability: notation rendered and transcribed by mw.py)
- Applied: C-20261018-1

### R-20261017-2 · 2026-10-17 · DAW and notation bridges
- Summary: Producer Pal (GPL-3.0), ahujasid/ableton-mcp (MIT), TwelveTake REAPER (MIT), mcp-score (MIT) are the usable bridges; Strudel tools are mostly AGPL. Research 02 R-115 to R-130.
- Track: tooling
- Sources: https://github.com/adamjmurray/producer-pal, https://github.com/TwelveTake-Studios/reaper-mcp, https://github.com/tskovlund/mcp-score
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261017-1 · 2026-10-17 · Fundamentals, first pass
- Summary: Modes, world scales, progressions, tempo, meter, form, motif development, ranges and caption vocabulary: ai-docs/research/03-music-fundamentals.md R-201 to R-210.
- Track: subject
- Sources: https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/Tutorial.md, https://www.hooktheory.com/theorytab/common-chord-progressions, https://www.flutopedia.com/scales.htm
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261105-4 · 2026-11-05 · Round two, group 11: open textbooks

Open Music Theory v1 (openmusictheory.github.io, CC BY-SA): form, singer/songwriter schema, lament, mixture, cadences, sentence, through a fetch tool's extraction. Cadences, mixture and the sentence into theory.md; the rest covered. v2 at viva.pressbooks.pub returned 403 and was not compared. Modulation page 404. Music Theory 21c (tobyrush.com/book, CC BY-NC-SA) contents skimmed.

### R-20261107-1 · 2026-11-07 · Blind model tests: lyric form and under-speech words
Owner's blind answers, set model-tests-nov7, ACE-Step XL SFT route, seeds 6101 and 6102 (lyric form), 6301 and 6302 (beds). Uneven against 4-3-4-3, words on the beat: no difference, then 4-3-4-3 slightly. Even 4-4 chorus against that form's shorter chorus, chorus contrast: the shorter chorus slightly, twice. Under-speech words: plain clearly less in the way on 6301, words slightly on 6302, so the words are not reliable; removed under the rule set before the test. The lyric form advice stays, marked weak: every favoured take sat on side B. Across both pages 8 of the 9 two-way picks other than 'no difference' went to side B, which a listener with no lean does about 4% of the time, so any result that sat on side B counts for less. This tests the listener's sense of fit and contrast, not whether stresses land on the mapped bars.

### R-20261109-1 · 2026-11-09 · Hill, Scoring the Screen: contextual harmony and film signs
Andy Hill, *Scoring the Screen* (2017), ch. 11 (p. 306-313): common-tone, cadence-free triad chains as the interior drama sound; ch. 3 (p. 49-50): horn fifth, falling minor third, oboe, low-woodwind tritone as Western film signs. Caption words untested on any model.

### R-20261118-1 · 2026-11-18 · Faulkner and Becker, Do You Know...?: how a standard is played
Robert R. Faulkner and Howard S. Becker, *Do You Know...? The Jazz Repertoire in Action* (2009), ch. 1: a working band's routine for a tune (short intro, melody chorus, solo choruses, closing melody chorus) and medleys at one tempo. Book rule, unverified on any model; gives a structure-tag order for jazz captions. Not carried: the sociology of repertoire. Holt, *Genre in Popular Music* (2007), was read alongside and added nothing the caption shape (genre + era + instruments + moods) lacks.

### R-20261117-1 · 2026-11-17 · Sadolin, Complete Vocal Technique: delivery steps and effects
Cathrine Sadolin, *Complete Vocal Technique* (2012), the modes (PDF p. 82-117) and effects (p. 180-212) chapters, translated into caption words: four delivery steps by loudness and brightness with their volume and range limits, and which effects suit which steps and styles. One teaching school's classification, book rule, unverified; the caption words are untested on ACE-Step or MiniMax. Not carried: anatomy, breathing and exercises.

### R-20261120-1 · 2026-11-20 · Surmani, Surmani and Manus, Alfred's Essentials of Music Theory: smooth progressions and checks
Andrew Surmani, Karen Farnum Surmani and Morton Manus, *Alfred's Essentials of Music Theory*, complete edition, Book 3 (lessons on inversions, progressions, harmonising, blues). Root-position progressions sound choppy; holding the shared note (IV in second inversion, V in first) keeps I-IV-V nearly still. Strong-beat melody notes come from the chord, passing and neighbour tones sit between. Most harmonisations close with V or V7 to I. A V7 in three voices drops its fifth. 12-bar blues layout and the six-note blues scale. Built as the voice-led chord track (total motion on eight progressions 487 to 115 semitones) and the `chord_fit` and `cadence` hints (four chorded tunes: 24 of 24 seeded in-key wrong notes found, key_fit found 0; 1 flag on 66 clean strong-beat notes). A beginner workbook for I, IV and V: the checks are hints, never failures. Not carried: notation basics, figured bass, forms, ear training.

### R-20261215-6 · 2026-12-15 · The Lucky Strike, Baker's Dozen: drum microtiming measured in milliseconds
- sources: https://www.theluckystrike.co.uk/writing/dilla (a side-project write-up by the site's author, read 2026-12-15 from the public page; no licence given, so method and numbers only, paraphrased; the article publishes no code); found through the site's side-projects hub, https://www.theluckystrike.co.uk/side-projects; harvest item luckystrike-dilla-groove.
- What it is: a browser drum machine built around one producer's feel. The author measured where each drum sits against the beat by finding kick, snare and hat onsets in short clips and stacking every bar on the others, and checked the tool on a synthetic beat with the snare 18 ms early (it read 18.4 ms). Reported: on three tracks from 2000 the snare sits about 19, 27-30 and 9 ms early (the last over swung hats and a late kick); on 1995-1996 tracks by other groups it sits on the beat. From 30 s previews, so a small sample; two kick patterns are estimates under the bass. Also: hits booked about 250 ms ahead on the audio clock (a frozen page delayed hits up to 76 ms without it), sample files trimmed to within half a millisecond of their attack, and recorded drums were the largest quality gain over synthesised ones.
- Changed: `mw.py groove`, written fresh from the method: per-band onsets (causal filters; a forward-and-backward filter rang before each hit and read kicks about 11 ms early), each band's filter delay measured against the unfiltered signal, a grid fitted to the kick band's main hits, offsets per step of the bar and swing per pair. On a synthetic beat of another family than its tests (ffmpeg noise and sine sources, 93.5 bpm, 8 bars), with the snare set 27 ms early and the off-beat hats 22 ms late, it read the snare at -27.2 to -27.4 ms, the off-beat hats at +21.6 ms, the on-beat hats at -0.3 ms and the eighth swing at 53.5 % (53.4 % set); `pulse` on the same file reports only a grid deviation of 0.13 steps. theory.md gains a bullet with the measured range. Not carried: the look-ahead scheduling (threewright and the musicwright-game sequencer already schedule on the audio clock), the drum machine itself.
- Magnitude: minor (one command, one bullet, no changed setting).

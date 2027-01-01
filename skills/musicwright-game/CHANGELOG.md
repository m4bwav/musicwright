# Changelog: musicwright-game

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

### C-20270101-2 · 2027-01-01 · A seam's level jump is compared with the other bar lines: `seam --bars` (0.5.1)
- because: musicwright:L-loop-fold-tail, missed once
- files: SKILL.md (Step 3)
- The comparison was a lesson to remember; now it is an option. Triggers unchanged.

### C-20270101-1 · 2027-01-01 · A tune the player performs grows into a song: `mw.py carry` (0.5.0)
- because: user request, R-20270101-1
- files: SKILL.md (description, Step 1, References), references/played-melody.md (new), evals/evals.json (trigger-6)
- New technique and command. In the description 'played notes become a song' took the place of the quoted 'intro then loop', 'why does my loop click' moved to the front, and "basics" and "Game Boy" went to make room. A draft without "or beat chart" failed trigger-3, so that stayed (T-20270101-1, L-003).

### C-20261223-2 · 2026-12-23 · Middleware facts, disclosure of delivered music, chiptune as notes
- because: R-20261223-3, R-20261223-4, R-20261223-5
- files: references/adaptive.md (Middleware terms, Disclosure), references/interactive.md (Retro and NES chiptune), references/chiptune.md (opening, Commodore 64), SKILL.md (description, Step 5), evals/evals.json (trigger-5)
- FMOD Studio's terms come from its own manual now, with its licence limits; read the tags of music that others deliver; write chip music as notes. The description names chiptune, which the body had covered since 0.1.64 without saying so.

### C-20261223-1 · 2026-12-23 · Intro and loop in one file; which engine reads which loop points
- because: R-20261223-1, R-20261223-2, R-20261223-6
- files: SKILL.md (description, Step 3, Step 4, References), references/loops.md (Checklist, Intro then loop, Layers from one piece, Engines and tags), references/unity.md (import table, Looping, Two clips, Mixer), evals/evals.json (trigger-4, outcome-1), LEARNINGS.md
- Reverses "Unity cannot play an intro once and then loop from file metadata". `mw.py loop --intro-from` writes such a file; two clips and `PlayScheduled` stay for joins a script must time. Stems take their one gain from `master --shared-gain` over the mix and its stems. Paid evals owed.

### C-20261220-6 · 2026-12-20 · Chiptune reference, Amiga Paula (0.1.73)
- because: user request (chip-era series)
- files: references/chiptune.md (Amiga Paula section); SKILL.md routing.
Adds the four-channel tracker layout on Paula and routes to procwright `sfx --chip PAULA`.

### C-20261220-5 · 2026-12-20 · Chiptune reference, Sound Blaster (0.1.72)
- because: user request (chip-era series)
- files: references/chiptune.md (Sound Blaster section); SKILL.md routing.
Adds FM music with PCM drums on the DSP and routes to procwright `sfx --chip SB`.

### C-20261220-4 · 2026-12-20 · Chiptune reference, AdLib OPL2 (0.1.71)
- because: user request (chip-era series)
- files: references/chiptune.md (AdLib OPL2 section); SKILL.md routing.
Adds 2-op FM arranging with rhythm mode and routes to procwright `sfx --chip OPL2`.

### C-20261220-3 · 2026-12-20 · Chiptune reference, PC speaker (0.1.70)
- because: user request (chip-era series)
- files: references/chiptune.md (PC speaker section); SKILL.md routing.
Adds one-voice timer arranging and routes to procwright `sfx --chip PCSPK`.

### C-20261220-2 · 2026-12-20 · Chiptune reference, Apple II speaker (0.1.69)
- because: user request (chip-era series)
- files: references/chiptune.md (Apple II section); SKILL.md routing.
Adds 1-bit duet arranging and routes to procwright `sfx --chip APPLE2`.

### C-20261220-1 · 2026-12-20 · Chiptune reference, C64 SID (0.1.68)
- because: user request (chip-era series)
- files: references/chiptune.md (Commodore 64 section); SKILL.md routing.
Adds SID voice roles and routes to procwright `sfx --chip SID`.

### C-20261219-4 · 2026-12-19 · Chiptune reference, Genesis (0.1.67)
- because: user request (chip-era series)
- files: references/chiptune.md (Genesis section); SKILL.md routing.
Adds YM2612 + PSG voice roles and routes to procwright `sfx --chip GEN`.

### C-20261219-3 · 2026-12-19 · Chiptune reference, SNES (0.1.66)
- because: user request (chip-era series)
- files: references/chiptune.md (SNES section); SKILL.md routing.
Adds SNES arranging rules and routes to procwright `sfx --chip SNES`.

### C-20261219-2 · 2026-12-19 · Chiptune reference, Game Boy (0.1.65)
- because: user request (chip-era series)
- files: references/chiptune.md (Game Boy section); SKILL.md routing.
Adds DMG arranging rules and routes to procwright `sfx --chip GB`.

### C-20261219-1 · 2026-12-19 · Chiptune reference, NES first (0.1.64)
- because: user request (chip-era series)
- files: references/chiptune.md (new); SKILL.md loops section.
Adds arranging rules for music a real NES can play and routes to procwright `sfx --chip NES`.

### C-20261202-1 · 2026-12-02 · Stinger playback fields in the implementation check (0.1.48)
- because: technique harvest leftovers (RimWorld sound defs, local study, ideas only; deferred as not edited in the first run)
- files: references/interactive.md (Implementation check)
- Stingers and layers hand over with no-repeat pools, voice cap 1, fade seconds and mute on pause. Triggers unchanged, so evals were not re-run.

### C-20261128-1 · 2026-11-28 · Adaptive-mix start values for the live sequencer
- because: harvest: kevintngo repo harvest 2026-11-28 (id kevintngo-audio; github.com/kevintngo/lumenwake, MIT: parameters only, nothing copied)
- files: references/adaptive.md (Live code sequencer)

Asymmetric smoothing of the intensity value, two-threshold stance switch, fight-layer gain ramp, fresh gain buses per piece, and a note on a 0.5 s scheduling window. Numbers were read from code, not judged by ear.

### C-20261122-1 · 2026-11-22 · rest music between songs in long sessions
- because: harvest: a colony sim's adaptive music, 2026-11-22
- files: SKILL.md (fatigue rule list)
- One line: long-session games rest music between songs, checked with mw.py fatigue. Adds a pointer, no new trigger, so no eval rerun.

### C-20261119-1 · 2026-11-19 · Unity mixer zones, duck knee, stinger ADPCM, stem DSP cost
- because: book round 6, Lanham, *Game Audio Development with Unity 5.X* (Packt 2017) ch. 3-5, 11; book rule, Unity 5 era, field names checked against unity.md's Unity 6.6 table
- files: references/unity.md (import table, Mixer), references/adaptive.md (Vertical layering)

### C-20261118-1 · 2026-11-18 · Live code sequencer (WebAudio)
- because: R-20261118-1 (idea from robinduckett/boo-mas)
- files: references/adaptive.md (new Live code sequencer), references/interactive.md (Layers caveat)

### C-20261117-1 · 2026-11-17 · piro as the retro/NES chiptune route
- because: technique harvest D3, [piropipo](https://github.com/miyo-hime/piropipo) README
- files: references/interactive.md (new Retro and NES chiptune)

### C-20261113-1 · 2026-11-13 · Layers carry density only; sparse-to-dense order; open intro, resolved outro
- because: R-20261113-1
- files: references/interactive.md (Layers, Transitions)

### C-20261106-90 · 2026-11-06 · seam --chords and loop --bits
- because: user request
- files: references/loops.md

### C-20261106-3 · 2026-11-06 · Mastering step names the shared-gain choice
- because: musicwright-produce:R-20261106-8
- files: SKILL.md (loop mastering step)

Offers one gain across cues beside one level.

### C-20261106-2 · 2026-11-06 · Stingers play at once by default
- because: user request, R-20261106-3
- files: references/adaptive.md (cue table, Techniques), references/unity.md

Reverses "quantised to the beat". Quantising stays as a choice.

### C-20261106-1 · 2026-11-06 · Phillips and Sweet applied; intro join fixed
- because: R-20261106-1
- files: SKILL.md, references/adaptive.md, loops.md, unity.md, interactive.md (new)
- Added and narrowed as the notes rank. Not applied: Sweet's immediate stingers, which reverse current guidance (decided in C-20261106-2). Not built yet: a chord check at the seam, a landmark check, `seam` tested on OGG.

### C-20261105-9 · 2026-11-05 · State-change delay before switching music
- because: R-20261105-4
- files: references/adaptive.md (Techniques)

State-change delay before switching music, from round-two reading; see the RESEARCH entry for how strong each source is.

### C-20261029-1 · 2026-10-29 · Loops on the web
- because: R-20261029-1
- files: references/loops.md (Engines and tags)
- WebAudio paragraph: decoded sample count check for lossy loops, circular-buffer mixing for loops synthesised in code.

### C-20261023-3 · 2026-10-23 · Seam ratio wording matches the code
- because: decisions 2026-10-23-listening-checks (bug list)
- files: SKILL.md (Step 3: cut the loop), references/loops.md (steps)
- The pages said a ratio of about 1 or less is clean; `mw.py seam` calls 2 or less clean.

### C-20261023-2 · 2026-10-23 · Cues from the level plan; mystery, warning, chase and villain-motif cues
- because: user request (books track 9: Rogers, Level Up! Levels 4, 10, 13, 17); decisions 2026-10-23-books-track9 M2-M6
- files: SKILL.md (description, Step 1, References), references/adaptive.md (Cues and lengths, new section Cues from the level plan), MAINTENANCE.md, evals/evals.json (trigger-3, outcome-2)
- Step 1 builds the cue list from a beat chart or LEVEL-PLAN.md when one exists and reads its music row for repeats; adaptive.md adds four cue types and rules on rotation, energy, the title piece, silence, stinger direction and a visual twin. MAINTENANCE.md now points at the hub's copy.

### C-20261023-1 · 2026-10-23 · Layers by subtraction; beds that never repeat
- because: user request (books track 8: DeSantis, Making Music ch. 37, 63, 72)
- files: references/adaptive.md (Techniques)
- Intensity layers come from one full take so they agree in key, tempo and length; ambient beds stack loops whose lengths share no factor.

### C-20261017-1 · 2026-10-17 · Created as an evergreen unit
- because: user request
- files: SKILL.md, RESEARCH.md, LEARNINGS.md, evergreen.json (skills: also TESTS.md and evals/evals.json)
- Initial version. Tier `moderate`, interval 30d. See R-20261017-1 for the research basis; the first test run, for a skill, is logged in TESTS.md.

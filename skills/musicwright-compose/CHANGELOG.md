# Changelog: musicwright-compose

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20261231-1 · 2026-12-31 · Numbers as music: `sonify.py` (0.4.0)
- because: nothing here turned data, a simulation or a game's state into sound. Method: https://bsky.app/profile/badpantssituation.bsky.social/post/3mekodhqfr22v (one sentence, no code), written fresh.
- files: SKILL.md (description, Step 3 table), references/symbolic.md (Numbers as music), ../musicwright/scripts/sonify.py, ../../tests/test_sonify.py
- The test tracks the pitch in the rendered sound and compares it with the data. No listener has judged how it sounds.

### C-20261221-1 · 2026-12-21 · FluidSynth floor, two licences corrected, Strudel's AI policy
because: R-20261221-1, R-20261221-2, R-20261221-3
files: references/notation.md (Play notation or tabs, Transcribe a recording), references/symbolic.md (Formats and libraries, Models that write notes, DAW and notation bridges), RESEARCH.md (Open questions, Search plan; one duplicate entry ID renumbered to R-20261120-2), and references/tools.md of the musicwright skill
FluidSynth 2.6.4 is the floor for MIDI and SoundFont files from elsewhere. Producer Pal is MIT. MuScriptor's weights are non-commercial. Strudel declines generated contributions.

### C-20261219-1 · 2026-12-19 · procwright JSON as compose input, render --mp4 and --twice, spread
because: user request (cross-pollinate musicwright with procwright: audio examples ship as synced highlighting MP4s; procwright-style determinism and range checks)
files: SKILL.md (description, Step 3 table, Step 4), references/notation.md (Play notation or tabs)
`mw.py render` reads procwright `chords`/`melody`/`rhythm` JSON; `--mp4` writes a piano-roll video through the vendored avclip.py; `--twice` checks the built-in synth renders the same bytes; `mw.py spread` reports expressive range over several scores and flags samey output.

Older entries: [ai-docs/changelog-archive/musicwright-compose.md](../../ai-docs/changelog-archive/musicwright-compose.md).

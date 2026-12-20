# Changelog: musicwright-compose

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20261219-1 · 2026-12-19 · procwright JSON as compose input, render --mp4 and --twice, spread
because: user request (cross-pollinate musicwright with procwright: audio examples ship as synced highlighting MP4s; procwright-style determinism and range checks)
files: SKILL.md (description, Step 3 table, Step 4), references/notation.md (Play notation or tabs)
`mw.py render` reads procwright `chords`/`melody`/`rhythm` JSON; `--mp4` writes a piano-roll video through the vendored avclip.py; `--twice` checks the built-in synth renders the same bytes; `mw.py spread` reports expressive range over several scores and flags samey output.

Older entries: [ai-docs/changelog-archive/musicwright-compose.md](../../ai-docs/changelog-archive/musicwright-compose.md).

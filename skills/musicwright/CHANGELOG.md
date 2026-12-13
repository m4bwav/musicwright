# Changelog: musicwright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-20261118-1 · 2026-11-18 · mw.py arrange and reverb; .mws part presets
- because: user request (follow-up to the voidstruck harvest, ideas only; reverb recipe measured)
- files: scripts/notation.py (part presets, drum steps, arrange_mws, built-in kick and hat sounds), scripts/mw.py (arrange, reverb), references/cli.md (arrange and reverb rows)
- New commands; SKILL.md text unchanged, so no eval rerun.

### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20261213-1 · 2026-12-13 · references/cli.md: VCSL pointer on the render row (0.1.56)
- because: R-20261213-1 (harvest note earshot-note-banks)
- files: references/cli.md (render row), RESEARCH.md
- A CC0 instrument source for users with no SoundFont; SKILL.md unchanged, so no eval rerun.

### C-20261128-1 · 2026-11-28 · mw.py slots: sound slots with candidates and a person's pick (0.1.47)
- because: user request (harvest of a game's sound-slot table with a human pick gate, ideas only)
- files: scripts/mw.py (slots), SKILL.md (Step 3, slots paragraph), references/contract.md (slots.json, agent keeps), references/cli.md (slots row)
- New command; a keep recorded --by agent/model/rule is a default and never ships.

Older entries: [ai-docs/changelog-archive/musicwright.md](../../ai-docs/changelog-archive/musicwright.md).

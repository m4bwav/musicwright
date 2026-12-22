# Changelog: musicwright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20261222-3 · 2026-12-22 · chord names in `render --mp4` no longer overlap (0.1.77)
- because: scripts/avclip.py was one version behind its home in procwright; a 32-chord progression rendered with both shows it
- files: scripts/avclip.py (0.1.2, now byte for byte the file in procwright and sfxwright)

### C-20261222-2 · 2026-12-22 · lora-check sizes split factors and reads PEFT and ai-toolkit files (0.1.77)
- because: musicwright-generate:R-20261222-1 ([research](../musicwright-generate/RESEARCH.md)); it called a LoKr trained on the 2B model a fit for XL
- files: scripts/mw.py (`lora-check`), references/cli.md, ../../tests/test_mw.py (#215)

### C-20261222-1 · 2026-12-22 · gen waits for a busy ComfyUI, keeps the good seeds and reports lost jobs (0.1.76)
- because: L-006 in [musicwright-generate](../musicwright-generate/LEARNINGS.md)
- files: scripts/mw.py (`gen_comfy`, `fetch_comfy_takes`, `collect_queued`, `upload_source`; `wait_comfy` and `comfy_outputs` are gone), scripts/comfy_queue.py (new), references/cli.md (`gen` row), ../../tests/test_mw.py, ../../tests/test_comfy_queue.py (new)
- SKILL.md text unchanged, so no eval rerun.

### C-20261221-1 · 2026-12-21 · lyriccheck hears singing again (0.1.75)
- because: whisper's voice filter cut sung passages, and faster-whisper's own reader fails with PyAV 19. On 14 JamendoLyrics excerpts large-v3 fell from 74.3% to 21.7% pooled word errors once the filter was off (seven held-out songs: 60.4% to 23.9%). Carrying earlier text into the next window did not help (22.5%), so it is off too.
- files: scripts/mw.py (WHISPER_SNIPPET), references/cli.md, tests/test_mw.py (one test)

### C-20261213-1 · 2026-12-13 · references/cli.md: VCSL pointer on the render row (0.1.56)
- because: R-20261213-1 (harvest note earshot-note-banks)
- files: references/cli.md (render row), RESEARCH.md
- A CC0 instrument source for users with no SoundFont; SKILL.md unchanged, so no eval rerun.

### C-20261128-1 · 2026-11-28 · mw.py slots: sound slots with candidates and a person's pick (0.1.47)
- because: user request (harvest of a game's sound-slot table with a human pick gate, ideas only)
- files: scripts/mw.py (slots), SKILL.md (Step 3, slots paragraph), references/contract.md (slots.json, agent keeps), references/cli.md (slots row)
- New command; a keep recorded --by agent/model/rule is a default and never ships.

### C-20261118-1 · 2026-11-18 · mw.py arrange and reverb; .mws part presets
- because: user request (follow-up to the voidstruck harvest, ideas only; reverb recipe measured)
- files: scripts/notation.py (part presets, drum steps, arrange_mws, built-in kick and hat sounds), scripts/mw.py (arrange, reverb), references/cli.md (arrange and reverb rows)
- New commands; SKILL.md text unchanged, so no eval rerun.

Older entries: [ai-docs/changelog-archive/musicwright.md](../../ai-docs/changelog-archive/musicwright.md).

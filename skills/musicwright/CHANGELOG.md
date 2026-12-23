# Changelog: musicwright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20261223-2 · 2026-12-23 · render keeps a MIDI file it did not write; a failed REST take keeps the others (0.2.1)
- because: two entries of the "not fixed" list of 0.2.0. Rendering `tune.abc` next to somebody's `tune.mid` wrote over it without a word. On the ACE-Step route seeds 1 to 5 with a failure at 2 left one take on disk, no ledger row and no takes 3 to 5; the ComfyUI route has gone on since 0.1.76
- files: scripts/mw.py (`midi_beside`, `cmd_render`, `rest_task`, `gen_rest`), scripts/notation.py (`write_midi` can sign a file), references/cli.md (render row), tests/test_mw.py
- MIDI files that `render` wrote before 0.2.1 carry no mark, so the first render next to one makes a `_render.mid`.

### C-20261223-1 · 2026-12-23 · mw.py keeps hits, samples, dynamics, loop points and the user's files
- because: musicwright-game:R-20261223-6, musicwright-score:R-20261223-2, musicwright-produce:R-20261223-2, musicwright-produce:R-20261223-3 (every documented command and option run on inputs whose answer is known)
- files: scripts/mw.py, references/cli.md, ../../tests/test_mw.py
- `loop --intro-from S` writes an intro and its loop into one file with the loop points in it. `master`, `edit` and `monobass` carry a file's loop points along, and `seam` scores the loop where they join.
- `loop` without `--bars` or `--end` runs to the last sample. It refused every other file, since the length it reads is rounded to 1 ms; also refused were most M4A takes, and a take cut to its bars elsewhere that is one sample short.
- `duck` keeps the end of the music. Under a longer voice or film a FLAC lost up to 1.1 s of it and a WAV up to 0.2 s, another amount in each run.
- A cover picture or a film in the source no longer ends up in an .ogg as a second stream (the stb_vorbis decoder refuses such a file) or stops an .m4a. `measure` reads a film's sound, not its picture.
- An OGG has the length of its music: after `gen`, `master` or `edit` wrote tags into it (ffmpeg 9.1 made it up to 841 samples longer), and without libvorbis (Homebrew's ffmpeg). One under a second is read back whole, so `seam` finds no click that is not there. `doctor` says when libvorbis is missing, and the error says what to do when ffmpeg's own Vorbis encoder aborts.
- ffmpeg gets no standard input. In a shell's `while read` loop it took names off the list, and a `q` there ended a 900 s file at 716 s with `ok: true`.
- `master` measures with `ebur128` and applies one gain wherever the peaks allow it. loudnorm, which can re-level a piece, runs only when they do not or when `--lra` asks for a smaller range; `--lra` has no default any more, since the old 11 sent every wider source into dynamic mode.
- `join` refuses a part too short for its slot and names one that goes quiet before its hit; the reply calls the hits `crossfade_starts_s`. `seam` reads every channel and finds a silence at the seam. `duck` copies the picture into .m4v and .webm too and refuses endings it cannot fill. `edit` keeps every sample of a plain conversion.
- No command writes over one of its inputs, REST takes included. A list may start with a minus (`--pans -0.2,0.25`) before Python 3.14 as well.
- SKILL.md text unchanged, so no eval rerun.

### C-20261222-5 · 2026-12-22 · `gen --task text2music` does the same as leaving the task out (0.2.0)
- because: naming the default crashed on every ComfyUI recipe, although `--help` lists it as a choice.
- files: scripts/mw.py (`check_task`), ../../tests/test_mw.py

### C-20261222-4 · 2026-12-22 · REST covers: a noise start, and a plan of what the strengths do (0.2.0)
- because: musicwright-generate:R-20261222-3. ACE-Step's server has two strengths, both coarse on turbo's 8 steps, and some values do nothing without a word. The warnings said 20 steps; the server cuts every turbo request to 8.
- files: scripts/mw.py (`--cover-noise`, `--no-fsq`, `cover_plan`), ../musicwright-generate/references/acestep-rest.md, ../../tests/test_mw.py
- Compared with upstream's own source lines at 2e59c9d. Nothing was generated, so how it sounds is open.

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

### C-20261215-3 · 2026-12-15 · gen: REST repaint level, dropped timesteps, unseeded planner (0.1.57)
- because: musicwright-generate:R-20261215-4
- files: scripts/mw.py (rest_warnings, outside_gain_db, gen_rest), references/cli.md (gen row)
- New warnings, and one measured field: how far the level outside the repainted part moved.

### C-20261215-1 · 2026-12-15 · promptlint --duration and gen: lyric-rate warning (0.1.57)
- because: musicwright-generate:R-20261215-1
- files: scripts/promptlint.py (--duration, lyric-rate), scripts/mw.py (gen warnings), references/cli.md (gen row)
- A warning when the lyric has too many or too few words for the length asked for.

### C-20261213-1 · 2026-12-13 · references/cli.md: VCSL pointer on the render row (0.1.56)
- because: R-20261213-1 (harvest note earshot-note-banks)
- files: references/cli.md (render row), RESEARCH.md
- A CC0 instrument source for users with no SoundFont; SKILL.md unchanged, so no eval rerun.

### C-20261208-1 · 2026-12-08 · mw.py gen --language, and a lyric language warning (0.1.55)
- because: musicwright-generate:R-20261208-1 (from a guide to ACE-Step V1 in ComfyUI, ideas only)
- files: scripts/mw.py (gen: `--language`, `language_warnings`), references/cli.md (gen row)
- `gen --language CODE` sets `language` on the ACE-Step ComfyUI graphs and `vocal_language` on REST. `gen` warns when the lyrics' script and the code sent disagree, or when lines start with a per-line language code (the ACE-Step V1 form, rare in 1.5's own examples).

### C-20261128-1 · 2026-11-28 · mw.py slots: sound slots with candidates and a person's pick (0.1.47)
- because: user request (harvest of a game's sound-slot table with a human pick gate, ideas only)
- files: scripts/mw.py (slots), SKILL.md (Step 3, slots paragraph), references/contract.md (slots.json, agent keeps), references/cli.md (slots row)
- New command; a keep recorded --by agent/model/rule is a default and never ships.

### C-20261118-1 · 2026-11-18 · mw.py arrange and reverb; .mws part presets
- because: user request (follow-up to the voidstruck harvest, ideas only; reverb recipe measured)
- files: scripts/notation.py (part presets, drum steps, arrange_mws, built-in kick and hat sounds), scripts/mw.py (arrange, reverb), references/cli.md (arrange and reverb rows)
- New commands; SKILL.md text unchanged, so no eval rerun.

Older entries: [ai-docs/changelog-archive/musicwright.md](../../ai-docs/changelog-archive/musicwright.md).

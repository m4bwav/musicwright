# Changelog: musicwright-produce

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20270102-2 · 2027-01-02 · The hiss recipe reads its noise floor from the track (0.7.1)
- because: R-20270102-2
- files: references/mixing.md (AI renders, the hiss row)
- The row named a fixed floor and noise tracking. It had been tried at one hiss level, where it works.

### C-20270102-1 · 2027-01-02 · LEAN: one side louder than the other; order of work with stems (0.6.0)
- because: R-20270102-1
- files: SKILL.md (Step 1, one flag), references/mixing.md (AI renders, new section "Order of work with stems"), references/flags.md (one row), ../musicwright/scripts/mw.py (`lean_of`, `lean_pullers`, `edit --lean`), ../musicwright/references/cli.md, tests/test_mw.py
- The order of work is a book rule without a test. Description unchanged; evals not re-run.

### C-20261223-1 · 2026-12-23 · master applies one gain; when loudnorm goes dynamic; loop tags and OGG length in ffmpeg
- because: R-20261223-1, R-20261223-2, R-20261223-3, musicwright:C-20261223-1
- files: SKILL.md (Step 3), references/loudness.md (loudnorm details), references/ffmpeg.md (two-pass recipe, silence strip, cutting an M4A, ducking, shell loops, OGG length, Tagging)
- loudness.md said only missing headroom makes loudnorm dynamic; a range over the LRA target or a range of 0 does too. ffmpeg.md's tag recipe did not change a tag an OGG already had, and with ffmpeg 9.1 it made the file longer; its ducking recipe ended the music with the voice, so `mw.py duck` stands there now. Description unchanged; evals not re-run.

### C-20261222-1 · 2026-12-22 · UVR 6 from the command line; licences of separator weights (0.2.0)
- because: R-20261222-1
- files: references/stems.md (one row, two sections), RESEARCH.md
- UVR was not installed or run here. Of the 51 community models it added, 23 declare no licence and 5 are non-commercial.

### C-20261215-5 · 2026-12-15 · stems: the lead vocal apart from the backing vocals (0.1.57)
- because: R-20261215-7
- files: references/stems.md
- Two RoFormer models and a subtraction split them. The page also says why `stemcheck` cannot judge such a set.

### C-20261120-1 · 2026-11-20 · stems.md points to mw.py stemcheck
- because: user request (technique harvest, arXiv:2610.17821, adopt-partly)
- files: references/stems.md (one line after the commands)
- Run stemcheck after separating; generative separators need it most. SKILL.md unchanged, evals not re-run.

### C-20261118-2 · 2026-11-18 · Reverb recipe measured; flag tables to flags.md
- because: user request (turn the recipe into a measured result; size budget back to green)
- files: references/mixing.md (Reverb and delay by job: measured RT60 and tail, afir irnorm=2), references/flags.md (new: mixcheck and analyze flag tables moved whole), SKILL.md (one line shortened)
- `mw.py reverb` runs the recipe. With afir's default IR norm the wet path sat about 43 dB under the dry; irnorm=2 fixes it. Not judged by ear yet. Evals not re-run.

### C-20261118-1 · 2026-11-18 · Synthesised reverb impulse
- because: user request (technique harvest from vitaminclaude/voidstruck, ideas only)
- files: references/mixing.md (Reverb and delay by job)
- Seeded noise, power-law decay and a falling one-pole lowpass as a recipe; not judged by ear.

### C-20261114-1 · 2026-11-14 · Roughness, quiet playback, stretch stems
- because: book distillation, Loy, Musimathics vols. 1-2 (R-20261114-1)
- files: references/mixing.md (one line), references/ffmpeg.md (one sentence)

Book rules, untested on generated audio.

### C-20261113-1 · 2026-11-13 · Rubber Band for pitch shifts
- because: user request (slide guitar study, ai-docs/research/2026-11-13-slide-guitar-study.md)
- files: references/ffmpeg.md (Stretching)

Rubber Band R3 with --formant and pitch or time maps over resampling, Audacity or librosa. Evals not re-run.

### C-20261107-2 · 2026-11-07 · Stretch, varispeed and formant notes
- because: book distillation, Roads, The Computer Music Tutorial 2e (everscout ai-music beat)
- files: references/ffmpeg.md (time-stretch note)

Added the book's failure modes as a short check; not tested on generated audio.

Older entries: [ai-docs/changelog-archive/musicwright-produce.md](../../ai-docs/changelog-archive/musicwright-produce.md).

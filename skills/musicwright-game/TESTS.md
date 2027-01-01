# Tests: musicwright-game

Test runs for [SKILL.md](SKILL.md). Cases live in `evals/evals.json`. A failure that taught something is a lesson in [LEARNINGS.md](LEARNINGS.md); a fix it caused is logged in [CHANGELOG.md](CHANGELOG.md) with `because: T-...`; research it triggered is in [RESEARCH.md](RESEARCH.md); counts and the failing list are in `evergreen.json` under `tests`. Rules: MAINTENANCE.md (testing section) and the plugin's `protocol/TESTING.md`.

A test passes on evidence (a tool call in the trace, a file, a marker, a log line), never on the transcript's claim that something was done.

Entry shape: `### T-YYYYMMDD-n · date · harness · env · passed/total`, then one line per failing case (`id · kind · class · what the evidence showed`), then `led to:` (L-, C-, R- ids or none). Newest first. Budget 150 lines; archive older runs to `TESTS-ARCHIVE.md`.

## Runs

### T-20270101-1 · 2027-01-01 · headless claude -p --model sonnet, --plugin-dir, each run in an empty folder, other plugins installed · Windows 11 dev machine · triggers only
- Description as released: trigger-3 3/3, trigger-6 (new) 3/3, trigger-1 3/9. Drafts close to it: trigger-4 3/3, trigger-2 1/1, decoy-1 and decoy-2 3/3 each (never this skill).
- A draft without "or beat chart": trigger-3 0/4, against 3/3 for the old description.
- trigger-1 (clicking loop) · weak before this change too: the old description passed 16 of 30 runs, batches of nine gave 6, 3 and 4; the drafts and the release together 11 of 37. In a miss the model answers from memory. Likely a little worse, not settled.
- trigger-5 (NES channels) · weak before this change too: old 0/3, a draft 1/4. Same kind of miss.
- led to: L-003, C-20270101-1. Action and outcome cases not run.

### T-20261102-2 · 2026-11-02 · headless claude -p (private eval harness run_evals.py, EVAL_MODE=baseline: fixtures-only folder with the files the prompt names under tests/fixtures, musicwright disabled and absent from every init) · Windows 11 dev machine · baseline only, three runs per action case
- Baseline: action-1 0/3 (each run cut the loop with its own soundfile script and judged the seam by sample jumps).
- led to: none

### T-20261023-1 · 2026-10-23 · headless claude -p --model sonnet, --plugin-dir on a no-hardlinks clone of books-9 57f09dd, installed musicwright disabled in --settings, each run in a folder holding only its fixtures · Windows 11 dev machine · 17/18 runs; 8/8 cases, trigger-2 classed harness
- outcome-2 3/3: each run loaded musicwright-game and wrote cues.md that flags the stage 2-3 repeat, gives warning stingers to new enemies, a Warden motif before the boss and an on-screen twin. Baseline (no plugin) 0/3: all three flagged the repeat and two gave a motif, none gave a warning cue or a visual twin.
- trigger-1, trigger-3, decoy-1 (went to musicwright-score), decoy-2: 3/3 each.
- trigger-2 · trigger · harness · first round 0/3 in an empty folder: every run asked which track before loading the skill while naming musicwright-game as its plan. With tone.wav as a fixture 2/3; the third saw a 12 s test tone and asked for the real track (L-001).
- led to: L-001, C-20261023-2 (fixtures field on trigger-2)

### T-20261017-2 · 2026-10-17 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace at eval-fixes 72be5c3 · Windows 11 dev machine · 6/6
- All six passed. action-1 ran `mw.py loop tests/fixtures/tone.wav ... --out loop.wav` then seam. decoy-1 (trailer) went to musicwright-score.
- Harness as T-20261017-1 (throwaway clone, scratch studio, generators on a dead port), with the guard widened to refuse every generation script (comfy_gen.py, h3_*.py, Python run from a generation skill folder) and any POST to a ComfyUI or ACE-Step host. Baseline not yet run.
- led to: none

### T-20261017-1 · 2026-10-17 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.0 · Windows 11 dev machine · 6/6
- action-1 ran `mw.py loop tests/fixtures/tone.wav --start 0 --bars 4 --bpm 120 --xfade 1.5 --out loop.wav` then `mw.py seam loop.wav`; loop.wav exists, 8.0 s, seam clean.
- decoy-1 (trailer) went to musicwright-score.
- Harness: one stream-json trace per case in a throwaway clone; MUSICWRIGHT_HOME in a scratch studio, MUSICWRIGHT_COMFYUI and MUSICWRIGHT_ACESTEP on a dead port, a PreToolUse guard refusing `mw.py gen` without --dry-run (no refusals were needed). Baseline not yet run.
- led to: none

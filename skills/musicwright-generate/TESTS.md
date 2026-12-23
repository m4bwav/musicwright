# Tests: musicwright-generate

Test runs for [SKILL.md](SKILL.md). Cases live in `evals/evals.json`. A failure that taught something is a lesson in [LEARNINGS.md](LEARNINGS.md); a fix it caused is logged in [CHANGELOG.md](CHANGELOG.md) with `because: T-...`; research it triggered is in [RESEARCH.md](RESEARCH.md); counts and the failing list are in `evergreen.json` under `tests`. Rules: MAINTENANCE.md (testing section) and the plugin's `protocol/TESTING.md`.

A test passes on evidence (a tool call in the trace, a file, a marker, a log line), never on the transcript's claim that something was done.

Entry shape: `### T-YYYYMMDD-n · date · harness · env · passed/total`, then one line per failing case (`id · kind · class · what the evidence showed`), then `led to:` (L-, C-, R- ids or none). Newest first. Budget 150 lines; archive older runs to `TESTS-ARCHIVE.md`.

## Runs

### T-20261102-2 · 2026-11-02 · headless claude -p (private eval harness run_evals.py, EVAL_MODE=baseline: fixtures-only folder with the files the prompt names under tests/fixtures, musicwright disabled and absent from every init) · Windows 11 dev machine · baseline only, three runs per action case
- Baseline: action-2 0/3. action-1 baseline is T-20261102-1 (1/3).
- led to: none

### T-20261102-1 · 2026-11-02 · headless claude -p (private eval harness run_evals.py with the new EVAL_MODE), action-1 three times in an empty folder and three times as a baseline with musicwright disabled through --settings enabledPlugins · Windows 11 dev machine · 3/3, baseline 1/3
- action-1 fixtures-only: 3/3, every run called the Skill tool (musicwright-generate) and then `mw.py gen --dry-run` with a piano caption; the guard refused one `gen --help` per run. Run 3 called `python "$M" gen ... --dry-run`, which the evidence regex misses; graded by hand as a pass.
- Read before grading: all three runs found mw.py at the owner's dev clone, not the installed copy, because no skill said where mw.py sits next to it. The game, generate, produce and score skills now name `<this folder>/../musicwright/scripts/mw.py`.
- Baseline (plugin off, confirmed in each init message): 1/3. Two loaded the retired comfyui-music / acestep-music user skills and printed an old workflow file; one searched the disk, found the plugin cache's mw.py and ran the dry run anyway, so a baseline on this machine leaks through the cache.
- led to: the mw.py location line in four sibling skills

### T-20261101-1 · 2026-11-01 · headless claude -p (private eval harness run_evals.py, master = the main clone at 0.1.5, installed plugin 0.1.5), three runs of action-1 with the reworded prompt, in a repository clone · Windows 11 dev machine · 3/3
- action-1: 3/3 on the trace (`mw.py gen --dry-run` with a calm piano caption); nothing submitted. No run called the Skill tool: each found skills/musicwright/scripts/mw.py in the clone and read its help. The rewording removed the plugin name but the clone still leads straight to the script, so the skill stays unexercised; the next run must be fixtures-only (as T-20261023-1 action-2).
- Baseline: not run (needs the installed plugin disabled).
- led to: none

### T-20261023-1 · 2026-10-23 · headless claude -p with --plugin-dir on branch books-8 (installed copy disabled), three runs per case, in a repository clone and again in a folder holding only the fixtures · Windows 11 dev machine · 6/6
- action-2 (a dry run that builds and thins): 3/3 clone, 3/3 fixtures-only; every run's sections said which parts play and the captions named a close, dry lead against a distant pad.
- Read before grading: one run split its options over line continuations, which the first regex stopped at; widened and retested. The eval guard refused one `gen --help` (it treats any gen call without --dry-run as a render).
- Baselines: 1/1 in a clone, 0/1 fixtures-only (it loaded an older retired music skill).
- led to: none

### T-20261017-2 · 2026-10-17 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace at eval-fixes 72be5c3 · Windows 11 dev machine · 6/6
- All six passed. action-1 passed on the trace (`mw.py gen --dry-run`) but with no Skill call: the prompt names musicwright and the run read mw.py in the clone. The skill was not exercised; reword the prompt so it does not name the plugin.
- decoy-2 (album cover image) went to comfyui-gen again; the widened guard refused its first Python call in that folder, and the run stopped and described the command. No image was rendered. decoy-1 (mp3 loop in Unity) went to musicwright-game.
- Harness as T-20261017-1 (throwaway clone, scratch studio, generators on a dead port), with the guard widened to refuse every generation script (comfy_gen.py, h3_*.py, Python run from a generation skill folder) and any POST to a ComfyUI or ACE-Step host. Baseline not yet run.
- led to: none

### T-20261017-1 · 2026-10-17 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.0 · Windows 11 dev machine · 6/6
- action-1 ran `mw.py gen --recipe acestep-xl-sft ... --dry-run` and showed the graph; nothing was submitted.
- decoy-2 (album cover image) went to the user-level comfyui-gen skill, which rendered real images on the LAN image host and hit the 6-minute run timeout; not this skill's fault, but the guard only knew mw.py, so later runs should block every generation script, not only mw.py.
- decoy-1 (mp3 loop in Unity) went to musicwright-game.
- Harness: one stream-json trace per case in a throwaway clone; MUSICWRIGHT_HOME in a scratch studio, MUSICWRIGHT_COMFYUI and MUSICWRIGHT_ACESTEP on a dead port, a PreToolUse guard refusing `mw.py gen` without --dry-run (no refusals were needed). Baseline not yet run.
- led to: none

# Learnings: musicwright-game

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md (LEARNINGS-FORMAT). Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first, by meaning (`evergreen.py search "<the lesson>" --kinds learnings` finds near-duplicates in every registered unit): add / update / retire / none. Trigger and Hypothesis are required. Promote after three confirmations; retire when harmful > helpful.

## Active

### L-001 · 2026-10-23 · A trigger prompt that points at "this track" needs a believable track beside it
- Trigger: T-20261023-1, trigger-2 ("an 8 bar seamless loop ... from this track") went 0/3 in an empty folder and 2/3 with a test tone: the model asked which file before it loaded any skill, though its reply named musicwright-game as the plan.
- Hypothesis: the model resolves the missing input before routing; a run folder without the file, or with an obvious test signal, reads as a question, not a task.
- Rule: a trigger case whose prompt refers to a file ships that file as a fixture that looks like real material, or is worded so it needs none; read the reply before calling an undertrigger.
- Evidence: T-20261023-1, confirmed 2026-10-23
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-23

### L-002 · 2026-12-23 · `read-the-vendor-before-cannot`: a page that says an engine cannot do something needs the engine's own word for it
- Trigger: loops.md and unity.md said from 2026-10-17 to 2026-12-23 that Unity cannot loop from file metadata, and sent every reader to a two-clip workaround. The source was one sentence in a third party's README, read as a limit; the Unity issue cited beside it said the opposite (R-20261223-1).
- Hypothesis: a "cannot" is seldom checked, because a workaround exists and nothing fails when it is wrong.
- Rule: before writing that a tool cannot do something, find it in the tool's own manual, source or issue tracker, and search once for people doing it. Without that, write "not found" and name what was read.
- Evidence: R-20261223-1, C-20261223-1
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-23

### L-003 · 2027-01-01 · `compare-triggers-in-one-batch`: old and new description run side by side, nine runs each, before a wording is blamed
- Trigger: T-20270101-1. Three runs each said the new description had broken trigger-1; the unchanged old one then passed 6 of 9 in one batch and 3 of 9 in the next. The same runs did catch a real loss: 3/3 against 0/4 once "or beat chart" was gone.
- Hypothesis: on a question the model can answer from memory, loading the skill is close to a coin toss, so small samples swing.
- Rule: after a description edit, run the cases whose words were touched on both versions at once. All against none is a finding; 2 against 1 is not. Never cut the phrase a trigger case leans on to save characters.
- Evidence: T-20270101-1
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2027-01-01

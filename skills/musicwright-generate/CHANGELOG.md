# Changelog: musicwright-generate

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.


### C-20261225-1 · 2026-12-25 · Cover, repaint and extract as ComfyUI templates (0.3.0)
- because: harvest of treehog2/ComfyUI-kukkiri, whose node pack brings its own workflow under Browse Templates; ours had nodes nobody could use without wiring 14 to 17 of them
- files: references/acestep.md (Cover, repaint, extend, extract), ../musicwright/comfy_nodes/musicwright_nodes/example_workflows/ (new), ../../scripts/comfy_templates.py (new), ../../tests/test_mw.py
- The workflows are made from what `mw.py gen --dry-run` sends, so both routes render the same; a test fails when a recipe moves on without them.

### C-20261223-1 · 2026-12-23 · Movements and trimmed takes: 10 to 15 s spare, not 5 to 10
- because: musicwright-score:L-score-tail-pad (parts 4 s over their slot went quiet 7.5 to 9.8 s before their end)
- files: SKILL.md (cheat-sheet row "goes quiet at the end", Step 4)
- Description unchanged; evals not re-run.

### C-20261222-2 · 2026-12-22 · Lego expectations, a LoRA that stays on after unload, and what cover strengths do (0.2.0)
- because: R-20261222-3, R-20261222-4
- files: references/acestep-rest.md (Start and check; Working from existing audio), RESEARCH.md
- Read in upstream's code and in one maintainer's guide, not run here. Evals not re-run (no trigger change).

### C-20261222-1 · 2026-12-22 · style-lora: training shift does nothing; train base and sft with Side-Step's `fixed` (0.1.78)
- because: R-20261222-5
- files: references/style-lora.md (Train with Side-Step), RESEARCH.md (#221)
- Training shift 3.0 is gone from the listed defaults: no ACE-Step 1.5 trainer reads it, and Side-Step does not save it with the adapter. Base and sft models are to be trained with Side-Step's `fixed`; the Gradio tab, the REST server and `vanilla` train every model at turbo's 8 noise levels and never drop the caption, so they suit turbo only. Read in the trainers' code, not compared by ear. SKILL.md untouched; evals not re-run (no trigger change).

### C-20261218-1 · 2026-12-18 · Lyria 4 replaces Lyria 3.5 as the hosted Google pick; RealTime gone
- because: R-20261218-1
- files: SKILL.md (description; model table Hosted row), references/hosted.md (table), references/models.md (Lyria row), RESEARCH.md
- Hosted row and references name `lyria-4` with its price, length and provenance; Lyria RealTime marked shut down.

### C-20261217-1 · 2026-12-17 · Magenta RealTime 3 row in models.md (0.1.62)
- because: R-20261217-1, L-005
- files: references/models.md (one row), RESEARCH.md, LEARNINGS.md
- No route or default changed. Evals not re-run (no trigger change).

### C-20261216-3 · 2026-12-16 · ScragVAE on the REST route, and looking at a decoder pair (0.1.61)
- because: R-20261216-3
- files: references/acestep-rest.md (Start and check), RESEARCH.md
- One bullet: the decoder variable is read when the server loads its models; the card says only the decoder was trained; `sheet --max-hz 24000` and `measure --silence-db` show a decoder's floor and `compare` does not; the card's figures have no stated method; GGUF is for acestep.cpp; ComfyUI needs a converted file. SKILL.md untouched; evals not re-run (no trigger change).

### C-20261216-2 · 2026-12-16 · ACE Music v1 Flash: prompt format, limits and routes (0.1.60)
- because: R-20261216-2
- files: SKILL.md (Step 1, pointer after the licence line), references/acemusic.md (new), references/models.md (Full songs row; ComfyUI audio nodes), ../musicwright/scripts/promptlint.py (`--model flash`), RESEARCH.md
- Flash reads another prompt than ACE-Step and runs in its own `acemusic` program or ComfyUI's template; the reference says how to write for it and the linter checks it. No recipe and no default changed. Evals not re-run (no trigger change).

### C-20261216-1 · 2026-12-16 · Japanese lyric script, ScragVAE in ComfyUI, an SFT/turbo merge (0.1.59)
- because: R-20261216-1
- files: references/acestep.md (Lyrics field: lint line, Non-English vocals), references/models.md (Alternate VAE), ../musicwright/scripts/promptlint.py (per-line check), RESEARCH.md
- The per-line syllable check leaves out lines with kana, Chinese characters or Hangul; one sentence on kana-only against kanji Japanese lyrics; the ComfyUI ScragVAE file with the `--set` that loads it; a community merge noted as unproven. SKILL.md untouched; evals not re-run (no trigger change).

### C-20261215-4 · 2026-12-15 · acestep-rest.md: what the server does silently (0.1.57)
- because: R-20261215-4
- files: references/acestep-rest.md (Start and check, Flow, Working from existing audio, levers), RESEARCH.md (R-20261215-4)
- What the server drops or changes without saying so.

### C-20261215-1 · 2026-12-15 · acestep.md: fit the lyric to the duration (0.1.57)
- because: R-20261215-1
- files: references/acestep.md (Lyrics field), RESEARCH.md (R-20261215-1)
- One bullet on how much text fits a length.

### C-20261212-1 · 2026-12-12 · Game loops need a developing theme and a repetition check (0.1.54)
- because: L-004 (a "battle loop" caption gave a 2 s figure on repeat; the listener rejected it, mixcheck passed it)
- files: LEARNINGS.md (L-004), ../musicwright/references/listening.md (repetition line)

### C-20261208-2 · 2026-12-08 · Caption form and section tag spelling from upstream's example prompts (0.1.55)
- because: R-20261208-2 (counts on upstream's 200 text2music examples)
- files: references/acestep.md (Caption, Lyrics field), RESEARCH.md
- Prose captions are as valid as tags; no upstream example caption holds a tempo or a negation. Upstream capitalises section tags and uses more of them than the tutorial's table.

### C-20261208-1 · 2026-12-08 · Lyric language: the field per route, and V1 guides' line codes (0.1.55)
- because: R-20261208-1
- files: references/acestep.md (Lyrics field, "Non-English vocals")
- The bullet named only the REST field `vocal_language`. It now gives `mw.py gen --language`, says what each route sends without it, and says that romanised lines with a per-line code (`[zh]`) are the V1 form, rare in 1.5's own examples (6 of 200).

### C-20261207-1 · 2026-12-07 · Published turbo file name; ComfyUI template defaults (0.1.53)
- because: R-20261207-1
- files: references/style-lora.md (Use it in ComfyUI), references/workflows/acestep15-turbo-lora.api.json (UNETLoader), references/models.md (ComfyUI audio nodes)
- The turbo DiT is named `acestep_v1.5_turbo.safetensors`, as Comfy-Org publishes it and as ComfyUI's templates load it, in place of the local name `acestep_v1.5_turbo_bf16.safetensors`; the turbo settings cite the templates; models.md gains the template defaults per variant. SKILL.md untouched; evals not re-run (no trigger change).

### C-20261205-1 · 2026-12-05 · References section shortened (0.1.50)
- because: user request (size budget review; SKILL.md 2,541 tokens against 2,500 green)
- files: SKILL.md (References). Each reference is linked where it applies; the section now names only hosted.md.

### C-20261118-1 · 2026-11-18 · Three cheat-sheet rows to acestep.md
- because: user request (size budget back to green)
- files: SKILL.md (Step 3 cheat-sheet: one pointer row), references/acestep.md (More fixes, rows moved whole)
- No text lost. Evals not re-run (no trigger change).

Older entries: [ai-docs/changelog-archive/musicwright-generate.md](../../ai-docs/changelog-archive/musicwright-generate.md).

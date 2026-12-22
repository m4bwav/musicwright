# Learnings: musicwright-generate

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md (LEARNINGS-FORMAT). Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first, by meaning (`evergreen.py search "<the lesson>" --kinds learnings` finds near-duplicates in every registered unit): add / update / retire / none. Trigger and Hypothesis are required. Promote after three confirmations; retire when harmful > helpful.

## Active

<!-- Example (delete once you have a real entry):
### L-001 · 2026-10-17 · One-line lesson in plain words
- Trigger: what happened, with dates or counts
- Hypothesis: why
- Rule: the shortest instruction that prevents the trigger
- Evidence: C-20261017-1, T-20261017-1, confirmed 2026-10-17
- Scope: skill | repo:<slug> | env:<name> | global
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-17
-->

### L-006 · 2026-12-22 · Read a job's status and its place in the queue, not only its outputs
- Trigger: `mw.py gen` had learned to survive a missed poll, but a POST, an upload or a download that a loading server left unanswered still ended it. One limit covered all takes together with the time behind other jobs, one failed seed threw the finished takes away, and `--collect` listed a job as pending for ever after a server restart. Sibling plugins had the same loop with other gaps.
- Hypothesis: such a loop looks finished after the first good run, and every copy learns the busy cases separately
- Rule: queue, wait, upload and download only through `../musicwright/scripts/comfy_queue.py`. Its copies in the sibling plugins are kept equal, and so is its test file
- Evidence: tests/test_comfy_queue.py; tried on a real server behind another render: 97 seconds in the queue with a 60 second limit, and the file came back
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-22

### L-005 · 2026-12-17 · A real-time music model is a live-accompaniment tool, not a faster cue renderer
- Trigger: Magenta RealTime 3 (Q8, audio.cpp) ran at RTF 0.58-0.69 with first audio in 0.6 s on the RTX 5060 Ti, yet on four game briefs its takes were 2-10 LU quieter, the house brief settled only after about 3 s, and the combat brief came out sparse; ACE-Step XL took 25.5 s per 30 s take offline.
- Hypothesis: a streaming model is trained to follow live input frame by frame; text-only, it starts cold and has no plan for a whole cue.
- Rule: for a rendered game cue keep ACE-Step; reach for Magenta RealTime 3 only when the music must answer live audio (a jam, a player's instrument, adaptive accompaniment), and drop its first 3-4 s before judging or looping a text-only take.
- Evidence: R-20261217-1 (harvest item google-magenta-realtime-3, measurements 2026-12-17; proxies only, not heard)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-17

### L-004 · 2026-12-05 · A "battle loop" caption made a 2 s figure on repeat, not a combat track
- Trigger: a README demo take captioned "battle loop, driving taiko drums, staccato strings, brass stabs, choir pads, intense" (seed 36380) was heard as one 2 s figure repeated; the listener said a battle loop means a full combat track that loops seamlessly, with melody and sections. mixcheck (loudness spread 0.8 LU) flagged nothing.
- Hypothesis: the word "loop" plus a list of percussive textures asks for an ostinato; with no melody or sections in the caption the model repeats one bar.
- Rule: for any game "loop" (battle, menu, exploration), caption a developing theme (a melody that develops, a countermelody, call and response) and pass `--sections` (for example Intro|Theme A|Theme B|Bridge|Climax); generate at full length and cut the loop afterwards. Before picking, compare takes on short-lag repetition (chroma self-similarity at a 2 s lag, or `mw.py analyze` repetition.share): mixcheck does not catch repetition.
- Evidence: rejected take: chroma self-similarity at 2 s lag 3.86, 4 s block variety 0.012; three re-takes at 75 s with a melody caption and sections: 2.1 to 2.8 and 0.020 to 0.044; the most varied (seed 38100) replaced it in the README, 2026-12-05.
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-05

### L-003 · 2026-11-14 · A slide LoKr from 1915-24 Hawaiian 78s did not beat its base model in a blind test
- Trigger: blind askwright set slide-ab-nov14, six prompts (delta blues, country, Hawaiian waltz, southern rock, swamp blues, western swing), five arms each on the same seed: turbo base, turbo LoKr epoch 20 and 50, XL SFT base, XL SFT LoKr epoch 50 (strength 1.0, 45 s). First picks: XL base 4, XL LoKr 1, none 1. Every turbo arm, adapter or not, was rejected in every prompt. The Hawaiian waltz, the genre the adapter was trained on, failed on all five ("no hint of steel guitar"). XL takes sounded like a fiddle more than a steel guitar in country.
- Hypothesis: 104 noisy acoustic 78 clips teach era and surface noise more than the instrument's glide; the base model size matters more than the adapter. Loss went flat by epoch 20 on both sizes.
- Rule: for an instrument the model lacks, start on the XL SFT base with caption words; do not expect a small LoKr on lo-fi archive audio to add the instrument. Any new adapter goes through the same blind test against its own base before it is used.
- Evidence: Music/slide-lora (private), ask/slide-ab-nov14 answered 2026-11-14 10:27-10:36
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-11-14

### L-002 · 2026-10-23 · Density section tags did not beat mood words on one blind pair; cfg 9 makes takes brighter
- Trigger: one caption and seed on ACE-Step 1.5 XL SFT, 180 s, five sections. The take with tags naming who plays (piano only, strings enter, horns and timpani join, full orchestra, piano alone) was not judged better than the take with mood words (calm, hopeful, rising, triumphant, peaceful); the listener found the mood take solid and missed a full-orchestra chorus in both, especially the density one. Separately, cfg 9 against 4.5 on the same seed raised the 2-5 kHz band from -11.8 to -7.6 dB and from -17.7 to -15.2.
- Hypothesis: the XL text encoder reads section tags as mood and timbre more than as an instrument count; a tutti needs the caption's instrument list, not a section tag.
- Rule: keep density tags as a try, not a promise; when a section must get fuller, name the added instruments in the caption too and check the sections by ear. Keep cfg at 4.5 unless the caption is ignored.
- Evidence: listening checks 2026-10-23 (decisions 2026-10-23-listening-checks, track 8 K10)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-23

### L-001 · 2026-10-18 · Base-checkpoint source tasks need DCW off; check a lego take is not noise before judging it
- Trigger: 2026-10-17, the first three lego takes on the 2B base came back as broadband noise; sheets showed no partials at all
- Hypothesis: the server forced DCW on for every model (ACE-Step issue #1259); base checkpoints were not trained for it
- Rule: send `dcw_enabled: false` for lego, complete and extract on base checkpoints (mw.py does), run a server at or after ca1e85f, and sheet every source-task take before anyone listens: noise has no harmonic lines
- Evidence: R-20261017-6, confirmed 2026-10-17 (three noise takes, then clean takes with the same seeds after the fix)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-17

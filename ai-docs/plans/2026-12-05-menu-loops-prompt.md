# Prompt: eight 2:30 loopable variations of the demo menu track

Run from the musicwright repo: `Execute ai-docs/plans/2026-12-05-menu-loops-prompt.md`

---

Make 8 new versions of musicwright's "Calm menu" demo (README "Hear it" section). They should sound like the same family of track: same mood, tempo, key and instruments. None may be a copy of it. Each must be exactly 150 s and loop seamlessly in a game: no silence and no fade at either end, no clipping, and no audible bump where the end joins the start.

## Source track

- Recipe `acestep-xl-sft` (ACE-Step 1.5 XL SFT, MIT weights; publishable). ComfyUI host `http://127.0.0.1:8199`.
- Seed 36437, 80 BPM, F major.
- Caption: `calm ambient game menu music, soft felt piano, warm synth pads, gentle harp arpeggios, airy, peaceful, lush reverb`
- The original was a 45 s take. Regenerate it with the same seed as a style reference if you need one.

## Steps

1. Read `skills/musicwright/SKILL.md`, `references/cli.md` and the game-loop guidance (`musicwright-game`) before you start. Run `python skills/musicwright/scripts/mw.py doctor`.
2. Work in a project folder: `mw.py new music/menu-loops --name "Menu loops" --use game-loop --duration 150`. Keep audio out of the repo.
3. Generate about 16 candidates so 8 strong ones survive. Split them two ways:
   - **Fresh seeds** (about 10): same caption, bpm and key, `--duration 170` (extra room to cut the loop). You may add one small variation word per seed, such as "music box", "soft strings" or "slower harp", and record it.
   - **Covers of the original** (about 6): `--task cover --src <seed-36437 take> --strength 0.3` to `0.5`, `--duration 170`. These keep the feel and change the notes. Discard any that sound like a copy: chroma similarity to the source above roughly 0.9.
4. Check every candidate: `mw.py mixcheck` (drop OVER-LIMITED or clipping; fix LOW-WIDE with `mw.py monobass`), `mw.py preview` for loudness-matched listening copies, and `mw.py fatigue`. The two notes below cover repetition and similarity.
5. Make each keeper loop: `mw.py loop TAKE --bars 50 --bpm 80 --start <downbeat after the intro> --xfade 0.5 --out OUT.wav --ogg --bits 24`. At 80 BPM in 4/4, 50 bars is exactly 150 s. Choose `--start` so neither end lands in a silent intro or a fade-out.
6. Prove the loop: `mw.py seam OUT.wav --chords` must pass. The first and last 0.5 s must be well above silence (short-term loudness no more than about 10 LU under the track median). True peak must be at or below -1 dBTP. Length must be 150.0 s ± 0.01. Re-cut or replace any that fail.
7. Optionally `mw.py master --preset game-music` for one even loudness across all 8. Re-run `seam` afterwards.
8. Choose the final 8 by measured variety. They must differ from each other and from the original, and none may be more repetitive than the original. Record each choice with `mw.py verdict`.
9. Deliver `menu_loop_01..08.wav` plus OGGs with loop tags. Write a table with route, seed, cover strength, start bar, LUFS, true peak and the seam result. Put the loudness-matched previews on an askwright page so the owner can listen and pick.
10. Log what you did in `ai-docs/log/` (a new dated file).

## Notes

- The battle demo was redone because one take repeated a 2 s figure, and mixcheck did not catch it. Check repetition with short-lag chroma self-similarity (the 2026-12-05 log has the method). The original menu take is the baseline.
- Nothing here gets published, so no wiki or README changes are needed.

## Resume (if this prompt runs again)

Read `ai-docs/HANDOFF.md` first. If the eight loops already exist and the askwright set `menu-loops/ask` has answers, do not regenerate. Apply the answers instead: verdicts with `--by` the listener, a re-roll of the slots that were not kept (same chain, fresh seeds; see the 2026-12-05 menu-loops log), and a new page for the replacements only. If it has no answers yet, stop. At the end, update HANDOFF.md and print `Execute ai-docs/plans/2026-12-05-menu-loops-prompt.md`.

Wiki gallery items follow the AGENTS.md rule: a description before each image or player, its command or prompt in a code block after it, wikiwright `check` at 0 errors before pushing the wiki.

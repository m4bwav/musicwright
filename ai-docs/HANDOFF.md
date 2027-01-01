# Handoff

## `mw.py carry`, 0.5.0 (2027-01-01)

[Log](log/2027-01-01-120000-carry.md). Waiting on a listener: six demos, 3 to 12 notes on six instruments. Next: fix what the listener hears first (the effect, the hand-over or the arrangement), then a wiki page with players; the triggers for a clicking loop and for NES channels fire about half the time or less (T-20270101-1 in musicwright-game).

Listening sets and check folders named on this page (`hw-checks`, `menu-loops`, `blind-pairs-nov7` and so on) are folders of the owner's music work folder, outside this repository.

## Game and score units refreshed (2026-12-23)

[Log](log/2026-12-23-013802-refresh-ee3e.md). Next, in this order: hear one file from `mw.py loop --intro-from` in Unity, Godot 4 and FMOD Studio, since only its loop points were checked; decide whether `mw.py master` gets a limiter for files whose peaks leave no room; run the paid trigger cases of both skills. The log lists the smaller open points.

## Menu loops waiting on the listener (2026-12-05)

Eight 150 s loops of the Calm menu demo were delivered in the owner's Music folder (`menu-loops/out`, table in RESULTS.md there; [log](log/2026-12-05-230000-menu-loops.md)). The askwright set `menu-loops/ask` asks which to keep, whether any seam is audible, and for notes. Next: `ask.py read` it, then record `mw.py verdict` with `--by` the listener and re-roll any slots that are not kept. Nothing to publish.

## Style LoRA "fretwood" rejected (2026-11-14)

The owner's acoustic-guitar folder became a personal-only dataset (commercial recordings, never in sold projects): 106 clips, trigger `fretwood`, LoKr on turbo, 50 epochs (loss 1.069 to 1.027). e30 and e50 were installed in ComfyUI with `lora-check`, and 20 same-seed takes went on a blind askwright page. Verdict: rejected, nothing kept (metallic tone, artifacts, near-identical variants; the one pick copied a training melody). Detail lives in the owner's private acoustic-lora README. No retrain without a new plan. Lesson: answers for private datasets live beside the data, so run `ask.py pending` first, never a file search in this repo. The finished chain prompts for the slide and style LoRA runs were archived beside the private datasets, not committed.

## Slide guitar, 0.1.31 (2026-11-13)

Tab slides now render as glides (see [research/2026-11-13-slide-guitar-study.md](research/2026-11-13-slide-guitar-study.md)). Owed: a listener A/B of `--slide-engine midi` (SoundFont glide) against `string` on one tab; ACE-Step prompt-tag A/B for slide; then the plan's palette and LoRA steps. The main clone's uncommitted hub LEARNINGS entries were generalised and committed on 2026-11-18; their `no-slide-or-bend-in-render` entry was dropped as superseded by L-guitar-slide-bends.

## 0.1.20 release repaired (2026-11-07, later still)

v0.1.20 had been created by hand before its tag's workflow ran, so the workflow failed and the release had no zip. The release record was deleted, the tag kept, and the workflow rerun: it passed and attached musicwright-0.1.20.zip. The root changelog gained its missing 0.1.20 section, and AGENTS.md now forbids the manual step. The wiki stays at 0.1.19, since 0.1.20 changed no commands. Merged worktree and branches for lit/manning and lit/hewitt removed.

Next dated work is unchanged: evergreen refreshes from 2026-11-15, generate first. No listener or owner question is open. Do not rerun this prompt before 2026-11-15 unless there are new answers.

## Blind answers applied, 0.1.19 (2026-11-07, later)

Items 1 and 2 below are answered and applied: [decisions/2026-11-07-blind-pairs-and-model-tests.md](decisions/2026-11-07-blind-pairs-and-model-tests.md). The owner's picks leaned to side B; the decision records how that weakens the roll-off and lyric results.

Released as 0.1.19 and installed. Wiki updated to 0.1.19 (commit 992d5ba): only new commands and options were run, on Windows, with no Linux rerun; older outputs still say 0.1.17 and the pages say so. references/cli.md had missed curve, diff and several options; fixed under Unreleased with a check in tests/check_skills.py, shipping with the next release.

Next dated work: evergreen refreshes from 2026-11-15, generate first. No listener or owner question is open. Do not rerun this prompt before 2026-11-15 unless there are new answers.


## Blind pages out, score closed (2026-11-07)

Items 1 and 2 below are rendered and waiting on the listener; item 3 is closed. Do not change skills until the answers are in.

- Item 1, askwright set blind-pairs-nov7/ask, eight clips: fade curve at 3 s and 15 s on two pieces, 128 kbps MP3 with and without a 14 kHz roll-off on two pieces, drop chorus on two songs. Keys in that folder's keys.json; open only after answers. Build scripts beside it.
- Item 2, askwright set model-tests-nov7/ask, six clips: lyric form (acestep-xl-sft, seeds 6101 and 6102, form A 4-3-4-3 with a shorter chorus shape, B 4-4-4-4, C uneven) and texture words under speech (seeds 6301, 6302). A failed test removes the advice from the skills. `ask.py read` each; `ask.py serve` if down.
- ffmpeg's `curve=log` is not a log fade: a fade-out is still at -3.2 dB at 97% of its length, which is a cliff. The test uses a constant-dB `volume` expression (dblog) at 3 s, and a slow shoulder then log (slowlog) at 15 s, against qsin and hsin. Any `edit --fade-curve` must not map "log" to ffmpeg's name.
- Texture numbers do not settle it: seed 6302 lost onsets and gained range with the words (onset strength 0.98 to 0.46), seed 6301 went the other way on onsets (0.43 to 0.60). The listener decides.
- Item 3 closed: Audiobox and SongEval, rerun on 11 two-way picks, beat chance on no axis ([research/04-learned-quality-score.md](research/04-learned-quality-score.md)). Not adopted.
- After the answers: rulings in a decision entry, skill edits, release, then the wiki (Commands still holds the old pack refusal wording; 0.1.18's commands are not on it).

## Owner picked every owed item (2026-11-06, last)

Answers: [decisions/2026-11-06-owed-items-all-picked.md](decisions/2026-11-06-owed-items-all-picked.md). This supersedes "nothing owed" in the sections below; the agent has work again.

Built, under Unreleased and not yet released: `mw.py diff`, `seam --chords`, `analyze --bpm` (librosa's `start_bpm`, confirmed in 1.0.0), `key_ends` in `analyze`, dithered 16-bit and `--bits 24` in `loop`. Tested on synthetic audio; `seam --chords` also ran on one real take (similarity 0.46). Nothing is calibrated, so no flags or thresholds, and none is proven useful on real music beyond that.

Owed next, in order:
1. Three blind pairs with randomised sides (draw them, do not fix them): long-fade curve (qsin, S-shape, log then cosine), top roll-off before low-bitrate MP3, drop chorus by stem mutes. No GPU. One askwright page.
2. Model tests on ACE-Step, on a free GPU: does it follow lyric form; does it obey texture words for music under speech. Short blind page. A failed test removes the advice from the skills.
3. Recheck the learned score once on the judged takes (ask.py answers across the listening sets). Adopt only if it predicts the owner's picks.
4. Release once items 1 to 3 have landed, then republish the wiki (Commands also still holds the old pack refusal wording).

Streaming stays at -14 LUFS: closed. Evergreen refreshes still start 2026-11-15, generate first.

## Owed items put to the owner (2026-11-06, last)

Askwright set ask-owner-nov6b, five questions: blind pairs, model-behaviour tests, mw.py additions, the streaming preset, the learned score. `ask.py read` it next session (`ask.py serve` if down); act on the answers, and take unpicked items off the owed lists where the question says so.

## Rechecked after the wiki (2026-11-06, last)

A continue session found no new agent work: no open pull requests, main CI green, 120 tests, checks green, budget yellow as before, no evergreen unit due until 2026-11-15 (generate). The books' owed items all need calibration or a listener. Removed the idle worktree musicwright-vw (PR #81 merged). musicwright-wt-sfx (branch sfxwright-note) was edited minutes earlier by another session and was left alone. Do not rerun this prompt before 2026-11-15 unless a listener or the owner has new answers.

## Wiki at 0.1.17 (2026-11-06, later)

Wiki republished from 0.1.10 to 0.1.17 (wiki commits 437b2e1 and 775e7ca, 17 pages, live check clean), rerun on Windows and on static ffmpeg 7.0.2 in WSL, 119 tests. New cases: `master --shared-gain`, the pack recipe, YuE2 cover. The run found one bug, the pack's misleading cover refusal, fixed under Unreleased; the wiki's Commands page describes the old wording until the next release, so correct that sentence then. The largest SKILL.md (produce) reads 2,502 tokens on a tag clone, 2 over green, recorded as yellow on the Development page. The Linux run needs a script file in WSL: a Windows PATH with parentheses breaks an inline `bash -lc`. Nothing else is owed by the agent. Next dated work: evergreen refreshes from 2026-11-15, generate first. All else needs a listener or the owner.

## SFT wide test answered, 0.1.17 (2026-11-06, late)

Rulings: [decisions/2026-11-06-sft-wide-and-shared-gain.md](decisions/2026-11-06-sft-wide-and-shared-gain.md). Default unchanged; pack recommended for calm and combat; `mw.py master --shared-gain` built and released in 0.1.17. Side B was the pack and the kept-differences side every time, by chance; the decision records it. This closes Katz 8 and Braddock's LUFS-flattening item below, as far as one pair can. Owed: the wiki is behind on `--shared-gain` (republish with the next real rerun, as the earlier sections describe). Next dated work: evergreen refreshes from 2026-11-15, generate first. Everything else owed needs a listener or the owner. Stale empty folders musicwright-wt-* removed; prune any others once idle.

## Owner's four answers (2026-11-06, night)

Set ask-owner-nov6. Stingers now play at once by default (applied; Sweet's question is closed). YuE2 vocal level waits for a project that needs a sung cover. Wider SFT blind test and shared-level pair are rendered: askwright set sft-wide/ask, seven blind questions (`ask.py serve` it if down; `ask.py read` for answers). Keys and numbers_after_answer.md stay closed until it is answered. Default changes only if the listener favours the pack across captions and its endings are acceptable. Level pair: raw cues differ by 7 LU (-18.7, -11.6, -13.6), one side keeps that with one gain, the other sets each to -18 LUFS; if the first wins, add a shared-gain option to `mw.py master` (none exists yet).

## Rechecked, one note unreleased (2026-11-06, evening)

A continue session found no new agent work: no open pull requests, all listening sets answered, no book left unread, 0.1.16 tagged, next evergreen refresh 2026-11-15 (generate). PR #98 (cover notes from Müller, packaged file) merged without a version bump; it is under Unreleased in CHANGELOG.md and ships with the next release, since one reference sentence does not need its own. Worktrees musicwright-wt-mixsecrets and musicwright-wt-muller sit on merged branches; left in place because the second merged minutes earlier and may still be in use, so remove them once idle. Still the one owner decision: Sweet's stinger change.

## Score evals re-run (2026-11-06)

musicwright-score 18/18 on 0.1.16 (T-20261106-1). The agent has nothing left to do before the evergreen refreshes from 2026-11-15 (generate first). Every owed item below needs the owner or a listener; the one decision is Sweet's stinger change. Next-session prompt unchanged.

## Listener answers acted on, 0.1.13 (2026-11-06)

ask-sft-pair: the owner preferred the pack clearly on seed 5101 and slightly on 5102, so `acestep-xl-sft-pack` is a recipe, not the default. The pack was side B both times (ask-spec did not randomise), settings differ, and its takes run to the end without a fade. Changing the default would need a wider blind test with randomised sides, several captions and an ending check. ask-yue2cover: tune carried and sounded good, female vocal barely audible; raising the vocal is unexplored. Details in musicwright-generate R-20261106-2.

Still waiting on the owner: Sweet's stinger change (below). Its "ask-yue2cover and ask-sft-pair" line is done.

### Owed from books

Karlin, Katz, Senior, Pattison, Braddock, Lerch and Waddell apply-now items are in, released (0.1.16 for the last three). Each below needs calibration or a listener:

- Karlin 5, 7, 8: do models obey under-speech texture words; build, cut and silence and hard-out fade lengths; a thin voice needing support in its range.
- Katz 9: `loop` writes 16-bit undithered WAV. Katz 10-13: OVER-LIMITED at 10, forte gap, clip times, fade curve.
- Senior 9-14: quiet double, pad mid, drop chorus by stem mutes, notch one note, vary the fourth repeat, familiarity warning.
- Pattison 7, 8: do models follow lyric form (the bar mapping depends on it), then a stable or unstable decision in the brief.
- Braddock 7-10: fade curve blind pair, `mw.py diff` residual, a DC fix, re-fading a render's own fade.
- Lerch 4, 5: `analyze --bpm` tempo prior (confirm librosa's `start_bpm`), key from head and tail as a second vote.
- Waddell 3: top roll-off before low-bitrate MP3 (blind pair).
- Disagreements, kept as they are: ceiling -1 dBTP against -0.3 (Waddell, Taylor, Bektas; the destinations here are lossy); streaming target -14 against -11 or louder to avoid Spotify's limiter (Braddock) and -14 to -7 (Taylor); long-fade curve `qsin` against Katz's S-shape and Braddock's log then cosine; BS.1770 against RMS and the ear (Braddock; Lerch backs BS.1770). Tables in the owner's book notes, music-round4-braddock.md.

## SFT pack installed, books applied (2026-11-06)

The owner told a session to install ComfyUI-AceStep_SFT, and it is in ComfyUI's custom_nodes at the audited commit 3e802ea, with soundfile and librosa added to the ComfyUI venv (a dry run showed additions only). ComfyUI was restarted on 8199; the nodes register. comfyui_layerstyle reports IMPORT FAILED for a missing `segment_anything`; the install did not cause it, and it was left alone.

Blind pair rendered in sft-pair: askwright set `sft-pair/ask` (`ask.py serve` it if down). Unanswered. After the answers, open the keys and numbers_after_answer.md, which name the routes. Add the pack to mw.py as a recipe only if the listener favours it clearly, since it adds a dependency.

Applied from the books: Muller (harmonic change rate in `analyze`; R-20261106-1 supersedes R-20261103-1), and Phillips and Sweet in musicwright-game (new references/interactive.md, intro join fix proven on real takes). All under Unreleased.

Waiting on the owner:
- Sweet's stinger change: play immediately and neutral by default, quantise by choice. It reverses "quantised to the beat" in adaptive.md, which is unchanged.
- ask-yue2cover and ask-sft-pair, then a release.

Owed, not built, all need calibration or a listener before any flag: `seam` chord comparison of the two ends and a landmark check (Phillips 2, 3); run `seam` on OGG to confirm the new checklist line works; a shared-gain option for stems if one is wanted (Sweet 1, the doc rule is in); middleware terms after checking live Wwise and FMOD docs (Sweet 20); Muller 2-6 and 8 (`--sketch`, `tempo_local`, thumbnail numbers, `compare --follows`, transposition-invariant share, spectral flux in `pulse`). Next books: Karlin and Wright, then the tracker's order.

## Group 12 books started (2026-11-06)

The owner's copies are listed in music-round4-PROGRESS.md (14 books, 7 wanted plus 7 extras). Notes exist for Muller, Phillips and Sweet and none is applied yet. Next: apply those three, then read the next books. Muller's reading rejects chord labels, DTW and HPSS as analyze checks; apply it as a new R- entry superseding R-20261103-1. Sweet's stinger change (play immediately and neutral by default, quantised by choice) reverses current guidance, so ask the owner before applying it. An AI-music everscout beat exists, read-only, first scan not run; public Reddit RSS is announced to end 2026-11-13.

## Owner's answers, 2026-11-06

Wanted books are listed for the owner in music-wanted-books.md. YuE2 melody cover is built (Unreleased; takes yue2cover_s4301 and s4302 in hw-checks); act on askwright set hw-checks/ask-yue2cover, then release. An everscout beat for AI music was approved. ComfyUI-AceStep_SFT was approved and its code audited at commit 3e802ea (network only for a Civitai LoRA lookup and a Hugging Face analyzer download; silence_latent.pt holds tensors only), but the session permission check refused the install. Once the owner has installed it: blind pair against acestep-xl-sft, same seeds and caption.

## Research round two queued (2026-11-05)

Owner's request: a full second research round, worked through the continue prompt. The plan and order are under "Round two" in [research/05-sources-to-mine.md](research/05-sources-to-mine.md), groups 7 to 12. Group 7 done 2026-11-05 (R-20261105-1). Group 8 done 2026-11-05 (R-20261105-2). Candidates, unbuilt: YuE2 melody cover in `mw.py gen` (1.29 GB SheetSage2 download); a blind pair with the ComfyUI-AceStep_SFT pack, which needs the owner's approval to install. Group 9 done 2026-11-05 (R-20261105-3). For the owner to decide: no everscout beat covers AI music (existing beats include ai-video, ai-voice, downtempo). A beat would catch fast-moving YuE2, ACE-Step and node-pack news that this one-off round goes stale on; the cost is a scan to run and review, and Reddit's RSS comes without comments. None was created. Groups 10 and 11 done 2026-11-05 (R-20261105-4), released as 0.1.12; the wiki stays at 0.1.10 since only reference notes changed. Round two is done except group 12: no wanted book is on disk, so it waits on the owner. Not read: Open Music Theory v2 (403). Owed: evergreen refreshes from 2026-11-15, generate first; a continue session has nothing to do before then unless the books folder has changed or the owner has answered the candidates above. Group 12 waits on the owner, who is seeing which books can be obtained; check the books folder in each session. Evergreen refreshes from 2026-11-15 go first once due. Progress lines go here as each pass ends. Rechecked 2026-11-06: unchanged. Books folder has no wanted book, candidates unanswered, no open PRs, both listening sets done, 0.1.12 installed; nothing to do before 2026-11-15.

## Round-two listening applied (2026-11-04)

The owner answered all of ask-round2. Rulings: [decisions/2026-11-04-listening-round2.md](decisions/2026-11-04-listening-round2.md). Released as 0.1.11; the wiki stays at 0.1.10, as only notes changed. Optional listening is finished and nothing is owed. Next dated work: evergreen refreshes from 2026-11-15, generate first. No retry of the Stable Audio caption was asked for or rendered; do it only when someone needs that route for a calm brief. Rechecked after the release, same day: unchanged; another continue session has nothing to do before 2026-11-15.

## Optional listening on a page (2026-11-04)

Owner's request: the leftover optional listening is now askwright set `ask-round2` in hw-checks (`ask.py serve` it if down; `ask.py read` for answers), four questions: SA3 and YuE2 through mw.py, the MM3 seed (blind; key preview_mm3_blind_blind_key.json, open only after it is answered), the sound near the end of the extract drums. The folder is not matched by the continue prompt's `Music/*/ask`, so check it by name. Act on the answers: recipe source notes, a note in the extract docs if it leaks, a bug hunt if a take is broken. Unanswered so far.

## Baseline and wiki at 0.1.10 (2026-11-04)

Both items owed by the section below are done: action-3's baseline is 0/3 (T-20261104-1), and the wiki is republished at 0.1.10, rerun on Windows and on static ffmpeg 7.0.2 in WSL with no new bugs. Nothing is owed. Optional listening is unchanged, and the next dated work is the evergreen refreshes from 2026-11-15 (generate first). Another continue session has nothing to do before then. Rechecked later on 2026-11-04: unchanged.

## Sound tests on askwright, 0.1.10 (2026-11-03)

Owner's request: sound tests are logged with askwright. The hub's take loop, listening.md and produce, generate, score and compose say so; `mw.py doctor` reports `askwright` (env, studio config, plugin cache). 0.1.9 had the rule in the hub only and eval action-3 scored 0/3; 0.1.10 scored 3/3 (T-20261103-2). askwright is not installed as a plugin on the owner's PC, so the studio config points at the clone. Owed: republish the wiki at 0.1.10 (it is at 0.1.8; needs a real rerun, no hurry), and action-3's baseline. Evals that serve a page should set ASKWRIGHT_HOME to a scratch folder, or their sets reach the shared inbox.

## Checked, nothing owed (2026-11-03)

A continue session found no agent work: no open pull requests, no unanswered askwright questions (hw-checks-listening and notation-stage3 are done), 0.1.8 released and installed, CI green. Next dated work: evergreen refreshes from 2026-11-15 (generate first). The RESEARCH.md note from the SongEval run still ships with the next release. Optional listening is listed in the section below. Rechecked later the same day by another continue session: unchanged. A third recheck agreed. `ask.py status` reports hw-checks-listening as `open: 7` with `done: true`: that counts question status, all seven are answered and applied. Another continue session has nothing to do before 2026-11-15.

## SongEval tried, not adopted (2026-11-03)

The owner allowed the install. SongEval scored the 20 judged audio files and got two of four clear ranked pairs backwards, including the flute reject and the blind cover pair; it mostly follows the kind of audio. Not adopted; item 4 is closed ([research/04-learned-quality-score.md](research/04-learned-quality-score.md)). The Owed list is empty apart from optional listening, no hurry: recipecheck_sa3_s4101 and recipecheck_yue2_s4102 in hw-checks, which MM3 seed is better, and the undecided sound near the end of extract2_drums_s4002. Evergreen refreshes for the skills fall due from 2026-11-15. The RESEARCH.md note ships with the next release; it needs no release of its own.

## Wiki at 0.1.8, SongEval blocked (2026-11-03)

Wiki republished at 0.1.8 (wiki commit 407dd49, 17 pages, live check clean), rerun on Windows and on static ffmpeg 7.0.2 in WSL; the run found no new bugs in mw.py. This clears item 1 of the section below.

Owed now: (1) the learned quality score (item 4). The ledger and studio hold 23 verdicts, so the ten-take bar is met, but SongEval has not run: installing its requirements was refused by the session's permission check, so nothing was installed. It waits on the owner allowing that install; the exact steps and the caveats, including a licence conflict, are in [research/04-learned-quality-score.md](research/04-learned-quality-score.md). (2) Optional listening, no hurry, as listed below. Nothing else on the Owed list is open.

## Listening verdicts applied (2026-11-03)

The owner answered all seven questions on hw-checks-listening. Rulings: [decisions/2026-11-03-listening-verdicts.md](decisions/2026-11-03-listening-verdicts.md). 0.1.8 carries them. Nothing is waiting on the agent's side of those answers.

Owed now: (1) republish the wiki at 0.1.8 (wiki-build/publish.sh in the owner's private notes), which also clears the two stale Errors entries and adds the new recipes and the cover default; (2) the learned quality score: count judged takes with `mw.py ledger` (this round added ten verdicts) and, at ten or more usable ones, try SongEval (item 4); (3) optional listening, no hurry: recipecheck_sa3_s4101 and recipecheck_yue2_s4102 in hw-checks prove the recipes run through `mw.py gen` but are unheard; which MM3 seed is better; the undecided cymbal or synth sound near the end of extract2_drums_s4002.

Later 2026-11-02: item 8 pass 2 (Essentia, MidiTok, AudioCraft, Stable Audio API; R-20261102-2), no gaps beyond one models.md line. Pass 3 done too (HF transformers, IT-JIM not found; R-20261102-3). Next: item 8 pass 4 (Torin Hopkins, MusicMakerApp, Kingy AI); item 7 extract waits on the owner picking a node pack Pass 4 done (Torin Hopkins, MusicMakerApp, Kingy AI: no gaps; R-20261102-4). Pass 5 done (Artlist, Mubert, Artificial Analysis arena: rows and a dated ranking in generate hosted.md; R-20261102-5). Pass 6 done (r/SunoAI, r/udiomusic RSS: afftdn denoise row in produce mixing.md, Suno upload flagging in hosted.md; R-20261102-6). Next: item 8 pass 7 (r/ArtificialInteligence music threads, HF audio discussions, awesome-ai-music lists); item 7 extract still waits on the owner picking a node pack. Pass 7 done (awesome-ai-music lists, r/ArtificialInteligence, HF discussions: four models.md rows, no extract node pack found; R-20261102-7). Next: item 8 pass 8 (Gearspace AI subforum, Kaggle audio forums, then group 4 blogs); item 7 extract still waits on the owner. Pass 8 done (Gearspace, Kaggle empty; SA3 inpainting/continuation noted, R-20261102-8). Next: item 8 pass 9 (Meta AI, Google Magenta, HF audio posts); item 7 extract still waits on the owner. Pass 9 done (Meta, Magenta, HF: no gaps; LeVo 2 licence unreadable, R-20261102-9). Next: item 8 pass 10 (OpenAI research, Sound on Sound tech, Music Business Worldwide); item 7 extract still waits on the owner. Pass 10 done (OpenAI none released, SoS nothing, MBW label deals into hosted.md; R-20261102-10). Pass 11 done (TDS and Synthtopia: nothing current, group 4 done; R-20261102-11). Pass 12 done 2026-11-03 (Müller via the FMP notebooks: chord recognition, DTW, HPSS are build candidates, no skill change; R-20261103-1). Pass 13 done 2026-11-03 (Farnell out of scope, Nierhaus not a gap; R-20261103-2). Pass 14 done 2026-11-03 (Dean, Zölzer: no gaps; R-20261103-3). Pass 15 done 2026-11-03 (Dodge, Foster: no gaps, group 5 done; R-20261103-4). Next: item 8 pass 16 (group 6 course syllabi: Ableton Learning Music, Soundfly, then Coursera and Kaggle Learn). 2026-11-03: node pack picked for item 7 extract (research 06): vendor the MIT RyanOnTheInside ACE-Step 1.5 extract and cover-with-semantic-hints guiders into comfy_nodes, then `mw.py gen --task extract` on the base checkpoint; do this before pass 16. Clones in node-pack-research. Done later 2026-11-03: extract route built and run (log): `mw.py gen --recipe acestep-xl-base --task extract` works in ComfyUI, but drums and vocals takes came out nearly the same (0.97), so isolation is unproven; listening owed by the owner on mwgen_extract_*_s3801, and a retry on a mix with clear drums and vocals. Next: item 8 pass 16, and the semantic-hint cover guider (same pack) for the cover-with-codes item. Pass 16 done 2026-11-03 (Ableton covered, Soundfly 403; R-20261103-5). Pass 17 done 2026-11-03 (Coursera covered, Kaggle Learn has no audio course; group 6 done, R-20261103-6). Done 2026-11-03: semantic-hint cover (`mw.py gen --task cover --hints`, MWAceStep15CoverGuider, PR #62); hintcover_s3901 follows the source contour (0.29 vs 0.03 for plaincover_s3901 at denoise 0.7), peaks 0 dBTP, unheard. Item 7 now waits only on listening (the owner: mwgen_extract_*_s3801, hintcover_s3901 vs plaincover_s3901 in hw-checks) and an extract retry on a mix with clear drums and vocals. Done 2026-11-03: item 4 loudness-curve fit, `mw.py curve FILES --shape t:lufs,...` (PR #64, 110 tests); the 2 and 4 LU lines are unjudged on real cues. Item 4 now holds only the learned score (recheck with ten or more judged takes). Item 8 is done: 05-sources-to-mine.md has six groups, all mined (the earlier "group 7" was a slip). Done 2026-11-03: extract retry on a clear mix (vocalsrc_s4001, punk rock with drums and shouted vocals, acestep-xl-sft): extract2_drums_s4002 and extract2_vocals_s4002 correlate 0.02 with each other (0.97 on the old source); drums hold the lows (sub -6.8 dB share), vocals the mids and presence (2-5 kHz -8.5, sub -33.8). The ComfyUI extract route separates; the first failure was the source. Item 7 now waits only on listening (the owner: extract2_*_s4002 against vocalsrc_s4001, hintcover_s3901 vs plaincover_s3901, in hw-checks). Nothing left the agent can do without the owner: listening verdicts, then recipes and the learned score (ten or more judged takes). Done 2026-11-03: 0.1.7 released and installed; wiki republished at 0.1.7 (a8f0c25, 17 pages, live clean). Its three findings are fixed under Unreleased (extract's empty caption, curve's zero-length span, the acestep-rest use line); the wiki's Errors page still describes the first two until the next release, which needs no hurry. The verdicts are now one page: askwright set hw-checks/ask (hw-checks-listening, seven questions; start it with `ask.py serve` if it is down; `ask.py read` for the answers). Act on its answers: recipes for what the owner keeps, route notes in the skills, and open preview_cover_blind_key.json only after cover-blind is answered.

State on 2026-10-25: 0.1.3 released: the three 0.1.2 wiki-run candidates fixed (loudness and true peak from the original after the padded best_input retry, mixcheck duration_s exact, pulse nulls tempo and grid when none; L-006). Verified on Windows (ffmpeg 9.0.1) and under WSL with static 7.0.2 (~/mw-ffmpeg/ffmpeg-7.0.2-amd64-static; tests run with python3 -m unittest, no pytest there). Wiki republished at 0.1.3 on 2026-10-25 (wiki commit 71599c7, 17 pages, 125 anchors, live clean). 0.1.4 candidates from that run (add a LEARNINGS entry when fixed): (1) mixcheck true peak on a mono file depends on the path: the normal pass reads it after `aformat=channel_layouts=stereo` (take_s1.flac -13.5 dBTP, plr 4.5 on 9.0.1) while the 0.1.3 retry reads the original like `measure` (-10.5, plr 7.5 on static 7.0.2), so the two builds now disagree by 3 dB; pick one (measure's -10.5 matches the file) for both paths. (2) After the padded retry the short-term contour still includes the padding: a 3.5 s 44.1 kHz tone reads short_term -22.5 on 7.0.2 against -21.8 on 9.0.1 (sub band -51.5 against -54.4).

## Flute solo (2026-11-01)

- Stage 3 closed by the owner (best: answer lead, percussion -12 dB; no fixed-bpm beat). basic-pitch preferred over pyin for transcription. FluidSynth 2.6.1 + GeneralUser GS now live in the private studio folder `fluidsynth/` (git-ignored); MUSICWRIGHT_FLUIDSYNTH is set and config.json has `soundfont`. Verified 2026-11-01: `mw.py doctor` finds both and an ABC render ran through FluidSynth (8.0 s, -23.9 LUFS). The studio config now also has a `fluidsynth` key, which mw.py reads after MUSICWRIGHT_FLUIDSYNTH (Unreleased). Next: the main Owed list from item 1. Later 2026-11-01: both 0.1.4 candidates from the 0.1.3 wiki run (mono true peak path, contour reading the padding) fixed under Unreleased; the padding fix is not yet rerun on static 7.0.2 in WSL. Continue prompt: 2026-11-01-musicwright-continue-prompt.md in the owner's private notes. Later still: the padding fix passes on static 7.0.2 in WSL (102 tests, 5 skips). Owed item 1: generate action-1 rerun with its new prompt, 3/3 on the trace but no Skill call in a clone (T-20261101-1); still owed: that case fixtures-only, and every baseline with the plugin disabled. 2026-11-02: generate action-1 fixtures-only 3/3 with a Skill call each, baseline 1/3 (T-20261102-1); harness has EVAL_MODE=clone|fixtures|baseline. Four sibling skills now name where mw.py sits. Later 2026-11-02: baselines for twelve action cases, three runs each (T-20261102-2): 6/36, all six in compose action-1 and action-2, whose file evidence a plain script also meets (tighten those cases to need mw.py). Harness copies the tests/fixtures files a prompt names. Later 2026-11-02: compose action-1 and action-2 now need a `mw.py render`/`notate` trace; baselines rescored 0/3 each, with the plugin 2/3 and 3/3 (T-20261102-3; the action-1 miss skipped the skill, worth watching). Later 2026-11-02: compose action-4 and produce action-4 ran on stand-in audio (harness EVAL_AUDIO, private eval harness, folder audio): baseline 0/3 each, with the plugin 3/3 each (T-20261102-4). Item 1 is closed; next is item 2 (real-hardware runs, GPU: check ComfyUI is idle first). Later 2026-11-02: item 3 done (gen --collect). Item 2 started: MiniMax Music 3 through `mw.py gen` on the PC, two takes in hw-checks (mm3_check_s3101 43 s, s3102 63 s; returns ~0.7 of the asked length, 105-140 s, peak 15.3 GB); unheard, listening verdict owed by the owner. Later 2026-11-02: Stable Audio 3 Medium (60 s in 9 s) and YuE2 int8 (78 s in 33 s, ~8.5 GB) ran natively through ComfyUI; takes in hw-checks (hwcheck_*), unheard. Still owed in item 2: REST recipes, cover/repaint/extract, waiting on the owner to run `uv sync` in the ACE-Step-1.5 clone (refused to the agent); listening verdicts on the MM3, SA3 and YuE2 takes, then recipes. Later 2026-11-02: item 2 still blocked (no venv in the ACE-Step-1.5 clone); item 4 half done (learned score, research 04). Later 2026-11-02: REST text2music, cover, repaint and extract all ran through mw.py gen (log); extract still needs a mixed-source test. Item 2 now waits only on listening verdicts (MM3, SA3, YuE2, rest_* in hw-checks). Next: item 4 loudness-curve fit. Later 2026-11-02: item 8 pass 1 (torchaudio, Demucs, librosa; `uvx --with numpy demucs`); item 7 cover at 0.7 and with audio codes still owed, skipped because the PC ComfyUI was busy; then run by queueing behind it (the owner: queue and wait, do not stop on a busy GPU): 0.7 keeps structure, 0.85 nearly copies (log). Still owed in item 7: cover with source audio codes (needs a node route), extract, listening.

## Listening checks and 0.1.1 (2026-10-23)

- Four blind pairs judged by the owner: REPEATS dropped as a flag (share still reported), TUNING-GAP over 30 cents, BRIGHT is a fatigue pointer, density section tags not shown to help. Rulings P1-P5 and the bug fixes: [decisions/2026-10-23-listening-checks.md](decisions/2026-10-23-listening-checks.md). The old item 7 bug list is fixed (92 tests, ten mutations caught).
- Release: tag `v0.1.1` runs release.yml. Then republish the wiki (item 5) and reinstall the plugin.

## Books track 11 (2026-10-23)

- `mw.py analyze`: tuning (offset, spread, trend, gap from the first file), repetition share, `--sections`; flags OFF-A440, DRIFT, REPEATS, TUNING-GAP. librosa stays optional and CI skips these tests. Rulings N1-N9: [decisions/2026-10-23-books-track11.md](decisions/2026-10-23-books-track11.md). Listener verdicts: see the section above. Installed skills 433 KB (yellow).

## Books track 9 (2026-10-23)

- musicwright-game builds its cue list from a beat chart or LEVEL-PLAN.md and adaptive.md has four new cue types and rules after Rogers, *Level Up!*; six MAINTENANCE.md files point at the hub's. Rulings M1-M6 and what was not built (`mw.py cues`): [decisions/2026-10-23-books-track9.md](decisions/2026-10-23-books-track9.md). Evals T-20261023-1 in the game TESTS.md (outcome-2 3/3, baseline 0/3).

## Books track 8 (2026-10-23)

- Built on branch books-8: `mw.py mixcheck`, `compare`, `preview` (matched, `--blind`, `--as phone|quiet`), `monobass`; `mix --shelves --shelf-hz --automate`; `master --peak`; `lra_hint` per preset; melody hints in `render --check`; prose in produce, hub, compose, generate, curate, game and score. Rulings K1-K11 and what was not built: [decisions/2026-10-23-books-track8.md](decisions/2026-10-23-books-track8.md).
- Calibration: 78 real AI renders on the owner's machine (mix flags fire on 1% to 18%; 43 raise none), the three judged flute takes (BELOW-RANGE separates the rejected one by 21 dB), 18 public-domain tunes against six random walks (melody flags 0/18 and 6/6). Rates are in musicwright-produce references/mixing.md and compose references/theory.md.
- Not built: a dynamic-EQ harshness repair, sibilance spikes, kick-bass onset coincidence, a codec-ceiling flag. Each needs material or labels this machine does not have yet.
- Evals T-20261023-1 (produce, hub, compose, generate TESTS.md): run action baselines in a folder holding only the fixtures, since a baseline in a clone finds mw.py. Density tags and BRIGHT were judged by ear on 2026-10-23 (above). Research: [research/index.md](research/index.md).

## Done

- Public repository m4bwav/musicwright: seven skills with references, evergreen companions and eval suites; mw.py with 15 commands; 49 unit tests on synthetic audio and a fake ComfyUI and ACE-Step server; check_skills.py and budget.py green; CI green on Linux, macOS and Windows (Python 3.9 and 3.14); release workflow; dependabot; secret scanning and push protection.
- Real runs: three ACE-Step XL flute takes sheeted and measured; master, loop with OGG tags and seam on real audio.
- Agent evals: T-20261017-1 40/42 over all seven skills, T-20261017-2 24/24 on hub, generate, game and compose after the routing fix.

## Owed

1. Done 2026-11-02 (T-20261102-1 to -4). Evals: baselines without the plugin, three runs per case, and a re-run of the generate action case with its new prompt (it no longer names the plugin). The compose and generate suites changed on 2026-10-18 (compose trigger-3, trigger-4, action-2); see their TESTS.md for the run after the plugin was reinstalled.
2. Not yet run on real hardware: the MiniMax Music 3 and REST recipes through `mw.py gen`, REST cover, repaint and extract, YuE2 and Stable Audio 3 (download, measure VRAM and time; add recipes only after a listener keeps a take).
3. Done 2026-11-02: `gen --no-wait` logs queued rows, `gen --collect DIR` fetches, measures and logs finished jobs (3 tests; checked against the real ComfyUI).
4. Loudness-curve fit done 2026-11-03 (`mw.py curve`, PR #64). Left: an optional learned quality score (tested 2026-11-02, research 04: Audiobox CE is a coarse pre-sort only, not built; recheck with ten or more judged takes, try SongEval). Open questions in the hub's RESEARCH.md.
5. Wiki: republished for 0.1.1 on 2026-10-23 (wiki commit e35cc91, 17 pages, live check clean; every example rerun on Windows and on Linux under WSL 2 against tag v0.1.1). The four bugs that run found (mixcheck/compare abort on static ffmpeg 7.0.2, seam on a downbeat loop, pulse on a swelling tone, the 420 KB claim) are fixed under Unreleased (log 2026-10-23, L-005); the wiki's Errors page still describes them until 0.1.2 ships. Next release: rerun the verification and republish with the publish script in the owner's private notes (wiki-build/publish.sh).
6. v0.1.0 released 2026-10-17; 0.1.1 carries tracks 8, 9, 11, the listening checks and the old item 7 bug list. Bump plugin.json, mw.py VERSION and CHANGELOG.md together.
7. Progress 2026-11-02 (log): repaint works in ComfyUI through the AudioLatentRepaintMask custom node (source now in skills/musicwright/comfy_nodes/, installed on the PC), and comfyui-gen has references/custom-nodes.md. Done 2026-11-02: `mw.py gen --task cover|repaint` on the acestep-xl-sft recipes runs through ComfyUI (no separate --route flag: the recipe picks the route), node shipped with the plugin, three tests; real repaint mwgen_repaint_s3601 in hw-checks. Left: an extract route (choosing a community pack waits on the owner, since installing one runs downloaded code), cover at strength 0.7 (denoise 0.3) and with audio codes, and listening on the native_repaint and mwgen_repaint takes. Next after this: item 8. Original plan: (the owner, 2026-11-02, ahead of item 4): ACE-Step source tasks inside ComfyUI so the REST server is not needed. Cover works with stock nodes (log 2026-11-02; denoise 0.5 to 0.7, keeps less structure than REST, unheard; try 0.3 and feeding the source audio codes). Repaint: write a custom node in ComfyUI's custom_nodes that builds a time-range noise mask over the 1D latent (check first how SetLatentNoiseMask and the sampler treat a [B,C,T] mask), then KSampler; check bit-identity outside the window as with REST. Extract: check community ACE-Step node packs first, else a custom node passing the task instruction. Then add `--route comfy` for cover/repaint in mw.py gen, and fold what was learned about writing custom nodes into the comfyui-gen skill (the owner wants custom node creation there).
8. Mine the sources in research/05-sources-to-mine.md for improvements (the owner, 2026-11-02): a few per session after item 7, in that file's order, findings as R- entries, skill changes only for real gaps; mark each source done there.

## Notation (2026-10-18)

- `mw.py render` (ABC, ASCII tab, MusicXML, MIDI to MIDI and audio; FluidSynth and a SoundFont when found, else a built-in sketch synth; `--check` lists bars that do not add up), `mw.py notate` (between ABC, MusicXML, MIDI and tab), `mw.py transcribe` (librosa pyin or basic-pitch; level gate and range filter). Readers and writers are stdlib in `scripts/notation.py`. musicwright-compose owns the route (Step 4, references/notation.md, R-20261018-1, L-001). Tests: 71, green on Python 3.9 and 3.14 locally.
- Verified here: FluidSynth 2.6.1 Windows zip with GeneralUser GS renders ABC, tab and transcriptions; basic-pitch runs only through `uv tool run --python 3.11 --from basic-pitch --with "numpy<2" --with "setuptools<81"` and needs PYTHONIOENCODING=utf-8 on Windows (mw.py sets it); pyin and basic-pitch agreed on 72% of frames on a solo flute take.
- Not yet done: the cover-for-realism route (render, then ACE-Step cover at 0.5-0.9) has not been run on hardware; Guitar Pro files are not read (export MusicXML from MuseScore or TuxGuitar); MuseScore CLI export is unverified here.

## Next steps

Start from INDEX.md, or paste [next-session-prompt.md](next-session-prompt.md). Run `python tests/check_skills.py`, `python tests/test_mw.py`, `python scripts/budget.py` before every commit; work through pull requests on main and merge your own once CI is green.

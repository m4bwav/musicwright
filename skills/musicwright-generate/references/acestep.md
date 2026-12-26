# ACE-Step 1.5 prompting and parameters

Applies to the XL models through ComfyUI (`acestep-xl-sft`) and the 2B model through the REST
server. Upstream guide: https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/Tutorial.md

The lyric language rule under "Lyrics field" comes from harvest item comfyui-wiki-acestep (https://comfyui-wiki.com/en/tutorial/advanced/audio/ace-step/ace-step-v1, a guide to ACE-Step V1, read 2026-12-08 beside ComfyUI's 1.5 text encoder; R-20261208-1).

## Caption (ComfyUI `tags`, REST `prompt`)

Hard limits: caption 512 characters, lyrics 4096. `duration` -1 lets the model size a vocal song from its lyrics (ACE-Step 1.5 docs, 2026-12-05).

Dimensions the model reads: style/genre, emotion, instruments, timbre texture, era and
production, vocal character, speed/rhythm feel, structure hints ("fade-out ending", "slow build").

- Comma-separated tags work well. Aim for 4+ dimensions, 15-35 tags.
- Repeat the most important element in other words ("solo flute ... single melodic line ...
  unaccompanied") so it survives.
- Contradictions get fused badly: "dark ambient" plus "happy pop" gives mush. Put contrast in time
  (sections or separate movements).
- Over-stacked tags can be sung as lyrics in vocal tracks. Keep vocal captions lean.
- Write the caption yourself. The planner's main job is audio codes, and the maintainer points people at custom mode or a bigger model for words; its "Enhance Caption" and simple mode have changed genre and language in several reports (issues #424, #677).
- EDM and house captions can sit on one chord for minutes. Adding "evolving sections, varied and moving chord harmony" fixed it in one user's A/B test, while seed, strength and guidance did not (discussion #1268; small sample, not tried here).
- A chord progression in the caption or lyrics gives no reliable bar-level control, says the maintainer (issue #1277). For exact chords use notation and `mw.py render`, then cover.
- Leaving an instrument out by asking is unreliable (discussion #1071, one report): name what plays instead.
- Prose works as well as tags. Upstream's tutorial says the format hardly matters, and all 200 text2music example prompts it ships have prose captions (median about 220 characters). None of them carries a tempo, and none names something to leave out: for no voice, "instrumental" is the word upstream's description parser and planner genre list know, and "no vocals" is in neither. A hosted service's guide that calls prose a mistake, caps a caption at 12 keywords or puts the bpm in the tags is describing its own front end (R-20261208-2; counted in text, not heard).

Examples that a listener kept:

```
melodic mid-tempo electronica, clean bright electric guitar melodies, warm analog synth pads,
round bass, organic electronic drums, sunny, nostalgic, hopeful, hi-fi, polished, smooth,
expressive flute lead throughout, instrumental
```
(bpm 96-112, major keys, 180 s, six sections ending "[Outro - fade out]")

```
solo flute, unaccompanied Native American cedar flute, shakuhachi-inspired breathy wooden tone,
single melodic line, pentatonic melody, ornamental grace notes, gentle breath vibrato, long
sustained notes with pauses, natural canyon reverb, intimate close-miked recording, meditative,
serene, spacious, contemplative, instrumental
```
(66 bpm, A minor, 60 s; one of three seeds still slipped a low drone under the flute: re-roll seeds)

## Lyrics field (`lyrics`)

Lint before the first render: `python skills/musicwright/scripts/promptlint.py --caption "..." --lyrics-file L --duration S --recipe R` (tempo or key in the caption, stacked tag modifiers, stretched vowels, Latin-script lines outside 6-10 syllables, cfg on turbo, lyrics sung faster than 3 syllables a second).

- Lyric length: fit the lyrics to the duration. Upstream's 200 example songs sing a median 0.9 syllables a second over the whole take (English 0.6 words a second) and only 4 go past 3; a community guide's 2-3 words a second is three to five times that, so do not follow it. `gen` warns past 3 a second (its default duration is 120 s), and promptlint does with `--duration`. One of ComfyUI's seven 1.5 templates trips it: 57 sung lines in 120 s, a structure upstream's songwriting skill sizes at 180 s or more (R-20261215-1; counted, not heard).

- Instrumental: `[Instrumental]`, or a section map such as `[Intro - guitar swells]` blank line
  `[Groove - drums enter]` ... `[Outro - fade out]`.
- Tags the model knows: [Intro] [Verse] [Pre-Chorus] [Chorus] [Bridge] [Outro] [Build] [Drop]
  [Breakdown] [Instrumental] [Guitar Solo] [Piano Interlude] [Fade Out] [Silence]; one modifier
  after a hyphen.
- Non-English vocals: write the lyrics in the language's own script and send its code with `mw.py gen --language ja` (one of 50 codes, or `unknown`); that is the usual 1.5 form. It sets `language` on the ComfyUI text encoder, which otherwise sends `en`, and `vocal_language` with `use_cot_language` false on REST, where the planner guesses when no code is sent. `gen` warns when the script and the code disagree. A song may mix languages. Guides to ACE-Step V1 (the 3.5B model) say to romanise each line and start it with a code (`[zh]wo3...`, `[ko]...`): that feeds V1's lyric tokenizer. In 1.5 the per-line code is rare, not absent: 6 of upstream's 200 `examples/text2music` prompts (5 of 51 Chinese, 1 of 21 Korean; commit ca1e85f) are romanised lines that each start with `[zh]` or `[ko]`, beside the language field, and 93 of the 103 Chinese, Japanese and Korean examples are in the language's own script. ComfyUI's 1.5 encoder has no step for the code and passes such lines on as written, so `gen` names them in a warning and still renders (R-20261208-1, count from R-20261208-2; read from source and counted, neither form sung or heard here). Japanese: all 27 of upstream's Japanese-script examples keep their kanji; a community guide's kana-only lyrics pin the readings and are unheard here (R-20261216-1). Stretched vowels ("feeeling") are unreliable: often ignored or mispronounced (ACE-Step 1.5 docs, checked 2026-12-05; upstream advice, untested here).
- Vocals: 6-10 syllables a line, sections tagged, 50+ languages; stressed syllables on strong
  beats (musicwright-compose: vocabulary.md, "Lyrics that sing").
- Tags that say who plays carry the arrangement: `[Intro - pad and kick only]`, `[Build - layers
  enter]`, `[Breakdown - drums drop out]`, `[Drop - full band]`, `[Outro - layers leave in reverse
  order]`, with the outro mirroring the intro. From the arrangement books (DeSantis ch. 72, 75);
  not yet compared against mood-only tags in a listening test here.
- For a real ending inside one render, ask for 10-15 s more than the target and name the ending in the caption; an exact `duration` cut off mid-fade twice in one user's test (discussion #1268).
- An ending holds up better as its own short render with an ending in its caption, joined with
  `mw.py join`, than as a trim of a render that just stops.
- How much section tags steer is disputed: they helped 3-minute instrumentals, but did not shape
  a 48 s mood arc or a 2-minute loudness curve. Shape short cues in post.
- How upstream writes tags: in its 200 text2music examples 1,704 of 1,710 section tag lines start with a capital, and beyond the list above they use `[Build-up]` (9 times, `[Build]` 5), `[Instrumental Break]` (34), `[Hook]`, `[Post-Chorus]`, `[Final Chorus]` and free ending tags such as `[Song ends abruptly]`. `[inst]` never appears as a section; the REST server takes it, or `[instrumental]`, to mean an instrumental only when it is the whole lyrics. A hosted guide's all-lowercase tag list is its house style (R-20261208-2; counted in text, not heard).

- Upstream's songwriting skill lists vocal tags such as `[whispered]`, `[falsetto]`, `[raspy vocal]`, `[harmonies]`, says uppercase lines sing harder and parentheses mark background vocals, and keeps matching lines within 1-2 syllables. No results shown; not tried here. A songwriting text disagrees on the last: syllables between stresses barely matter and unmatched lengths carry meaning (Pattison ch. 14, 18). Neither view is tested here.
- Picking sung takes: screen with `mw.py lyriccheck`, not upstream's Gradio "Auto Score". Its lyric-alignment score reads the model's own cross-attention, the kind of signal 1.5's training rewarded, so the model grades what it learned to raise; REST and ComfyUI do not return it anyway (R-20261215-2; read, not measured).

## Parameters (ComfyUI graph)

| Node / field | Default (`acestep-xl-sft`) | Effect |
|---|---|---|
| KSampler cfg | 4.5 | adherence vs harshness; 7 is the template default and can sound harsh |
| sampler / scheduler | er_sde / linear_quadratic | smoother than euler/simple at the same steps |
| steps | 50 | XL sft/base; turbo uses 8 |
| ModelSamplingAuraFlow shift | 3.0 | higher = firmer, lower = looser |
| planner (clip_name2) | qwen_1.7b_ace15 | 0.6B fast, 4B smarter but crowds a 16 GB card beside the XL DiT |
| LM cfg_scale | 2.0 | raise to 3 when the caption is ignored |
| LM temperature | 0.85 | 1.0 for more variety |
| bpm, keyscale, timesignature | set by brief | bpm is an anchor, not a click: expect +-2 bpm, so measure (`mw.py pulse`) before lining a take up with other material; common keys (C G D Am Em) hold best. 30-300 bpm accepted; extremes unstable; 4/4 most reliable. Set keyscale even when it does not matter to the brief: it cleared major against minor clashes between parts in one user's test (discussion #1268) |
| infer_method | ode | ode is deterministic; sde adds variety on a locked seed (REST `--set '{"infer_method":"sde"}'`) (ACE-Step 1.5 docs, checked 2026-12-05; upstream advice, untested here) |
| duration | 10-600 s | 2-4 min is the stable zone |

## Control map: change only the wrong level

| Level | Controls | Use when |
|---|---|---|
| global | caption (`tags` / `prompt`), style words, bpm, keyscale, LM temperature | the whole take is off-brief |
| per section | section tags in `lyrics`, `repaint` with `--start`/`--end` | one passage is wrong, the rest is kept |
| per stem | `lego`, `complete`, `extract` with `--track` ([acestep-rest.md](acestep-rest.md)) | one part is wrong or missing |

Fix at the narrowest level that is wrong: re-captioning a whole take to mend one bar throws away
what worked (after Foster, *Generative Deep Learning* 2e, ch. 11, on separate control levels).

## Timing (16 GB RTX 5060 Ti)

XL sft: about 80-100 s per 180 s track; 60 s takes in well under a minute each once loaded; a
600 s track about 10 min. The first job after a server start also loads about 10 GB of weights.
If the planner crawls (about 1.6 s per token in the server log instead of about 0.1), VRAM is
degraded: restart ComfyUI when nobody else is using it, then requeue.

## Audio as input

- Timbre/style reference (ComfyUI, native): LoadAudio → VAEEncodeAudio → `ReferenceTimbreAudio`
  between the text encoder and the KSampler, with `generate_audio_codes` false. Copies the sound,
  not the melody. Untested here.
  Upstream's REST pipeline loops a clip shorter than 30 s and builds its reference from random 10 s pieces of the start, middle and end, averaged over time, so choose at least 30 s that sound the same throughout (trim intros and breakdowns) and expect timbre, not tune. Whether the ComfyUI node samples the same way is unchecked.
- Cover, repaint, extend, extract: REST server ([acestep-rest.md](acestep-rest.md)). In ComfyUI: cover and repaint on the XL recipes, extract on `acestep-xl-base` (`mw.py gen --recipe acestep-xl-base --task extract --src mix.wav --track drums`) through the MW nodes vendored in `comfy_nodes/musicwright_nodes/acestep15` (MIT, from ComfyUI_RyanOnTheInside). 15 s warm for 30 s. The source must hold the part: on a mix with no clear drums or vocals both takes came out nearly the same (correlation 0.97); on a punk mix with both they separated (0.02) and a listener rated each as mostly that part alone (2026-11-03), though near the end of the drums the cymbals sounded a little too much like a synth note, heard as a leak (2026-11-04), so listen to the end of a take before relying on it. Cover follows the source's semantic hints unless `--strength` is given (MWAceStep15CoverGuider; see acestep-rest.md). For someone who works in ComfyUI itself: Browse Templates > musicwright_nodes holds the three as ready-made workflows (load a song, describe it, Run; the length is read from the file) once `comfy_nodes/musicwright_nodes` is in `custom_nodes` and ComfyUI was restarted.
- Cover keeps structure and feel, not the tune: the maintainer says it does not preserve a melody note for note (issue #972), and users report either a near copy or a different song (discussions #1250, #1252). To keep a melody, try the hint cover, compare strengths on one seed, and judge by ear. A chroma or alignment score cannot settle it: it reads harmony, not the sung line, and has no accepted threshold for one pair, only rankings across a set (Müller 2nd ed., 7.3). Pitch tracking assumes one lead line, and overlap and strong upper harmonics trip it (8.2), so a failed match on a dense mix proves little. YuE2 has a route built for it: ComfyUI's `audio_yue2_music_cover` template transcribes the melody with SheetSage2 into an editable ABC score, then sings new style and lyrics over it (non-commercial terms for companies): `mw.py gen --recipe yue2-3b-int8 --task cover --src FILE --lyrics-file L --caption STYLE`, no listener verdict yet.
- Only use reference audio the user owns or has licensed.

## More fixes

Moved from the SKILL.md cheat-sheet (ACE-Step XL).

| Problem | Change |
|---|---|
| loops on itself or wanders off | temperature ladder: hold the seed, try LM temperature 0.7, 0.85, 1.0, then change the seed (low = safe, loopy; high = wanders) |
| a reference or cover was used | before release, transcribe both (`mw.py transcribe`) and compare melodic contours and note n-grams; a long shared run is a copy |
| any cue going out, no reference used | listen for a tune you already know before release; models trained on little music can return a training track (Hands-On GenAI ch. 9, unverified); if one shows, change seed or caption |

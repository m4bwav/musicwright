# Research: musicwright-generate

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The first research pass is in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: AI music generation: models, licences, hosted APIs, ACE-Step and MiniMax prompting and parameters, re-roll strategy. Tier `fast`. Last refresh 2026-10-17; next due per `evergreen.json`.

## Current understanding

- ACE-Step 1.5 (2B, XL 4B) is MIT and its model card allows commercial use of outputs; XL sft through ComfyUI peaks about 12.9 GB on 16 GB; v0.1.8 (2026-05-18) is the latest release. Confidence high (R-013, R-014).
- MiniMax Music 3 open weights (2026-08) run natively in ComfyUI; licence needs on-product attribution and AI disclosure, free under USD 20M revenue (R-011, R-012).
- YuE2 (native nodes, ABC score layer) and Stable Audio 3 (licensed data, loops and SFX) are the next local engines to measure; neither is measured on 16 GB yet (R-015, R-021).
- Hosted: Lyria 3.5 USD 0.08 a song with SynthID; ElevenLabs Music USD 0.15 a minute, Enterprise needed for film, TV and studio games; Suno has no public API and caps downloads; Udio downloads are off (R-001 to R-009).
- Adding a part to an existing track: ACE-Step `lego` on a base checkpoint through the REST server (`mw.py gen --task lego --src --track`); native ComfyUI cannot. Source tasks must run with the planner off and, on base checkpoints, with DCW off (R-20261017-4, R-20261017-5, R-20261017-6). Lego plays along with the lead rather than answering it; `duck --stem` keyed by the lead shapes the answer, and a listener kept that route (R-20261017-6).
- Prompting: caption = sound, lyrics/sections = time; tempo and key in their fields; one caption holds one colour, so mood arcs are rendered as movements; cfg 4.5 er_sde linear_quadratic was preferred over cfg 7 euler by a listener (ACE-Step tutorial; local verdicts).
- Ownership: purely AI output is not copyrightable in the US; vendor 'you own it' clauses are contract terms (R-085, R-086).

## Open questions

- YuE2 and Stable Audio 3 Medium VRAM and time on 16 GB.
- MiniMax Music 3 against ACE-Step XL in a listening test.
- Can a caption or setting make lego answer in the rests rather than play along? (R-20261017-6: it plays along; ducking shapes the answer afterwards.)
- Tencent SongGeneration and SongBloom licences and homes.

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last refresh.

Subject:

- github.com/ace-step/ACE-Step-1.5 releases, docs/en/Tutorial.md and API.md; huggingface.co/MiniMaxAI/MiniMax-Music3; github.com/multimodal-art-projection/YuE; stability.ai news
- ai.google.dev/gemini-api/docs/music-generation and /pricing; elevenlabs.io/pricing/api; suno.com/pricing and /legal/terms
- `AI music lawsuit OR settlement OR licensing 2026` (Suno, Udio, GEMA); copyright.gov/ai
- Forums: github.com/ace-step/ACE-Step-1.5/discussions and issues; ComfyUI discussions (audio)

Tooling:

- `path:SKILL.md "AI music generation"` on GitHub code search, sorted by recently updated; `npx skills find "AI music generation"` and skills.sh weekly installs
- `https://registry.modelcontextprotocol.io/v0/servers?search=AI music generation`; fallback `"AI music generation" mcp server site:glama.ai OR site:pulsemcp.com`
- `"AI music generation" skill OR plugin OR "mcp server" 2026 site:github.com`; supersession sweep `"AI music generation" skill deprecated OR archived 2026`

Practice:

- `"claude code" OR codex OR cursor "AI music generation" "my workflow" 2026`; hn.algolia.com `search_by_date?query=AI music generation`
- Reddit r/aimusic, r/WeAreTheMusicMakers, r/gamedev RSS (reading through RSS only)

Testing:

- `music generation benchmark OR evaluation 2026` (SongEval, WildSongBench, MusicCaps)
- local timing and VRAM runs recorded in the ledger

Best sources: model cards and repos, vendor pricing and terms pages, court and regulator pages; trade press only as leads. Noisy: SEO 'best AI music generator' listicles and scraped directories.

## Findings log

### R-20261115-1 · 2026-11-15 · Quiet check

- Summary: no new ACE-Step 1.5 release or successor model found since 11-03; nothing new on MiniMax, Lyria or licensing in the searches run. Tooling: nothing new. Testing: nothing new.
- Track: subject, tooling, testing
- Sources: https://github.com/ACE-Step/ACE-Step-1.5
- Magnitude: 0
- applied: none

### R-20261103-1 · 2026-11-03 · Quiet check

- Summary: ACE-Step-1.5 still at v0.1.8; no MiniMax Music successor; nothing new on YuE2 or ComfyUI audio nodes; Suno/Udio unchanged (no API, Udio downloads off). ElevenLabs Music list price still USD 0.15/min (a 50% OpenRouter launch discount ended 2026-10-19). Aggregator lists Stable Audio 3.0 hosted at USD 0.26/generation and Google tiers as 'Lyria 3 Pro' (USD 0.08/song) and 'Lyria 3 Clip' (USD 0.04/30 s): open question whether the main file's 'Lyria 3.5' name is right; confirm on ai.google.dev pricing. Tooling: nothing new. Testing: CMI-RewardBench v2 (arxiv 2603.00610) shows Gemini-2.5-Pro under 80% agreement with human preference, so LLM judges of takes stay a pre-sort only.
- Track: subject, tooling, testing
- Sources: github.com/ace-step/ACE-Step-1.5/releases; cometapi.com/ai-music-api-pricing; openrouter.ai audio collection; arxiv.org/html/2603.00610v2
- Magnitude: 0.15
- applied: none (note only)

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20261106-6 · 2026-11-06 · Pattison against the syllable-matching note
- Summary: Pattison, *Writing Better Lyrics* ch. 14, 18 says syllables between stresses barely matter and unmatched line lengths carry meaning, against upstream's matching lines within 1-2 syllables. Untested on either side. minimax3.md now says to mark stresses in writing, since an agent cannot read aloud.
- Track: practice
- Sources: the book, by chapter
- Magnitude: 1
- Applied: references/acestep.md (Lyrics field), references/minimax3.md

### R-20261017-6 · 2026-10-18 · Lego on base checkpoints: DCW, base against XL, percussion over free time
- Summary: (1) On ACE-Step servers that force DCW on, lego on a base checkpoint returns noise (issue #1259); PRs #1273 and #1282 resolve DCW from the model config and expose `dcw_enabled` in the API, so mw.py sends `dcw_enabled: false` for base-only tasks and the server should be at or after commit ca1e85f. (2) After the fix, lego on the 2B base returns the new part alone and centres on the source's tonal centre (the flute source sat in D although A minor was asked for). It does not answer in the rests: the part is about as loud in the lead's rests as under its notes, follows the lead's dynamics and plays on into the lead's silent tail. Ducking the part under the lead (`duck --stem`, ratio 3, threshold 0.02, attack 80 ms, release 700 ms) moved it about 4-5 dB toward the rests (`mw.py answer`: -4.8 dB to -0.4 dB for the kept seed). mw.py's REST route reproduced a direct-API take for the same seed. (3) XL base with `ACESTEP_OFFLOAD_TO_CPU=true` on a 16 GB card: 530 s for three 60 s takes including the load, peak 13.5 GB; one of its three seeds held a single tone for the whole take. 2B base: 16-25 s per 60 s take, peak 7.5 GB. (4) Percussion lego over a free-time solo invents its own grid: with bpm 66 in the metadata one seed held a steady 66 bpm, one was gridded at another tempo, one was sparse; without bpm it chose 83-112 bpm. No take followed the lead's note onsets better than chance (`mw.py pulse` reads the solo as no pulse). A beat under a free-time take needs a tempo-locked base (re-render the lead at a fixed bpm) or accents placed on phrases. (5) A listener kept both the plain and the ducked mix of the 2B base seed 8101 (the ducked one best) over the other seeds and over a part rendered without the source (which pulled in a bass and rhythm section or ignored the lead's breaths).
- Track: testing
- Sources: https://github.com/ace-step/ACE-Step-1.5/issues/1259, https://github.com/ace-step/ACE-Step-1.5/pull/1273, https://github.com/ace-step/ACE-Step-1.5/pull/1282, local runs 2026-10-17/18 on a 16 GB RTX 5060 Ti (ledger and verdicts in the owner's studio)
- Magnitude: moderate (a server-version requirement, a new step for adding a part, a kept recipe)
- Applied: C-20261018-1

### R-20261017-5 · 2026-10-17 · Adding a part to an existing track: routes
- Summary: ACE-Step 1.5 `lego` on a base checkpoint is the only open route found that generates a new stem conditioned on the user's own audio. Tasks by checkpoint: turbo and sft do text2music, cover and repaint; only `acestep-v15-base` (2B, 4.79 GB on Hugging Face) and `acestep-v15-xl-base` (4B, 19.95 GB as fp32 shards; about 10 GB as Comfy-Org's bf16 file) do `extract`, `lego` and `complete`. The docs put XL base at 24 GB or more; on 16 GB it needs CPU offload. REST fields: `task_type`, `track_name` (one of woodwinds, brass, fx, synth, strings, percussion, keyboard, guitar, bass, drums, backing_vocals, vocals; a flute is `woodwinds`), `track_classes` for complete, `repainting_start`/`repainting_end` as the window, `audio_cover_strength` for cover, `model`, `inference_steps` (server default 8, base wants 50), `guidance_scale` (default 7.0). The server refuses absolute `src_audio_path` values outside its temp folder, so the source is uploaded as multipart field `src_audio`; the other fields can travel as one JSON `param_obj` form field. Native ComfyUI has no source tasks: `ReferenceTimbreAudio` only attaches timbre latents, and the Comfy tutorial says cover and repaint are not supported. ComfyUI_RyanOnTheInside has `ACEStep15NativeLegoGuider` (needs a restart and a base file in ComfyUI's format); ComfyUI-AceMusic wraps ACE-Step v1 and has no lego. YuE2 edits regenerate the whole recording (CC BY-NC weights); Stable Audio 3 inpaints and continues but has no stem conditioning; MiniMax Music 3 takes no audio. Hosted: Suno Studio (Premier) adds parts to imported audio; ElevenLabs inpainting replaces sections and does not layer; Lyria takes no audio; Udio downloads are off. Lego history: noise and unsynced output in issues #311, #369, #1048, #1255; fixes #810 (2026-03) and #1287 (2026-08-16).
- Track: subject
- Sources: github.com/ace-step/ACE-Step-1.5 docs/en/INFERENCE.md (Lego, Complete), docs/en/API.md, docs/en/Tutorial.md (DiT selection), acestep/constants.py (TRACK_NAMES, TASK_INSTRUCTIONS), acestep/api/http/release_task_audio_paths.py; huggingface.co/api/models/ACE-Step/acestep-v15-base and -xl-base; docs.comfy.org/tutorials/audio/ace-step/ace-step-v1-5; github.com/ryanontheinside/ComfyUI_RyanOnTheInside; github.com/hiroki-abe-58/ComfyUI-AceMusic; help.suno.com/en/articles/7940161; elevenlabs.io/docs/eleven-api/guides/how-to/music/inpainting (all checked 2026-10-17)
- Magnitude: moderate (new capability: mw.py gen --task)

### R-20261017-4 · 2026-10-17 · Lego ignores the source when the planner runs (before #1287)
- Summary: with `thinking` true, servers older than ACE-Step PR #1287 (merged 2026-08-16) let the 5Hz LM write audio codes from the text alone for `lego` and `complete`; those codes pre-empt the source ("Audio codes provided, ignoring src_audio"), so the new part never hears the track. #1287 skips the LM for both tasks as an interim default. A client can get the same effect on any server version by sending `thinking: false` with `use_cot_caption` and `use_cot_language` false; mw.py does this for every source task.
- Track: subject
- Sources: github.com/ace-step/ACE-Step-1.5 commit 14c0211 (PR #1287) message and tests (checked 2026-10-17)
- Magnitude: moderate

### R-20261017-3 · 2026-10-17 · Recipe check on a solo-instrument brief
- Summary: Three seeds of the default XL recipe for an unaccompanied flute: two came out solo, one added a low drone. Seed variance, not the caption, decided it; keep the fish-then-lock workflow.
- Track: testing
- Sources: local run 2026-10-17
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261017-2 · 2026-10-17 · Tooling: official vendor skills and MCP servers
- Summary: ElevenLabs ships an official music skill and MCP (music_v2_5); MiniMax ships an MCP; ace-step publishes ace-step-skills; calesthio/generative-media-skills covers several providers. Every Suno MCP is unofficial. See research 02 R-131 to R-136.
- Track: tooling
- Sources: https://github.com/elevenlabs/skills, https://github.com/ace-step/ace-step-skills
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261017-1 · 2026-10-17 · Model landscape, first pass
- Summary: Full table of models by task, licence, 16 GB fit and ComfyUI support, plus legal and platform rules: ai-docs/research/01-models-landscape.md (R-001 to R-097). Changes to earlier local notes: ACE-Step 1.5 is MIT, not Apache 2.0; MiniMax Music 3 is open weights under its own community licence, not CC BY-NC.
- Track: subject
- Sources: https://github.com/ace-step/ACE-Step-1.5, https://huggingface.co/MiniMaxAI/MiniMax-Music3/blob/main/LICENSE, https://ai.google.dev/gemini-api/docs/music-generation
- Magnitude: n/a (initial)
- Applied: C-20261017-1


### R-20261102-2 · 2026-11-02 · Sources pass 2: Essentia, MidiTok, AudioCraft, Stable Audio API

- Essentia: PyPI still ships only 2.1b6 dev builds; AGPL rule in models.md stands; nothing it adds over librosa and beat_this for mw.py today.
- MidiTok 3.1.0 (Python >=3.10): a tokenizer for training symbolic models; no use in a plugin that does not train. No change.
- AudioCraft 1.3.0: MusicGen weights still CC BY-NC; models.md row correct. No change.
- Stable Audio 3 Large: API-only; resellers list about USD 0.02 a take (WaveSpeed text-to-audio, async poll). Stability's own price page not found. Added to the models.md row.
- Hugging Face transformers audio docs: not read this pass (moved to pass 3).


### R-20261102-3 · 2026-11-02 · Sources pass 3: Hugging Face transformers audio docs, IT-JIM blog

- transformers text-to-audio docs: the `"text-to-audio"` pipeline now leads with speech models (CSM, Dia, Bark, VITS); its install line needs `torchcodec`, matching research 04's torchaudio 2.9 note. MusicGen through transformers carries the same CC BY-NC weights as AudioCraft. No change.
- IT-JIM blog: no post on ACE-Step, LeVo or YuE found by search; the list's claim is unverified. Skipped.
- Gap noted, not acted on: LeVo (Tencent SongGeneration) is absent from models.md; a SongEval leaderboard (wizwand.com) puts it level with YuE. Add a row only after its licence and a local run are checked.

### R-20261102-4 · 2026-11-02 · Sources pass 4: Torin Hopkins, MusicMakerApp, Kingy AI

- Torin Hopkins (CU Boulder ATLAS): a researcher (AIMC 2023 papers on AI jam partners, AR drumming), not a resources page; nothing on model use or prompting. Skipped.
- MusicMakerApp: a hosted Suno-style text and lyrics to song app; no "Creation Lab" or vendor prompt guide found. Skipped.
- Kingy AI (kingy.ai): tool profiles and video summaries of Suno, Udio, Mureka, Musick AI, MusicGen; self-described as partly sponsored. Nothing the hosted-model notes lack. No change.

### R-20261102-5 · 2026-11-02 · Sources pass 5: Artlist, Mubert, Artificial Analysis

- Artlist help and blog: text-to-music runs Google Lyria 3; prompt template genre + mood + instruments + tempo/energy + structure + use case (matches the caption guidance); licence per plan, official licence text not found. Row added to hosted.md.
- Mubert: API v3 with Company_ID and License_Token, 150+ channels; royalty-free and sub-licensing claimed by the vendor (github.com/MubertAI/skills, mubert.com blog). Third-party tutorials still show the retired v2 endpoint. Row added to hosted.md.
- Artificial Analysis Music Arena v1.1 (instrumental): Suno v6 1148 leads, Lyria 3.5 1078, Stable Audio 3 Large 1014, MiniMax Music 3.0 1000; ACE-Step and YuE absent. Added as an outside ranking in hosted.md, dated.

### R-20261102-7 · 2026-11-02 · Sources pass 7: awesome-ai-music lists, r/ArtificialInteligence

- GitHub lists: Curated-Awesome-Lists/awesome-ai-music-generation (503 stars, mostly old research repos) and wildminder/awesome-ai-music (per-model pages with ComfyUI node packs, quants and LoRAs; the better index). New to models.md, each checked at its repo or HF card: DiffSynth-Music (Apache 2.0, control templates on ACE-Step 1.5), acestep.cpp and the official acestep.vst3 (MIT), ACE-Step Transcriber (MIT). Neither list names a ComfyUI node pack with ACE-Step extract, so item 7 extract is unchanged.
- r/ArtificialInteligence search RSS for music (top of month) returned nothing. Hugging Face audio discussions skipped: no single forum; the per-model community tabs are covered by the model checks.

### R-20261102-8 · 2026-11-02 · Sources pass 8: Gearspace, Kaggle, Stability audio news

- Gearspace AI subforum and Kaggle audio forums: searches found no relevant threads (KVR threads instead, opinion only). One vendor-blog figure (raw Suno export near -11 LUFS short-term against -7 to -8 for a commercial rock master) adds nothing the produce loudness presets lack.
- Stable Audio 3 (released 2026-05-20, arXiv 2026-05-18): the Medium HF card says it supports inpainting and continuation, through stable-audio-tools `generate_diffusion_cond_inpaint`; the card shows no mask input and no ComfyUI route. Added to the models.md row as a possible second repaint route, untested.

### R-20261102-9 · 2026-11-02 · Sources pass 9: Meta AI, Google Magenta, Hugging Face audio posts

- Meta AI: no audio or music model since AudioCraft/MusicGen; the MusicGen row (CC BY-NC weights) stands.
- Google Magenta: Magenta RealTime 2 (2026-06-04, google/magenta-realtime-2, CC BY 4.0, 2.4B Base and 230M Small, 48 kHz stereo, ~200 ms control latency, text/audio/MIDI steering) is already in models.md; HF API confirms the licence tag. Lyria stays hosted only.
- Hugging Face blog: no 2026 music post found. LeVo 2 (Tencent SongGeneration v2-large, released 2026-03-01) surfaced again; its licence is a custom Tencent file ("Other" on HF) that could not be read (GitHub 404, HF 401 without login), and third parties disagree on commercial use. No models.md row until the licence is read from the source.

### R-20261102-10 · 2026-11-02 · Sources pass 10: OpenAI research, Sound on Sound, Music Business Worldwide

- OpenAI: no released music model; only October 2025 reports (The Information) of one in development (text and audio prompts, Juilliard score annotation). No models.md row.
- Sound on Sound: no AI mastering or separation article surfaced; search returned vendor blogs only. No change.
- Music Business Worldwide: Udio licensed by UMG (2025-10), Warner (2025-11), Merlin, Kobalt (2026-04) and NMPA (2026-06); Sony none; downloads still off, licensed platform not launched (2026-11). Suno: Warner deal 2025-11 (licensed models promised in 2026), UMG and Sony talks stalled (FT 2026-04). hosted.md Udio and Suno rows updated.

### R-20261102-11 · 2026-11-02 · Sources pass 11: Towards Data Science audio, Synthtopia

- Towards Data Science: the music and audio pieces found are 2023-2024 explainers (Landschoot's audio diffusion intro and Tiny Audio Diffusion, a MusicLM overview); nothing on current models. No change.
- Synthtopia: AI items are instruments and synth tools (SPIN on MusicGen, Combobulator, sonicLAB Fundamental 4.1 with text-to-preset and an MCP server, MicroMusic), not music generators. No change; group 4 blogs done.

### R-20261105-1 · 2026-11-05 · Round two, group 7: ACE-Step community

Read: 13 of the 70 most-commented issues (400 listed), 11 of 112 discussions, DCW.md and the start of ALT_VAE.md, and keyword scans (not full reads) of Tutorial.md, the Musician's Guide and INFERENCE.md.

- Issues #424, #677: planner rewrites captions; #1277: no chord control; #972, discussions #1250, #1252: cover does not keep a melody. Into acestep.md.
- Discussion #1268 (one user's A/B day, 1-3 runs per condition, Apple Silicon): static harmony on EDM captions, keyscale clearing clashes, duration padding. Into acestep.md as reports, untested here. Also, not added: `use_adg` is implemented for xl-sft though docs say base only; INFERENCE.md gives shift both ways for sft, and seeds outweighed it; `retake_seed` with `retake_variance` 0.3 explores near a good seed. Candidates if the REST route needs them; `--set` can already pass them.
- Issues #1259, #1288, #1299: noise from sft and base through ACE-Step's own pipeline is DCW, fixed by #1273 and #1282. ComfyUI was unaffected. Fits the ComfyUI-first ruling.
- Discussions #1256, #1364: rights questions unanswered by maintainers. The repository LICENSE, two model cards and the Space LICENSE are MIT with no output clause; the clause the askers quote was not found, and may sit somewhere not read. Noted in licences.md.
- ALT_VAE.md: ScragVAE, an MIT community VAE selectable on the Python route. Discussion #1366: latent-init reference in ComfyUI matches the cover denoise route. No change; ScragVAE is a listening-test candidate. Discussion #1372 is a vendor's demo: skipped. Issue #1280: the maintainer says the project is still maintained; latest tagged release v0.1.8, 2026-05-18, against commits since.
- Not read: the remaining issues, mostly install, LoRA and GPU reports; LoRA training is outside the skill.

### R-20261105-2 · 2026-11-05 · Round two, group 8: ComfyUI music

Read: docs.comfy.org ACE-Step 1.5 page and blog post (first part of each, mostly launch claims); templates audio_ace_step1_5_xl_sft and _xl_base, audio_yue2_music_cover, audio_stable_audio_3_medium, audio_minimax_music_3; READMEs of ace-step/ACE-Step-ComfyUI and jeankassio/ComfyUI-AceStep_SFT (first part plus a keyword scan); descriptions of the two most-downloaded Civitai workflows through its API.

- Recipes against templates: steps, shift, sampler and encoder settings match for MiniMax, Stable Audio and YuE2. The ACE-Step `acestep-xl-sft` differences (cfg 4.5, er_sde) are deliberate; `-classic` is the template. XL base template cfg is 6, the extract recipe 7: not tested, no change.
- YuE2 cover through SheetSage2 (1.29 GB encoder) answers the melody complaint in R-20261105-1. Build candidate for `mw.py gen`; needs the download and a listening test.
- Stable Audio 3 reprompt template gives a caption shape: into models.md. May bear on its missed calm brief; untested.
- ComfyUI-AceStep_SFT (MIT) claims closer parity with the official pipeline: the official silence latent instead of core's approximation, a float32 schedule, APG guidance, `lm_codes_strength`. Its own checks are bit-identity and speed, not quality. Installing runs downloaded code, so it waits on the owner; a blind pair against `acestep-xl-sft` would decide it.
- ACE-Step-ComfyUI is a client for a cloud or local server, not native nodes: not useful beside the current route.
- Civitai descriptions gave no settings with evidence. OpenArt and RunComfy answered but were not read; comfyworkflows.com did not respond.

### R-20261105-3 · 2026-11-05 · Round two, group 9: Reddit

Read through RSS, top of month and year: r/comfyui, r/StableDiffusion and r/LocalLLaMA (music search), r/SunoAI, r/udiomusic, r/mixingmastering, r/audioengineering, r/GameAudio, r/WeAreTheMusicMakers. All active. 718 entries; titles filtered, about 15 post bodies read. RSS carries no comments, so advice in replies was not seen, and several posts were link-only. Three yearly feeds needed a slower retry after HTTP 429.

- YuE2 is the month's most-posted local music model: several free studios and node packs, with an editable score, separate music and sound seeds, your own MIDI or score, and lyrics sung as written. All are makers' claims. It supports building the melody-cover candidate in R-20261105-2.
- models.md still said YuE2 was unmeasured at 24 GB, though int8 was measured here on 2026-11-02: corrected.
- Mixing and game-audio feeds: common questions already covered by the produce and game skills. No new numbers; no skill change.
- Everscout: no beat covers AI music. See HANDOFF.

### R-20261106-7 · 2026-11-06 · Wider blind test of the SFT pack

`acestep-xl-sft` against `acestep-xl-sft-pack`, three captions and two seeds, 60 s, levels matched, one listener. Calm: pack slightly and clearly (the other route had "a slight background note/noise"). Combat: pack clearly twice (the other route "too repetitive", "a little harsh"; it also measured about 2 LU louder with peaks to +0.4 dBTP before matching). Town: no difference, then the other route slightly (both "a little tinny"). Endings: both calm pairs "stop early"; a town take stopped a couple of seconds short. Numbers agree: pack calm 5202 ends with 9.25 s of silence, and three of the other calm takes hold gaps starting between 51 and 55 s.

Caveat: the pack was side B in all six pairs, and the shared-level pair kept its given order too. Seeds came from os.urandom, the shuffle is fair (49% swaps in 2,000 draws) and correlation with the sources confirmed the keys (1.0 against about 0), so this was chance, about 1 in 128, but an order effect cannot be ruled out. The listener did not always pick B and gave concrete reasons.

### R-20261106-2 · 2026-11-06 · Listener answers: SFT pack pair, YuE2 cover

- SFT pack against `acestep-xl-sft`, same model, seeds 5101 and 5102, one caption, clips matched at -16 LUFS: the pack clearly on 5101 ("A is close but its not as good and stops early"), slightly on 5102. The agent's prior was no difference. Limits: the pack was side B both times, so a side bias is not ruled out, and pack and core settings differ, so the cause is not isolated.
- Early stops are measured too: recipe takes fall to about -35 LUFS or lower before 60 s; pack takes run to the end without a fade (last tenth -19.5 and -14.2 LUFS).
- `mw.py gen --recipe acestep-xl-sft-pack --seeds 5101` decoded to the same audio (MD5) as the heard pack take, so the recipe reproduces it.
- YuE2 cover: "tune carries over and it sounds good" for the better of two takes (which one was not asked), against a guess of tune carried but weak. The 0.96 score match predicted the tune, not the quality. Vocals were barely audible, a faint female chorus, though the brief asked for a female vocal. Unexplored: raising the vocal.

### R-20261105-4 · 2026-11-05 · Round two, group 10: prompt guides

Read through a fetch tool's extraction, not raw text, except the SKILL.md: stability.ai/guides/stable-audio-3-prompt-guide, docs.comfy.org/tutorials/audio/yue2/yue2, raw.githubusercontent.com/ace-step/ACE-Step-1.5/main/.claude/skills/acestep-songwriting/SKILL.md, the deAPI ACE-Step guide (promotional; left out, and its 19 languages conflict with the 50+ in acestep.md, not resolved). No community MiniMax Music 3 prompt guide found. Notes into models.md and acestep.md.

### R-20261208-2 · 2026-12-08 · deAPI's ACE-Step 1.5 prompting guide, checked against upstream's docs and 200 example prompts
- sources: https://deapi.ai/blog/ace-step-1-5-prompting-guide-how-to-write-tags-structure-lyrics-and-generate-better-music (a hosted service's blog post dated 2026-06-12, read 2026-12-08: the public page only, no account, no API call); ACE-Step 1.5 at ca1e85f (MIT): `README.md`, `docs/en/Tutorial.md`, `API.md` and `INFERENCE.md`, `acestep/constants.py`, `acestep/api/server_utils.py`, `acestep/genres_vocab.txt` and the 200 files of `examples/text2music/`; the ACE-Step V1 README at 1bee4c9; ComfyUI `comfy_extras/nodes_ace.py` and `comfy/text_encoders/ace15.py` at 17fc6fe (GPL-3.0, read for what the node takes, no code reused); harvest item deapi-acestep-prompting. Text only: nothing generated, nothing heard, so every prompt rule below is advice or a count, not a result.
- Which version: the service runs 1.5 (a bpm field, turbo at 8 steps), but the guide carries V1 facts. Its "3.5B" for turbo and base is V1's size; 1.5 is a 2B DiT and XL 4B, and its "~10B" for XL matches no upstream figure. Its 19 languages with ten strong ones is the V1 README's sentence; 1.5 lists 50 codes, which settles the conflict R-20261105-4 left open in favour of the 50+ in acestep.md. Its 27 steps for base is the step count of V1's speed table; upstream's 1.5 API table recommends 32-64 for base and 8 for turbo and says guidance acts on base only, which fits the service fixing turbo at 8 steps and cfg 1. Its other ranges (base 5-100 steps, cfg 3-20, 30 s minimum, reference clips of 5-60 s) are the service's own limits.
- Where the guide and upstream's tutorial disagree, the 200 text2music example prompts upstream ships were counted:
  - Tempo: the guide wants the bpm in the tags as well as in the field. The tutorial says to keep it out of the caption, and 0 of 200 example captions carry one. `promptlint.py` flags all five of the guide's examples for it.
  - Caption form: the guide calls a prose caption a mistake and wants 5-12 keywords, with dilution past 15; its own five examples have 14 to 17. The tutorial says the format hardly matters, and all 200 example captions are prose, median 222 characters. 48 of them run past the 512 characters INFERENCE.md gives as the maximum, so what that limit does is still unchecked.
  - Section tags: the guide wants them lowercase (all 34 tag lines in its examples are). In upstream's examples 1,704 of 1,710 tag lines start with a capital. Its `[build-up]` has company (`[Build-up]` 9 times, `[Build]` 5); `[inst]` as a section has none (`[Instrumental Break]` 34 times). The REST server reads lyrics as instrumental only when they are empty or exactly `[inst]` or `[instrumental]`.
  - Instrumentals: three of the guide's five captions say "no vocals", one of them beside a choir. No upstream example caption negates a voice or an instrument, and "instrumental" is in the planner's genre vocabulary while "no vocals" is not. The guide contradicts itself on empty sections: one passage says an empty chorus tag gives silence, and its trailer example uses empty verse and chorus tags as instrumental passages. Every upstream example has sung lines, so there is nothing to compare.
  - Line length: the guide says 4-8 syllables a line and that 12 or more break the rhythm; the tutorial says 6-10. By promptlint's counter the 1,285 sung lines of the 52 English examples have a median of 7: 989 at 6-10, 163 at 4-5, 58 under 4 (shouts, hooks and ad-libs), 75 over 10. The guide's 43 sung lines sit at 4-7 and promptlint flags 20 of them. It also flags 296 lines across 45 of upstream's 52 English examples, so the per-line warning is noisy against upstream's own material. Left as it is: which range sings better needs a listener (the one blind test here on line shape, in vocabulary.md, called it a weak lever).
  - Language: the guide says to open a section with a marker such as `[ja]`. In 1.5 the language is one field (`language` in ComfyUI, `vocal_language` on REST) and ComfyUI's encoder passes the lyrics through as written. The marker is not foreign to 1.5 all the same: 6 of the 200 examples (5 of 51 Chinese, 1 of 21 Korean) are written as romanised lines that each start with `[zh]` or `[ko]`, two of them with `[en]` alone on a line, beside the language field, and a code search of upstream finds no romanising step. 93 of the 103 Chinese, Japanese and Korean examples are in the language's own script. So own script with one code is the usual form, and a per-line code is a minority form the model has been shown, not V1-only syntax. Whether it sings differently is unheard.
- Genre words: 44 of the guide's 46 genre tags are entries in upstream's planner genre vocabulary (178,571 lines; "orchestral score" and "generative" are missing), as are all 54 genres in musicwright-compose's vocabulary.md. 27 of the guide's are not in vocabulary.md (among them darkwave, breakcore, phonk, dream pop, hyperpop, gypsy jazz). Not added: with a list that long, presence says the planner can emit the word, not that the model renders the style.
- Vendor claims left untested: the XL turbo holds niche genres, rare instruments and takes past 200 s better than the 2B turbo; sketch on turbo, refine on XL turbo, finish on base; a reference clip should be dry, one texture and 10-30 s, and vocal-heavy or dense mixes work badly. The last agrees with the upstream pipeline note in acestep.md (a clip that sounds the same throughout).
- Changed: acestep.md gains two bullets, on caption form and on how upstream writes section tags. No recipe, lint rule or script changed.
- Magnitude: minor (two bullets, one open conflict settled, no changed setting).

### R-20261215-1 · 2026-12-15 · Rikunarita's ACE-Step 1.5 prompt guide (note.com), counted against upstream's examples
- sources: https://note.com/rikunarita/n/n5c9d53950b27 (Japanese, dated 2026-03-08 in the author's feed, read 2026-12-15 from the public page; all rights reserved, paraphrased); ACE-Step 1.5 at 2e59c9d (MIT): `docs/en/Tutorial.md`, `.claude/skills/acestep-songwriting/SKILL.md` and the 200 files of `examples/text2music/` (unchanged since ca1e85f); Comfy-Org/workflow_templates at 75a102c: the seven ACE-Step 1.5 templates; harvest item rikunarita-acestep15-prompt-guide. Text only: nothing generated or heard.
- What it is: a student's walkthrough that follows upstream's tutorial closely (caption against lyrics, 6-10 syllables a line, metadata in its fields, the four turbo variants by shift, the troubleshooting table). Those parts are covered in acestep.md and models.md already. Three parts are its own:
  - Lyric pace: it says ACE-Step sings about 2-3 words a second, so a 47 s take wants 90-140 words. Upstream's tutorial gives no rate. Counted over the whole take on upstream's 200 example prompts: the 52 English ones sing a median 0.62 words a second (largest 2.18); by promptlint's syllable counter (vowel groups for Latin script, one per kana, kanji or Hangul character) all 200 sit at a median 0.89 syllables a second, 12 above 2, 4 above 3, largest 4.49. A 47 s lyric written to the guide's middle (122 words, 2.6 a second) is 3.2 syllables a second. The guide's rate looks like a sung-phrase pace applied to a whole take with its intro, breaks and outro.
  - Cover strength bands: 30-50 % for a genre change, 50-70 % for a moderate one, 70-90 % for a subtle one. No source given; upstream says only 0.0-1.0, higher closer to the source, default 1.0. The direction agrees with what acestep-rest.md measured (0.85 nearly a copy, 0.5-0.75 the useful range on ComfyUI); the bands are not adopted.
  - Its third example caption carries "85 BPM", against its own rule to keep tempo out of the caption; promptlint flags it.
- Held out from another family (ComfyUI's templates, never looked at while choosing the limit): at 3 syllables a second, 1 of the 7 templates is flagged, `audio_ace_step_1_5_checkpoint`: 57 sung lines (three verses, pre-chorus, two choruses, bridge) at 385 syllables in its 120 s, 3.21 a second. Upstream's songwriting skill sizes two verses, two choruses and a bridge at 180-240 s, so the two rules agree that the take is too short for the lyric. The other six sit at 0.88-2.24.
- Changed: `promptlint.py --duration` and `mw.py gen` warn when the lyrics run past 3 sung syllables a second of the duration; acestep.md gains a lyric-length bullet. Not heard: whether a dense lyric is rushed or cut off needs a listener.
- Magnitude: minor (one warning, no changed setting).

### R-20261215-2 · 2026-12-15 · "ACE-Step 1.5 Explained" (Art in Tech): the training rewards and upstream's take scores
- sources: https://artintech.substack.com/p/ace-step-15-explained (Jordi Pons, dated 2026-02-10 in the blog's feed, read 2026-12-15 from the public page; all rights reserved, paraphrased; the author says the paper is thin on detail and the RL code and data are not public); ACE-Step 1.5 at 2e59c9d (MIT): `docs/en/API.md`, `GRADIO_GUIDE.md`, `Tutorial.md`, `acestep/core/scoring/dit_score.py` and `lm_score.py`, `acestep/api/job_result_payload.py`; harvest item artintech-acestep15-explained. Text and code reading only: nothing generated or heard.
- What it is: an explainer of the 1.5 paper and code. Of its 12 claims that bear on settings or tooling, 9 are here already (48 kHz output, the planner's metadata and caption rewrite, 5 Hz codes decoded to 25 Hz, the 64-channel latent, the Qwen3-0.6B caption encoder, the source tasks, turbo at 8 steps, under 4 GB with the planner off, LoRA); the vendor's speed figures are not taken, since local timings are kept instead.
- New: the two reinforcement-learning stages train on the model's own signals, with no human preference data. The DiT stage rewards agreement between several lyric-to-audio cross-attention heads; the planner stage rewards the PMI of the caption given the audio codes, log P(caption | codes) - log P(caption), which favours captions specific to the audio over generic ones (one more reason for specific captions).
- Upstream exposes the same kinds of signal as take scores, in the Gradio UI only ("Auto Score", off by default, and a Score button per take): a DiT lyric-alignment score from a DTW path through selected cross-attention heads, coverage squared times monotonicity squared times confidence, 0 to 1; and an LM score, a sigmoid of PMI / 0.1, 0.5 at PMI 0. Upstream's tutorial suggests screening a batch by the alignment score. The REST server's result carries no score (its payload has the audio, seed, prompt, lyrics, `metas`, model names and the planner's caption and lyrics; API.md has no score field), and ComfyUI's nodes return none, so neither route mw.py drives can read it. Whether training used exactly these formulas is not public.
- Changed: acestep.md gains a bullet on picking sung takes: the alignment score is the kind of signal the model was trained to raise, so `mw.py lyriccheck` (a faster-whisper transcript scored by word error rate) stays the screen. A Gradio user may still read the score as a second opinion beside the transcript, never instead of a listener. No recipe, lint rule or script changed.
- Magnitude: minor (one bullet, no changed setting).

### R-20261215-3 · 2026-12-15 · r/AceStep, the month to 2026-12-14: ACE Music v1 Flash, a new open-weight song model
- sources: r/AceStep top posts of the 30 days to 2026-12-14, read through the Arctic Shift archive (posts and comments, all rights with their authors; nothing reused); the model card and LICENSE of huggingface.co/ACE-Music/ACE-Music-V1-Flash (created 2026-12-11, read 2026-12-15); github.com/ACE-Music/ACE-Music-V1-Flash at 5ea44b7 (Apache 2.0), `docs/INSTALL.md` and `docs/API.md`; harvest item acestep-reddit-2026-12. Text only: no weights downloaded, nothing generated, nothing heard.
- The window: 7 posts. 6 are songs shared without settings (ACE-Step 1.5 XL with Stable Audio 3, XL singing Indonesian, two made with ACE Music v1 Flash) or a demo site for LoRAs behind a login; the one how-to (the 1.5 SFT DiT with the 1.7B planner on an 8 GB card under Windows) was removed before it was archived. No workflow, LoRA recipe or fix to take. The sub is small; check it again only beside another ACE source.
- New here: ACE Music v1 Flash, the local edition of the team's hosted ACE Music v1. Not an ACE-Step checkpoint: a Qwen3.5 2B planner run as a looped transformer (its middle 8 of 24 layers twice per token), a draft model, a 2B DiT and a convolutional decoder; up to 10 minutes of 48 kHz stereo in 30 languages, optionally writing an ABC score first; covers follow the song's ABC score. The card puts it ahead of YuE2 on WildSongBench (self-reported).
- Runtime: its own `acemusic` program (desktop app, CLI, local HTTP service and an agent skill); no ComfyUI node found. The card names 8 GB cards as the floor (`--staged`, one model at a time) and about 13 GB of disk. The same service can run ACE-Step 1.5 (turbo, sft, XL), YuE2 and ACE-Step 1.0 as optional models.
- Licence (weights): a community licence, not MIT. Commercial use is allowed until USD 500k annual revenue, then a written licence is needed; a service whose main purpose is generating music for others needs one at any revenue, while music made inside a game, video editor or assistant does not. Anything built on it that others use shows "ACE Music" linked to acemusic.ai, a CLI or plugin in its help or version output and docs. Neither the weights nor their outputs may train or improve another model, so Flash takes cannot be a dataset for an ACE-Step LoRA. No claim on outputs.
- Changed: models.md gains a row. The local default order is unchanged until a listener compares Flash with ACE-Step XL; `mw.py` has no route to the `acemusic` service.
- Magnitude: minor (one table row).

### R-20261216-2 · 2026-12-16 · ACE Music v1 Flash: its prompt format, counted on its 200 examples, and where it runs
- sources: github.com/ACE-Music/ACE-Music-V1-Flash at 1ee1691 (0.3.0, Apache 2.0; R-20261215-3 read it at 5ea44b7): `docs/PROMPTING.md`, `COVER.md`, `API.md`, `CLI.md`, `MODELS.md`, `HOW_IT_WORKS.md`, `RESULTS.md`, `INSTALL.md`, the agent skill in `skills/acemusic`, the request checks in `acemusic/options.py`, `acemusic/lm/contract.py` and `acemusic/backend/pytorch/dit.py`, and `acemusic/data/examples.json` (200 prompts); the model card and LICENSE on huggingface.co/ACE-Music/ACE-Music-V1-Flash (read through a summarizer); Comfy-Org/docs `tutorials/audio/ace-music/ace-music-v1-flash.mdx` at fb6c175 and Comfy-Org/workflow_templates `templates/audio_ace_music_flash.json` at 1e877c8; a third-party prompt guide (sammcj/agentic-coding, `Skills/llm-prompting-guide/references/ace-music-v1-flash.md` at 8fbb2f4, Apache 2.0), used as the held-out input; harvest item ace-music-v1-flash. Text and code only: no weights downloaded, nothing generated, nothing heard.
- Counted on the 200 examples (160 sung in 30 languages, 40 instrumental), each beside the guide's rule:
  - Section tags carry arrangement notes after a dash: 1,853 of 2,189 tags, and 1,525 of them several notes with commas; 194 of 200 examples have such a tag. ACE-Step's tutorial asks for one modifier a tag.
  - A tempo in the description: 34 of 200 carry a BPM (42 a tempo, key or metre), against 0 of 200 in ACE-Step 1.5's examples (R-20261208-2). The guide calls such words a hint and gives `bpm`, `keyscale` and `timesignature` to fix them.
  - Every one of the 200 lyrics opens with a section tag. Of the 155 sung examples with two or more chorus tags, 153 write lines under every one; the guide says the model does not repeat a chorus written once.
  - Backing vocals in parentheses: 72 of 200. Written-out vocalizations with stretched vowels: 21.
  - Descriptions run 29 to 597 characters, median 346 (the guide: about 30 to 600, median about 350).
  - `promptlint.py` as it was, on these 200: 4,186 warnings (2,559 syllables, 1,525 tag-stack, 60 stretched-vowel, 42 caption-meta), no example clean. It is ACE-Step advice and wrong for this model.
- Limits, from the code: a request without a description, or with description and lyrics over 4,096 characters together, is refused (`options.py`). The language model's prompt then adds two headings, 20 characters, and is cut at 4,096 with no error (`contract.py`), so 4,077 to 4,096 passes and loses the end of the lyrics: upstream's example 020 (4,084) loses its last 8 characters. The renderer reads the first 512 tokens of the plan's description and the first 2,048 tokens of the lyrics (`dit.py`). `plan_caption` holds 2,048 characters; duration 0.08 to 600 s.
- Guide against code: the guide says a tag-only lyric sets the section order of an instrumental. `contract.py` replaces tag-only lyrics with `[Instrumental]` before the language model reads them; the renderer still gets the tags. Unheard either way.
- New since R-20261215-3: the plan can be previewed and edited before the music (`acemusic plan`, `plan_caption`); LoRA adapters load (one at a time, language-model adapters for Flash); a cover's vocal line moves by octaves and its score by semitones; the service covers with ACE-Step 1.5 from the recording's audio codes; exports are loudness-matched to -16 LUFS; optional speech and sound-effect models run through audio.cpp.
- ComfyUI: R-20261215-3 found no node. Comfy-Org's tutorial and template now give a native text-to-music graph: one 6.92 GB INT8 checkpoint in `models/checkpoints`, `AceMusicFlashGenerateABC`, `TextEncodeAceMusicFlash`, `EmptyAceMusicFlashLatentAudio`, KSampler 15 steps, cfg 1, `ab3`, `simple`, 60 s ceiling; no reference audio, retake, repaint or stems. The template's own example carries tempo, metre and key in its description.
- Vendor's comparison (RESULTS.md, self-reported): on its own 200 prompts, SongBench mean 6.782 against 5.899 for ACE-Step 1.5 XL and a sung phoneme error rate of 0.0907 against 0.1213, every model without guidance. Automatic metrics on the vendor's prompts; no listener here has compared them.
- Held-out (the third-party guide's 7 fenced prompt blocks, another author): old checks 17 warnings and no block clean; `--model flash` 0 warnings, 7 clean. This measures false alarms only. That guide gives 4,074 as the safe length (22 characters of overhead); the count here is 20 of headings plus a final newline that is cut harmlessly.
- Changed: `promptlint.py --model flash` (limits, lines before the first tag, an empty chorus tag beside a written one, numbering or emoji in sung lines, a voice named over tag-only lyrics); on the 200 examples it gives 1 warning (example 020's length) and leaves 199 clean. New [references/acemusic.md](references/acemusic.md); models.md's row and ComfyUI node list corrected; SKILL.md points to the reference.
- Not built, for the owner: a `mw.py gen` recipe on ComfyUI's template (needs the 6.92 GB checkpoint, a listener's verdict before it is a recipe, and the licence's "ACE Music" credit in a tool offered to others), and the listening comparison with ACE-Step XL.
- Magnitude: minor (a lint mode, a reference, a corrected row; no default changed).

### R-20261215-4 · 2026-12-15 · ACE-Step 1.5 issues and discussions, 2026-11-05 to 2026-12-14: what the REST server does silently
- sources: https://github.com/ace-step/ACE-Step-1.5/issues (now ACE-Music/ACE-Step-1.5): the 20 issues and 13 pull requests opened in the window, the 25 older ones updated in it, and the 8 discussions updated in it, titles all, and the threads of the 27 that bear on generation; the code at 2e59c9d (MIT), read for each claim: `acestep/api/http/release_task_request_builder.py` and `release_task_models.py`, `acestep/inference.py`, `acestep/audio_utils.py` (`normalize_audio`), `acestep/llm_inference.py`, `acestep/ui/gradio/api/api_routes.py`; harvest item acestep15-issues-2026-12. Code reading and a simulation only: no server run, nothing generated or heard.
- The window: one commit reached main, a README note (2e59c9d); 1 of the 13 pull requests merged, that one. All 5 issues closed in the window were closed without a fix in the code: 4 by the stale bot after 28 days (`not_planned`), 1 marked completed by its author while its fix PR was closed unmerged. So "closed" there is no sign of a fix; every claim below was checked in the code at 2e59c9d.
- Repaint loudness (issue #1374): the server peak-normalises every result to -1 dBFS (`enable_normalization` true, `normalization_db` -1, neither a REST field), after repaint has spliced the source back in, so audio outside the window moves by one gain whenever the source does not already peak at -1 dBFS or the new window peaks higher. The recipe note's bit-identical outside (2026-11-02) fits a source this server made. Simulated on this repository's flute sample (peak -2.67 dBFS) with a 6 s window at +6 dB, at -12 dB, and an extension at +3 dB: the rest moves by -2.01, +2.39 and -1.31 dB, and `mw.py`'s new least-squares measure reads the same three values.
- `timesteps` on `/release_task` (issue #1382): declared in the request model, never read by the request builder, so a custom schedule silently falls back to steps and shift. Fix PR #1383 closed unmerged.
- Seeds (PR #1283, open): with one take per request the planner's sampling ignores the seed (the vllm backend never applies it; PyTorch seeds only batches), and REST runs the planner for metadata on every text2music request when it is loaded. With `thinking` or the caption rewrite on, a locked seed does not re-render a REST take. ComfyUI's route is unaffected (R-20261106-2).
- Also confirmed in code: the Gradio app's `--enable-api` runs each job inside the request (issue #1381); on fp16-only cards sung takes give NaN latents from the lyric encoder and the suggested `ACESTEP_DTYPE` is never read (PR #1377, open). Already covered here: `use_cot_language: false` with a chosen language (PR #1302's override; mw.py sends it), lego through the server (issue #1375: one user gets usable lego mainly with a LoRA and on 2B rather than XL base, in line with R-20261017-6's XL seed that held one tone).
- Not taken: rights questions (#1392, #1406, discussion #1256) still have no maintainer answer, as licences.md says; the Mac MLX double load on 16 GB (#1405), ROCm and Windows install reports, LoRA training CLI bugs (#1404, #683, #705), a portable-package fix script (discussion #1380, runs downloaded code), an XL-on-8 GB streaming fork (discussion #1371, a candidate for its own row), and a seamless-loop question with no answer (#1408; musicwright-game's loops.md covers it).
- Changed: `mw.py gen` on the REST route warns when `--set` carries `timesteps` and when the seed will not re-render the take, and reports `outside_gain_db` for each repaint take with a warning from 0.1 dB; acestep-rest.md gains the repaint, seed, Gradio and fp16 notes and marks `timesteps` as not served.
- Magnitude: minor (two warnings, one measurement, no changed setting).

### R-20261215-5 · 2026-12-15 · ACE-Step 1.5 model cards (2B and XL, base, sft, turbo): turbo does use shift
- sources: the model cards, `config.json` and file listings of huggingface.co/ACE-Music (the org was renamed from ACE-Step: the org page answers 404, each old model URL redirects) for `Ace-Step1.5`, `acestep-v15-base`, `-sft`, `-turbo-shift1`, `-turbo-shift3`, `-turbo-continuous`, `acestep-v15-xl-base`, `-xl-sft` and `-xl-turbo`, read 2026-12-15; their `modeling_*.py` files and github.com/ACE-Music/ACE-Step-1.5 at 2e59c9d (MIT): `acestep/models/turbo/` and `xl_turbo/modeling_*.py` (`generate_audio`), `acestep/api/http/release_task_request_builder.py` and `release_task_models.py`, `acestep/api/job_generation_setup.py`, `docs/en/API.md` and `INFERENCE.md`; harvest item acestep15-model-cards. Text and code only: no weights downloaded, nothing generated or heard.
- The cards give steps and whether CFG applies, and no cfg or shift value: base and sft 50 steps with CFG, turbo 8 without (2B and XL alike). The six 2B repositories carry one identical card; the three XL cards differ only in their variant lines. A `turbo-rl` 2B DiT is still listed as "to be released".
- XL cards: about 4B parameters (the index counts 4,987,310,726), VRAM 12 GB with CPU offload and INT8, 16 GB with offload, 20 GB without, 24 GB with the 4B planner; every planner size works with XL. The weights the card calls bf16 (~18.8 GB) are 19,949,242,904 bytes, 4.0 bytes a parameter, so the shards are fp32 although `config.json` says bfloat16 (models.md already says fp32 shards). Only the XL configs name the cross-attention layers used for lyric alignment (`lyric_alignment_layers_config`), the signal Gradio's Auto Score reads (R-20261215-2).
- Turbo and shift (code, not the cards): `release_task_models.py` and API.md say shift acts only on base models, and this reference said turbo ignores it. The code disagrees: REST passes `shift` (default 3.0) and `inference_steps` (default 8) to the turbo DiT unchanged, which builds a linear schedule of that many steps, clamps more than 20 to 20, and bends it by shift. INFERENCE.md agrees with the code (set shift 3 for turbo; the Python API's default is 1.0). Guidance is forced to 1.0, and `use_adg` and the cfg interval are ignored, on both turbo sizes.
- The grid: with no step count the turbo code rounds shift to 1, 2 or 3 and maps custom timesteps to the 20 values of those three 8-step schedules; the separate `turbo-continuous` checkpoint takes any shift from 1 to 5 instead. Steps other than 8, or a shift other than 1, 2 or 3, therefore run turbo off the schedules its own code keeps it to. Whether that sounds worse is untested here.
- Changed: acestep-rest.md says turbo uses shift and steps up to 20; `mw.py gen` on the REST route warns, for a turbo DiT or none named on text2music, cover and repaint, when cfg is not 1, when steps pass 20, and when steps or shift leave the 8-step shift 1, 2 or 3 schedules.
- Magnitude: minor (a corrected sentence and three warnings; no default changed).

### R-20261216-1 · 2026-12-16 · Rikunarita's ACE-Step 1.5 XL post (note.com): kana-only Japanese lyrics, a ComfyUI ScragVAE file, an SFT/turbo merge
- sources: https://note.com/rikunarita/n/n4b380e7e501f (Japanese, dated 2026-07-08 on the page, read 2026-12-16 through a summarizing fetch, so the wording here is second hand; all rights reserved, paraphrased). Its three attachments (two ComfyUI workflows and a 25 KB lyric-writing context file for a chat model) are closed to automated reading and were not read; what follows is what the post's text shows of them. The model pages of megagrump/Ace-Step-1.5-ScragVAE-ComfyUI and Aryanne/acestep-v15-test-merges on Hugging Face (both MIT, stored copies, cards only). ACE-Step 1.5 at 2e59c9d (MIT): `examples/text2music/` (200 files) and `docs/en/ALT_VAE.md`. Comfy-Org/workflow_templates (MIT): `audio_ace_step1_5_xl_turbo.json`. ACE-Step V1 at 2571b81 (Apache 2.0): its example JSON files, as the held-out set. Harvest item rikunarita-acestep15-xl-post. Text and counting only: nothing downloaded, generated or heard.
- The setup: ComfyUI's XL turbo template as published (the XL turbo DiT, the 0.6B caption encoder with the 4B planner, cfg 1) with one file changed, the VAE. The post names no steps, shift, sampler, speed or hardware. The author picks one of five seeds (1 to 5) by ear and reports for each seed what went wrong: off pitch in most rejects, a first verse skipped in 2 of 5 takes of one song, a final chorus that repeated earlier words, one abrupt ending, a key change asked for in the caption that none of 5 takes made, and a 132 bpm song heard at half tempo. The verdict against a hosted service is the author's ear on three songs.
- ScragVAE in ComfyUI: ALT_VAE.md lists ScragVAE for the Python route only. The post loads a ComfyUI conversion, `ace_1.5_scrag_vae.safetensors`, whose card calls it a conversion of the original, MIT, drop-in for every 1.5 DiT. The stock template loads `ace_1.5_vae.safetensors` through VAELoader, and the recipes here carry that name as `vae`, so `mw.py gen --set '{"vae": "ace_1.5_scrag_vae.safetensors"}'` puts the file in the graph (dry run on `acestep-xl-sft`: the VAELoader names it, nothing else changes). The post claims more dynamic range and more top end and shows no take made with the stock VAE on the same seed. Unheard here.
- The SFT/turbo merge (`acestep_v1.5_xl_merge_sft_turbo_ta_0.5.safetensors`, a community file whose card says only "test merges"): one take, at the seed the author had picked and the turbo settings, gave noise and worse pitch, and the author advises against it. One take on turbo settings does not judge a half-SFT model, which may want more steps and guidance; nobody has shown settings for it.
- Japanese lyrics: the context file has the chat model write every kanji and katakana word in hiragana (the long-vowel mark kept, English words left in Latin letters), 12-13 morae a line, matching lines of repeated sections equal in morae, counted by running code, not by eye; the caption is English prose of up to 1,000 characters, with vocal techniques in the caption only. Counted against upstream: 31 of the 200 examples are tagged `ja`; 27 are in Japanese script and all 27 use kanji (1,854 of their 5,450 kana and kanji characters, 34 %), 578 of their 590 sung lines; 3 are romanised and 1 is English. So upstream's material shows the model kanji, and kana-only text is a form it has barely been shown as a whole lyric. It does fix the reading of each word, which may be why the author uses it; no take compares the two.
- Line length and pace: upstream's 590 Japanese lines have a median of 9 kana morae plus kanji (quartiles 8 and 11, largest 18), a lower bound because a kanji is counted as one mora; 68 sit at 12-13 and 12 above. The post's first song is 42 sung lines at 12-13 morae, 504-546 morae in 195 s, 2.6-2.8 a second. Upstream's 27 Japanese songs run 0.55-1.74 a second with a kanji as one mora (median 0.93) and 0.82-2.35 with a kanji as two (median 1.26; two a kanji is an assumption, not counted). The post's lyric is denser than all of them either way and stays under the 3 a second where `promptlint` warns. Like the author's earlier guide (R-20261215-1), it writes more words per second than upstream's examples.
- A fault this exposed in `promptlint.py`: the 6-10 syllable check skipped a line only when it had no Latin letter, so a Japanese, Chinese or Korean line with one English word in it was counted on that word alone. On upstream's 200 examples all 75 such lines (20 Japanese, 10 Korean, 45 Chinese, in 18 files) were warned, each with a count that ignored the rest of the line; a kana-only lyric that keeps English words, as the post's rule allows, gets the same false warning. Now a line with any kana, Chinese character or Hangul is left out of that check: 0 of 75 warned, the 1,132 warnings on Latin-script lines unchanged.
- Held out (ACE-Step V1's own example files, another repository, not opened until the change was committed): 86 mixed lines in 11 of 37 files, 64 warned before and 0 after; warnings on Latin-script lines 129 before and after; lines without Latin letters 0 before and after. The 22 mixed lines not warned before had 6-10 syllables in their Latin words alone (14 of them more Latin syllables than characters); those mostly English lines are no longer checked either.
- Changed: `promptlint.py` (the skip), two tests; acestep.md (one sentence on Japanese script); models.md (the ComfyUI ScragVAE file and how to swap it, the merge). No recipe and no default changed.
- Open: a listening pair for ScragVAE against the stock VAE on one seed; kana-only against kanji lyrics on one seed; whether a Japanese line wants its own length range. All need the owner's downloads or ears.
- Magnitude: minor (one lint fault fixed, three sentences, no changed setting).

### R-20261113-1 · 2026-11-13 · Teaching a model one instrument
- sources: https://github.com/ACE-Step/ACE-Step-1.5 ; https://arxiv.org/abs/2602.00744 ; https://github.com/Stability-AI/stable-audio-tools ; https://github.com/facebookresearch/audiocraft/blob/main/docs/MUSICGEN.md ; https://arxiv.org/abs/2503.11562 ; https://adp.library.ucsb.edu/index.php/resources/detail/516
- ACE-Step 1.5 has LoRA training (8 songs, about 1 h on a 3090, 12 GB listed), reference audio and repaint; Stable Audio Open fine-tunes through stable-audio-tools; MusicGen-melody conditions on chroma (CC BY-NC); DDSP needs 30-60 min of mono data. US recordings published 1925 entered the public domain on 2026-01-01. Detail: ai-docs/research/2026-11-13-slide-guitar-study.md.

### R-20261113-2 · 2026-11-13 · ACE-Step 1.5 LoKr adapters in ComfyUI
- ComfyUI `comfy/lora.py` (`model_lora_keys_unet`, ACEStep15 branch, local checkout read 2026-11-13) maps `base_model.model.<module>` and `lycoris_<module with _>` onto `diffusion_model.decoder.<module>.weight`; `comfy/weight_adapter` includes LoKr. Side-Step LoKr files use `lycoris_layers_N_..._proj` keys with `lokr_w1`, `lokr_w2`, `alpha`: all 272 modules matched the turbo DiT by name and Kronecker shape; 0 fit the XL SFT file (hidden 2560 vs 2048).
- The ACE-Step 1.5 turbo checkpoint `model.safetensors` has the same key set as ComfyUI's repackaged XL files (decoder, encoder, tokenizer, detokenizer, null_condition_emb), and ComfyUI's UNETLoader lists it.
- ACE-Step docs/en/API.md: turbo `inference_steps` 1-20, recommended 8; `shift` affects base models only.
- Measured Side-Step run (turbo, LoKr dim 64, alpha 128, ~100 clips): ~8.9 GB VRAM, ~2 min per epoch on a 16 GB RTX 5060 Ti.
- Magnitude: minor (new route, no changed claim).

### R-20261207-1 · 2026-12-07 · Comfy-Org ACE-Step 1.5 files and the seven ComfyUI templates
- sources: https://huggingface.co/Comfy-Org/ACE-Step-1.5 (README and file listing at 371bb16, last changed 2026-10-28); https://github.com/Comfy-Org/workflow_templates at 16779bd (MIT): templates `audio_ace_step1_5_xl_turbo`, `_xl_sft`, `_xl_base`, `audio_ace_step_1_5_checkpoint`, `_split`, `_split_4b`, `_split_llm`, and `benchmarks/audio_ace_step1_5_xl_turbo.json`; harvest item acestep-comfy-workflows. Only JSON, the README and file listings were read: no weights downloaded, nothing generated, nothing heard.
- Template settings: all five turbo templates (2B split, 2B with the 4B planner, the lyric-writing one, the all-in-one checkpoint, XL turbo) run 8 steps, cfg 1, euler/simple, shift 3. XL SFT: 50 steps, cfg 7; XL base: 50 steps, cfg 6; both euler/simple, shift 3. All three XL templates load `qwen_4b_ace15`; of the split-file templates only the plain 2B one loads the 1.7B planner. Planner cfg 2, temperature 0.85, top_p 0.9, top_k 0, min_p 0 everywhere, except top_p 1.0 in XL SFT. Into models.md.
- Against our graphs, on 12 loader, sampler and planner fields: `acestep-xl-sft-classic` matches the XL SFT template on 11; the difference is planner top_p (recipe 0.9, template 1.0), missed in R-20261105-2. Not changed: its kept takes were made at 0.9. `acestep-xl-base` matches the XL base template on 8 (cfg 7, er_sde, linear_quadratic and the 1.7B planner are ours), as noted before. The bundled turbo LoRA workflow matched the 2B split template on 11; the difference was the DiT file name.
- File identity: Comfy-Org's `acestep_v1.5_turbo.safetensors` and `acestep_v1.5_base.safetensors` carry the same size (4,787,825,604 bytes) and SHA-256 in the Hugging Face listings as upstream's `acestep-v15-turbo/model.safetensors` and the `acestep-v15-base` `model.safetensors`. The bundled workflow and style-lora.md used `acestep_v1.5_turbo_bf16.safetensors`, a name in no published listing: 3 of the workflow's 4 model files were in the Comfy-Org listing, 4 of 4 after the rename; the same 3 and 4 against the ModelScope mirror's listing and against the loader lists of a ComfyUI 0.45.3 host that holds the published files.
- Nodes, read from that host's `/object_info`: `ModelSamplingAuraFlow` has an optional `sampling` input (`flow` or `img_to_img_velocity`, default `flow`) that the newest template and the benchmark graph set; a graph that leaves it out stays valid, so `mw.py gen` is unchanged. Templates save through `SaveAudioAdvanced` (flac, mp3, opus); `SaveAudio` is still there.
- XL turbo (`acestep_v1.5_xl_turbo_bf16.safetensors`, 9.97 GB) has a template and no recipe here. Candidate: a listening test as the ComfyUI draft route against `acestep-rest`; it needs the download, which is the owner's call.
- Not adopted: the lyric template has a paid partner LLM node write the tags and lyrics and splits them on a `---` line. The XL SFT and XL base example captions are prose of 720 and 864 characters, past the 512-character caption limit acestep.md takes from the ACE-Step docs; whether ComfyUI's encoder cuts a caption there is unchecked.
- Names and licence tags: the templates' download notes say `Comfy-Org/ace_step_1.5_ComfyUI_files`, which redirects to Comfy-Org/ACE-Step-1.5; upstream's Hugging Face models now answer under ACE-Music (the old ACE-Step URLs redirect). The repackage card is tagged apache-2.0, the upstream cards MIT.
- Magnitude: minor (one file name corrected, one paragraph added, no recipe changed).

### R-20261208-1 · 2026-12-08 · ComfyUI Wiki's ACE-Step V1 guide, read against ComfyUI's 1.5 text encoder
- sources: https://comfyui-wiki.com/en/tutorial/advanced/audio/ace-step/ace-step-v1 (the guide dates itself 2025-05-18; read 2026-12-08) and its three workflow files in github.com/comfyui-wiki/ComfyUI-Wiki-Workflows under `workflows/audio/ace-step/v1/` (no licence; settings read, nothing reused); ComfyUI `comfy_extras/nodes_ace.py` at ca1622c, `comfy/text_encoders/ace.py` at 5d3cc85 and `comfy/text_encoders/ace15.py` at d158420 (GPL-3.0, read for what the nodes take, no code reused); ACE-Step 1.5 `docs/en/API.md` and `acestep/constants.py` at ca1e85f (MIT); the model card of ACE-Step/ACE-Step-v1-chinese-rap-LoRA; harvest item comfyui-wiki-acestep. Text and JSON only: no weights downloaded, nothing generated, nothing heard.
- The guide is for ACE-Step V1 (the 3.5B all-in-one checkpoint), not 1.5. The wiki's 1.5 model page lists no guide of its own, and its 1.5 news page points to the docs.comfy.org tutorial and Comfy-Org's templates (R-20261207-1).
- Language in V1: the guide says ComfyUI's native V1 node converts only Japanese kana, so other languages are romanised by hand with a code at the start of each line (`[zh]`, `[ko]`), or go through the language-switch node of the custom pack billwuhao/ComfyUI_ACE-Step (already on the watch list in harvest.json), which it says still mishandles Japanese. ComfyUI's V1 lyric tokenizer agrees: it reads a two-letter code at the start of a line, knows 17 codes and falls back to `en`.
- Language in 1.5: `TextEncodeAceStepAudio1.5` takes one `language` input (50 codes and `unknown`, default `en`). The encoder writes it into a `# Languages` header above the lyrics and passes the lyrics to the Qwen tokenizer as written: the encoder parses no per-line code and has no romanising step. The REST field is `vocal_language`, with the same 51 values and default `en`; `use_cot_language` (default true) lets the planner detect the language. The per-line code is not V1-only, though: 6 of the 200 prompts in ACE-Step 1.5's `examples/text2music` at ca1e85f (5 of 51 Chinese, 1 of 21 Korean) are romanised lines that each start with `[zh]` or `[ko]`, two of them with a code alone on its own line, beside the language field, while 93 of the 103 Chinese, Japanese and Korean examples are in the language's own script. So own script with one code is the usual 1.5 form and the per-line code is rare; the count is from R-20261208-2, an entry that arrives with pull request 179.
- Gap here: acestep.md named only `vocal_language`, and `mw.py gen` had no language option. The ComfyUI graphs sent the recipe's `en` whatever the lyrics were; `--set '{"language": "ja"}'` reached the graph, but `--set '{"vocal_language": "ja"}'` on a ComfyUI recipe was dropped without a word. Now `gen --language CODE` sets the field on either route, and `gen` warns when the lyrics' script and the code sent disagree or lines carry a per-line code (the warning names it as the V1 form, rare in 1.5's examples, and the render goes ahead). Dry-run cases on lyrics written for the check (the language carried and whether a warning shows): Japanese, Chinese with per-line codes, English and instrumental, 2 of 6 right before and 6 of 6 after; a Korean set kept aside until the code was final, 0 of 5 before and 5 of 5 after.
- Unmeasured: whether a wrong code audibly changes how 1.5 sings, and how it sings romanised lines with per-line codes against the same words in their own script. No take was made, so this rests on the upstream docs' advice to send the language.
- Audio to audio: the guide's V1 workflow is LoadAudio, VAEEncodeAudio and a KSampler at denoise 0.4, higher for more change. That is the route of `gen --task cover --strength` (denoise = 1 - strength); nothing new for 1.5, where a listener here preferred the semantic-hint cover.
- V1 graph settings in the three workflows: ModelSamplingSD3 shift 5, 50 steps, cfg 5, euler/simple, `lyrics_strength` 0.99, and a LatentOperationTonemapReinhard (multiplier 1.0) applied through LatentApplyOperationCFG, which the guide says makes the vocals more prominent as the multiplier rises. None of the 1.5 templates read for R-20261207-1 uses those three nodes. Not tried on 1.5.
- LoRA: the guide loads the official Chinese rap LoRA (Apache-2.0 card, strength 1.16), trained on the V1 checkpoint. In ComfyUI's own nodes a V1 latent is 8 channels by 16 at 44.1 kHz and a 1.5 latent is 64 channels at 48 kHz, with different text encoders, so a V1 LoRA is not a 1.5 adapter; `mw.py lora-check` is the test for any one file. The card's rap delivery words (mumble rap, chopper rap, melodic rap, double-time rap) are caption vocabulary for that LoRA, untried on 1.5.
- Not adopted: the guide's V1 tag lists, `[inst]`, `variance=` values and an XML-like experimental prompt. They are V1 material taken from the ACE-Step project page, or already in acestep.md.
- Magnitude: minor (one option, one warning, one corrected bullet; no recipe changed).

# Music models by task (checked 2026-10-17)

"16 GB" = runs on a 16 GB consumer GPU (measured where marked). ComfyUI: native = core node,
partner = paid API node, custom = third-party pack. Sources and finding numbers (R-0xx) are in
ai-docs/research/01-models-landscape.md. The ACE-Step 1.5 template paragraph under "ComfyUI audio nodes" is
from harvest item acestep-comfy-workflows (https://huggingface.co/Comfy-Org/ACE-Step-1.5, read 2026-12-07).

## Full songs and instrumentals

| Model | Open | Licence (outputs) | 16 GB | ComfyUI | Notes |
|---|---|---|---|---|---|
| ACE-Step 1.5 2B / XL 4B (base, sft, turbo) | yes | MIT; model card allows commercial use of outputs | yes, measured: 2B 10.4 GB, XL 12.9 GB peak | native | 10 s-10 min; cover, repaint; extract/lego/complete on base only (REST server; in ComfyUI cover through stock nodes, repaint through musicwright's AudioLatentRepaintMask node, `mw.py gen --task` on the XL recipes, and extract on acestep-xl-base through the vendored MW extract nodes, isolation unproven); LoRA; v0.1.8 (2026-05-18) |
| ACE Music v1 Flash (ACE-Music, 2026-12-11; R-20261215-3, R-20261216-2) | open weights; code Apache 2.0 | own community licence: commercial use until USD 500k annual revenue, then a written licence; a service mainly for generating music for others needs one at any revenue (music inside a game or editor does not); a product, plugin or CLI built on it shows "ACE Music" and acemusic.ai (CLI: help or version output and docs); no training other models, LoRAs included, on it or its outputs; no claim on outputs | card: from 8 GB with `--staged`, 13 GB disk; unmeasured here | native (text to music only: one 6.92 GB INT8 checkpoint, template `audio_ace_music_flash`); also its own `acemusic` service, CLI and HTTP API | prompt format, limits and routes: [acemusic.md](acemusic.md); not an ACE-Step checkpoint: looped Qwen3.5 2B planner, 2B DiT, decoder; up to 10 min of 48 kHz stereo, 30 languages, optional ABC score first, covers through the song's score (read by SheetSage2, CC BY-NC 4.0); benchmarks self-reported; the same service can also run ACE-Step 1.5 and YuE2 |
| MiniMax Music 3 | open weights | MiniMax-Music3 Community Licence: free under USD 20M revenue, show "MiniMax-Music3" in the product UI, disclose AI output | yes (int8 text encoder, dynamic loading) | native | up to 5 min, 32 kHz; text-to-music only; takes often come back shorter than asked |
| YuE2-3B | open weights | CC BY-NC 4.0 plus creator permission: individuals may sell outputs, companies need a licence | yes, int8; users report 12-16 GB cards for full songs | native | lyrics + style through an editable ABC score; covers via SheetSage2, whose weights are plain CC BY-NC 4.0: the creator permission names only YuE2-3B and its VAEs |
| Stable Audio 3 Small / Small-SFX / Medium | open weights (Large API-only) | Stability Community Licence: free under USD 1M revenue, you own outputs; its text encoder, T5Gemma, is under the Gemma Terms of Use, whose use restrictions also bind | likely (0.46B / 1.4B) | native | licensed training data; instrumental and SFX up to 6:20; no vocals; Large through resellers about USD 0.02 a take (WaveSpeed, 2026-11; Stability's own price unchecked); inpainting and continuation through stable-audio-tools `generate_diffusion_cond_inpaint` (HF card), no ComfyUI route seen, untested here |
| HeartMuLa-oss-3B | yes | Apache 2.0 (codec and lyric transcriber too) | unknown; `--lazy_load true` unloads each module | custom | songs up to 4 min by default; keep the codec at fp32, bf16 may dull the audio |
| MuLaCover (HeartMuLa team, 2026-09-16) | open weights; code Apache 2.0 | **non-commercial**: CC BY-NC 4.0, and its own terms bar selling, monetising or publishing the outputs commercially without a written licence | unknown | unchecked | covers from audio or from melody and chord MIDI; a separate model from HeartMuLa, untested here (R-20261222-6) |
| DiffRhythm 1.2 / 2 | yes | **not for work that may be sold**: both are Apache 2.0 themselves, but always load MuQ-MuLan-large as the style encoder, whose weights are CC BY-NC 4.0; 1.2 also decodes through a VAE under the Stability Community Licence | v1 yes (8 GB chunked) | custom | full songs; repo quiet |
| DiffSynth-Music (DiffSynth-Studio) | yes | Apache 2.0 on the card; its track separator is Demucs, whose weights have no clear licence (see Stems) | low-VRAM offload stated, unmeasured | none (Python, DiffSynth-Studio) | control templates on the ACE-Step 1.5 backbone: beats (click track), keep vocals and write the band, keep the band and write vocals, prosody, reference; ships its own track separator; HF card 2026-09 |
| MusicGen | weights NC | CC BY-NC 4.0 | yes | custom | non-commercial: not a default |
| Magenta RealTime 2 | yes | CC BY 4.0 weights, no claim on outputs | offline on NVIDIA | none | real-time only on Apple Silicon |
| Magenta RealTime 3 | yes (Google; 2.3B streaming encoder-decoder) | CC BY 4.0 weights (credit Google if you ship the weights), Google claims no rights in outputs | yes: Q8 GGUF about 2.8 GB of VRAM on the RTX 5060 Ti | none; audio.cpp (MIT, prebuilt Windows CUDA 13.3) | live accompaniment: listens to input audio and plays a role (bass, drums, other) in 40 ms frames; also text-only. Measured 2026-12-17: RTF 0.58-0.69, first audio 0.6 s warm; quieter (-14 to -22 LUFS), needs a few seconds to settle, sparse on a combat brief; an offline game cue stays with ACE-Step (R-20261217-1) |
| ACE-Step 1.5 in C++ | acestep.cpp (MIT, GGML: CPU, CUDA, ROCm, Metal, Vulkan; text + lyrics to 48 kHz WAV or MP3) and acestep.vst3 (MIT, official, a DAW plugin built on it) | | | none | for a machine without Python or a DAW-side draft; unmeasured here |
| Tencent SongGeneration, SongBloom | unclear | official repos gone or 404 | | custom | do not depend on them |
| Lyria 4 / 3.5 / 3 Clip (RealTime shut down 2026-12-15) | hosted | Gemini API terms, SynthID watermark | n/a | none | Lyria 4 USD 0.10 a request up to 5 min; 3.5 USD 0.08 a song, 0.04 a 30 s clip |
| ElevenLabs Music v2.5 | hosted | paid plans commercial, but film, TV and studio games need Enterprise | n/a | partner (SFX and speech only) | USD 0.15 a minute; stems, inpainting |
| Suno v6 / v6-wild / v6-mini | hosted | paid tiers get rights within a monthly download cap; remixes non-commercial | n/a | none | no public API; downloads capped (Pro 20, Premier 60 a month) |
| Udio | hosted | downloads disabled since 2025-10-29 | n/a | none | |

ACE-Step turbo also ships as turbo-shift1 (more detail, looser prompt following), turbo-shift3 (clearer timbre, can sound dry and thin) and an experimental turbo-continuous; the REST server picks one with `--model`, e.g. `acestep-v15-turbo-shift3` (ACE-Step 1.5 Tutorial). None tested here.

Local default order: ACE-Step XL, then MiniMax Music 3, YuE2 for score-led songs, Stable Audio 3
for loops and SFX.

## Editing and analysis

| Task | Tool | Licence | Note |
|---|---|---|---|
| Stems | adefossez/demucs v4 (`htdemucs`, `htdemucs_ft`, `htdemucs_6s`) | MIT code; no clear licence on the weights: the maintainer cannot grant one, and calls `htdemucs_6s` likely non-commercial | upstream archived; the fork is the home, little maintenance; `uvx --with numpy demucs` (the package leaves numpy out) |
| Stems, best vocals | BS-RoFormer / Mel-RoFormer via python-audio-separator, ZFTurbo MSST, UVR | MIT code, weights vary | |
| Separate by text prompt | Meta SAM Audio | SAM Licence, gated | read the licence before commercial use |
| Voice conversion | RVC WebUI, Applio | MIT | never convert into a real singer's voice without consent |
| Singing synthesis | DiffSinger | Apache 2.0 code | the community vocoder its guide starts from is CC BY-NC-SA 4.0 |
| Lyrics and captions from audio | ACE-Step Transcriber (HF ACE-Step/acestep-transcriber, MIT, audio-text-to-text); HeartTranscriptor (a Whisper tuned for lyrics: Chinese, English, Japanese, Korean, Spanish) | MIT; Apache 2.0 | untested here; HeartTranscriptor was trained on separated vocals, so split the stems first |
| Transcription to MIDI | MuScriptor (2026-07, weights CC BY-NC 4.0), MT3, basic-pitch | Apache 2.0 (MT3, basic-pitch) | |
| Beats, tempo, key | beat_this (MIT), librosa, Essentia (AGPL: call it, never vendor it) | | |
| Captioning | Music Flamingo; Qwen3-Omni; ACE-Step's LM and ACE-Step Captioner | NVIDIA non-commercial, research only; Apache 2.0; MIT | |
| Mastering | Matchering 2 (GPL-3.0, reference mastering), ffmpeg loudnorm | | |
| Sound effects | Stable Audio 3 Small-SFX, MMAudio (video to SFX), ElevenLabs SFX (USD 0.12 a minute) | Stable Audio 3 as above; MMAudio: MIT code, checkpoints CC BY-NC 4.0; ElevenLabs by plan | |

## ComfyUI audio nodes (0.38.2)

Native: ACE-Step 1.0 and 1.5 (`TextEncodeAceStepAudio1.5`, `EmptyAceStep1.5LatentAudio`,
`ReferenceTimbreAudio`), YuE2 (`YuE2GenerateABC`, `YuE2GenerateMusic`, `SheetSage2AudioToABC`),
MiniMax Music 3 (`MiniMaxMusic3TextEncode`, `EmptyMiniMaxMusic3LatentAudio`), Stable Audio;
LoadAudio, SaveAudio (FLAC), SaveAudioMP3, SaveAudioOpus, TrimAudioDuration, AudioConcat,
VAEDecodeAudioTiled. Partner: ElevenLabs (no music node), Sonilo (music). No Lyria, Suno or
Udio nodes. Templates ship for every native model (`audio_*` in the workflow templates).

Newer builds add ACE Music v1 Flash (`AceMusicFlashGenerateABC`, `TextEncodeAceMusicFlash`,
`EmptyAceMusicFlashLatentAudio`; Comfy-Org's tutorial and template, read 2026-12-16, R-20261216-2). The tutorial
names no first version; a third-party guide says 0.49.0, unchecked here.

ACE-Step 1.5 template defaults (seven templates and the Comfy-Org/ACE-Step-1.5 files, read 2026-12-07,
R-20261207-1): every turbo graph runs 8 steps, cfg 1, euler/simple, shift 3, whether it loads
`acestep_v1.5_turbo` (4.79 GB), the all-in-one `ace_step_1.5_turbo_aio` checkpoint (10.0 GB, through
CheckpointLoaderSimple) or `acestep_v1.5_xl_turbo_bf16` (9.97 GB). XL SFT runs 50 steps at cfg 7 and XL base
50 at cfg 6, both euler/simple, shift 3. Every XL template loads the 4B planner (8.4 GB); the recipes here
use the 1.7B one beside the XL DiT on 16 GB. Planner settings are cfg 2, temperature 0.85 and top_p 0.9,
except top_p 1.0 in the XL SFT template. XL turbo has no recipe: no take made with it has been heard here.

## Measured here

Measured 2026-11-02 on the RTX 5060 Ti 16 GB (weights from Comfy-Org/stable-audio-3 and Comfy-Org/YuE2,
ungated): Stable Audio 3 Medium, 8 steps lcm/simple cfg 1, a 60 s take in 9 s, exactly 60.0 s, -16.3 LUFS,
-1.9 dBTP. YuE2 3B int8 with ABC planning (template settings), 90 s asked, 78 s returned in 33 s, about
8.5 GB VRAM, -14.7 LUFS and +0.1 dBTP (master before use). A listener kept one take of each on 2026-11-03, so both are recipes
(`stable-audio3-medium`, `yue2-3b-int8`). Still unmeasured: any side-by-side listening test of ACE-Step against
MiniMax, or between these models.

## Stable Audio 3 captions

ComfyUI's template expands short ideas into one sentence in this order: genre and adjectives, main instruments, supporting layers, rhythm and percussion, mood woven in, then `BPM: X. Length: Y seconds`. It has separate versions for music, instrument, SFX and one-shot. Follow that shape by hand; not yet compared here by ear.

`TrackType: Music`, `Instrument` or `SFX` selects the output type (Stability's guide); whether the local ComfyUI route honours it is untested. In the same guide, audio-to-audio `init_noise_level` runs from 0.3 (almost no change) to 0.9 (large change), and inpainting works better on a large section first, since a very small one may ignore the prompt.

Variations of a loop: `mw.py gen --recipe stable-audio3-medium --task cover --src loop.wav --caption "..." --seeds 1,2,3,4` noises the source part of the way and denoises it with each seed (Tero Parviainen's recipe, in [Jordi Pons' list](https://artintech.substack.com/p/14-unconventional-uses-of-stable)). Checked by measurement, not by ear (R-20261223-7):

- At the default `--strength 0.5` chords and hits stay where they were, while timbre and detail change. Towards 0.3 the beat goes first, then the chords; at 0.2 little is left. Fresh seeds of the same caption do not share the chords. A plain, evenly spaced beat at a tempo named in the caption can match by itself; an uneven one does not.
- It holds the source more closely than an ACE-Step cover, which restyles. For another style over a tune, use ACE-Step or YuE2.
- The caption matters less than the source: describe the loop you have. An empty caption works too in the model, but `gen` asks for one.
- A quiet source is not followed: `gen` raises it for the model, lowers the takes again by the same amount and says so (`source_raised_db`). It refuses a silent one. The level is read from the peak, so one loud click hides a quiet body and the takes do not follow it: take the click out or level the source first.
- The take has the source's length to the sample (at 44.1 kHz), but a new seam: run `mw.py loop` and `mw.py seam` again.
- Repaint, continuation and turning a recording into samples need inpainting, which ComfyUI's own nodes do not offer for this model; stable-audio-tools does.

## YuE2 prompting

From ComfyUI's YuE2 page. Musical directions go in Style; Lyrics holds only sung words. Long prompts shrink the song budget (25 tokens per second): if audio cuts off, raise Max Duration, or shorten the prompt if the log says the budget was reduced. A notation warning means raising `max_abc_tokens`. For covers, keep line lengths and syllable counts near the original.

## Teaching a model one instrument

Checked 2026-11-13 (R-20261113-1). The ACE-Step LoKr route was run 2026-11-14 on 51 Hawaiian steel 78s (2B turbo and XL SFT): in a blind test neither adapter beat its base; the XL SFT base was preferred (LEARNINGS L-003). The other routes are untested.

- ACE-Step 1.5 LoRA: the repo's Gradio LoRA tab; its benchmark is 8 songs in about 1 hour on a 24 GB card and it lists 12 GB; a few songs suffice; captioned full mixes train fine. XL (4B) needs 12 GB with offload for inference, 20 GB recommended. LoRA training on XL: one fork reports about 2 GB of VRAM by streaming the weights from RAM (style-lora.md, small card).
- ACE-Step reference audio (style guidance) and repaint (regenerate a span with the rest as context): place a slide phrase or steer with a slide clip. Untested for timbre.
- Stable Audio Open: fine-tune with stable-audio-tools (`train.py --ckpt-path`); its community licence limits commercial use.
- MusicGen-melody (1.5B, 3.3B large): text plus a melody chromagram; chroma carries pitch class, not glides; CC BY-NC 4.0.
- Timbre transfer: RAVE/BRAVE (both CC BY-NC 4.0) or DDSP (Apache 2.0) over a rendered line; DDSP is monophonic and wants 30-60 min of clean audio. A Karplus-Strong model alone stays a plucked synth.
- Source audio from mixes: Demucs `htdemucs_6s` guitar stem, UVR or MVSep; no slide-specific separator. Bleed is acceptable for a LoRA or timbre model, risky for notes heard bare; sparse recordings (one guitar and a voice) separate best.
- Rights for a style LoRA on old records: US sound recordings published before 1923 entered the public domain on 1 January 2022, and each later year enters on 1 January 100 years after publication (1925 in 2026). Check each record. Caption in generic style words, never a performer's name; keep a model trained on non-public-domain audio out of anything that may be sold, and disclose AI content where a store asks.
- Full study with sources: the repository's ai-docs/research/2026-11-13-slide-guitar-study.md.

Alternate VAE: `ACESTEP_VAE_CHECKPOINT=scragvae` (MIT community finetune of the Oobleck VAE, auto-downloads, no GGUF) for a timbre and transient A/B on the REST route; untested here (ACE-Step 1.5 ALT_VAE doc, 2026-12-05). On the ComfyUI route a community conversion of it, `ace_1.5_scrag_vae.safetensors` (MIT, placed beside the stock VAE file), loads through the same VAELoader: `mw.py gen --set '{"vae": "ace_1.5_scrag_vae.safetensors"}'` swaps it on any ACE-Step recipe, so the A/B can keep the seed and the DiT. Its download is the user's call, and nobody here has heard it. A community XL merge of SFT and turbo is not worth the download yet: the one guide that tried it, at its turbo settings and seed, heard noise and worse pitch and advises against it (R-20261216-1).

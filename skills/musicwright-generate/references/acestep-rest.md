# ACE-Step REST server

Sources include the ACE-Step 1.5 docs (harvest item acestep15-docs-inference, https://github.com/ACE-Music/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/docs/en/INFERENCE.md, read 2026-12-05).

The ACE-Step 1.5 repository ships an API server (`acestep-api`, default `http://127.0.0.1:8001`).
It runs the 2B turbo model with the 5Hz LM planner and offers the tasks ComfyUI core lacks.
API reference: https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/API.md

## Start and check

```bash
cd <ACE-Step-1.5 checkout> && uv run acestep-api --host 127.0.0.1 --port 8001
curl http://127.0.0.1:8001/health        # models_initialized false until the first job loads them
```

- Choose the model at start: `ACESTEP_CONFIG_PATH=acestep-v15-base ACESTEP_INIT_LLM=false acestep-api --host
  127.0.0.1 --port 8001` for lego, complete and extract (the planner is off for source tasks, so skip
  loading it); add `ACESTEP_OFFLOAD_TO_CPU=true` for `acestep-v15-xl-base` on 16 GB.
- On Windows with the DiT offloaded to the CPU, the server's memory is reported to grow by 4 to 12 GB per
  generation (upstream PR #1368, open 2026-12-22): on long batches watch RAM and restart the server between jobs.
- Another decoder at start: `ACESTEP_VAE_CHECKPOINT=scragvae` loads ScragVAE (675 MB, fetched when the models
  first load, so the user's call) in place of the stock VAE. The server reads it when it loads the models and no
  request field changes it, so an A/B is two server starts. Its card says only the decoder was trained and the
  encoder is the stock one: latents, LoRAs and source audio read the same, and with the seed locked as below the
  two takes are one set of latents decoded twice. To look at such a pair: `mw.py sheet A B --max-hz 24000` shows
  a decoder's noise floor in a silent head or tail (the default sheet stops at 8 kHz), and
  `mw.py measure --silence-db -60 A B`, then -70 and -80, brackets it: the take whose silence stops being
  reported first has the higher floor. `mw.py compare` reads a floor as no change and ends at 16 kHz, so it
  under-reads a lift above 12 kHz. The card's own figures (29 dB more dynamic range, 2.3 dB more at 12-24 kHz)
  come with no clip count or method and no named training audio; unheard here. The repository's GGUF is for
  acestep.cpp, not this server. ComfyUI needs a converted file: one user reports the published one fails there
  with "VAE is invalid" (R-20261216-3).
- Restart the server to get the base model back after a PEFT LoRA. `POST /v1/lora/unload` answers "unloaded,
  using base model", but at 2e59c9d the adapter's layers stay in the model and keep acting. Loading a second LoRA
  under another name turns the first one off. Under the same name, the first keeps acting in every layer the second
  does not cover; the name defaults to the folder's, so two folders called `final` clash: send `adapter_name` (read in
  the code, not run; R-20261222-4). LoKr files take another path that does restore the model.
- Source tasks on base checkpoints need a server at or after commit ca1e85f (PRs #1273 and #1282):
  older servers force DCW on and base and sft models then return noise (issues #1259, #1288, #1299). mw.py sends
  `dcw_enabled: false` for these tasks; an older server ignores the field, so update the checkout.
- The Gradio UI (port 7860) is a separate process. Started with `--enable-api` it mounts the same routes, but
  runs each job inside the request, so one long job holds up every other call (issue #1381, open at 2e59c9d):
  use `acestep-api`, which queues.
- On cards without bf16 (Pascal, Turing: T4, P40, 1080 Ti, RTX 6000) the model runs in fp16, and any take with
  lyrics fails with "NaN or Inf latents" while instrumentals work: the lyric encoder overflows fp16. The
  `ACESTEP_DTYPE=float32` the error suggests is not read anywhere; the fix (PR #1377) was open at 2e59c9d. Render
  sung takes through ComfyUI or on a bf16 card.
- The first `/release_task` loads the models inside the request (about 2.5 min on a 16 GB card):
  use a 900 s submit timeout (mw.py does).
- It peaks about 10.4 GB with the 2B turbo and planner, 7.5 GB with the 2B base (16-25 s per 60 s
  take) and 13.5 GB with XL base on CPU offload (about 530 s for three 60 s takes, load included).
  Do not run it beside ComfyUI's ACE-Step XL or a video model on 16 GB: free ComfyUI's models first
  (`POST /free` with `{"unload_models": true, "free_memory": true}` cancels nothing) once its queue
  has been idle a few minutes, and stop the server by its process id afterwards.
- If the venv breaks after a Python update: `uv python install 3.12`, move `.venv` aside, `uv sync`,
  check `torch.cuda.is_available()`. Ask before rebuilding someone's environment.
- On Windows with Smart App Control on, the venv launcher can be blocked ("An Application Control
  policy has blocked this file"); start it through uv's base Python with the venv's site-packages
  added instead of rebuilding.

## Flow

`POST /release_task` (JSON) → `{"data": {"task_id"}}`; poll `POST /query_result`
`{"task_id_list": [id]}` until `status` 1 (done) or 2 (failed); download each result's `file`
through `GET /v1/audio?path=...`. `mw.py gen --recipe acestep-rest` does all of this.

Text-to-music payload: `prompt` (caption), `lyrics` (`[instrumental]` when none), `audio_duration`,
`audio_format` (server default mp3; mw.py sends wav, keep it for loops), `batch_size` (server default 2, max 8; mw.py sends 1), `thinking` (LM planner on),
`bpm`, `key_scale`, `use_random_seed` false + `seed`, or `sample_query` for a plain-language
description the LM turns into caption and lyrics.
With a hand-written caption send `use_cot_caption: false` (and `use_cot_language: false` with `vocal_language` set): the LM rewrites the caption whenever it is loaded, thinking on or off (ACE-Step 1.5 docs, checked 2026-12-05; upstream advice, untested here).

The seed does not fix a take on this route while the planner writes anything: at one take per request its
sampling ignores the seed (the default vllm backend never uses it; the PyTorch one seeds only batches of two or
more), so with `thinking` or the caption rewrite on, the same seed gives a different take (PR #1283, open at
2e59c9d; read in the code, untested here). `mw.py gen` says so. To fish and then lock a seed here, render with
`--set '{"thinking": false, "use_cot_caption": false}'` and give `--bpm` and `--key`, since the planner still
fills any field left empty; or fish through a ComfyUI recipe, whose planner takes the seed (R-20261106-2
re-rendered a kept take to the same MD5).

## Working from existing audio (`--task`)

| `task_type` | Does | Checkpoint | mw.py |
|---|---|---|---|
| `cover` | new performance following the source's structure | any | `--task cover --src F --strength 0.2-1` |
| `repaint` | regenerate a time window, keep the rest | any | `--task repaint --src F --start S --end E` |
| extend | repaint past the end to lengthen | any | as repaint, `--end` beyond the source |
| `lego` | add one part that plays along with the source | base only | `--task lego --src F --track woodwinds` |
| `complete` | add a backing band to a single part | base only | `--task complete --src F --track drums,bass` |
| `extract` | pull one part out of a mix | base only | `--task extract --src F --track vocals` |

Repaint can also swap only the words, or turn a verse into a chorus, inside the window while melody and band stay: give the new lyrics for that window (ACE-Step 1.5 docs, checked 2026-12-05; upstream advice, untested here). Repaint works on 3-90 s per pass; chain passes to extend further. The window edge is soft by default (`chunk_mask_mode` `auto`); when audio outside it must not move, add `--set '{"chunk_mask_mode": "explicit"}'` for a hard mask. Untested here; a check: repaint one window both ways, then `mw.py diff` outside it should be near silent for explicit.

The server peak-normalises every result to -1 dBFS, and for repaint that includes the source it splices back
in, with no request field to turn it off (issue #1374, closed by the stale bot unfixed; still so at 2e59c9d). The
rest of the track keeps its level only when the source already peaks at -1 dBFS and the new window peaks no
higher, as with a source this server made (the bit-identical check in recipes.json). A mastered or imported
source comes back louder or quieter outside the window, and a loud new window pulls the whole song down.
`mw.py gen --task repaint` on this route reports `outside_gain_db` per take and warns from 0.1 dB; ComfyUI's
repaint does not normalise.

Cover has two strengths here and they do different things; `mw.py gen` prints both effects as `cover_plan` (R-20261222-3; read in the code, unheard):

- `--strength` (`audio_cover_strength`, default 1) is the share of the steps that see the source, rounded down. On turbo's 8 steps anything under 0.13 rounds to none, and the take then ignores the source.
- `--cover-noise` (`cover_noise_strength`, default 0) starts the take from the source mixed with noise instead of from pure noise, and skips the steps before that point. This is what `--strength` does in ComfyUI. On turbo at shift 3 it has 8 positions: under 0.03 does nothing, 0.2 leaves 5 steps, and above 0.6 one step is left. `--strength` then counts only the steps left: 0.3 of 5 is one step.
- On a Mac the server ignores `--cover-noise`: its MLX backend, the default there, is never given the value and runs every step from pure noise. Use ComfyUI's `--strength` there, or a server on another machine.
- `--no-fsq` sends task `cover-nofsq`: the steps that see the source get its full latents instead of its 5 Hz codes. One DAW plugin's maintainer reports covers that follow the source better.
- That maintainer's starting point, by ear: `--cover-noise 0.2`, with `--strength 0.3` for instrumentals and 0.5-0.7 with vocals. Going lower on the noise start changes the chords.
- On sft and base the plan can be a step off, because the model rounds its schedule to bf16. Give `--steps 50` there: the server's default is 8 for every model, and also what it uses for a step count that is not a whole number (`20.5`, `50.0`).

Smoothing a join between two takes (upstream suggestion, untested here): `mw.py join a.wav b.wav` with a short crossfade, repaint a 4-8 s window centred on the seam, then `mw.py seam` on the result and listen.

ComfyUI is now the first choice for cover, repaint and extract: in a blind pair on one source a listener preferred the semantic-hint cover over a denoise-0.7 cover, rated the ComfyUI repaint better than the REST one, and rated extract on a punk mix as mostly the asked part alone (2026-11-03; one spot in the drums leaked, see acestep.md). Cover and repaint run without this server: `--task cover` or `--task repaint` on `acestep-xl-sft` goes through ComfyUI (cover at denoise 1 - strength: measured 2026-11-02 on one 30 s source, strength 0.7 keeps the source's structure with new timbre (log-spectrum correlation per 2 s 0.77-0.91, waveform 0.1-0.8; REST cover at 0.6 gave 0.62, ComfyUI at 0.3-0.5 gave 0.42-0.48), 0.85 is nearly a copy (waveform 0.9, and it clipped at 0 dBTP), so use 0.5-0.75 here; repaint needs the `AudioLatentRepaintMask` node from the hub's `comfy_nodes/` copied into ComfyUI's custom_nodes, and the audio outside the window comes back through a VAE round trip, correlation 0.96-1.00, not bit-identical). `--task cover` without `--strength` (ComfyUI; `--hints` says the same) follows the source's semantic hints, its 5 Hz codes decoded to 25 Hz, through the vendored `MWAceStep15CoverGuider` at denoise 1, as REST cover does with audio codes; first run 2026-11-03 on the same source with a jazz-trio caption: loudness-contour correlation to the source 0.29 against 0.03 for a denoise-0.7 cover with the same seed, and it peaked at 0 dBTP (master it). Give `--strength` for the denoise route.

- Parts (`--track`): woodwinds, brass, fx, synth, strings, percussion, keyboard, guitar, bass, drums,
  backing_vocals, vocals. There is no "flute": use `woodwinds` and say flute in the caption.
- `POST /v1/init {"model": ..., "slot": 1-3, "init_llm": false}` switches DiT or LM without a restart (slots 2-3 need `ACESTEP_CONFIG_PATH2/3` at start); requests take a `model` field; `GET /v1/models` and `GET /v1/stats` report state. An unset `ACESTEP_LM_MODEL_PATH` plans with the 0.6B LM. With `ACESTEP_API_KEY` set, send a Bearer header or `ai_token` (ACE-Step 1.5 API/INFERENCE docs, checked 2026-12-05; server was down, unverified live).
- The server loads one DiT at start, named by `ACESTEP_CONFIG_PATH` (default `acestep-v15-turbo`).
  For lego, complete and extract start it with `acestep-v15-base` (2B, 4.8 GB download) or
  `acestep-v15-xl-base` (4B, 20 GB as fp32 shards; needs `ACESTEP_OFFLOAD_TO_CPU=true` on 16 GB).
  Download with the checkout's `acestep-download --model <name> --skip-main`.
- mw.py uploads `--src` (the server refuses absolute paths outside its temp folder), sends the other
  fields as one `param_obj` JSON field, uses the source length as `--duration`, sends 50 steps for
  base-only tasks unless `--steps` says otherwise, and turns the planner off for every source task:
  with it on, servers before PR #1287 (2026-08-16) ignore the source (R-20261017-4).
- `--cfg`, `--steps`, `--shift` and `--set '{json}'` go into the payload; `--sampler`, `--scheduler`
  and `--planner` do not exist on this route and are listed under `ignored`.
- Turbo forces guidance to 1.0 (so `--cfg`, `use_adg` and `cfg_interval_*` do nothing) but does use shift, whatever API.md says: REST sends 8 steps at shift 3 by default, on a linear schedule bent by shift. The server runs at most 8 turbo steps, turbo-continuous included: it cuts the request before the model sees it, so API.md's 1-20 does not hold (R-20261222-3). Its code snaps custom timesteps to the 8-step schedules of shift 1, 2 and 3, so other steps or shifts leave the grid it was given (turbo-continuous takes shift 1-5); untested here. `mw.py gen` warns on each (R-20261215-5). DCW is on by default for turbo, off for base/sft (`dcw_mode` low/high/double/pix, default double; `dcw_scaler` 0.05, `dcw_high_scaler` 0.02, range 0-0.1). Base/sft levers: `use_adg`, steps 32-64 (64+ best), `cfg_interval_start/end`, `infer_method` ode/sde, custom `timesteps` (Python and Gradio only: `/release_task` declares the field and drops it, issue #1382, its fix PR #1383 closed unmerged; mw.py warns). LM fields: `lm_cfg_scale` (REST default 2.5), `lm_top_k`, `lm_top_p` 0.9, `lm_negative_prompt`, `lm_repetition_penalty`. `POST /format_input` or `use_format` has the LM rewrite caption and lyrics (same caveat as a hand-written caption) (ACE-Step 1.5 API/INFERENCE docs, checked 2026-12-05; server was down, unverified live).
- Sheet the result beside the source: check whether it is the new part alone or a mix, and whether
  its notes start in the source's rests (an answer) or on top of its notes (a double).
  `mw.py answer PART --lead SRC` measures it, and `mw.py analyze SRC PART` gives the part's
  tuning gap from the source (`cents_from_first`; TUNING-GAP over 30 cents). Lego plays
  along (about the same level in the rests as under the lead) and carries on into the lead's
  silent tail; `mw.py duck PART --under SRC --stem` shapes it into an answer (R-20261017-6).
- Expect most lego takes to fail, and fish with many seeds: one user counted about 1 usable take in 10 over a dense mix
  and 1 in 4 over a sparse one, on 24-32 s sources, with 2B base, XL base and acestep.cpp alike (issue #1375). A DAW
  plugin's maintainer gets good ones for vocals, backing vocals and brass, from a couple of minutes of source. For a
  short source, repeat it in whole bars to about 2 min, run lego on that and trim the part back. Without a LoRA the
  maintainer uses the 2B base, since plain XL base garbles now and then; with a LoRA trained on XL base, XL
  (both by ear, unheard here; R-20261222-4).
- Percussion lego over a free-time source invents its own tempo. Run `mw.py pulse SRC` first; with no
  steady pulse, re-render the source at a fixed bpm or place accents on its phrases.

Use only source audio the user owns or has licensed.

# Train and use a style LoRA (ACE-Step 1.5)

Checked 2026-11-13 (R-20261113-2). Training measured on one run. The first blind verdict (2026-11-14, LEARNINGS L-003) found the slide adapter no better than its base model, so nothing here is a recipe.

File names and turbo settings in "Use it in ComfyUI" follow the Comfy-Org repackage and ComfyUI's templates (harvest item acestep-comfy-workflows, https://huggingface.co/Comfy-Org/ACE-Step-1.5, read 2026-12-07; R-20261207-1).

## Data and captions

- Clips of at most about 120 s, each with `<clip>.caption.txt`, `<clip>.lyrics.txt` (`[Instrumental]`) and a dataset.json listing them.
- Every caption starts with a trigger word nobody else uses (`slidesteel`, `fretwood`), then generic style words. Put era and noise words (`1920s, vintage mono 78rpm recording, surface noise`) in the caption so the hiss binds to them, not to the trigger; leave them out at generation time.
- Fill `bpm`, `keyscale` and `timesignature` from a detector, never from the LM (it makes them up); keep Genre Ratio at 0. The official tutorial says trigger tags have limited effect, so judge style transfer by caption words, not by the trigger alone.
- Never a performer's name in a caption or file name.
- Licence tag per set, kept beside the adapter: **sellable** (public-domain recordings, CC0, own recordings) or **personal-only** (anything else). A personal-only adapter never goes into a product that may be sold, and stores that ask get an AI disclosure either way. See [licences.md](licences.md).

## Train with Side-Step (two runs)

Side-Step ships in the ACE-Step 1.5 repository (`train.py`). It refuses paths outside its own root ("Path escapes safe root"): keep tensors in `preprocessed_tensors/<name>` and output in `lora_output/<name>` under the ACE-Step checkout. The dataset JSON may live anywhere. `--preprocess` only preprocesses; training is a second run.

```
python train.py --plain --yes fixed --checkpoint-dir ./checkpoints --model-variant turbo --preprocess --dataset-json /abs/dataset.json --tensor-output ./preprocessed_tensors/<name> --max-duration 125
python train.py --plain --yes fixed --checkpoint-dir ./checkpoints --model-variant turbo --dataset-dir ./preprocessed_tensors/<name> --output-dir ./lora_output/<name> --adapter-type lokr --epochs 100 --save-every 10 --offload-encoder
```

- Measured on a 16 GB RTX 5060 Ti: about 8.9 GB VRAM in use during training, about 2 min per epoch over about 100 clips (so 100 epochs is about 3.3 h). The docs call 16 GB the minimum: long clips can run out of memory, so free VRAM between auto-labelling, preprocessing and training. Progress goes to TensorBoard (`lora_output/<name>/runs`), not the console.
- Official defaults (ACE-Step 1.5 LoRA tutorial, checked 2026-12-05; vendor advice, not measured here): LoKr dim 64, alpha 128, DoRA on, lr 0.03, gradient accumulation 4; about **500 epochs for about 100 songs, 800 for 10-20**. Our first run (100 epochs) was far below that, which may explain L-003. If VRAM runs out, turn on gradient checkpointing or cap clips at 125 s. Plain LoRA on a small set: rank 8-32, alpha twice the rank, dropout 0.1, lr 1e-4, warmup 50-100 steps. `python scripts/lora_plan.py --clips N` prints the epoch count, wall time and checkpoints to audition.
- Evaluate: audition three checkpoints (about 40%, 70% and 100% of the epochs) on fixed seeds against the base model, blind; the TensorBoard loss should fall steadily without spikes. The REST server also trains (`POST /v1/training/start_lokr` on :8001), but use it for turbo only (next bullet). Full SFT needs 8 GPUs of 40 GB or more, so it is out of reach here.
- Train base and sft models with Side-Step's `fixed`, as above. The Gradio tab, the REST server and Side-Step's `vanilla` train every model at turbo's 8 noise levels, the lowest 0.3, and never drop the caption, which a model that runs with cfg needs. A 50-step render on the linear schedule makes its last 6 steps below 0.3 at shift 3, and its last 14 at shift 1: noise levels such an adapter never saw. Only `vanilla` warns, and `--yes` skips its question. Read in the code at 2e59c9d; nobody here has compared the two by ear (R-20261222-5).
- Shift is a generation setting. The tutorial lists a training shift of 3.0, but no trainer reads it, and Side-Step does not save it with the adapter although its page says so. Note the model variant, steps and shift beside the adapter yourself.
- Two traps in this trainer, read in its code at 2e59c9d (R-20261222-1). With LoKr, leave `--attention-type` at `both`: with `self` or `cross` the target names match nothing and every linear layer is trained instead, the MLP included. And preprocess again when you change model size: 2B and XL tensors have the same shape, so training XL on tensors made with a 2B model raises no error.
- Checkpoints: `lora_output/<name>/checkpoints/epoch_N_loss_X/lokr_weights.safetensors` (LyCORIS LoKr, keys `lycoris_<decoder module>`; metadata names the algo and targets, by default q/k/v/o projections).

## Train on a small card (reported, not run here)

XL does not fit an 8 GB card whole. Both routes below keep the frozen weights in RAM and move them through the card (R-20261222-1).

- ai-toolkit (MIT) trains both sizes: `arch: ace_step_15` or `ace_step_15_xl`, with `layer_offloading: true` and `layer_offloading_transformer_percent`. Its files load in ComfyUI as they are.
- The fork Sion971/ace-step-studio (MIT) adds `--stream-blocks --stream-prefetch` to Side-Step's `fixed`. Its author reports, for 16 songs at rank 16 on an 8 GB card, 2.07 GiB peak and about 60 s an epoch for XL, and 1.25 GiB and 24 s for 2B turbo, where the normal mode takes 5.4 GiB and 22 s. XL needs about 10 GB of free RAM. The official trainer has no such mode.

## Use it in ComfyUI (native nodes, no custom pack)

ComfyUI's LoRA loader already maps `lycoris_*` and `base_model.model.*` keys onto the ACE-Step 1.5 decoder, and its weight adapters include LoKr, so no key conversion is needed. What must match is the **model size**: an adapter trained on turbo (2B, hidden 2048) does not fit the XL files (hidden 2560) and loads nothing. An adapter trained on the XL SFT model fits `acestep_v1.5_xl_sft_bf16` in ComfyUI (360 modules matched, 2026-11-14) and runs on the acestep-xl-sft recipe.

1. Put the DiT it was trained on into `models/diffusion_models`. For turbo that is `acestep_v1.5_turbo.safetensors` (4.79 GB): download it from Comfy-Org/ACE-Step-1.5 (`split_files/diffusion_models`) or copy the checkout's `checkpoints/acestep-v15-turbo/model.safetensors` under that name. They are one file (same size and SHA-256 on Hugging Face, 2026-12-07), and ComfyUI's turbo templates load it by that name; `acestep_v1.5_base.safetensors` is the 2B base checkpoint in the same way.
2. Check and install the adapter:
   `mw.py lora-check <lokr_weights.safetensors> --unet <models/diffusion_models/that file> --install <ComfyUI>/models/loras --name <trigger>_turbo_lokr_eN`
   It reports matched modules, keys ComfyUI will not map and shape mismatches (the wrong model size), and copies only when everything fits. It reads LoKr, LoHa, PEFT, kohya and ai-toolkit files. `active_layers` counts the layers the adapter changes: compare it with the targets you asked for. `zero_count` counts adapters that do nothing, and `broken` names layers with a missing or unfitting matrix. A file with less data than its header lists is refused: download it again.
3. Generate with the LoRA chained after the UNETLoader (`LoraLoaderModelOnly`, repeat `--lora` to stack):
   `mw.py gen --recipe acestep-xl-sft --set "{\"unet\":\"acestep_v1.5_turbo.safetensors\"}" --steps 8 --cfg 1.0 --sampler euler --scheduler simple --lora <file>:1.0 --caption "<trigger>, <style words>" ...`
   Turbo is distilled: the ACE-Step docs recommend 8 steps, and each of ComfyUI's turbo templates (2B, 2B with the 4B planner, the all-in-one checkpoint, XL turbo) runs 8 steps, cfg 1, euler, simple, shift 3. No listener has judged these settings here. Sweep strength (0.6, 0.8, 1.0) on fixed seeds and let the listener pick.
4. Or open [workflows/acestep15-turbo-lora.api.json](workflows/acestep15-turbo-lora.api.json) in ComfyUI (API format, the same graph) and change the LoRA name, strength and caption.

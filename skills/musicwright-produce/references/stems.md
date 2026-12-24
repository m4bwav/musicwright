# Stem separation (checked 2026-11-02)

Use it to: make game layers from one track (drums only for a combat layer), remove AI vocals
from an instrumental, check which stem an artefact sits in, or feed a remix. Separated stems
carry bleed and artefacts; fine for game layers at moderate levels, not for exposed solos.

| Tool | Licence | Notes |
|---|---|---|
| Demucs v4 (`adefossez/demucs`, v4.1.0 on PyPI) | MIT code, weights unclear (musicwright-generate references/licences.md) | upstream archived; the fork is the home, little maintenance. 4.1.0 no longer imports torchaudio, so the torchaudio 2.9 TorchCodec change does not touch it; the `demucs-torchcodec` and `demucs-infer` forks are not needed. Models `htdemucs` (default), `htdemucs_ft` (about 4x slower, a bit better), `htdemucs_6s` (adds guitar and piano; piano weak), `mdx_extra` |
| BS-RoFormer / Mel-RoFormer | MIT code, weights vary | best vocal separation; through `python-audio-separator`, ZFTurbo Music-Source-Separation-Training, or the UVR GUI |
| Meta SAM Audio | SAM Licence, gated | separate by a text prompt ("the flute"); read the licence first |
| ACE-Step `extract` | MIT | from the generator itself (base model, REST server) |
| UVR 6 `UVR_CLI` | MIT code, weights vary (list below) | Windows command line of Ultimate Vocal Remover 6 (2026-12-11): RoFormer, SCNet, MDX, VR and Demucs models, and ensembles of them; the section below |
| ElevenLabs, Suno, Mureka | plan terms | stems from the hosted service when the track came from there |

Commands (run 2026-11-02 on Windows: demucs 4.1.0, torch 2.15 CPU, Python 3.14; a 10 s clip in 3 s on CPU). The package does not declare numpy, so a bare `uvx demucs` fails with `No module named numpy`:

```bash
uvx --with numpy demucs --two-stems=vocals song.wav      # vocals + accompaniment
uvx --with numpy demucs -n htdemucs_ft song.wav          # drums, bass, other, vocals
```

uv installs the CPU build of torch from PyPI. For the GPU, add `--with torch --index https://download.pytorch.org/whl/cu128` (unchecked) or run it in a venv that already has CUDA torch, and pass `-d cuda`.

Lead vocal apart from backing vocals (karaoke, a lead to replace, harmonies to keep): run two
RoFormer models, one that takes out every voice and a karaoke model that takes out only the lead.
Then derive by subtraction: backing = mix minus all voices, backing vocals = all voices minus lead.
Turn the separator's output normalisation off first (python-audio-separator: normalization
threshold 1.0), since a rescaled stem cannot be subtracted, and give all tracks one shared gain.
They sum to the mix by construction, so stemcheck's residual says nothing here: the separators'
misses land in the derived tracks, so listen to those. Not yet run here (RESEARCH R-20261215-7).

## UVR 6 from a script (Windows; read at 6.0.3, not run here)

UVR 6 is a rewrite of the UVR GUI, and its installer also brings `UVR_CLI.exe`, so RoFormer separation no longer needs
a Python environment. The user installs it (https://github.com/Anjok07/ultimatevocalremovergui) and downloads each
model in its window: the command line cannot download one. From a checkout, `python -m uvr6.cli` takes the same commands.

```bat
UVR_CLI list-models
UVR_CLI separate --defaults --method mdx --model "<name as list-models prints it>" --format WAV --set wav_type_set="32-bit Float" --output stems\job1 song.wav
```

- `--defaults` every time; without it the run takes whatever was last saved in the window.
- `--method mdx` is also the method for RoFormer, MDX23C and SCNet models. Several songs in one call load the model once.
- Files are 16-bit unless `wav_type_set` says otherwise. Ask for float when a stem will be subtracted from the mix;
  normalising is off by default.
- One output folder per job, and read the stems from it: `1_song_(Vocals).wav`. A name already there is not replaced,
  the new file ends in `_2`. An ensemble also keeps every model's stems unless `--set is_save_all_outputs_ensemble=false`.
- Exit code 0: every file saved. 1: the run failed or some files are missing. 2: nothing ran (wrong option, unknown
  setting, model not installed).

## Which separator weights may go into work that is sold

"MIT code" says nothing about the weights. UVR 6 records what each publisher declared for the 51 community models it
added (`uvr6/data/download_checks_uvr6.json`, 2026-12-18): 23 declare no licence, 5 are non-commercial, 2 GPL-3.0,
21 permissive. No licence means no permission.

| Weights | Declared licence |
|---|---|
| XLANCE MSR: vocals, bass, drums, percussion, guitar, keys, synthesizer, orchestra (`chenxie95/xlance-msr-ckpt`) | MIT |
| BS-Polarformer Vocals pre-train (ZFTurbo, release v1.0.20) | MIT |
| BS-RoFormer Karaoke and Room Dereverb (anvuew) | GPL-3.0 |
| BS-RoFormer Karaoke 3 Stem (GiantAILab) | CC BY-NC 4.0 |
| BS-RoFormer Bowed Strings and Drums-Other (gilliaan) | CC BY-NC-SA 4.0 |
| BS-RoFormer HyperACE, Inst FNO, Large Inst, Resurrection (unwa); Mel-Band Flowers, Vocals FV7, Small Karaoke (Gabox); SCNet Huge (aname) | none |

For any other model read the licence on its own page before the stems go into something sold, and ask the publisher when
there is none. A declared licence does not say what the model was trained on. How these models compare by ear or by
score is not tested here.

After separating, run `mw.py stemcheck song.wav separated/htdemucs/song/*.wav`: do the stems sum back to the mix (residual, per band), each stem's share, and bleed between pairs; generative separators (SAM Audio, FLOMSS-style flow models) need it most.

Then `mw.py measure` each stem: all layers of one piece must share length, tempo
and key, and should be mastered to the same preset.

"""Plan an ACE-Step 1.5 style-LoRA (LoKr) run: epochs, wall time, checkpoints to audition, Side-Step command.

Provenance: written fresh by musicwright from the epoch table in the ACE-Step 1.5 LoRA training tutorial
(docs/en/LoRA_Training_Tutorial.md, commit ca1e85f, read 2026-12-05); harvest item acestep15-docs-training.
Source: https://github.com/ACE-Music/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/docs/en/LoRA_Training_Tutorial.md
Usage: python scripts/lora_plan.py --clips 100 [--minutes-per-epoch 2.0] [--name slide]
"""
import argparse


def epochs_for(clips):
    """Vendor advice: about 800 epochs for 10-20 songs, about 500 for about 100; interpolate, clamp outside."""
    if clips <= 20:
        return 800
    if clips >= 100:
        return 500
    return int(round((800 - (clips - 20) * 300 / 80) / 10) * 10)


def plan(clips, minutes_per_epoch, name):
    ep = epochs_for(clips)
    save = max(10, ep // 20)
    audition = [int(round(ep * f / save)) * save for f in (0.4, 0.7, 1.0)]
    hours = ep * minutes_per_epoch / 60
    cmd = ("python train.py --plain --yes fixed --checkpoint-dir ./checkpoints --model-variant turbo "
           f"--dataset-dir ./preprocessed_tensors/{name} --output-dir ./lora_output/{name} --adapter-type lokr "
           f"--epochs {ep} --save-every {save} --offload-encoder")
    return {"epochs": ep, "save_every": save, "audition": audition, "hours": round(hours, 1), "command": cmd}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--clips", type=int, required=True, help="number of training clips")
    ap.add_argument("--minutes-per-epoch", type=float, help="measured minutes per epoch "
                    "(default 0.02 x clips, from 2 min/epoch over 100 clips on a 5060 Ti)")
    ap.add_argument("--name", default="<name>")
    a = ap.parse_args()
    if a.clips < 1:
        ap.error("--clips must be at least 1")
    if a.minutes_per_epoch is not None and a.minutes_per_epoch <= 0:
        ap.error("--minutes-per-epoch must be positive")
    mpe = a.minutes_per_epoch if a.minutes_per_epoch is not None else 0.02 * a.clips
    p = plan(a.clips, mpe, a.name)
    print(f"epochs {p['epochs']}  save-every {p['save_every']}  about {p['hours']} h")
    print("audition epochs " + ", ".join(map(str, p["audition"])) + " on fixed seeds vs the base model, blind")
    print(p["command"])


if __name__ == "__main__":
    main()

"""Lint an ACE-Step 1.5 caption and lyrics before the first render (stdlib).

Provenance: written fresh by musicwright from the prompting advice in the ACE-Step 1.5 musician's guide and
tutorial (docs/en, commit ca1e85f, read 2026-12-05); harvest item acestep15-docs-prompting.
Source: https://github.com/ACE-Music/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/docs/en/ace_step_musicians_guide.md Upstream advice,
not measured here: each warning is a reason to look, not a rule.
Usage: python promptlint.py --caption "..." [--lyrics-file F] [--recipe acestep-rest] [--cfg 7] [--json]
"""
import argparse
import json
import re

TEMPO_KEY = re.compile(r"\b(\d{2,3}\s*bpm|[A-G][#b]?\s*(major|minor|maj|min)\b|\d/\d\s*time|\d/4)", re.I)
TAG = re.compile(r"^\[([^\]]+)\]\s*$")
STRETCH = re.compile(r"([aeiou])\1{2,}", re.I)


def syllables(line):
    words = re.findall(r"[a-zA-Z']+", line)
    return sum(max(1, len(re.findall(r"[aeiouy]+", w.lower())) - (w.lower().endswith("e") and len(w) > 2)) for w in words)


def lint(caption, lyrics="", recipe="", cfg=None):
    out = []
    if TEMPO_KEY.search(caption or ""):
        out.append(("caption-meta", "tempo, key or meter in the caption: put them in bpm/keyscale/timesignature"))
    if cfg is not None and "turbo" in recipe or (cfg is not None and recipe.startswith("acestep-rest")):
        out.append(("cfg-turbo", "cfg is ignored on turbo models: lower shift or switch recipe instead"))
    for n, raw in enumerate((lyrics or "").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = TAG.match(line)
        if m:
            if m.group(1).count(" - ") > 1 or (" - " in m.group(1) and "," in m.group(1).split(" - ", 1)[1]):
                out.append(("tag-stack", f"line {n}: one modifier per tag: {line}"))
            continue
        if STRETCH.search(line):
            out.append(("stretched-vowel", f"line {n}: stretched vowels are often ignored or mispronounced"))
        if not re.search(r"[a-zA-Z]", line):
            continue  # syllable count is Latin-script only
        s = syllables(line)
        if s < 6 or s > 10:
            out.append(("syllables", f"line {n}: about {s} syllables (6-10 sings best)"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--caption", default="")
    ap.add_argument("--lyrics-file")
    ap.add_argument("--recipe", default="")
    ap.add_argument("--cfg", type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    lyr = open(a.lyrics_file, encoding="utf-8").read() if a.lyrics_file else ""
    res = lint(a.caption, lyr, a.recipe, a.cfg)
    if a.json:
        print(json.dumps([{"code": c, "message": m} for c, m in res]))
    else:
        print("\n".join(f"{c}: {m}" for c, m in res) or "OK")


if __name__ == "__main__":
    main()

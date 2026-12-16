"""Lint an ACE-Step 1.5 caption and lyrics before the first render (stdlib).

Provenance: written fresh by musicwright from the prompting advice in the ACE-Step 1.5 musician's guide and
tutorial (docs/en, commit ca1e85f, read 2026-12-05); harvest item acestep15-docs-prompting.
Source: https://github.com/ACE-Music/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/docs/en/ace_step_musicians_guide.md Upstream advice,
not measured here: each warning is a reason to look, not a rule.
harvestwright: rikunarita-acestep15-prompt-guide https://note.com/rikunarita/n/n5c9d53950b27 tier - 2026-12-15
The lyric-rate check (with --duration) was added after a community guide advised 2-3 words a second; upstream's
200 examples/text2music prompts sing a median 0.9 syllables a second and 4 of them more than 3 (R-20261215-1 in
musicwright-generate).
harvestwright: rikunarita-acestep15-xl-post https://note.com/rikunarita/n/n4b380e7e501f tier - 2026-12-16
The 6-10 check leaves out any line with kana, Chinese characters or Hangul, an English word in it or not: all 75
such mixed lines in upstream's Japanese, Korean and Chinese examples were warned on their Latin words alone
(R-20261216-1 in musicwright-generate).
Usage: python promptlint.py --caption "..." [--lyrics-file F] [--duration 120] [--recipe acestep-rest] [--cfg 7] [--json]
       python promptlint.py --model flash --caption "..." [--lyrics-file F] [--duration 180] [--json]
"""
import argparse
import json
import re

TEMPO_KEY = re.compile(r"\b(\d{2,3}\s*bpm|[A-G][#b]?\s*(major|minor|maj|min)\b|\d/\d\s*time|\d/4)", re.I)
TAG = re.compile(r"^\[([^\]]+)\]\s*$")
STRETCH = re.compile(r"([aeiou])\1{2,}", re.I)
# Kana, CJK ideographs and Hangul: one character is counted as one sung syllable (a kanji with several morae
# counts once, so Japanese rates read low, never high).
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
# Syllables a second over the whole take; 196 of upstream's 200 example songs sit at or below it.
RATE_MAX = 3.0


def syllables(line):
    words = re.findall(r"[a-zA-Z']+", line)
    return sum(max(1, len(re.findall(r"[aeiouy]+", w.lower())) - (w.lower().endswith("e") and len(w) > 2)) for w in words)


def sung_syllables(lyrics):
    """Syllables in the sung lines: section tags skipped, Latin by vowel groups, kana/CJK/Hangul one per character."""
    total = 0
    for raw in (lyrics or "").splitlines():
        line = raw.strip()
        if line and not TAG.match(line):
            total += syllables(line) + len(CJK.findall(line))
    return total


# ACE Music v1 Flash (its own `acemusic` service, not an ACE-Step checkpoint) reads another prompt format, so
# --model flash runs these checks in place of the ACE-Step ones above and below.
# harvestwright: ace-music-v1-flash https://github.com/ACE-Music/ACE-Music-V1-Flash tier - 2026-12-16
# Written fresh from docs/PROMPTING.md, docs/API.md and the request checks in acemusic/options.py and
# acemusic/lm/contract.py (Apache 2.0, commit 1ee1691, read 2026-12-16), and from counts over its 200 example
# prompts (R-20261216-2 in musicwright-generate). Nothing was generated or heard: each warning is a reason to look.
FLASH_MAX = 4096      # description + lyrics, each stripped: the service refuses a longer request
FLASH_HEADINGS = 20   # the language model's prompt adds two headings (20 characters), then is cut at FLASH_MAX
FLASH_SECONDS = 600
NOT_SUNG = re.compile(r"^(\d{1,2}[.)]\s|[-*\u2022]\s)|[\u2600-\u27bf\U0001f300-\U0001faff]")
VOICE = re.compile(r"\b(vocals?|singer|sung|sings?|rapper|rapped)\b", re.I)
NO_VOICE = re.compile(r"\b(instrumental|no vocals?|without vocals?|vocal[- ]less|wordless)\b", re.I)


def lint_flash(caption, lyrics="", duration=None):
    """Checks for ACE Music v1 Flash: the limits its service enforces and the lyric layout its examples share."""
    out = []
    cap, lyr = (caption or "").strip(), (lyrics or "").strip()
    if not cap:
        out.append(("flash-caption", "no description: the service refuses a request without one"))
    size = len(cap) + len(lyr)
    if size > FLASH_MAX:
        out.append(("flash-length", f"description and lyrics are {size} characters together; the service refuses "
                                    f"more than {FLASH_MAX}: cut {size - FLASH_MAX}"))
    elif size + FLASH_HEADINGS > FLASH_MAX:
        out.append(("flash-length", f"description and lyrics are {size} characters together; with its headings the "
                                    f"language model's prompt is cut at {FLASH_MAX}, so the last "
                                    f"{size + FLASH_HEADINGS - FLASH_MAX} characters of the lyrics are lost: cut that many"))
    if duration and duration > FLASH_SECONDS:
        out.append(("flash-duration", f"{duration:g} s asked; Flash writes at most {FLASH_SECONDS} s"))
    tagged, sung, chorus, cur = False, 0, [], None
    for n, raw in enumerate(lyr.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = TAG.match(line)
        if m:
            name = m.group(1).split(" - ")[0].strip().lower()
            cur = [n, 0] if "chorus" in name and not name.startswith(("pre", "post")) else None
            if cur:
                chorus.append(cur)
            tagged = True
            continue
        sung += 1
        if cur:
            cur[1] += 1
        if not tagged and sung == 1:
            out.append(("flash-no-section", f"line {n}: sung lines before the first section tag; every one of "
                                            "upstream's 200 example lyrics opens with a tag such as [Intro] or [Verse 1]"))
        if NOT_SUNG.search(line):
            out.append(("flash-not-sung", f"line {n}: numbering, a bullet or an emoji is read as words to sing: {line[:40]}"))
    if any(k for _, k in chorus):
        for n, k in chorus:
            if not k:
                out.append(("flash-chorus-once", f"line {n}: a chorus tag with no lines under it is an instrumental "
                                                 "passage; Flash sings only what is written, so write the chorus out again"))
    if lyr and not sung and VOICE.search(cap) and not NO_VOICE.search(cap):
        out.append(("flash-no-words", "the description names a voice but the lyrics hold only tags: the language "
                                      "model is then told [Instrumental]; add the sung lines or say instrumental"))
    return out


def lint(caption, lyrics="", recipe="", cfg=None, duration=None, model="acestep"):
    if model == "flash":
        return lint_flash(caption, lyrics, duration)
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
        if CJK.search(line) or not re.search(r"[a-zA-Z]", line):
            continue  # 6-10 is advice for Latin-script lines; a line with kana, CJK or Hangul is left alone
        s = syllables(line)
        if s < 6 or s > 10:
            out.append(("syllables", f"line {n}: about {s} syllables (6-10 sings best)"))
    if duration and duration > 0:
        sung = sung_syllables(lyrics)
        if sung / duration > RATE_MAX:
            need = -(-sung // int(RATE_MAX))
            out.append(("lyric-rate", f"about {sung} sung syllables in {duration:g} s, {sung / duration:.1f} a second; "
                                      f"upstream's example songs median 0.9, rarely above {RATE_MAX:g}: cut lines or "
                                      f"set the duration to at least {need} s"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--caption", default="")
    ap.add_argument("--lyrics-file")
    ap.add_argument("--duration", type=float, help="seconds of the take; checks how densely the lyrics are sung")
    ap.add_argument("--recipe", default="")
    ap.add_argument("--cfg", type=float)
    ap.add_argument("--model", choices=["acestep", "flash"], default="acestep",
                    help="flash: ACE Music v1 Flash's prompt format (length limits, section tags, repeated "
                         "choruses) in place of the ACE-Step 1.5 checks; --recipe and --cfg are then unused")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    lyr = open(a.lyrics_file, encoding="utf-8").read() if a.lyrics_file else ""
    res = lint(a.caption, lyr, a.recipe, a.cfg, a.duration, a.model)
    if a.json:
        print(json.dumps([{"code": c, "message": m} for c, m in res]))
    else:
        print("\n".join(f"{c}: {m}" for c, m in res) or "OK")


if __name__ == "__main__":
    main()

"""Carry a short played melody into a whole piece (mw.py carry).

The player's few notes come from a small set; the answer that follows is free, and then the piece goes on with the same
tune harmonised. Everything here is notes: `compose` returns .mws text for the loop and for a lead-in that swells under
the sound effect. A `.melody.json` (format "played-melody") says what was played; sfxwright writes one, any tool can.
"""
import json
import math
import random
from pathlib import Path

import notation

MODES = {"dorian": (0, 2, 3, 5, 7, 9, 10), "major": (0, 2, 4, 5, 7, 9, 11), "mixolydian": (0, 2, 4, 5, 7, 9, 10),
         "minor": (0, 2, 3, 5, 7, 8, 10), "phrygian": (0, 1, 3, 5, 7, 8, 10), "lydian": (0, 2, 4, 6, 7, 9, 11)}
LEADS = {"ocarina": 79, "flute": 73, "panpipe": 75, "horn": 60, "harp": 46, "musicbox": 10, "crystal": 9}


def read_melody(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != "played-melody" or d.get("version") != 1:
        raise notation.NotationError("%s is not a played-melody version 1 file (sfxwright: sfx.py melody writes one)" % Path(path).name)
    try:
        notes = [(int(n["midi"]), float(n["beats"])) for n in d["notes"]]
        return {"notes": notes, "tonic": notation.parse_pitch_name(d["tonic"]), "mode": d["mode"], "bpm": float(d["bpm"]),
                "meter": int(d["meter"][0]), "instrument": d.get("instrument", "ocarina"), "bloom_bars": int(d.get("bloom_bars", 1)),
                "files": d.get("files") or {}, "bleed_s": (d.get("timing_s") or {}).get("bleed")}
    except (KeyError, TypeError, ValueError, IndexError) as e:
        raise notation.NotationError("%s: a field is missing or wrong (%s)" % (Path(path).name, e))


def parse_play(text):
    notes, beats = [], 1.0
    for tok in text.split():
        p, _, b = tok.partition(":")
        try:
            beats = float(b) if b else beats
        except ValueError:
            raise notation.NotationError("cannot read %r; write it like A4:1.5" % tok)
        if not 0 < beats <= 16:
            raise notation.NotationError("a note lasts more than 0 and at most 16 beats, got %r" % tok)
        notes.append((notation.parse_pitch_name(p), beats))
    return notes


def triads(tonic, mode):
    """Major and minor triads of the mode: [(symbol, degree, root pitch class, pitch classes)]. Diminished ones are left out."""
    scale, out = MODES[mode], []
    for d in range(7):
        r, t, f = scale[d], scale[(d + 2) % 7], scale[(d + 4) % 7]
        third, fifth = (t - r) % 12, (f - r) % 12
        if fifth == 7:
            root = (tonic + r) % 12
            out.append((notation._pname(60 + root)[:-1] + ("m" if third == 3 else ""), d, root, frozenset((root + i) % 12 for i in (0, third, 7))))
    return out


def by_bar(notes, meter, bars):
    """Notes as (pitch, start, beats) cut at the bar lines, one list per bar."""
    out, at = [[] for _ in range(bars)], 0.0
    for p, b in notes:
        left = b
        while left > 1e-9:
            k = int(at // meter + 1e-9)
            n = min(left, (k + 1) * meter - at)
            if k < bars:
                out[k].append((p, at - k * meter, n))
            at, left = at + n, left - n
    return out


def fit(chord, bar):
    """How much of a bar's melody the chord holds; the first beat and long notes count most."""
    return sum(n * (1.5 if s == 0 else 1.0) * (1 if p % 12 in chord[3] else -0.6) for p, s, n in bar)


def harmonise(bars, chords, rng, last_open=True):
    """One chord a bar. Home first when the tune can bear it; the last bar stays off the first chord, so the piece can turn round."""
    out = []
    for i, bar in enumerate(bars):
        run = next((k for k, c in enumerate(reversed(out)) if c is not out[-1]), len(out))  # how long the last chord has held

        def score(c):
            s = fit(c, bar) + rng.random() * 0.6
            s += 99 if i == 0 and c[1] == 0 and fit(c, bar) >= 0 else 0
            s -= 1.2 * run if out and out[-1] is c else 0
            if i == len(bars) - 1 and last_open:
                s += {0: -9, 4: 2.5, 6: 2.0}.get(c[1], 0) - (9 if out and c is out[0] else 0)
            return s
        out.append(max(chords, key=score))
    return out


def answer(rng, trigger, chords, scale_pcs, meter, lo, hi):
    """The free half. It borrows the played rhythm, leans the other way, and lands on chord tones on strong beats."""
    first = [n for p, s, n in by_bar(trigger, meter, 1)[0]]
    first = first if abs(sum(first) - meter) < 1e-6 else [1.0] * meter
    ladder = [p for p in range(lo, hi + 1) if p % 12 in scale_pcs]
    direction = -1 if trigger[-1][0] >= trigger[0][0] else 1
    cur, out = min(range(len(ladder)), key=lambda i: abs(ladder[i] - trigger[-1][0])), []
    for k, chord in enumerate(chords):
        rhythm = [float(meter)] if k == len(chords) - 1 else list(first)
        if k % 2 and len(rhythm) > 2 and k != len(chords) - 1:
            rhythm = rhythm[::-1]
        at = 0.0
        for b in rhythm:
            if at == 0 or b >= 2:  # strong or long: the nearest chord tone that goes our way
                tones = [i for i, p in enumerate(ladder) if p % 12 in chord[3]]
                cur = min(tones, key=lambda i: (abs(i - (cur + direction)), i))
            else:
                cur = cur + direction * rng.choice((1, 1, 1, 2))
            if cur <= 1 or cur >= len(ladder) - 2:
                direction = -direction
            cur = max(0, min(len(ladder) - 1, cur))
            out.append((ladder[cur], b))
            at += b
    return out


def _tok(p, b):
    return "%s:%g" % ("-" if p is None else notation._pname(p), b)


def _voicing(chord, low=53):
    return sorted(low + (pc - low) % 12 for pc in chord[3])


def compose(mel, seed=1, sections=4, shape="loop", title=""):
    """The piece as .mws text plus what a check or an engine needs to know about it."""
    notes, meter, tonic, mode = mel["notes"], mel["meter"], mel["tonic"], mel["mode"]
    if mode not in MODES:
        raise notation.NotationError("unknown mode %r; have %s" % (mode, ", ".join(sorted(MODES))))
    if meter not in (3, 4):
        raise notation.NotationError("carry writes 3/4 and 4/4, got %r" % meter)
    if not 3 <= len(notes) <= 16:
        raise notation.NotationError("a played melody has 3 to 16 notes, got %d" % len(notes))
    rng = random.Random("carry:%s:%s:%s" % (seed, tonic, notes))
    total = sum(b for _, b in notes)
    tb = int(math.ceil(total / meter - 1e-9))
    trig = list(notes) + ([(None, tb * meter - total)] if tb * meter - total > 1e-9 else [])
    period = max(4, 2 * tb)
    chords = triads(tonic, mode)
    pcs = {(tonic + i) % 12 for i in MODES[mode]}
    played = [p for p, _ in notes]
    lo, hi = min(min(played), tonic) - 3, max(max(played), tonic + 12) + 3
    times = 2 if tb == 1 else 1  # one bar is too short for a phrase: say it, answer, say it, answer further
    slow = [(p if p is None else p - 12, b * 2) for p, b in trig]  # the tune at half speed, an octave down

    def section(with_slow):
        span = period // times
        bars = []
        for _ in range(times):
            bars += by_bar([(p, b) for p, b in trig if p is not None], meter, tb) + [[] for _ in range(span - tb)]
        under = by_bar([(p, b) for p, b in slow if p is not None], meter, period) if with_slow else [[]] * period
        both = [a + b for a, b in zip(bars, under)]
        ch = harmonise(both, chords, rng)
        lead = []
        for t in range(times):
            lead += trig + answer(rng, notes, ch[t * span + tb:(t + 1) * span], pcs, meter, lo, hi)
        return ch, lead

    plain, big = section(False), section(True)
    parts = {k: [] for k in ("lead", "pad", "bass", "harp", "strings", "bells", "shaker", "kick")}
    steps, prog = meter * 2, []
    rest = _tok(None, period * meter)
    for i in range(sections):
        kind = ("plain", "moving", "full", "thin")[i % 4]
        ch, lead = big if kind == "full" else plain
        prog += ch
        parts["bells" if kind == "thin" else "lead"] += [_tok(p if p is None or kind != "thin" else p + 12, b) for p, b in lead]
        parts["lead" if kind == "thin" else "bells"].append(rest)
        for c in ch:
            v = _voicing(c)
            parts["pad"].append("+".join(notation._pname(p) for p in v) + ":%d" % meter)
            root = 36 + (c[2] - 36) % 12
            parts["bass"] += [_tok(root, meter)] if kind in ("plain", "thin") else [_tok(root, meter - 1), _tok(root + 7, 1)]
            if kind in ("moving", "full"):
                walk = [v[0], v[1], v[2], v[1] + 12, v[2], v[1]]
                parts["harp"] += [_tok(walk[j % 6] + 12, 0.5) for j in range(steps)]
        if kind not in ("moving", "full"):
            parts["harp"].append(rest)
        used = sum(b for _, b in slow)
        parts["strings"] += ([_tok(p, b) for p, b in slow] + ([_tok(None, period * meter - used)] if period * meter > used else [])) if kind == "full" else [rest]
        parts["shaker"].append(("Xxxx" * 2)[:steps] + "*%d" % period if kind in ("moving", "full") else rest)
        parts["kick"].append(("x...x..." if meter == 4 else "x.....") + "*%d" % period if kind == "full" else rest)
    home = chords[0]
    bars = period * sections
    if shape == "stop":  # two bars of ending on the major chord of home, also in a minor mode
        end = (notation._pname(60 + tonic % 12)[:-1], 0, tonic % 12, frozenset((tonic + i) % 12 for i in (0, 4, 7)))
        for name, toks in parts.items():
            tail = {"lead": [_tok(tonic + 12, 2 * meter)], "bass": [_tok(36 + (tonic - 36) % 12, 2 * meter)],
                    "pad": ["+".join(notation._pname(p) for p in _voicing(end)) + ":%d" % (2 * meter)]}.get(name, [_tok(None, 2 * meter)])
            toks += tail
        prog += [end, end]
        bars += 2
    sounding = {k: v for k, v in parts.items() if any(not t.startswith("-:") for t in v)}
    lead_prog = mel.get("program") or LEADS.get(mel["instrument"], 79)
    head = (["title: " + title] if title else []) + ["bpm: %g" % mel["bpm"], "meter: %d/4" % meter]
    lines = head + ["# one chord a bar: " + " ".join(c[0] for c in prog)]
    for name, toks in sounding.items():
        number = " %d" % lead_prog if name == "lead" else ""
        lines.append("part %s%s: %s" % (name, number, " ".join(toks)))
    swell = "+".join(notation._pname(p) for p in _voicing(home)) + ":%d" % (mel["bloom_bars"] * meter)
    return {"mws": "\n".join(lines) + "\n", "bars": bars, "trigger_bars": tb, "section_bars": period, "chords": [c[0] for c in prog],
            "leadin_mws": "\n".join(head + ["part pad: " + swell, "part strings: " + swell]) + "\n",
            "seconds": bars * meter * 60.0 / mel["bpm"], "pcs": pcs, "open_end": shape == "loop" and prog[-1][1] != 0 and prog[-1] is not prog[0],
            "off_mode": sorted({notation.midi_name(p) for p in played if p % 12 not in pcs})}


def checks(score, piece, mel):
    """Readings a person or a test can act on: notes outside the mode, chord tones on the first beat of each bar, lengths."""
    meter, pitched = mel["meter"], [t for t in score.tracks if not t.drums]
    want = piece["bars"] * meter
    ends = {t.name: round(max(n.end() for n in t.notes), 3) for t in pitched if t.notes}
    hit = total = 0
    for t in pitched:
        if t.name not in ("lead", "bells"):
            continue
        for n in t.notes:
            if abs(n.start % meter) < 1e-6:
                parts = notation.chord_parts(piece["chords"][int(n.start // meter)])
                hit, total = hit + (n.pitch % 12 in {(parts[0] + i) % 12 for i in parts[2]}), total + 1
    stray = sorted({notation.midi_name(n.pitch) for t in pitched for n in t.notes if n.pitch % 12 not in piece["pcs"]})
    return {"notes_outside_mode": stray, "downbeats_on_chord": round(hit / total, 2) if total else None,
            "too_long": sorted(k for k, v in ends.items() if v > want + 1e-6), "ends_open": piece["open_end"]}

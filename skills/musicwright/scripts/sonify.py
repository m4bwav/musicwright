#!/usr/bin/env python3
"""sonify.py: numbers that change over time play a synth (standard library only). One JSON object per run.
harvestwright: bsky-sim-synth https://bsky.app/profile/badpantssituation.bsky.social/post/3mekodhqfr22v blog - 2026-12-31
(method only, described in a sentence by @badpantssituation: harmonized voices whose pitch is a blob's position, filter
cutoff by how close the blobs are; written fresh)

  map FILE.csv --pitch a,b [--bright c] [--hit d] --out song.wav
        each --pitch column is a voice: its value picks a step of the key, low value = low note
        --bright opens the low-pass filter (dull to bright); --hit plucks a note whenever it goes up
  demo --out song.wav [--csv blobs.csv] [--voices 6] [--seed 1]
        blobs drifting in a box: height is pitch, crowding is brightness, a collision plucks

Rows are evenly spaced unless --time names a column. All pitch columns share one range (so that voices compare)
unless --each. The result is checked: every note in the key, the note within a step of the value at each row, no
clipping, not more note changes than an ear can follow. Whether it sounds good is for a listener to say.
"""
import argparse, array, csv, json, math, os, sys, wave

RATE, CTRL = 44100, 100          # samples and control steps a second
MODES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10), "dorian": (0, 2, 3, 5, 7, 9, 10),
         "lydian": (0, 2, 4, 6, 7, 9, 11), "phrygian": (0, 1, 3, 5, 7, 8, 10), "mixolydian": (0, 2, 4, 5, 7, 9, 10),
         "major pentatonic": (0, 2, 4, 7, 9), "minor pentatonic": (0, 3, 5, 7, 10), "whole tone": (0, 2, 4, 6, 8, 10),
         "chromatic": tuple(range(12))}
NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
STICK = 0.65                     # a value must pass a step's border by 0.15 of a step before the note changes
BUSY = 8.0                       # note changes a second in one voice above which the ear hears a blur
TOP = 0.6                        # highest sample, room for the game or video it goes under


def parse_key(text):
    """'A minor pentatonic', 'F# dorian', 'Bb' -> (pitch class, mode name)."""
    root, _, mode = text.strip().partition(" ")
    base = NAMES.get(root[:1].upper())
    if base is None or root[1:] not in ("", "#", "b"):
        raise ValueError("unknown key %r; write it like 'A minor pentatonic'" % text)
    mode = " ".join(mode.lower().split()) or "major"
    if mode not in MODES:
        raise ValueError("unknown mode %r; one of %s" % (mode, ", ".join(MODES)))
    return (base + {"": 0, "#": 1, "b": -1}[root[1:]]) % 12, mode


def ladder(key, low, octaves):
    """MIDI notes of the key from the first at or above `low`, that many octaves, top note included."""
    root, mode = parse_key(key)
    return [n for n in range(low, low + 12 * octaves + 12) if (n - root) % 12 in MODES[mode]][:len(MODES[mode]) * octaves + 1]


def read_csv(path, time=None, counters=()):
    """{column: [numbers]}; rows are resampled to even steps when `time` names a column. A counter jumps at its row
    instead of sloping up to it, so that one event stays one event."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 2:
        raise ValueError("need a header and at least 2 rows")
    if any(None in r for r in rows):
        raise ValueError("a row has more cells than the header (a decimal comma? write 1.5, not 1,5)")
    out = {}
    for name in rows[0]:
        try:
            col = [float(r[name]) for r in rows]
        except (TypeError, ValueError):
            continue
        if name is not None and all(math.isfinite(v) for v in col):
            out[name] = col
    if time is not None:
        ts = pick(out, time)
        if any(b <= a for a, b in zip(ts, ts[1:])):
            raise ValueError("--time column %r must rise from row to row" % time)
        n = max(2, 1 + int(round((ts[-1] - ts[0]) / min(b - a for a, b in zip(ts, ts[1:])))))
        if n > 1000000:
            raise ValueError("--time column %r has rows %d times closer together than the whole is long; cut the file into parts "
                             "or leave --time out for evenly spaced rows" % (time, n - 1))
        grid = [ts[0] + (ts[-1] - ts[0]) * i / (n - 1) for i in range(n)]
        out = {k: [(held if k in counters else at_time)(ts, v, t) for t in grid] for k, v in out.items() if k != time}
    return out


def pick(table, name):
    if name not in table:
        raise ValueError("no column %r with a number in every row; there are: %s" % (name, ", ".join(sorted(table)) or "none"))
    return table[name]


def at_time(ts, vs, t):
    lo, hi = 0, len(ts) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if ts[mid] <= t else (lo, mid)
    u = (t - ts[lo]) / (ts[hi] - ts[lo])
    return vs[lo] + (vs[hi] - vs[lo]) * min(1.0, max(0.0, u))


def held(ts, vs, t):
    """The value of the last row at or before t."""
    lo, hi = 0, len(ts)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if ts[mid] <= t + 1e-9 * (ts[-1] - ts[0]) else (lo, mid)
    return vs[lo]


def stretch(col, n):
    """A column as n control steps: straight lines between rows, or the mean of the rows in a step when there are more."""
    out = []
    if len(col) > n:
        for i in range(n):
            part = col[i * len(col) // n:(i + 1) * len(col) // n]
            out.append(sum(part) / len(part))
        return out
    for i in range(n):
        p = i * (len(col) - 1) / max(1, n - 1)
        j = min(int(p), len(col) - 2)
        out.append(col[j] + (col[j + 1] - col[j]) * (p - j))
    return out


def unit(col, lo, hi):
    return [min(1.0, max(0.0, (v - lo) / (hi - lo))) if hi > lo else 0.5 for v in col]


def to_steps(u, count):
    """0..1 -> index on a ladder of `count` notes, holding a note until the value has clearly left it."""
    out, now = [], None
    for v in u:
        p = v * (count - 1)
        if now is None or abs(p - now) > STICK:
            now = int(p + 0.5)
        out.append(now)
    return out


def ranks(v):
    order, out, i = sorted(range(len(v)), key=lambda k: v[k]), [0.0] * len(v), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2.0
        i = j + 1
    return out


def rank_corr(a, b):
    """Spearman's rho, None when one side never changes."""
    a, b = ranks(a), ranks(b)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    sa, sb = sum((x - ma) ** 2 for x in a), sum((y - mb) ** 2 for y in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sa * sb) if sa and sb else None


# ---------------------------------------------------------------- sound
_TABLES = {}


def table(freq, cutoff):
    """One period (1024 points) of a saw through a low-pass, no partial above 16 kHz. Kept per half octave and third of an octave of cutoff."""
    key = (math.ceil(2 * math.log2(freq)), int(round(3 * math.log2(cutoff))))
    if key not in _TABLES:
        f, fc = 2 ** (key[0] / 2.0), 2 ** (key[1] / 3.0)
        amps = [(h, 1.0 / h / math.sqrt(1 + (h * f / fc) ** 4)) for h in range(1, min(60, max(1, int(16000 / f))) + 1)]
        amps = [(h, a) for h, a in amps if a > 0.001] or [(1, amps[0][1])]
        t = [sum(a * math.sin(2 * math.pi * h * i / 1024) for h, a in amps) for i in range(1024)]
        _TABLES[key] = t + [t[0]]
    return _TABLES[key]


def voice(notes, bright, gain, phase=0.0):
    """Mono samples of one voice: notes glide in 40 ms, the filter follows `bright` (0..1). A dull filter makes high
    notes quieter, as on a real synth (24 dB over three octaves at the lowest setting, 3 dB at the default)."""
    hop, out, pitch, bri = RATE // CTRL, array.array("f"), float(notes[0]), bright[0]
    freq = 440.0 * 2 ** ((pitch - 69) / 12)
    last = table(freq, 250 * 32 ** bri)
    for n, b in zip(notes, bright):
        pitch += (n - pitch) * 0.45
        bri += (b - bri) * 0.2
        nxt = 440.0 * 2 ** ((pitch - 69) / 12)
        tab, step, d = table(nxt, 250 * 32 ** bri), freq / RATE * 1024, (nxt - freq) / hop / RATE * 1024
        for i in range(hop):
            j = int(phase)
            s = tab[j] + (tab[j + 1] - tab[j]) * (phase - j)
            if last is not tab:       # cross-fade between two filter settings, so that a change makes no click
                o = last[j] + (last[j + 1] - last[j]) * (phase - j)
                s = o + (s - o) * i / hop
            out.append(s * gain)
            phase += step
            step += d
            if phase >= 1024:
                phase -= 1024
        freq, last = nxt, tab
    return out


def pluck(buf, at, note, gain, seconds=0.9):
    """Add a plucked note: a bright start whose upper partials die first."""
    f = 440.0 * 2 ** ((note - 69) / 12)
    parts = [(h, 1.0 / h) for h in (1, 2, 3, 4) if h * f < 16000]
    for i in range(min(int(seconds * RATE), len(buf) - at)):
        t = i / RATE
        e = min(1.0, i / 60.0) * math.exp(-4.5 * t) * (1 - i / (seconds * RATE))
        buf[at + i] += gain * e * sum(a * math.exp(-5.0 * (h - 1) * t) * math.sin(2 * math.pi * h * f * t) for h, a in parts)


def play(pitch, bright=None, hits=None, key="A minor pentatonic", low=45, octaves=3, seconds=20.0, each=False, span=None):
    """Columns -> (left, right, report). pitch: [(name, values)]; bright, hits: values or None."""
    n = max(2, int(round(seconds * CTRL)))
    notes = ladder(key, low, octaves)
    lo, hi = span or (min(min(v) for _, v in pitch), max(max(v) for _, v in pitch))
    gain, voices, tracks = 0.5 / math.sqrt(len(pitch)), [], []
    astray = []
    b = unit(stretch(bright, n), min(bright), max(bright)) if bright else [0.45] * n
    total = n * (RATE // CTRL)
    left, right = array.array("f", bytes(4 * total)), array.array("f", bytes(4 * total))
    for k, (name, col) in enumerate(pitch):
        u = unit(stretch(col, n), *((min(col), max(col)) if each else (lo, hi)))
        track = [notes[i] for i in to_steps(u, len(notes))]
        tracks.append(track)
        changes = sum(x != y for x, y in zip(track, track[1:]))
        rows = unit(col, *((min(col), max(col)) if each else (lo, hi)))
        then = [track[i * (n - 1) // (len(col) - 1)] for i in range(len(col))]     # the note that sounds at each row
        astray.append(sum(abs(v * (len(notes) - 1) - notes.index(t)) > 1.25 for v, t in zip(rows, then)) / len(rows))
        rho = rank_corr(rows, then) if len(col) > n else rank_corr(u, track)
        voices.append({"column": name, "notes": len(set(track)), "changes_per_s": round(changes / seconds, 2),
                       "follows": None if rho is None else round(rho, 3)})
        pan = 0.5 if len(pitch) == 1 else 0.2 + 0.6 * k / (len(pitch) - 1)
        gl, gr = math.cos(pan * math.pi / 2), math.sin(pan * math.pi / 2)
        for i, s in enumerate(voice(track, b, gain, phase=(k * 397) % 1024)):
            left[i] += s * gl
            right[i] += s * gr
    plucks = dropped = 0
    if hits:
        prev, wait = hits[0], -1
        for i, v in enumerate(hits[1:], 1):
            at = int(i * (n - 1) / (len(hits) - 1))
            if v > prev and at <= wait:
                dropped += 1
            elif v > prev:
                extra = array.array("f", bytes(4 * total))[:min(total - at * (RATE // CTRL), RATE)]
                pluck(extra, 0, tracks[plucks % len(tracks)][at] + 12, 0.35)
                for j, s in enumerate(extra):
                    left[at * (RATE // CTRL) + j] += s * 0.7
                    right[at * (RATE // CTRL) + j] += s * 0.7
                plucks, wait = plucks + 1, at + 4
            prev = v
    fade = int(0.03 * RATE)
    for i in range(min(fade, total // 2)):
        for ch in (left, right):
            ch[i] *= i / fade
            ch[total - 1 - i] *= i / fade
    top = max(max(map(abs, left)), max(map(abs, right)), 1e-9)
    if top > TOP:
        for ch in (left, right):
            for i in range(total):
                ch[i] *= TOP / top
    root, mode = parse_key(key)
    bad = ["%s: a note outside the key" % v["column"] for v, t in zip(voices, tracks) if any((x - root) % 12 not in MODES[mode] for x in t)]
    bad += ["%s: pitch does not follow the column, %d%% of its rows are off by more than a step" % (v["column"], round(100 * o))
            for v, o in zip(voices, astray) if o > 0.1]
    notes_ = ["%s: never changes note" % v["column"] for v in voices if v["follows"] is None]
    notes_ += ["%s: %d steps a second, averaged to %d" % (name, len(col) / seconds, CTRL) for name, col in pitch if len(col) > n]
    notes_ += ["%d events closer than 50 ms to the one before have no pluck of their own" % dropped] if dropped else []
    bad += ["%s: %.1f note changes a second, a blur; smooth the column or raise --seconds" % (v["column"], v["changes_per_s"])
            for v in voices if v["changes_per_s"] > BUSY]
    return left, right, {"key": key, "from_note": notes[0], "to_note": notes[-1], "range": [lo, hi], "voices": voices,
                         "plucks": plucks, "seconds": round(total / RATE, 2), "peak": round(min(top, TOP), 3), "problems": bad, "remarks": notes_}


def write_wav(path, left, right):
    pcm = array.array("h", bytes(4 * len(left)))
    pcm[0::2] = array.array("h", (int(max(-1, min(1, v)) * 32767) for v in left))
    pcm[1::2] = array.array("h", (int(max(-1, min(1, v)) * 32767) for v in right))
    if sys.byteorder == "big":
        pcm.byteswap()
    with open(path, "wb") as f, wave.open(f, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- a small simulation to hear it with
def blobs(voices, seed, seconds, rate=20):
    """Blobs bouncing slowly in a box: {y1.., crowding, collisions}."""
    s = (seed * 2654435761 + 1) % 2 ** 32

    def rnd():
        nonlocal s
        s = (s * 1664525 + 1013904223) % 2 ** 32
        return s / 2 ** 32
    pos = [[rnd(), rnd(), (rnd() - 0.5) * 0.24, (rnd() - 0.5) * 0.24] for _ in range(voices)]
    out = {"y%d" % (i + 1): [] for i in range(voices)}
    out["crowding"], out["collisions"], near, count = [], [], set(), 0
    for _ in range(int(seconds * rate) + 1):
        crowd, now = 0.0, set()
        for i, p in enumerate(pos):
            for a in (0, 1):
                p[a] += p[a + 2] / rate
                if not 0 <= p[a] <= 1:
                    p[a], p[a + 2] = min(1.0, max(0.0, p[a])), -p[a + 2]
            for j in range(i):
                d = math.hypot(p[0] - pos[j][0], p[1] - pos[j][1])
                crowd += 1 / (1 + (d / 0.15) ** 2)
                if d < 0.12:
                    now.add((j, i))
        count += len(now - near)
        near = now
        for i, p in enumerate(pos):
            out["y%d" % (i + 1)].append(round(p[1], 5))
        out["crowding"].append(round(crowd, 5))
        out["collisions"].append(count)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("map", "demo"):
        s = sub.add_parser(name)
        if name == "map":
            s.add_argument("file")
            s.add_argument("--pitch", required=True, help="columns, one voice each, comma-separated")
            s.add_argument("--bright", help="column that opens the filter")
            s.add_argument("--hit", help="column that plucks a note when it goes up, 20 a second at most")
            s.add_argument("--time", help="column with the time of each row")
            s.add_argument("--each", action="store_true", help="scale each pitch column by its own range")
            s.add_argument("--range", help="lowest,highest value for the pitch columns, to compare runs")
        else:
            s.add_argument("--voices", type=int, default=6)
            s.add_argument("--seed", type=int, default=1)
            s.add_argument("--csv", help="also write the simulation's numbers")
        s.add_argument("--key", default="A minor pentatonic")
        s.add_argument("--low", type=int, default=45, help="lowest MIDI note (default 45 = A2)")
        s.add_argument("--octaves", type=int, default=3)
        s.add_argument("--seconds", type=float, default=20.0)
        s.add_argument("--out", required=True, help="WAV file to write")
    a = ap.parse_args(argv)
    try:
        if not 1 <= a.seconds <= 600 or not 1 <= a.octaves <= 6 or not 21 <= a.low <= 108 - 12 * a.octaves:
            raise ValueError("--seconds 1 to 600, --octaves 1 to 6, --low from 21, top note at most 108")
        used = a.file if a.cmd == "map" else a.csv or ""
        if os.path.normcase(os.path.realpath(used)) == os.path.normcase(os.path.realpath(a.out)) or (
                os.path.exists(used) and os.path.exists(a.out) and os.path.samefile(used, a.out)):
            raise ValueError("--out would overwrite the numbers in %s" % a.out)
        span = None
        if a.cmd == "demo":
            if not 1 <= a.voices <= 16:
                raise ValueError("--voices goes from 1 to 16")
            data = blobs(a.voices, a.seed, a.seconds)
            pitch, bright, hits, each = [(k, v) for k, v in data.items() if k[0] == "y"], data["crowding"], data["collisions"], False
            span = (0.0, 1.0)
            if a.csv:
                with open(a.csv, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f, lineterminator="\n")
                    w.writerow(data)
                    w.writerows(zip(*data.values()))
        else:
            data = read_csv(a.file, a.time, (a.hit,))
            names = [c.strip() for c in a.pitch.split(",") if c.strip()]
            if not 1 <= len(names) <= 16:
                raise ValueError("--pitch takes 1 to 16 columns")
            pitch, each = [(c, pick(data, c)) for c in names], a.each
            bright, hits = (pick(data, c) if c else None for c in (a.bright, a.hit))
            if a.range:
                lo, _, hi = a.range.partition(",")
                span = (float(lo), float(hi))
                if not -math.inf < span[0] < span[1] < math.inf:
                    raise ValueError("--range is lowest,highest")
                if each:
                    raise ValueError("--each and --range exclude each other")
        left, right, report = play(pitch, bright, hits, a.key, a.low, a.octaves, a.seconds, each, span)
        write_wav(a.out, left, right)
    except (ValueError, OSError, csv.Error) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    print(json.dumps(dict({"ok": not report["problems"], "out": a.out}, **report)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

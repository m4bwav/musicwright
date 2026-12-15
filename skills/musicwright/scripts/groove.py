"""Drum microtiming: how far each hit sits from the beat grid, per band and per step of the bar, in milliseconds.

Standard-library Python 3.9+. The caller (mw.py groove) decodes the audio with ffmpeg into one mono float signal
per band (low for the kick, mid for the snare, high for the hats) and hands them over with the tempo. Every bar
is stacked on the others: each onset goes to the nearest step of a 16-step (by default) bar on a grid fitted to
one band's hits, and each step reports the mean, median and spread of its hits' offsets. Negative is early.

harvestwright: luckystrike-dilla-groove https://www.theluckystrike.co.uk/writing/dilla blog - 2026-12-15
(method only: a drum machine write-up that measured snares sitting 9-30 ms ahead of the beat on 2000-era records
by stacking every bar of a short clip against the grid; no code was published, this is written fresh)
"""
import math

HOP_S = 0.001  # 1 ms frames
WIN_S = 0.004  # 4 ms energy window; a frame's time is the window's end
RISE_FRAMES = 3  # level rise measured over 3 ms
MIN_GAP_S = 0.05  # two onsets in one band at least 50 ms apart
LOOK_S = 0.03  # the hit's peak is looked for in the 30 ms after its rise
FLOOR_DB = 30.0  # onsets more than 30 dB under the band's loudest frame are ignored (bleed, tails)
MAIN_DB = 6.0  # the grid is fitted to the anchor band's hits within 6 dB of its loudest hit
ALIGN_S = 0.004  # a band onset within 4 ms of an unfiltered one is the same hit, for measuring the filter delay
REF = "all"  # the unfiltered signal: when it comes with bands, it times them and is not reported itself


def envelope_db(x, rate):
    """Frame levels in dB: mean square over WIN_S, every HOP_S, from a running sum (linear in the length)."""
    hop, win = max(1, int(round(rate * HOP_S))), max(1, int(round(rate * WIN_S)))
    acc, cum = 0.0, [0.0]
    for v in x:
        acc += v * v
        cum.append(acc)
    env = []
    for i in range(0, max(len(x) - win, 0) + 1, hop):
        s = (cum[i + win] - cum[i]) / win
        env.append(10 * math.log10(s) if s > 1e-14 else -140.0)
    return env, hop / rate, win / rate


def onsets(x, rate):
    """Onsets as (seconds, peak dB): rises of the level, each placed where the level first gets halfway (in dB)
    from the quiet before the hit to the hit's peak. A sudden attack crosses that point within a fraction of a
    millisecond of its start, so hits of one kit share the same small bias."""
    env, hop, win = envelope_db(x, rate)
    if not env:
        return []
    top = max(env)
    rise = [0.0] * len(env)
    for i in range(RISE_FRAMES, len(env)):
        rise[i] = max(0.0, env[i] - env[i - RISE_FRAMES])
    mean = sum(rise) / len(rise)
    sd = math.sqrt(sum((v - mean) ** 2 for v in rise) / len(rise))
    thr = max(mean + 3 * sd, 6.0)
    gap, look, last, out = int(MIN_GAP_S / hop), int(LOOK_S / hop), -10 ** 9, []
    i = 1
    while i < len(env) - 1:
        if rise[i] > thr and rise[i] >= rise[i - 1] and rise[i] >= rise[i + 1] and i - last >= gap:
            seg = env[i:i + look]
            pk = max(seg)
            if pk >= top - FLOOR_DB:
                before = env[max(0, i - 20):max(1, i - RISE_FRAMES)]
                quiet = min(before) if before else env[0]
                half = quiet + (pk - quiet) / 2
                j = max(0, i - 20)
                while j < i + look and env[j] < half:
                    j += 1
                # interpolate between frames j-1 and j for sub-millisecond placement
                frac = 0.0
                if j > 0 and env[j] != env[j - 1]:
                    frac = (half - env[j - 1]) / (env[j] - env[j - 1])
                t = (j - 1 + frac) * hop + win
                out.append((t, pk))
                last = i
                i += gap
                continue
        i += 1
    return out


def beat_phase(times, period):
    """The phase (seconds, 0 to period) that puts the most hits near a beat, each scored 1 on the beat falling to 0
    an eighth of a beat away, searched in 1 ms steps."""
    win = period / 8
    best, phase = -1.0, 0.0
    steps = max(1, int(period * 1000))
    for s in range(steps):
        ph = period * s / steps
        score = 0.0
        for t in times:
            d = (t - ph) / period
            d = abs(d - round(d)) * period
            if d <= win:
                score += 1 - d / win
        if score > best:
            best, phase = score, ph
    return phase


def fit_grid(times, period, phase):
    """A least-squares line (phase, period) through the hit times within an eighth of a beat of the grid at
    `phase`, refined three times. Returns (phase, period, hits used) or None with under 3 such hits."""
    if len(times) < 3:
        return None
    win = period / 8

    def near(ph, per):
        pts = []
        for t in times:
            k = round((t - ph) / per)
            if abs(t - (ph + k * per)) <= win:
                pts.append((k, t))
        return pts

    ph, per = phase, period
    pts = near(ph, per)
    for _ in range(3):
        if len(pts) < 3:
            return None
        n = len(pts)
        mk = sum(k for k, _ in pts) / n
        mt = sum(t for _, t in pts) / n
        skk = sum((k - mk) ** 2 for k, _ in pts)
        if skk <= 0:
            ph = mt - mk * per
        else:
            per = sum((k - mk) * (t - mt) for k, t in pts) / skk
            ph = mt - per * mk
        pts = near(ph, per)
    return ph, per, len(pts)


def align(band, ref):
    """A band filter delays its onsets (a 150 Hz lowpass by about a millisecond); the unfiltered signal's onsets do
    not. The band's delay is the median gap from its loudest hits to the nearest unfiltered onset within
    ALIGN_S, and every band onset moves back by it. Returns (onsets, delay ms) or (onsets, None) with under
    3 matches."""
    if not band or not ref:
        return band, None
    top = max(p for _, p in band)
    rt = sorted(t for t, _ in ref)
    gaps = []
    for t, p in band:
        if p < top - MAIN_DB:
            continue
        near = min(rt, key=lambda r: abs(r - t))
        if abs(near - t) <= ALIGN_S:
            gaps.append(t - near)
    if len(gaps) < 3:
        return band, None
    gaps.sort()
    d = gaps[len(gaps) // 2]
    return [(t - d, p) for t, p in band], round(d * 1000, 2)


def _stats(v):
    n = len(v)
    m = sum(v) / n
    s = sorted(v)
    med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    sd = math.sqrt(sum((a - m) ** 2 for a in v) / n)
    return round(m, 1), round(med, 1), round(sd, 1)


def swing_pct(by_step, step_s, span):
    """Swing of note pairs `span` steps apart (the eighths: half a beat; the sixteenths: 1 step): where the off
    note sits in its pair, as a percent (50 straight, 66.7 triplet), from the median offsets of the on and off
    steps. None when either side has under 2 hits."""
    on = [o for k, offs in by_step.items() for o in offs if k % (2 * span) == 0]
    off = [o for k, offs in by_step.items() for o in offs if k % (2 * span) == span]
    if len(on) < 2 or len(off) < 2:
        return None
    mo, mf = sorted(on)[len(on) // 2], sorted(off)[len(off) // 2]
    return round(50 * (1 + (mf - mo) / 1000 / (span * step_s)), 1)


def measure(bands, rate, bpm, steps=16, beats=4, anchor="low", first_beat=None, max_share=0.25):
    """bands: {name: samples}. Returns the groove report (a dict) or raises ValueError with the reason."""
    if bpm <= 0:
        raise ValueError("--bpm must be above 0")
    if steps % beats:
        raise ValueError("--steps must be a whole multiple of --beats")
    hits = {name: onsets(x, rate) for name, x in bands.items()}
    latency = {}
    if REF in hits and len(hits) > 1:
        ref_hits = hits.pop(REF)
        for name in list(hits):
            hits[name], latency[name] = align(hits[name], ref_hits)
    top = {name: max((p for _, p in h), default=0.0) for name, h in hits.items()}
    order = [anchor] if anchor in hits else []
    order += sorted((n for n in hits if n not in order), key=lambda n: -len(hits[n]))
    period = 60.0 / bpm
    # the grid follows each band's main hits only: a snare body or a hat leaking into a band sits lower
    main = {name: [t for t, p in h if p >= top[name] - MAIN_DB] for name, h in hits.items()}
    # which offset is the beat: where most main hits of all bands land (a sparse kick part alone is ambiguous)
    phase = first_beat if first_beat is not None else beat_phase([t for v in main.values() for t in v], period)
    fit, used = None, None
    for name in order:
        fit = fit_grid(main[name], period, phase)
        if fit:
            used = name
            break
    if not fit:
        raise ValueError("fewer than 3 hits near a beat in any band; check --bpm (the tempo, not double or half)")
    ph, per, n_fit = fit
    # the bar starts on the grid beat nearest --first-beat, else nearest the first main kick (low band), else the
    # anchor's first main hit
    lead = "low" if main.get("low") else used
    ref = first_beat if first_beat is not None else min(main[lead])
    t0 = ph + round((ref - ph) / per) * per
    spb = steps // beats
    step_s = per / spb
    limit = max_share * step_s
    report = {}
    for name, ts in hits.items():
        by_step, lev, off_grid = {}, {}, 0
        for t, pk in ts:
            u = (t - t0) / step_s
            k = round(u)
            off = (t - (t0 + k * step_s)) * 1000
            if abs(off) > limit * 1000:
                off_grid += 1
                continue
            by_step.setdefault(k % steps, []).append(off)
            lev.setdefault(k % steps, []).append(pk - top[name])
        rows = []
        for k in sorted(by_step):
            m, med, sd = _stats(by_step[k])
            rows.append({"step": k + 1, "beat": f"{k // spb + 1}.{k % spb + 1}", "hits": len(by_step[k]),
                         "mean_ms": m, "median_ms": med, "sd_ms": sd,
                         "level_db": round(sum(lev[k]) / len(lev[k]), 1)})
        allo = [o for v in by_step.values() for o in v]
        row = {"onsets": len(ts), "on_grid": len(allo), "off_grid": off_grid, "steps": rows}
        if allo:
            row["mean_ms"], row["median_ms"], row["sd_ms"] = _stats(allo)
        sw = {}
        if spb % 2 == 0:
            v = swing_pct(by_step, step_s, spb // 2)
            if v is not None:
                sw["eighth"] = v
        if spb >= 4:
            v = swing_pct(by_step, step_s, 1)
            if v is not None:
                sw["sixteenth"] = v
        if sw:
            row["swing_pct"] = sw
        report[name] = row
    return {"bpm_given": bpm, "bpm_fitted": round(60.0 / per, 3), "anchor": used, "anchor_hits_fitted": n_fit,
            "first_beat_s": round(t0, 4), "step_ms": round(step_s * 1000, 1), "steps": steps, "beats": beats,
            "max_offset_ms": round(limit * 1000, 1), "band_delay_ms": latency, "bands": report}
